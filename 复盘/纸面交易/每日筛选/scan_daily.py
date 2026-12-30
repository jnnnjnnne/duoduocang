#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
每日信号扫描 v2（只做主板）：大阴线+收MA20下 ∪ 大阴线后续阴
口径来源：复盘/纸面交易/形态回测_20261229.md + 2026-12-29 四维量化/暴跌日追加

规则（全部满足才买，缺一不买）：
  [日级]  主板信号只数 >= 400
  [大盘]  通达信口径跌停家数 >= 60 家（全A 含ST 含20cm，读 out/tdx_limit_YYYYMMDD.json）
          或  主板等权跌幅 <= -2.5%
          两种口径二选一（或关系）；无通达信文件时回退脚本自算（主板剔ST）
  [个股]  量比 vr >= 1.0  且  距MA60 < -10%
  [板块]  所属行业当日平均跌幅 <= -3%
  [风控]  黑名单剔除 + 近30条公告无硬风险关键词（立案/处罚/造假/退市风险等）
执行：T+1 开盘价等权买入合格清单，T+2 收盘价卖出；开盘涨停剔除、开盘跌停不买。

用法：
  python scan_daily.py
  python scan_daily.py --date 2026-12-28
  python scan_daily.py --no-verify --no-ann
"""
import sys, json, time, csv, urllib.request, argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent
OUT = BASE / "out"
LEDGER = BASE / "signals.csv"
BLACK = BASE / "blacklist.csv"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
KLINE = "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol={sym}&scale=240&ma=no&datalen={n}"
LIST = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData?page={p}&num=100&sort=symbol&asc=1&node={node}"
HY = "https://vip.stock.finance.sina.com.cn/q/view/newSinaHy.php"
F10 = "https://emweb.securities.eastmoney.com/PC_HSF10/CompanySurvey/PageAjax?code={sym}"
IND_CACHE = BASE / "industry_map.json"
ANN = "https://np-anotice-stock.eastmoney.com/api/security/ann?sr=-1&page_size=30&page_index=1&ann_type=A&client_source=web&stock_list={code}"
KLINE_N = 110

BIG_N = 400
DT_MIN = 60
MKT_MIN = -2.5
VR_MIN = 1.0
D60_MAX = -10.0
IND_RET = -3.0
IND_RATIO = 15.0

RISK_HARD = ["立案", "行政处罚", "警示函", "监管函", "纪律处分", "公开谴责", "通报批评",
             "虚假记载", "重大遗漏", "误导性陈述", "财务造假", "退市风险", "终止上市",
             "暂停上市", "重大违法", "资金占用", "违规担保", "无法表示意见", "否定意见",
             "会计差错", "失信", "被冻结"]
RISK_SOFT = ["问询函", "关注函", "监管工作函", "股份冻结", "被执行", "诉讼", "仲裁",
             "减持", "质押", "预亏", "业绩预减", "风险提示"]

def fetch(url, timeout=15, tries=3):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(0.5 * (k + 1))
    raise last

def fetch_gbk(url, timeout=15, tries=2):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=timeout).read().decode("gbk", "ignore")
        except Exception:
            time.sleep(0.5)
    return ""

# ---------------- 代码表：只做主板 ----------------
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
        if code.startswith(("300", "301", "688", "689")):
            continue
        if not (sym.startswith("sh6") or sym.startswith("sz0")):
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
    data, fail, t0 = {}, [], time.time()
    with ThreadPoolExecutor(max_workers=24) as ex:
        futs = {ex.submit(_kline, s): s for s, _, _ in codes}
        for f in as_completed(futs):
            sym, bars = f.result()
            if bars is None:
                fail.append(sym)
            else:
                data[sym] = bars
    if fail:
        retry, fail = fail, []
        with ThreadPoolExecutor(max_workers=6) as ex:
            for f in as_completed({ex.submit(_kline, s): s for s in retry}):
                sym, bars = f.result()
                if bars is None:
                    fail.append(sym)
                else:
                    data[sym] = bars
    print(f"   日K {len(data)}/{len(codes)}，失败 {len(fail)}，{time.time()-t0:.0f}s")
    return data, fail

# ---------------- 行业映射 ----------------
def get_industry(codes):
    """行业映射：东财 F10 EM2016 一级行业；本地缓存，只补抓新增股票"""
    mp = {}
    if IND_CACHE.exists():
        try:
            mp = json.loads(IND_CACHE.read_text(encoding="utf-8"))
        except Exception:
            mp = {}
    missing = [c for _, c, _ in codes if c not in mp]
    if missing:
        def one(c):
            sym = ("SH" if c.startswith("6") else "SZ") + c
            try:
                a = json.loads(fetch(F10.format(sym=sym), timeout=12, tries=2))
                em = (a.get("jbzl") or [{}])[0].get("EM2016") or ""
                return c, em.split("-")[0].strip() if em else ""
            except Exception:
                return c, ""
        with ThreadPoolExecutor(max_workers=12) as ex:
            for c, ind in ex.map(one, missing):
                if ind:
                    mp[c] = ind
        try:
            IND_CACHE.write_text(json.dumps(mp, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return mp

def get_index_ret():
    try:
        a = json.loads(fetch(KLINE.format(sym="sh000001", n=5), timeout=12, tries=2))
        if len(a) >= 2:
            return a[-1]["day"], (float(a[-1]["close"]) / float(a[-2]["close"]) - 1) * 100
    except Exception:
        pass
    return None, None

# ---------------- 公告风险 ----------------
def ann_scan(code):
    try:
        a = json.loads(fetch(ANN.format(code=code), timeout=10, tries=1))
        lst = (a.get("data") or {}).get("list") or []
        titles = " ".join((x.get("title") or "") for x in lst)
    except Exception:
        return None
    hard = [k for k in RISK_HARD if k in titles]
    soft = [k for k in RISK_SOFT if k in titles]
    return hard, soft

# ---------------- 指标 ----------------
def yin_streak(bars, i):
    n, j = 0, i
    while j >= 0 and bars[j][4] < bars[j][1]:
        n += 1
        j -= 1
    return n

def big_yin(bars, i):
    if i < 1:
        return False
    pc = bars[i - 1][4]
    if pc <= 0:
        return False
    _, o, _, _, c, _ = bars[i]
    return (c < o) and ((o - c) / pc >= 0.04) and (c / pc - 1 <= -0.05)

def analyze(bars, i):
    if i < 60 or i >= len(bars):
        return None
    d, o, h, l, c, v = bars[i]
    pc = bars[i - 1][4]
    if pc <= 0 or c <= 0:
        return None
    ret = c / pc - 1
    ma20 = sum(b[4] for b in bars[i - 19:i + 1]) / 20.0
    ma60 = sum(b[4] for b in bars[i - 59:i + 1]) / 60.0
    v5 = sum(b[5] for b in bars[i - 5:i]) / 5.0
    vr = v / v5 if v5 > 0 else 0.0
    rng = h - l
    cpos = (c - l) / rng if rng > 0 else 0.5
    ys = yin_streak(bars, i)
    A = big_yin(bars, i) and c < ma20
    B = big_yin(bars, i - 1) and (c < o)
    dist60 = (c / ma60 - 1) * 100 if ma60 > 0 else 0.0
    return dict(day=d, close=c, pc=pc, chg=ret * 100, body=abs(c - o) / pc * 100,
                vr=vr, cpos=cpos, ys=ys, dist60=dist60,
                A=A, B=B, dn=(c <= round(pc * 0.9 + 1e-9, 2) + 1e-9),
                f15=(cpos < 0.1 and 1.3 <= vr <= 2.5 and ys >= 2),
                f07=(1.3 <= vr <= 2.5 and cpos < 0.2 and dist60 < -10 and ys >= 2))

# ---------------- 台账 ----------------
COLS = ["signal_date", "code", "name", "kind", "industry", "close", "chg_pct", "body_pct", "vr",
        "close_pos", "yin_streak", "dist_ma60", "ind_ret", "ind_ratio", "f15", "f07", "sig_limit",
        "qualified", "reason", "risk", "buy_date", "buy_open", "can_buy", "sell_date", "sell_close", "ret_pct"]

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

def load_black():
    if not BLACK.exists():
        with open(BLACK, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerow(["code", "name", "reason", "added"])
        return {}
    with open(BLACK, "r", encoding="utf-8-sig", newline="") as f:
        return {r["code"]: r for r in csv.DictReader(f) if r.get("code")}

def load_tdx_limit(ymd):
    """通达信口径涨跌停家数（2026-12-30 老板定：大盘确认改用通达信数）。
    读 out/tdx_limit_YYYYMMDD.json，格式 {"date":"2026-12-30","zt":49,"dt":63,"source":"通达信选股"}；
    数据由跑前用通达信 MCP（tdx_screener 查「涨停」「跌停」）写入。文件不存在返回 None（回退脚本自算）。"""
    p = OUT / f"tdx_limit_{ymd}.json"
    if not p.exists():
        return None
    try:
        j = json.loads(p.read_text(encoding="utf-8"))
        return {"zt": int(j["zt"]), "dt": int(j["dt"]), "source": str(j.get("source", "通达信"))}
    except Exception:
        return None

def verify_ledger(rows, data):
    changed = 0
    for r in rows:
        if r.get("sell_date") or not r.get("signal_date"):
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
        bb = bars[idx + 1]
        if not r.get("buy_date"):
            r["buy_date"] = bb[0]
            r["buy_open"] = f"{bb[1]:.3f}"
            zt = round(bars[idx][4] * 1.1 + 1e-9, 2)
            r["can_buy"] = "1" if bb[1] < zt - 1e-6 else "0"
            changed += 1
        if idx + 2 <= len(bars) - 1:
            sb = bars[idx + 2]
            r["sell_date"] = sb[0]
            r["sell_close"] = f"{sb[4]:.3f}"
            r["ret_pct"] = f"{(sb[4] / float(r['buy_open']) - 1) * 100:.2f}"
            changed += 1
    return changed

def summarize_days(rows, n=10):
    days = defaultdict(lambda: dict(n=0, buy=0, win=0, rets=[]))
    for r in rows:
        d = r.get("signal_date")
        if not d:
            continue
        x = days[d]
        x["n"] += 1
        if r.get("ret_pct") not in (None, "") and r.get("can_buy") != "0":
            x["buy"] += 1
            v = float(r["ret_pct"])
            x["rets"].append(v)
            if v > 0:
                x["win"] += 1
    out = []
    for d in sorted(days)[-n:]:
        x = days[d]
        out.append((d, x["n"], x["buy"], x["win"] / x["buy"] * 100 if x["buy"] else None,
                    sum(x["rets"]) / x["buy"] if x["buy"] else None))
    return out

# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--no-ann", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    print("1) 代码表 ...", flush=True)
    codes = get_codes()
    print(f"   主板 {len(codes)} 只（剔 ST/退市/创业板/科创板）")

    print("2) 日K ...", flush=True)
    data, _ = fetch_all(codes)

    cnt = Counter(b[-1][0] for b in data.values() if b)
    latest = args.date or cnt.most_common(1)[0][0]
    print(f"3) 信号日 = {latest}（覆盖 {cnt.get(latest, 0)} 只）")

    print("4) 行业映射（东财 F10 一级行业，缓存补抓）...", flush=True)
    industry = get_industry(codes)
    print(f"   行业覆盖 {sum(1 for _, c, _ in codes if c in industry)}/{len(codes)} 只")
    _, idx_ret = get_index_ret()

    # ---- 当日全样本指标 ----
    day_chg, day_dn = {}, set()
    for sym, code, name in codes:
        bars = data.get(sym)
        if not bars:
            continue
        if args.date:
            idx = next((k for k, b in enumerate(bars) if b[0] == latest), None)
        else:
            idx = (len(bars) - 1) if bars[-1][0] == latest else None
        if idx is None or idx < 1:
            continue
        pc = bars[idx - 1][4]
        c = bars[idx][4]
        if pc <= 0:
            continue
        day_chg[code] = (c / pc - 1) * 100
        if c <= round(pc * 0.9 + 1e-9, 2) + 1e-9:
            day_dn.add(code)
    n_all = len(day_chg)
    mkt = sum(day_chg.values()) / n_all if n_all else 0.0
    dt_n = len(day_dn)
    up_ratio = (sum(1 for v in day_chg.values() if v > 0) / n_all * 100) if n_all else 0.0

    # ---- 信号 ----
    sigs = []
    for sym, code, name in codes:
        bars = data.get(sym)
        if not bars:
            continue
        if args.date:
            idx = next((k for k, b in enumerate(bars) if b[0] == latest), None)
        else:
            idx = (len(bars) - 1) if bars[-1][0] == latest else None
        if idx is None:
            continue
        x = analyze(bars, idx)
        if x is None or not (x["A"] or x["B"]):
            continue
        x.update(code=code, name=name, kind=("AB" if x["A"] and x["B"] else ("A" if x["A"] else "B")),
                 ind=industry.get(code, ""))
        sigs.append(x)

    N = len(sigs)
    ind_sum, ind_cnt = defaultdict(float), Counter()
    for code, chg in day_chg.items():
        ind = industry.get(code)
        if ind:
            ind_sum[ind] += chg
            ind_cnt[ind] += 1
    sig_ind = Counter(s["ind"] for s in sigs)
    for s in sigs:
        ind = s["ind"]
        if ind and ind_cnt.get(ind):
            s["ind_ret"] = ind_sum[ind] / ind_cnt[ind]
            s["ind_ratio"] = sig_ind[ind] / ind_cnt[ind] * 100
        else:
            s["ind_ret"], s["ind_ratio"] = None, None

    black = load_black()
    for s in sigs:
        s["bl"] = s["code"] in black

    g_sig = N >= BIG_N
    tdxlim = load_tdx_limit(latest.replace("-", ""))
    dt_gate = tdxlim["dt"] if tdxlim else dt_n          # 通达信口径优先，无文件回退脚本自算
    dt_label = "通达信跌停" if tdxlim else "主板跌停(自算·未取通达信)"
    g_mkt = (dt_gate >= DT_MIN) or (mkt <= MKT_MIN)
    g_day = g_sig and g_mkt
    if tdxlim:
        print(f"   大盘确认：通达信口径 跌停 {tdxlim['dt']} 家 / 涨停 {tdxlim['zt']} 家（tdx_limit_{latest.replace('-', '')}.json）")
    else:
        print(f"   大盘确认：缺 tdx_limit_{latest.replace('-', '')}.json，回退脚本自算 主板跌停 {dt_n} 家")

    for s in sigs:
        p_ok = (s["vr"] >= VR_MIN) and (s["dist60"] < D60_MAX)
        s_ok = (s["ind_ret"] is not None) and (s["ind_ret"] <= IND_RET)
        s["p_ok"], s["s_ok"] = p_ok, s_ok
        reasons = []
        if s["bl"]:
            reasons.append("黑名单")
        if not p_ok:
            reasons.append("个股不合格(量比<1.0或距MA60>=-10%)")
        if not s_ok:
            reasons.append("板块不合格(行业平均跌幅>-3%)" if s["ind_ret"] is not None else "无行业数据")
        s["reasons"] = reasons

    cand = [s for s in sigs if g_day and s["p_ok"] and s["s_ok"] and not s["bl"]]
    ann_fail = 0
    if cand and not args.no_ann:
        print(f"5) 公告风险扫描 {len(cand)} 只 ...", flush=True)
        with ThreadPoolExecutor(max_workers=10) as ex:
            for s, r in ex.map(lambda s: (s, ann_scan(s["code"])), cand):
                if r is None:
                    s["risk"] = "未核"
                    ann_fail += 1
                else:
                    hard, soft = r
                    s["risk"] = ("硬:" + ",".join(hard)) if hard else (("关注:" + ",".join(soft)) if soft else "")
    else:
        for s in cand:
            s["risk"] = "未核" if args.no_ann else ""

    for s in sigs:
        if "risk" not in s:
            s["risk"] = ""
        s["qualified"] = "1" if (g_day and s["p_ok"] and s["s_ok"] and not s["bl"] and not s["risk"].startswith("硬")) else "0"

    qual = [s for s in sigs if s["qualified"] == "1"]

    # ---- 台账 ----
    ledger = load_ledger()
    if not args.no_verify:
        ch = verify_ledger(ledger, data)
        print(f"6) 台账回填变更 {ch} 处")
    ledger = [r for r in ledger if r.get("signal_date") != latest]
    for s in sigs:
        ledger.append(dict(signal_date=latest, code=s["code"], name=s["name"], kind=s["kind"], industry=s["ind"],
                           close=f"{s['close']:.3f}", chg_pct=f"{s['chg']:.2f}", body_pct=f"{s['body']:.2f}",
                           vr=f"{s['vr']:.3f}", close_pos=f"{s['cpos']:.3f}", yin_streak=s["ys"],
                           dist_ma60=f"{s['dist60']:.2f}",
                           ind_ret=("" if s["ind_ret"] is None else f"{s['ind_ret']:.2f}"),
                           ind_ratio=("" if s["ind_ratio"] is None else f"{s['ind_ratio']:.1f}"),
                           f15="1" if s["f15"] else "0", f07="1" if s["f07"] else "0",
                           sig_limit="1" if s["dn"] else "0", qualified=s["qualified"],
                           reason=";".join(s["reasons"]), risk=s["risk"],
                           buy_date="", buy_open="", can_buy="", sell_date="", sell_close="", ret_pct=""))
    save_ledger(ledger)

    # ---- 报告 ----
    ymd = latest.replace("-", "")
    L = []
    L.append(f"# 每日信号 · {latest}\n")
    L.append(f"> 生成 {datetime.now().strftime('%Y-%m-%d %H:%M')} ｜ 新浪日K（不复权）｜ 主板有效样本 {n_all} 只（剔 ST/退市/创业板/科创板/停牌）\n")
    L.append("## 0. 结论\n")
    can_buy = g_day and len(qual) > 0
    L.append(f"- **今日：{'可买' if can_buy else '不可买'}**（合格清单 {len(qual)} 只）")
    L.append(f"- 日级门槛：主板信号 {N} 只（≥{BIG_N}）{'✓' if g_sig else '✗'} ｜ 大盘确认：{dt_label} {dt_gate} 家（≥{DT_MIN}）/ 主板等权 {mkt:+.2f}%（≤{MKT_MIN}%）{'✓' if g_mkt else '✗'}")
    if can_buy:
        L.append("- 动作：次日（T+1）开盘价等权买入下方「合格清单」全部；买入次日（T+2）收盘价卖出；开盘涨停（买不到）剔除，开盘即跌停不买。")
    else:
        miss = []
        if not g_sig:
            miss.append(f"信号只数不足（{N}<{BIG_N}）")
        if not g_mkt:
            miss.append(f"大盘确认不足（{dt_label} {dt_gate}<{DT_MIN} 且 等权 {mkt:+.2f}%>{MKT_MIN}%）")
        if g_day and len(qual) == 0:
            miss.append("个股/板块资格过滤后无合格标的")
        L.append("- 原因：" + "；".join(miss) + "。**不买，仅记录。**")
    L.append("")
    L.append("## 1. 大盘门槛\n")
    L.append("| 指标 | 当日 | 门槛 | 判定 |\n|---|---|---|---|")
    L.append(f"| 主板信号只数 | {N} | ≥{BIG_N} | {'✓' if g_sig else '✗'} |")
    if tdxlim:
        L.append(f"| 通达信跌停家数（全A 含ST 含20cm） | {tdxlim['dt']}（涨停 {tdxlim['zt']}） | ≥{DT_MIN}（或等权达标） | {'✓' if tdxlim['dt'] >= DT_MIN else '✗'} |")
    else:
        L.append(f"| 主板跌停家数（脚本自算·主板剔ST） | {dt_n} | ≥{DT_MIN}（或等权达标） | {'✓' if dt_n >= DT_MIN else '✗'} |")
    L.append(f"| 主板等权跌幅 | {mkt:+.2f}% | ≤{MKT_MIN}%（或跌停达标） | {'✓' if mkt <= MKT_MIN else '✗'} |")
    L.append(f"| 上证指数涨跌 | {'—' if idx_ret is None else f'{idx_ret:+.2f}%'} | 参考 | — |")
    L.append(f"| 上涨家数占比 | {up_ratio:.1f}% | 参考（<10% 历史日均 +1.39%） | — |\n")

    L.append("## 2. 合格清单\n")
    if not g_day:
        L.append("（日级门槛未通过，无合格清单）\n")
    elif not qual:
        L.append("（无）\n")
    else:
        L.append("| 代码 | 名称 | 行业 | 收盘 | 跌幅% | 量比 | 收位 | 连阴 | 距MA60% | 行业跌% | 行业信号占比% | 类型 | 公告 |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for s in sorted(qual, key=lambda r: r["code"]):
            L.append(f"| {s['code']} | {s['name']} | {s['ind']} | {s['close']:.2f} | {s['chg']:.2f} | {s['vr']:.2f} | {s['cpos']:.2f} | {s['ys']} | {s['dist60']:.1f} | {s['ind_ret']:.2f} | {s['ind_ratio']:.1f} | {s['kind']} | {s['risk'] or '无'} |")
        L.append("")

    L.append("## 3. 信号池与淘汰原因\n")
    L.append(f"信号 {N} 只（A {sum(1 for s in sigs if s['A'])} / B {sum(1 for s in sigs if s['B'])} / 重叠 {sum(1 for s in sigs if s['A'] and s['B'])}）。")
    if g_day:
        rc = Counter()
        for s in sigs:
            if s["qualified"] == "1":
                rc["合格"] += 1
            else:
                if s["bl"]:
                    rc["黑名单"] += 1
                if not s["p_ok"]:
                    rc["个股不合格"] += 1
                if not s["s_ok"]:
                    rc["板块不合格"] += 1
                if s["risk"].startswith("硬"):
                    rc["公告硬风险"] += 1
        L.append("| 结果 | 只数 |\n|---|---|")
        for k, v in rc.most_common():
            L.append(f"| {k} | {v} |")
        if ann_fail:
            L.append(f"\n> 公告未核 {ann_fail} 只（接口失败），保守计入合格，请人工复核。")
        L.append("")

    L.append("## 4. 板块分布（信号最集中 top 10）\n")
    L.append("| 行业 | 信号只数 | 行业内信号占比% | 行业平均涨跌% |\n|---|---|---|---|")
    for ind, c in [(k, v) for k, v in sig_ind.most_common() if k][:10]:
        cnt_i = ind_cnt.get(ind)
        L.append(f"| {ind or '未知'} | {c} | {(c / cnt_i * 100) if cnt_i else 0:.1f} | {(ind_sum[ind] / cnt_i) if cnt_i else 0:+.2f} |")
    L.append("")

    def sec(title, rows_):
        if not rows_:
            return f"### {title}（0 只）\n\n（无）\n"
        t = [f"### {title}（{len(rows_)} 只）\n", "| 代码 | 名称 | 收盘 | 跌幅% | 量比 | 收位 | 连阴 | 距MA60% |\n|---|---|---|---|---|---|---|---|"]
        for r in sorted(rows_, key=lambda z: -z["vr"])[:30]:
            t.append(f"| {r['code']} | {r['name']} | {r['close']:.2f} | {r['chg']:.2f} | {r['vr']:.2f} | {r['cpos']:.2f} | {r['ys']} | {r['dist60']:.1f} |")
        return "\n".join(t) + "\n"
    L.append("## 5. 备选观察池（独立于主策略，仅观察）\n")
    L.append(sec("⑮ 收位<0.1 & 量比1.3~2.5 & 连阴≥2", [s for s in sigs if s["f15"]]))
    L.append(sec("⑦ 量比1.3~2.5 & 收位<0.2 & 距MA60<-10% & 连阴≥2", [s for s in sigs if s["f07"]]))

    L.append("## 6. 台账回填（近 10 个信号日：次日开盘买、T+2 收盘卖）\n")
    L.append("| 信号日 | 信号数 | 合格数 | 可买数 | 胜率 | 平均收益% |\n|---|---|---|---|---|---|")
    qd = Counter(r["signal_date"] for r in ledger if r.get("qualified") == "1")
    for d, n, buy, wr, avg in summarize_days(ledger, 10):
        L.append(f"| {d} | {n} | {qd.get(d, 0)} | {buy} | {'—' if wr is None else f'{wr:.1f}%'} | {'—' if avg is None else f'{avg:+.2f}'} |")
    L.append("")
    L.append("> 门槛口径与回测见 `../形态回测_20261229.md`（四维量化、8 个暴跌日两节）。回测为 AI 操作化假设、不复权、未计费用（约 0.10%/笔）。")
    if tdxlim:
        L.append(f"> 大盘确认的跌停家数取通达信选股口径（全A 含ST 含20cm），数据文件 `out/tdx_limit_{latest.replace('-', '')}.json`（2026-12-30 老板定）。")
    else:
        L.append("> 未找到当日通达信涨跌停文件，跌停家数按脚本自算（仅主板、剔ST）；通达信口径见 README。")
    L.append("> 公告风险扫描只覆盖最新 30 条公告标题，可能漏报；黑名单见 `blacklist.csv`。")

    rp = OUT / f"信号_{ymd}.md"
    rp.write_text("\n".join(L) + "\n", encoding="utf-8")

    dp = OUT / f"信号明细_{ymd}.csv"
    with open(dp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["code", "name", "industry", "close", "chg_pct", "body_pct", "vr", "close_pos", "yin_streak",
                    "dist_ma60", "ind_ret", "ind_ratio", "kind", "f15", "f07", "sig_limit", "qualified", "reason", "risk"])
        for s in sorted(sigs, key=lambda r: -r["vr"]):
            w.writerow([s["code"], s["name"], s["ind"], f"{s['close']:.2f}", f"{s['chg']:.2f}", f"{s['body']:.2f}",
                        f"{s['vr']:.2f}", f"{s['cpos']:.2f}", s["ys"], f"{s['dist60']:.1f}",
                        "" if s["ind_ret"] is None else f"{s['ind_ret']:.2f}",
                        "" if s["ind_ratio"] is None else f"{s['ind_ratio']:.1f}",
                        s["kind"], 1 if s["f15"] else 0, 1 if s["f07"] else 0, 1 if s["dn"] else 0,
                        s["qualified"], ";".join(s["reasons"]), s["risk"]])

    print(f"7) 报告 {rp}")
    print(f"   信号 {N} 只，合格 {len(qual)} 只；日级{'通过' if g_day else '未通过'}（信号{'✓' if g_sig else '✗'} 大盘{'✓' if g_mkt else '✗'}）")
    print(f"   结论：{'可买' if can_buy else '不可买'}")
    print(f"   总耗时 {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
