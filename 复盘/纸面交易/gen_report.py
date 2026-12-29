# -*- coding: utf-8 -*-
"""纸面交易日报生成器（2026-12-29 老板指定：桌面每天固定一份 HTML 日报）

读同目录 ledger.json / candidates_pool.md / journal.md，生成自包含 HTML：
  daily-review/paper-trading/纸面交易日报_YYYYMMDD.html
并复制：
  桌面  -> <用户桌面>/纸面交易日报.html（固定名，每日覆盖）
  知识库 -> D:/我的知识库/复盘/纸面交易/纸面交易日报_YYYYMMDD.html（按日归档）

用法： python gen_report.py [YYYYMMDD]
全部数据来自本地文件，不联网、不编造；取不到的项目显示「—」。
"""
import io
import json
import os
import re
import shutil
import sys
import datetime
import html as H

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(HERE, "ledger.json")
POOL = os.path.join(HERE, "candidates_pool.md")
JOURNAL = os.path.join(HERE, "journal.md")
KB_DIR = r"D:/我的知识库/复盘/纸面交易"


def find_desktop():
    cands = [
        os.path.join(os.path.expanduser("~"), "Desktop"),
        os.path.join(os.environ.get("USERPROFILE", ""), "Desktop"),
        r"C:/Users/Administrator/Desktop",
    ]
    for c in cands:
        if os.path.isdir(c):
            return c
    return None


def rd(p):
    try:
        return io.open(p, encoding="utf-8").read()
    except Exception:
        return ""


def md_inline(s):
    s = H.escape(s or "")
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return s


def parse_pool(text):
    """返回 {'在池': (head, rows), '已移出': (head, rows)}"""
    out = {}
    sec = None
    head = None
    rows = []

    def flush():
        if sec:
            out[sec] = (head or [], rows)

    for raw in text.splitlines():
        l = raw.rstrip()
        if l.startswith("## "):
            flush()
            sec = None
            head = None
            rows = []
            if "在池" in l:
                sec = "在池"
            elif "已移出" in l:
                sec = "已移出"
            continue
        if not sec or not l.startswith("|"):
            continue
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if cells and all(set(c) <= set("-: ") for c in cells):
            continue
        if head is None:
            head = cells
        else:
            rows.append(cells)
    flush()
    return out


def table(head, rows, cls="t"):
    if not head and not rows:
        return '<div class="empty">—</div>'
    h = "".join("<th>%s</th>" % md_inline(c) for c in head)
    body = "".join(
        "<tr>" + "".join("<td>%s</td>" % md_inline(c) for c in r) + "</tr>" for r in rows
    )
    return '<table class="%s"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (
        cls,
        h,
        body,
    )


def fmt_money(x, signed=False):
    try:
        v = float(x)
    except Exception:
        return "—"
    if signed:
        return format(v, "+,.2f")
    return "{:,.2f}".format(v)


def pnl_class(v):
    try:
        f = float(v)
    except Exception:
        return ""
    return "up" if f > 0 else ("down" if f < 0 else "")


def nav_svg(nav):
    if not nav or len(nav) < 2:
        return '<div class="empty">净值记录不足 2 天，暂不画图</div>'
    pts = [(str(n.get("date", "")), float(n.get("nav", 0) or 0)) for n in nav]
    vals = [v for _, v in pts]
    lo = min(vals + [1.0])
    hi = max(vals + [1.0])
    if hi - lo < 1e-6:
        hi = lo + 0.01
    pad = (hi - lo) * 0.15
    lo -= pad
    hi += pad
    W, Hh, L, R, T, B = 640, 200, 54, 14, 14, 26
    n = len(pts)
    def X(i):
        return L + (W - L - R) * (i / max(1, n - 1))
    def Y(v):
        return T + (Hh - T - B) * (hi - v) / (hi - lo)
    line = " ".join(("%.1f,%.1f" % (X(i), Y(v))) for i, (_, v) in enumerate(pts))
    dots = "".join(
        '<circle cx="%.1f" cy="%.1f" r="3" fill="%s"><title>%s 净值 %.4f</title></circle>'
        % (X(i), Y(v), "#dc2626" if v >= 1 else "#16a34a", d, v)
        for i, (d, v) in enumerate(pts)
    )
    y1 = Y(1.0)
    axis = (
        '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#9ca3af" stroke-dasharray="4 3"/>'
        '<text x="%.1f" y="%.1f" font-size="10" fill="#6b7280" text-anchor="end">1.000</text>'
        % (L, y1, W - R, y1, L - 4, y1 + 3)
    )
    labels = ""
    step = max(1, n // 6)
    for i in range(0, n, step):
        labels += '<text x="%.1f" y="%d" font-size="10" fill="#6b7280" text-anchor="middle">%s</text>' % (
            X(i),
            Hh - 8,
            pts[i][0][5:],
        )
    return (
        '<svg viewBox="0 0 %d %d" style="width:100%%;max-width:640px;height:auto">%s'
        '<polyline fill="none" stroke="#1e40af" stroke-width="2" points="%s"/>%s%s</svg>'
        % (W, Hh, axis, line, dots, labels)
    )


def main():
    ymd = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().strftime("%Y%m%d")
    ymd_dash = "%s-%s-%s" % (ymd[:4], ymd[4:6], ymd[6:8])
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    led = {}
    try:
        led = json.loads(rd(LEDGER) or "{}")
    except Exception:
        led = {}
    meta = led.get("meta") or {}
    stats = led.get("stats") or {}
    positions = led.get("positions") or []
    history = led.get("history") or []
    nav = led.get("nav_history") or []
    cash = led.get("cash")

    pool = parse_pool(rd(POOL))
    in_pool = pool.get("在池", ([], []))
    out_pool = pool.get("已移出", ([], []))
    journal = rd(JOURNAL)
    day_rows = [l[2:].strip() for l in journal.splitlines() if l.startswith("- " + ymd_dash)]

    # 概览
    equity = stats.get("equity")
    if equity is None:
        try:
            equity = float(cash) + sum(
                float(p.get("market_value") or p.get("value") or 0) for p in positions
            )
        except Exception:
            equity = cash
    init = float(meta.get("initial_capital") or 50000)
    navv = (float(equity) / init) if equity not in (None, "") else None
    tries = stats.get("trades")
    wins = stats.get("wins")
    winrate = ("%.0f%%" % (100.0 * float(wins) / float(tries))) if tries else "—"

    pos_rows = []
    for p in positions:
        qty = p.get("quantity") or p.get("shares") or p.get("qty") or ""
        bp = p.get("buy_price") or p.get("cost_price") or p.get("price") or ""
        cp = p.get("current_price") or p.get("last_price") or p.get("close") or ""
        pnl = p.get("pnl_pct") or p.get("float_pnl_pct") or ""
        pos_rows.append(
            [
                str(p.get("symbol") or p.get("code") or ""),
                str(p.get("name") or ""),
                str(p.get("buy_date") or ""),
                str(qty),
                str(bp),
                str(cp),
                str(pnl),
                str(p.get("hold_days") or p.get("days") or ""),
            ]
        )

    hist = list(reversed(history[-10:]))
    hist_rows = []
    for t in hist:
        hist_rows.append(
            [
                str(t.get("id") or ""),
                str(t.get("symbol") or "") + " " + str(t.get("name") or ""),
                str(t.get("buy_date") or "") + " @ " + str(t.get("buy_price") or ""),
                str(t.get("sell_date") or "") + " @ " + str(t.get("sell_price") or ""),
                str(t.get("quantity") or ""),
                fmt_money(t.get("pnl"), signed=True),
                (str(t.get("pnl_pct")) + "%") if t.get("pnl_pct") is not None else "—",
                str(t.get("sell_reason") or "")[:60],
            ]
        )

    day_html = ""
    if day_rows:
        items = []
        for r in day_rows:
            txt = md_inline(r)
            short = md_inline(r[:110] + ("…" if len(r) > 110 else ""))
            items.append("<li><details><summary>%s</summary><div>%s</div></details></li>" % (short, txt))
        day_html = '<ul class="flow">%s</ul>' % "".join(items)
    else:
        day_html = '<div class="empty">当日流水：无（journal 中无 %s 开头的记录）</div>' % ymd_dash

    out_pool_html = ""
    oh, orows = out_pool
    if orows:
        orows = orows[:8]
        out_pool_html = table(oh, orows)
    else:
        out_pool_html = '<div class="empty">暂无已移出记录</div>'

    cards = [
        ("总资产 equity", fmt_money(equity), ""),
        ("现金 cash", fmt_money(cash), ""),
        ("净值 nav", ("%.4f" % navv) if navv else "—", pnl_class((navv or 1) - 1)),
        ("已实现盈亏", fmt_money(stats.get("realized_pnl"), signed=True), pnl_class(stats.get("realized_pnl") or 0)),
        ("已平仓 / 胜率", "%s 笔 / %s" % (tries if tries is not None else "—", winrate), ""),
        ("最大回撤", (str(stats.get("max_drawdown_pct")) + "%") if stats.get("max_drawdown_pct") is not None else "—", ""),
    ]
    cards_html = "".join(
        '<div class="card"><div class="k">%s</div><div class="v %s">%s</div></div>' % (k, c, v)
        for k, v, c in cards
    )

    doc = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>纸面交易日报 %(ymd_dash)s</title>
<style>
:root{--bg:#f4f6fa;--card:#fff;--ink:#1f2937;--sub:#6b7280;--line:#e5e7eb;--red:#dc2626;--green:#16a34a;--accent:#1e40af}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.6;padding:20px 14px 44px}
.wrap{max-width:1020px;margin:0 auto}
header{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:8px;padding-bottom:12px;border-bottom:2px solid var(--accent);margin-bottom:16px}
h1{font-size:22px}
.meta{color:var(--sub);font-size:12px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.card .k{font-size:12px;color:var(--sub)}
.card .v{font-size:20px;font-weight:700;margin-top:2px}
.up{color:var(--red)} .down{color:var(--green)}
h2{font-size:16px;margin:20px 0 8px;padding-left:8px;border-left:4px solid var(--accent)}
table{width:100%%;border-collapse:collapse;background:var(--card);font-size:13px;border:1px solid var(--line);border-radius:8px;overflow:hidden}
th,td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;word-break:break-word}
th{background:#f8fafc;color:#374151;font-weight:600;white-space:nowrap}
tr:last-child td{border-bottom:none}
.sub{font-size:12px;color:var(--sub);margin:6px 0 0}
.empty{background:var(--card);border:1px dashed var(--line);border-radius:8px;padding:12px;color:var(--sub);font-size:13px}
.flow{list-style:none}
.flow li{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin-bottom:6px;font-size:13px}
.flow summary{cursor:pointer}
.flow .full{margin-top:6px;color:#374151;white-space:pre-wrap}
.panel{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px}
footer{margin-top:22px;color:var(--sub);font-size:12px;border-top:1px solid var(--line);padding-top:10px}
</style></head><body><div class="wrap">
<header><div><h1>纸面交易日报 · %(ymd_dash)s</h1><div class="meta">生成时间 %(now)s · 规则 v1.19 · 数据源：ledger.json / candidates_pool.md / journal.md</div></div>
<div class="meta">只模拟，不动真金，不构成投资建议</div></header>
<div class="cards">%(cards)s</div>

<h2>一、候选池 · 在池（%(np)d 只）</h2>
%(inpool)s
<p class="sub">口径：只选龙头入池；走势转弱、失去龙头地位当日剔除；不设保留天数上限。T+1 日 9:25 由买入任务读此表，按开盘价买入（一字涨停/封死买不到按空仓，不替代）。</p>

<h2>二、持仓（%(npos)d 只）</h2>
%(pos)s

<h2>三、当日买卖流水（%(nday)d 条）</h2>
%(day)s

<h2>四、最近成交（最近 10 笔，共 %(nh)d 笔）</h2>
%(hist)s

<h2>五、净值走势（nav_history，%(nnav)d 个交易日）</h2>
<div class="panel">%(svg)s</div>

<h2>六、候选池 · 已移出（最近 8 条，共 %(nout)d 条）</h2>
%(outpool)s

<footer>本页由 daily-review/paper-trading/gen_report.py 生成；桌面固定名「纸面交易日报.html」每日覆盖，知识库按日归档于 复盘/纸面交易/。涨红跌绿为 A 股惯例。数据全部取自本地文件，未联网。</footer>
</div></body></html>""" % {
        "ymd_dash": ymd_dash,
        "now": now,
        "cards": cards_html,
        "np": len(in_pool[1]),
        "inpool": table(in_pool[0], in_pool[1]),
        "npos": len(pos_rows),
        "pos": table(
            ["代码", "名称", "买入日", "股数", "成本价", "现价", "盈亏%", "持有天数"],
            pos_rows,
        )
        if pos_rows
        else '<div class="empty">当前空仓</div>',
        "nday": len(day_rows),
        "day": day_html,
        "nh": len(history),
        "hist": table(
            ["编号", "标的", "买入", "卖出", "股数", "盈亏额", "盈亏%", "卖出原因"],
            hist_rows,
        )
        if hist_rows
        else '<div class="empty">暂无成交记录</div>',
        "nnav": len(nav),
        "svg": nav_svg(nav),
        "nout": len(orows),
        "outpool": out_pool_html,
    }

    out = os.path.join(HERE, "纸面交易日报_%s.html" % ymd)
    io.open(out, "w", encoding="utf-8", newline="\n").write(doc)
    print("OK", out, len(doc))

    desk = find_desktop()
    if desk:
        try:
            shutil.copyfile(out, os.path.join(desk, "纸面交易日报.html"))
            print("OK desktop", os.path.join(desk, "纸面交易日报.html"))
        except Exception as e:
            print("WARN desktop copy failed:", e)
    else:
        print("WARN desktop not found")

    if os.path.isdir(KB_DIR):
        try:
            shutil.copyfile(out, os.path.join(KB_DIR, "纸面交易日报_%s.html" % ymd))
            print("OK kb", os.path.join(KB_DIR, "纸面交易日报_%s.html" % ymd))
        except Exception as e:
            print("WARN kb copy failed:", e)
    else:
        print("WARN kb dir not found:", KB_DIR)


if __name__ == "__main__":
    main()
