# -*- coding: utf-8 -*-
"""
纸面执行账户（5 万元 / 每次 8 只）
规则：
  1) 信号日 D：scan_daily.py 产出「合格清单」（qualified=1）。
  2) D 的下一交易日（T+1）开盘价买入：合格清单按代码升序取前 K 只；
     每只预算 = 50000 / K，按 100 股整数倍取整；开盘涨停（买不到）剔除、开盘跌停不买。
  3) 买入次日（T+2）收盘价卖出。
本脚本每天盘后（15:45 以后，scan_daily 跑完）执行一次，自动完成：
  结算持仓（到卖点的）+ 执行待买入计划（T+1 已出的）+ 登记当日新合格清单。
状态文件：account.json；输出：out/执行_YYYYMMDD.md
"""
import csv
import json
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
import scan_daily as sd  # noqa: E402

ACC = BASE / "account.json"
SIG = BASE / "signals.csv"
OUT = BASE / "out"
CAP = 50000.0
K = 8


def load_acc():
    if ACC.exists():
        return json.loads(ACC.read_text(encoding="utf-8"))
    return {"capital": CAP, "cash": CAP, "k": K, "positions": [], "trades": [],
            "plans": [], "nav": [], "created": "2026-12-29"}


def save_acc(a):
    ACC.write_text(json.dumps(a, ensure_ascii=False, indent=1), encoding="utf-8")


def get_bars(codes):
    """抓需要关注的股票日K（最后约120根）"""
    res = {}

    def one(code):
        sym = ("sh" if code.startswith("6") else "sz") + code
        try:
            t = sd.fetch(sd.KLINE.format(sym=sym, n=120), timeout=15, tries=2)
            a = json.loads(t)
            bars = [(b["day"], float(b["open"]), float(b["high"]), float(b["low"]),
                     float(b["close"]), float(b["volume"])) for b in a]
            return code, bars
        except Exception:
            return code, None

    with ThreadPoolExecutor(max_workers=16) as ex:
        for c, b in ex.map(one, codes):
            if b:
                res[c] = b
    return res


def limit_px(c):
    return round(c * 1.1 + 1e-9, 2), round(c * 0.9 + 1e-9, 2)


def main():
    OUT.mkdir(exist_ok=True)
    a = load_acc()
    if not SIG.exists():
        print("signals.csv 不存在，先跑 scan_daily.py")
        return
    with open(SIG, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    sig_days = sorted({r["signal_date"] for r in rows})
    if not sig_days:
        print("signals.csv 为空")
        return

    log = []          # 当日动作日志
    # ---- 1) 登记新信号日的计划 ----
    known = {p["signal_date"] for p in a["plans"]}
    for d in sig_days:
        if d in known:
            continue
        q = [r for r in rows if r["signal_date"] == d and r["qualified"] == "1"]
        if q:
            codes = sorted({r["code"] for r in q})
            a["plans"].append({
                "signal_date": d, "status": "pending", "codes": codes,
                "close": {r["code"]: float(r["close"]) for r in q},
                "names": {r["code"]: r["name"] for r in q},
                "buy_date": "", "picked": [], "skipped": [], "note": ""})
            log.append(f"- 新计划：信号日 {d}，合格 {len(codes)} 只 → 等 T+1 开盘买入前 {K} 只")
        else:
            a["plans"].append({"signal_date": d, "status": "none", "codes": [], "close": {}, "names": {},
                               "buy_date": "", "picked": [], "skipped": [], "note": "无合格标的"})

    # ---- 2) 抓数据 ----
    need = set(p["code"] for p in a["positions"])
    for pl in a["plans"]:
        if pl["status"] == "pending":
            need |= set(pl["codes"])
    bars = get_bars(sorted(need)) if need else {}

    # ---- 3) 先卖：持仓到 T+2 收盘 ----
    for pos in list(a["positions"]):
        b = bars.get(pos["code"]) or []
        days = [x[0] for x in b]
        if pos["buy_date"] not in days:
            continue
        i = days.index(pos["buy_date"])
        if i + 1 >= len(b):
            continue  # T+2 还没出
        sell_date, sell_px = b[i + 1][0], b[i + 1][4]
        proceeds = pos["shares"] * sell_px
        a["cash"] += proceeds
        tr = dict(pos)
        tr.update(sell_date=sell_date, sell_price=sell_px, proceeds=round(proceeds, 2),
                  pnl=round(proceeds - pos["cost"], 2),
                  ret_pct=round((sell_px / pos["buy_price"] - 1) * 100, 2))
        a["trades"].append(tr)
        a["positions"].remove(pos)
        log.append(f"- 卖出 {pos['code']} {pos['name']} {pos['shares']}股 @ {sell_px:.2f}（{sell_date}收盘），"
                   f"盈亏 {tr['pnl']:+.2f} 元（{tr['ret_pct']:+.2f}%）")

    # ---- 4) 再买：pending 计划到 T+1 开盘 ----
    for pl in a["plans"]:
        if pl["status"] != "pending":
            continue
        cand = []
        for c in pl["codes"]:
            b = bars.get(c) or []
            days = [x[0] for x in b]
            if pl["signal_date"] not in days:
                continue
            i = days.index(pl["signal_date"])
            if i + 1 >= len(b):
                continue  # T+1 未出
            d1, o1 = b[i + 1][0], b[i + 1][1]
            up, dn = limit_px(pl["close"][c])
            if o1 >= up - 1e-9:
                pl["skipped"].append(f"{c}:开盘涨停")
                continue
            if o1 <= dn + 1e-9:
                pl["skipped"].append(f"{c}:开盘跌停")
                continue
            cand.append((c, d1, o1))
        if not cand:
            continue  # T+1 还没到，或全部被剔
        buy_date = cand[0][1]
        cand.sort(key=lambda x: x[0])
        budget = CAP / K
        picked = []
        for c, d1, o1 in cand[:K]:
            lot = int(budget // (o1 * 100))
            if lot <= 0:
                pl["skipped"].append(f"{c}:每股{o1:.2f}元，预算{budget:.0f}元买不起1手")
                continue
            shares = lot * 100
            cost = shares * o1
            if cost > a["cash"]:  # 现金不足则按现金缩手数
                shares = int(a["cash"] // (o1 * 100)) * 100
                if shares <= 0:
                    pl["skipped"].append(f"{c}:现金不足")
                    continue
                cost = shares * o1
            a["cash"] -= cost
            a["positions"].append({"code": c, "name": pl["names"].get(c, ""), "shares": shares,
                                   "signal_date": pl["signal_date"], "buy_date": d1, "buy_price": o1,
                                   "cost": round(cost, 2)})
            picked.append({"code": c, "name": pl["names"].get(c, ""), "shares": shares,
                           "buy_price": o1, "cost": round(cost, 2)})
            log.append(f"- 买入 {c} {pl['names'].get(c,'')} {shares}股 @ {o1:.2f}（{d1}开盘），金额 {cost:.2f} 元")
        pl["status"] = "executed"
        pl["buy_date"] = buy_date
        pl["picked"] = picked
        log.append(f"- 计划 {pl['signal_date']} 执行完毕：候选可买 {len(cand)} 只，取前 {len(picked)} 只，"
                   f"买入日 {buy_date}，剔除 {len(pl['skipped'])} 只")

    # ---- 5) 净值 ----
    latest_day = max((b[-1][0] for b in bars.values()), default=None)
    mv = 0.0
    for pos in a["positions"]:
        b = bars.get(pos["code"])
        px = b[-1][4] if b else pos["buy_price"]
        mv += pos["shares"] * px
    equity = a["cash"] + mv
    if latest_day and (not a["nav"] or a["nav"][-1]["date"] < latest_day):
        a["nav"].append({"date": latest_day, "equity": round(equity, 2), "cash": round(a["cash"], 2),
                         "mv": round(mv, 2)})

    a["nav"] = a["nav"][-60:]
    save_acc(a)

    # ---- 6) 输出 ----
    L = []
    L.append(f"# 纸面执行日志 · {latest_day or '—'}\n")
    L.append(f"> 本金 {CAP:.0f} 元 ｜ 每次取前 {K} 只 ｜ 买入 T+1 开盘 ｜ 卖出 T+2 收盘\n")
    L.append("## 今日动作\n")
    L.extend(log if log else ["- 无（无新信号、无待买、无到卖点的持仓）"])
    L.append("")
    L.append("## 账户\n")
    L.append(f"- 现金 {a['cash']:.2f} 元 ｜ 持仓市值 {mv:.2f} 元 ｜ 净值 {equity:.2f} 元（{(equity/CAP-1)*100:+.2f}%）")
    L.append(f"- 累计平仓 {len(a['trades'])} 笔")
    if a["positions"]:
        L.append("\n### 持仓\n")
        L.append("| 代码 | 名称 | 股数 | 买入日 | 买入价 | 成本 | 最新价 | 浮盈% |")
        L.append("|---|---|---|---|---|---|---|---|")
        for pos in a["positions"]:
            b = bars.get(pos["code"])
            px = b[-1][4] if b else pos["buy_price"]
            L.append(f"| {pos['code']} | {pos['name']} | {pos['shares']} | {pos['buy_date']} | {pos['buy_price']:.2f} | {pos['cost']:.2f} | {px:.2f} | {(px/pos['buy_price']-1)*100:+.2f} |")
    if a["trades"]:
        L.append("\n### 已平仓\n")
        L.append("| 信号日 | 代码 | 名称 | 股数 | 买入价 | 卖出价 | 盈亏元 | 收益% |")
        L.append("|---|---|---|---|---|---|---|---|")
        for t in a["trades"][-20:]:
            L.append(f"| {t.get('signal_date','')} | {t['code']} | {t['name']} | {t['shares']} | {t['buy_price']:.2f} | {t['sell_price']:.2f} | {t['pnl']:+.2f} | {t['ret_pct']:+.2f} |")
    L.append("\n### 计划\n")
    for pl in a["plans"][-6:]:
        L.append(f"- {pl['signal_date']} · {pl['status']} · 候选 {len(pl['codes'])} 只" +
                 (f" · 买入日 {pl['buy_date']}" if pl.get("buy_date") else "") +
                 (f" · 剔除：{';'.join(pl['skipped'][:6])}" if pl.get("skipped") else ""))
    if latest_day:
        (OUT / f"执行_{latest_day.replace('-','')}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
