#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
每日信号扫描：大阴线+收MA20下  ∪  大阴线后续阴
口径来源：复盘/纸面交易/形态回测_20261229.md（新浪日K，不复权，剔ST/退市）
主策略：当日信号只数 >= 500 → 次日开盘等权买入全部信号，买入次日收盘卖出
备选：⑮ 收位<0.1 & 量比1.3~2.5 & 连阴>=2 ；⑦ 量比1.3~2.5 & 收位<0.2 & 距MA60<-10% & 连阴>=2

用法：
  python scan_daily.py                 # 以最新完整交易日为信号日
  python scan_daily.py --date 2026-12-28
  python scan_daily.py --no-verify     # 跳过台账回填
"""
import sys, os, json, time, csv, urllib.request, urllib.error, argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent
OUT = BASE / "out"
LEDGER = BASE / "signals.csv"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
KLINE = "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol={sym}&scale=240&ma=no&datalen={n}"
LIST = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData?page={p}&num=100&sort=symbol&asc=1&node={node}"
KLINE_N = 110          # 需 >= 62 根，留停牌缓冲
WORKERS = 24
BIG_N = 500            # 主策略门槛：当日信号只数

def fetch(url, timeout=15, tries=3):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(0.6 * (k + 1))
    raise last

# ---------------- 代码表 ----------------
def _page(args):
    node, p = args
    try:
        t = fetch(LIST.format(p=p, node=node), timeout=12)
        return json.loads(t) if t and t.strip() not in ("null", "[]") else []
    except Exception:
        return []

def get_codes():
    jobs = [(node, p) for node in ("sh_a", "sz_a") for p in range(1, 51)]
    rows = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for r in ex.map(_page, jobs):
            rows.extend(r)
    seen, out = set(), []
    for x in rows:
        sym = x.get("symbol", "")
        name = x.get("name", "") or ""
        code = x.get("code", "") or sym[2:]
        if not sym or sym in seen:
            continue
        if "ST" in name.upper() or "退" in name:
            continue
        # 只保留 A 股常见前缀
        if not (sym.startswith("sh6") or sym.startswith("sz0") or sym.startswith("sz3")):
            continue
        seen.add(sym)
        out.append((sym, code, name))
    out.sort(key=lambda z: z[1])
    return out

# ---------------- 日K ----------------
def _kline(sym):
    try:
        t = fetch(KLINE.format(sym=sym, n=KLINE_N), timeout=12, tries=2)
        a = json.loads(t)
    except Exception:
        return sym, None
    if not isinstance(a, list) or len(a) < 65:
        return sym, None
    bars = []
    for b in a:
        try:
            bars.append((b["day"], float(b["open"]), float(b["high"]), float(b["low"]),
                         float(b["close"]), float(b["volume"])))
        except Exception:
            continue
    if len(bars) < 65:
        return sym, None
    return sym, bars

def fetch_all(codes):
    data = {}
    fail = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(_kline, s): s for s, _, _ in codes}
        done = 0
        for f in as_completed(futs):
            sym, bars = f.result()
            done += 1
            if bars is None:
                fail.append(sym)
            else:
                data[sym] = bars
            if done % 1000 == 0:
                print(f"  K线 {done}/{len(codes)}  {time.time()-t0:.0f}s", flush=True)
    print(f"  抓取完成 {len(data)}/{len(codes)}，失败 {len(fail)}，用时 {time.time()-t0:.0f}s")
    return data, fail

# ---------------- 指标 ----------------
def limit_pct(code):
    if code.startswith(("300", "301", "688", "689")):
        return 0.20
    return 0.10

def zt_price(prev_close, code):
    return round(prev_close * (1 + limit_pct(code)) + 1e-9, 2)

def yin_streak(bars, i):
    n = 0
    j = i
    while j >= 0 and bars[j][4] < bars[j][1]:
        n += 1
        j -= 1
    return n

def big_yin(bars, i):
    """第 i 根是否大阴线：收<开、实体>=4%、跌幅>=5%"""
    if i < 1:
        return False
    d, o, h, l, c, v = bars[i]
    pc = bars[i - 1][4]
    if pc <= 0:
        return False
    return (c < o) and ((o - c) / pc >= 0.04) and (c / pc - 1 <= -0.05)

def analyze(bars, i):
    """返回第 i 根的指标 dict；数据不足返回 None"""
    if i < 60 or i >= len(bars):
        return None
    d, o, h, l, c, v = bars[i]
    pc = bars[i - 1][4]
    if pc <= 0 or c <= 0:
        return None
    ret = c / pc - 1
    body = abs(c - o) / pc
    ma20 = sum(b[4] for b in bars[i - 19:i + 1]) / 20.0
    ma60 = sum(b[4] for b in bars[i - 59:i + 1]) / 60.0
    v5 = sum(b[5] for b in bars[i - 5:i]) / 5.0
    vr = v / v5 if v5 > 0 else 0.0
    rng = h - l
    cpos = (c - l) / rng if rng > 0 else 0.5
    ys = yin_streak(bars, i)
    dist60 = c / ma60 - 1 if ma60 > 0 else 0.0
    by_today = big_yin(bars, i)
    A = by_today and c < ma20
    B = big_yin(bars, i - 1) and (c < o)
    f15 = (cpos < 0.1) and (1.3 <= vr <= 2.5) and (ys >= 2)
    f07 = (1.3 <= vr <= 2.5) and (cpos < 0.2) and (dist60 < -0.10) and (ys >= 2)
    return dict(day=d, open=o, high=h, low=l, close=c, chg=ret * 100, body=body * 100,
                vr=vr, cpos=cpos, ys=ys, dist60=dist60 * 100, A=A, B=B,
                f15=f15, f07=f07, ma20=ma20)

def kind_of(x):
    if x["A"] and x["B"]:
        return "AB"
    return "A" if x["A"] else ("B" if x["B"] else "")

# ---------------- 报告 ----------------
def fmt_row(r):
    return "| {} | {} | {:.2f} | {:.2f} | {:.2f} | {:.2f} | {:.2f} | {} | {:.1f} | {} | {} | {} |".format(
        r["code"], r["name"], r["close"], r["chg"], r["body"], r["vr"], r["cpos"], r["ys"],
        r["dist60"], r["kind"], "✓" if r["f15"] else "", "✓" if r["f07"] else "")

HEAD = "| 代码 | 名称 | 收盘 | 跌幅% | 实体% | 量比 | 收位 | 连阴 | 距MA60% | 类型 | ⑮ | ⑦ |\n|---|---|---|---|---|---|---|---|---|---|---|---|"

def section(title, rows, limit=50):
    s = [f"### {title}（{len(rows)} 只）\n"]
    if not rows:
        s.append("（无）\n")
        return "\n".join(s)
    s.append(HEAD)
    show = rows if len(rows) <= limit else sorted(rows, key=lambda r: -r["vr"])[:limit]
    for r in show:
        s.append(fmt_row(r))
    if len(rows) > limit:
        s.append(f"\n> 仅列量比最高的 {limit} 只，全量见 `out/信号明细_{rows[0]['day'].replace('-', '')}.csv`")
    s.append("")
    return "\n".join(s)

# ---------------- 台账 ----------------
COLS = ["signal_date", "code", "name", "kind", "groups", "close", "chg_pct", "body_pct", "vr",
        "close_pos", "yin_streak", "dist_ma60", "f15", "f07", "buy_date", "buy_open",
        "can_buy", "sell_date", "sell_close", "ret_pct"]

def load_ledger():
    if not LEDGER.exists():
        return []
    with open(LEDGER, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def save_ledger(rows):
    with open(LEDGER, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)

def verify_ledger(rows, data, codes):
    """回填：买入日=信号日后首根K线；卖=买入日后首根K线收盘；开盘涨停=买不到"""
    nm = {c: n for _, c, n in codes}
    changed = 0
    for r in rows:
        if r.get("sell_date"):
            continue
        if not r.get("signal_date"):
            continue
        sym = ("sh" if r["code"].startswith("6") else "sz") + r["code"]
        bars = data.get(sym)
        if not bars:
            continue
        idx = None
        for k, b in enumerate(bars):
            if b[0] == r["signal_date"]:
                idx = k
                break
        if idx is None or idx + 1 >= len(bars):
            continue
        bb = bars[idx + 1]  # 买入日
        if not r.get("buy_date"):
            r["buy_date"] = bb[0]
            r["buy_open"] = f"{bb[1]:.3f}"
            zt = zt_price(bars[idx][4], r["code"])
            r["can_buy"] = "1" if bb[1] < zt - 1e-6 else "0"
            changed += 1
        if idx + 2 <= len(bars) - 1:
            sb = bars[idx + 2]
            r["sell_date"] = sb[0]
            r["sell_close"] = f"{sb[4]:.3f}"
            bo = float(r["buy_open"])
            r["ret_pct"] = f"{(sb[4] / bo - 1) * 100:.2f}"
            changed += 1
    return changed

def summarize_days(rows, n=10):
    days = {}
    for r in rows:
        d = r["signal_date"]
        if not d:
            continue
        x = days.setdefault(d, dict(n=0, buy=0, win=0, rets=[], kinds=Counter()))
        x["n"] += 1
        if r.get("ret_pct") not in (None, ""):
            if r.get("can_buy") == "0":
                continue
            x["buy"] += 1
            v = float(r["ret_pct"])
            x["rets"].append(v)
            if v > 0:
                x["win"] += 1
    out = []
    for d in sorted(days)[-n:]:
        x = days[d]
        if x["buy"]:
            out.append((d, x["n"], x["buy"], x["win"] / x["buy"] * 100,
                        sum(x["rets"]) / x["buy"]))
        else:
            out.append((d, x["n"], 0, None, None))
    return out

# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--no-verify", action="store_true")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print("1) 取代码表 ...", flush=True)
    codes = get_codes()
    print(f"   A股（剔ST/退市）{len(codes)} 只")

    print("2) 抓日K（新浪，不复权）...", flush=True)
    data, fail = fetch_all(codes)

    # 最新交易日（众数）
    cnt = Counter(b[-1][0] for b in data.values() if b)
    latest = args.date or cnt.most_common(1)[0][0]
    print(f"3) 信号日 = {latest}（覆盖 {cnt.get(latest, 0)} 只）")

    sigs = []
    n_eval = 0
    for sym, code, name in codes:
        bars = data.get(sym)
        if not bars:
            continue
        if args.date:
            idx = None
            for k, b in enumerate(bars):
                if b[0] == latest:
                    idx = k
                    break
        else:
            idx = len(bars) - 1 if bars[-1][0] == latest else None
        if idx is None:
            continue
        x = analyze(bars, idx)
        if x is None:
            continue
        n_eval += 1
        if x["A"] or x["B"]:
            x.update(code=code, name=name)
            x["kind"] = kind_of(x)
            sigs.append(x)

    # 台账
    ledger = load_ledger()
    if not args.no_verify:
        ch = verify_ledger(ledger, data, codes)
        print(f"4) 台账回填变更 {ch} 处")

    # 追加今日信号（同日先去重）
    if not args.date or True:
        ledger = [r for r in ledger if r.get("signal_date") != latest]
        for s in sigs:
            grp = []
            if s["f15"]:
                grp.append("f15")
            if s["f07"]:
                grp.append("f07")
            ledger.append(dict(signal_date=latest, code=s["code"], name=s["name"], kind=s["kind"],
                               groups="+".join(grp), close=f"{s['close']:.3f}", chg_pct=f"{s['chg']:.2f}",
                               body_pct=f"{s['body']:.2f}", vr=f"{s['vr']:.3f}", close_pos=f"{s['cpos']:.3f}",
                               yin_streak=s["ys"], dist_ma60=f"{s['dist60']:.2f}",
                               f15="1" if s["f15"] else "0", f07="1" if s["f07"] else "0",
                               buy_date="", buy_open="", can_buy="", sell_date="", sell_close="", ret_pct=""))
        save_ledger(ledger)

    N = len(sigs)
    nA = sum(1 for s in sigs if s["A"])
    nB = sum(1 for s in sigs if s["B"])
    nAB = sum(1 for s in sigs if s["A"] and s["B"])
    f15 = [s for s in sigs if s["f15"]]
    f07 = [s for s in sigs if s["f07"]]

    # 档位
    if N >= BIG_N:
        tier = "执行档（当日信号 ≥500 只）"
        action = ("次日（T+1）开盘价等权买入「全部信号」；持有到买入次日（T+2）收盘价卖出。"
                  "开盘即涨停（买不到）的剔除。回测该档：胜率 63.4%，期望 +1.79%/笔，2026 +1.28%，2026H2 +0.96%。")
    else:
        tier = "观望档（当日信号 <500 只）"
        old = None
        for lo, hi in [(0, 5), (5, 10), (10, 30), (30, 100), (100, 500)]:
            if lo <= N < hi:
                old = (lo, hi)
        action = ("主策略不执行（次日不买）。回测该只数区间历史期望为负或接近零（<5只 −0.98%，"
                  "5~10 −0.59%，10~30 −0.14%，30~100 +0.07%，100~500 −0.33%）。"
                  "仅作记录；备选观察池见 ⑮/⑦ 清单（小额、独立于主策略）。")

    # 写报告
    ymd = latest.replace("-", "")
    lines = []
    lines.append(f"# 每日信号 · {latest}\n")
    lines.append(f"> 生成时间 {datetime.now().strftime('%Y-%m-%d %H:%M')} ｜ 数据源：新浪日K（不复权）｜ "
                 f"全市场有效样本 {n_eval} 只（已剔 ST/退市/停牌）\n")
    lines.append("## 0. 结论\n")
    lines.append(f"- **档位：{tier}**")
    lines.append(f"- **信号总数：{N} 只**（A 大阴+收MA20下 {nA}；B 大阴后续阴 {nB}；重叠 {nAB}）")
    lines.append(f"- **动作：{action}**\n")
    lines.append("## 1. 口径（固定）\n")
    lines.append("- 大阴线：收<开、实体≥4%（|收−开|/前收）、跌幅≥5%")
    lines.append("- A = 当日大阴线 且 收盘<MA20；B = 前一日大阴线 且 当日收阴（收<开）")
    lines.append("- 量比 vr = 当日成交量 / 前5日均量（不含当日）；收位 = (收−低)/(高−低)；连阴 = 连续收阴天数；距MA60 = 收盘/MA60−1")
    lines.append("- ⑮ = 收位<0.1 且 1.3≤vr≤2.5 且 连阴≥2；⑦ = 1.3≤vr≤2.5 且 收位<0.2 且 距MA60<−10% 且 连阴≥2\n")
    lines.append(section("⑮ 收位<0.1 & vr1.3~2.5 & 连阴≥2", f15, 100))
    lines.append(section("⑦ vr1.3~2.5 & 收位<0.2 & 距MA60<-10% & 连阴≥2", f07, 100))
    lines.append(section("全部信号", sigs, 60 if N > 60 else 1000))
    # 历史实际结果
    lines.append("## 2. 台账回填（近 10 个信号日实际结果：次日开盘买、T+2 收盘卖）\n")
    lines.append("| 信号日 | 信号数 | 可买数 | 胜率 | 平均收益% |\n|---|---|---|---|---|")
    for d, n, buy, wr, avg in summarize_days(ledger, 10):
        if buy:
            lines.append(f"| {d} | {n} | {buy} | {wr:.1f}% | {avg:+.2f} |")
        else:
            lines.append(f"| {d} | {n} | 0 | — | — |")
    lines.append("")
    lines.append("> 说明：累计统计以 `signals.csv` 为准；历史回测含全部 2025-01~2026-12 样本，非本台账。")
    lines.append("> 未计交易费用（约 0.10%/笔）；口径为 AI 操作化假设，回测来源 `形态回测_20261229.md`。")

    report = "\n".join(lines) + "\n"
    rp = OUT / f"信号_{ymd}.md"
    rp.write_text(report, encoding="utf-8")

    # 全量明细 CSV
    dp = OUT / f"信号明细_{ymd}.csv"
    with open(dp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["code", "name", "close", "chg_pct", "body_pct", "vr", "close_pos", "yin_streak", "dist_ma60", "kind", "f15", "f07"])
        for s in sorted(sigs, key=lambda r: -r["vr"]):
            w.writerow([s["code"], s["name"], f"{s['close']:.2f}", f"{s['chg']:.2f}", f"{s['body']:.2f}",
                        f"{s['vr']:.2f}", f"{s['cpos']:.2f}", s["ys"], f"{s['dist60']:.1f}", s["kind"],
                        1 if s["f15"] else 0, 1 if s["f07"] else 0])

    print(f"5) 报告 {rp}")
    print(f"   明细 {dp}")
    print(f"   信号 {N} 只（A {nA} / B {nB} / 重叠 {nAB}），⑮ {len(f15)} 只，⑦ {len(f07)} 只")
    print(f"   档位：{tier}")
    print(f"   总耗时 {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
