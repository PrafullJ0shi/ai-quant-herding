"""Build the static report page (docs/index.html) and README figures from results/results.json.

  python scripts/build_site.py
"""
from __future__ import annotations

import html
import json
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "results/results.json").read_text())
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
(DOCS / "data").mkdir(exist_ok=True)

STYLE = """
.q{--paper:#FAF9F6;--ink:#1B1B1A;--muted:#5E5D58;--soft:#9C9A93;--rule:#DAD7CF;--accent:#1F4E8C}
@media (prefers-color-scheme:dark){.q{--paper:#141516;--ink:#E9E7E2;--muted:#A6A39C;--soft:#6E6C67;--rule:#2F3134;--accent:#86AEE6}}
.q .bg{fill:var(--paper)}
.q .serif{font-family:Newsreader,Georgia,'Times New Roman',serif}
.q .mono{font-family:'IBM Plex Mono',ui-monospace,Menlo,Consolas,monospace}
.q .t12{font-size:12px}.q .t14{font-size:14px}.q .t16{font-size:16px}.q .t26{font-size:26px}.q .t34{font-size:34px}
.q .ink{fill:var(--ink)}.q .muted{fill:var(--muted)}.q .soft{fill:var(--soft)}.q .acc{fill:var(--accent)}
.q .grid{stroke:var(--rule);stroke-width:1}
.q .axis{stroke:var(--muted);stroke-width:1}
.q .l-acc{stroke:var(--accent);stroke-width:1.8;fill:none;stroke-linejoin:round}
.q .l-ink{stroke:var(--ink);stroke-width:1.2;fill:none;stroke-linejoin:round}
.q .l-muted{stroke:var(--muted);stroke-width:1.2;fill:none;stroke-dasharray:5,4}
.q .l-soft{stroke:var(--soft);stroke-width:1.2;fill:none;stroke-dasharray:2,3}
.q .band1{fill:var(--soft);opacity:.22}.q .band2{fill:var(--soft);opacity:.38}
.q .node{fill:var(--paper);stroke:var(--ink);stroke-width:1}
.q .node-acc{fill:var(--paper);stroke:var(--accent);stroke-width:1.8}
.q .mask{fill:var(--paper)}
.q .conn{stroke:var(--muted);stroke-width:1.2;fill:none}
.q .conn-acc{stroke:var(--accent);stroke-width:1.6;fill:none}
.q .w600{font-weight:600}.q .w500{font-weight:500}
"""


def esc(s) -> str:
    return html.escape(str(s))


def svg_open(slug, w, h, title, desc):
    return (f'<svg class="q" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-labelledby="{slug}-title {slug}-desc"><title id="{slug}-title">{esc(title)}</title><desc id="{slug}-desc">{esc(desc)}</desc>'
            f'<defs><style>{STYLE}</style>'
            f'<marker id="{slug}-arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9" fill="none" stroke="var(--muted)" stroke-width="1.4"/></marker>'
            f'<marker id="{slug}-arra" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9" fill="none" stroke="var(--accent)" stroke-width="1.6"/></marker></defs>'
            f'<rect class="bg" width="{w}" height="{h}"/>')


def money(v):
    return f"${v:,.0f}"


def pct(v, d=1, sign=False):
    if v is None:
        return "n/a"
    s = f"{v * 100:+.{d}f}%" if sign else f"{v * 100:.{d}f}%"
    return s.replace("-", "−")


def num(v, d=2, sign=False):
    if v is None:
        return "n/a"
    s = f"{v:+.{d}f}" if sign else f"{v:.{d}f}"
    return s.replace("-", "−")


def dt(s):
    return datetime.strptime(s[:10], "%Y-%m-%d")


# ---------------------------------------------------------------------------- equity chart
def equity_svg(slug="equity"):
    W, H = 960, 440
    x0, x1, y0, y1 = 72, 936, 28, 352
    T = R["test"]
    series = [
        ("AQH, half-off (H)", T["H"]["equity"], "l-acc"),
        ("AQH, full size (N)", T["N"]["equity"], "l-ink"),
        ("Buy-and-hold", R["buy_and_hold"]["equity"], "l-muted"),
        ("Random direction, median", T["H"]["random"]["median_equity"], "l-soft"),
    ]
    allp = [p for _, s, _ in series for p in s]
    tmin, tmax = min(dt(p[0]) for p in allp), max(dt(p[0]) for p in allp)
    vmin = min(p[1] for p in allp); vmax = max(p[1] for p in allp)
    vmin = min(800, (vmin // 100) * 100); vmax = (vmax // 200 + 1) * 200
    span = (tmax - tmin).total_seconds()
    X = lambda d: x0 + (dt(d) - tmin).total_seconds() / span * (x1 - x0)
    Y = lambda v: y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)
    o = [svg_open(slug, W, H, "Equity on $1,000, test period", "Out-of-sample equity of AI Quant Herding (both exit variants) against buy-and-hold and the median random-direction run, HYPE and SOL, Dec 2025 to Nov 2026.")]
    step = 200 if vmax - vmin > 600 else 100
    v = vmin
    while v <= vmax + 1:
        o.append(f'<line class="grid" x1="{x0}" x2="{x1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
        o.append(f'<text class="mono t12 muted" x="{x0 - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{money(v)}</text>')
        v += step
    o.append(f'<line class="axis" x1="{x0}" x2="{x0}" y1="{y0}" y2="{y1}"/>')
    m = datetime(tmin.year, tmin.month, 1)
    while m <= tmax:
        if m >= tmin:
            xx = x0 + (m - tmin).total_seconds() / span * (x1 - x0)
            o.append(f'<line class="axis" x1="{xx:.1f}" x2="{xx:.1f}" y1="{y1}" y2="{y1 + 4}"/>')
            lab = m.strftime("%b") if m.month != 1 else m.strftime("%b %Y")
            o.append(f'<text class="mono t12 muted" x="{xx:.1f}" y="{y1 + 20}" text-anchor="middle">{lab}</text>')
        m = datetime(m.year + (m.month // 12), m.month % 12 + 1, 1)
    o.append(f'<line class="axis" x1="{x0}" x2="{x1}" y1="{Y(1000):.1f}" y2="{Y(1000):.1f}" stroke-dasharray="1,0"/>')
    for name, sr, cls in series[::-1]:
        pts = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in sr)
        o.append(f'<polyline class="{cls}" points="{pts}"/>')
    for i, (name, sr, cls) in enumerate(series):
        lx = x0 + (i % 2) * 432; ly = H - 36 + (i // 2) * 22
        o.append(f'<line class="{cls}" x1="{lx}" x2="{lx + 24}" y1="{ly - 4}" y2="{ly - 4}"/>')
        o.append(f'<text class="serif t14 ink" x="{lx + 32}" y="{ly}">{esc(name)} · {money(sr[-1][1])}</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------------------- forecast fans
def fan_svg(slug="forecast"):
    W, H = 960, 300
    coins = ["BTC", "ETH", "SOL", "HYPE"]
    pw, gap = 216, 24
    o = [svg_open(slug, W, H, "Chronos-Bolt 5-day forecast per coin", "Last 30 daily closes and the zero-shot Chronos-Bolt quantile forecast for the next five days for BTC, ETH, SOL and HYPE.")]
    for k, c in enumerate(coins):
        n = R["now"][c]
        hist = n["history"][-20:]
        q = n["quantiles"]["days"]  # [h][9]
        lo = min(min(v for _, v in hist), min(d[0] for d in q)); hi = max(max(v for _, v in hist), max(d[-1] for d in q))
        pad = (hi - lo) * 0.08; lo -= pad; hi += pad
        px0 = 24 + k * (pw + gap); px1 = px0 + pw; py0, py1 = 56, 236
        nx = len(hist) - 1 + 2 * len(q)
        X = lambda i: px0 + (i if i < len(hist) else len(hist) - 1 + 2 * (i - len(hist) + 1)) / nx * (px1 - px0)
        Y = lambda v: py1 - (v - lo) / (hi - lo) * (py1 - py0)
        o.append(f'<text class="serif t16 ink w600" x="{px0}" y="24">{c}</text>')
        med = n["chronos_med5"]
        o.append(f'<text class="mono t12 muted" x="{px0}" y="42">close {n["close"]:,.2f}</text>')
        o.append(f'<text class="mono t12 acc" x="{px1}" y="42" text-anchor="end">5d {pct(med, 1, True)}</text>')
        o.append(f'<line class="grid" x1="{px0}" x2="{px1}" y1="{py1}" y2="{py1}"/>')
        last_i = len(hist) - 1
        o.append(f'<line class="grid" x1="{X(last_i):.1f}" x2="{X(last_i):.1f}" y1="{py0}" y2="{py1}"/>')
        base = hist[-1][1]
        for a, b, cls in ((0, 8, "band1"), (2, 6, "band2")):
            up = [(X(last_i), Y(base))] + [(X(last_i + 1 + h), Y(q[h][b])) for h in range(len(q))]
            dn = [(X(last_i + 1 + h), Y(q[h][a])) for h in range(len(q))][::-1] + [(X(last_i), Y(base))]
            o.append(f'<polygon class="{cls}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in up + dn)}"/>')
        o.append(f'<polyline class="l-ink" points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(hist))}"/>')
        mpts = [(X(last_i), Y(base))] + [(X(last_i + 1 + h), Y(q[h][4])) for h in range(len(q))]
        o.append(f'<polyline class="l-acc" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in mpts)}"/>')
        o.append(f'<text class="mono t12 muted" x="{px0}" y="{py1 + 18}">{hist[0][0][5:]}</text>')
        o.append(f'<text class="mono t12 muted" x="{px1}" y="{py1 + 18}" text-anchor="end">+5d</text>')
        o.append(f'<text class="mono t12 muted" x="{px0}" y="{py1 + 36}">hi {hi - pad:,.0f} · lo {lo + pad:,.0f}</text>' if c in ("BTC", "ETH") else
                 f'<text class="mono t12 muted" x="{px0}" y="{py1 + 36}">hi {hi - pad:,.2f} · lo {lo + pad:,.2f}</text>')
    o.append(f'<text class="mono t12 muted" x="24" y="{H - 8}">Accent: median path. Dark band: 30–70% quantiles. Light band: 10–90%. Grey line: last 20 closes.</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------------------- architecture
def arch_svg(slug="architecture"):
    W, H = 960, 368
    N = {
        "candles": (24, 40, 216, "Daily candles", "Binance spot, Hyperliquid", False),
        "hf": (24, 148, 216, "HF cross-check", "zongowo111/v2-crypto-ohlcv", False),
        "herd": (24, 256, 216, "Herd lean", "herd-of-top-traders, 70/30", False),
        "chronos": (288, 40, 200, "Chronos-Bolt", "amazon/chronos-bolt-small", True),
        "lgbm": (288, 148, 200, "LightGBM", "walk-forward, embargo 5d", False),
        "gate": (528, 148, 192, "Agreement gate", "AI side = herd side", True),
        "bt": (752, 148, 184, "backtesting.py", "$25 risk, 1.5 ATR stop", False),
        "site": (752, 256, 184, "Results and page", "OOS vs baselines", False),
    }
    h = 64
    o = [svg_open(slug, W, H, "AI Quant Herding pipeline", "Daily candles feed a zero-shot Chronos-Bolt forecast and a walk-forward LightGBM model; their joint side must match the top-trader herd lean before backtesting.py simulates the trade.")]
    A = f'marker-end="url(#{slug}-arr)"'
    AA = f'marker-end="url(#{slug}-arra)"'
    # connectors first
    o.append(f'<path class="conn" d="M240,60 H286" {A}/>')                                    # candles -> chronos
    o.append(f'<path class="conn" d="M240,84 H256 Q264,84 264,92 V172 Q264,180 272,180 H286" {A}/>')  # candles -> lgbm
    o.append(f'<path class="conn" d="M132,148 V106" {A}/>')                                    # hf -> candles
    o.append(f'<path class="conn" d="M388,104 V146" {A}/>')                                    # chronos -> lgbm
    o.append(f'<path class="conn-acc" d="M488,180 H526" {AA}/>')                               # lgbm -> gate
    o.append(f'<path class="conn" d="M240,288 H616 Q624,288 624,280 V214" {A}/>')              # herd -> gate
    o.append(f'<path class="conn-acc" d="M720,180 H750" {AA}/>')                               # gate -> bt
    o.append(f'<path class="conn" d="M844,212 V254" {A}/>')                                    # bt -> site
    # labels with masks
    for x, y, w, t in ((140, 120, 96, "CROSS-CHECK"), (396, 120, 72, "FEATURES"), (404, 296, 80, "HERD LEAN")):
        o.append(f'<rect class="mask" x="{x}" y="{y}" width="{w}" height="16"/>')
        o.append(f'<text class="mono t12 muted" x="{x + 4}" y="{y + 12}">{t}</text>')
    for key, (x, y, w, name, sub, acc) in N.items():
        o.append(f'<rect class="mask" x="{x}" y="{y}" width="{w}" height="{h}"/>')
        o.append(f'<rect class="{"node-acc" if acc else "node"}" x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/>')
        o.append(f'<text class="serif t16 w600 {"acc" if acc else "ink"}" x="{x + 12}" y="{y + 26}">{esc(name)}</text>')
        o.append(f'<text class="mono t12 muted" x="{x + 12}" y="{y + 46}">{esc(sub)}</text>')
    o.append(f'<line class="grid" x1="24" x2="936" y1="{H - 32}" y2="{H - 32}"/>')
    o.append(f'<text class="mono t12 muted" x="24" y="{H - 12}">Accent: the two AI-side decisions that must agree. Arrows show data flow at each daily close (00:00 UTC, 05:30 IST).</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------------------- walk-forward timeline
def wf_svg(slug="walkforward"):
    W, H = 960, 244
    x0, x1 = 120, 936
    t0, t1 = datetime(2017, 8, 1), datetime(2026, 12, 31)
    X = lambda d: x0 + (d - t0).days / (t1 - t0).days * (x1 - x0)
    folds = R["walkforward"]["folds"]
    pick = [folds[0], folds[len(folds) // 2], folds[-1]]
    o = [svg_open(slug, W, H, "Walk-forward splits", "Three of the expanding-window folds: each model trains on data whose 5-day label ends before its 91-day test block; the preregistered test period is the herd window.")]
    for yr in range(2018, 2027):
        xx = X(datetime(yr, 1, 1))
        o.append(f'<line class="grid" x1="{xx:.1f}" x2="{xx:.1f}" y1="24" y2="180"/>')
        o.append(f'<text class="mono t12 muted" x="{xx:.1f}" y="200" text-anchor="middle">{yr}</text>')
    for i, f in enumerate(pick):
        y = 32 + i * 40
        lab = f"fold {f['fold'] + 1}"
        o.append(f'<text class="mono t12 muted" x="{x0 - 12}" y="{y + 13}" text-anchor="end">{lab}</text>')
        a, b = X(t0), X(dt(f["train_end"]))
        o.append(f'<rect class="band2" x="{a:.1f}" y="{y}" width="{b - a:.1f}" height="16"/>')
        c, d = X(dt(f["test_start"])), X(dt(f["test_end"]))
        o.append(f'<rect fill="var(--ink)" x="{c:.1f}" y="{y}" width="{max(d - c, 3):.1f}" height="16"/>')
    y = 152
    o.append(f'<text class="mono t12 muted" x="{x0 - 12}" y="{y + 13}" text-anchor="end">periods</text>')
    a, b = X(datetime(2021, 1, 1)), X(dt(R["test_period"][0]))
    o.append(f'<rect class="band1" x="{a:.1f}" y="{y}" width="{b - a:.1f}" height="16"/>')
    o.append(f'<text class="mono t12 ink" x="{a + 8:.1f}" y="{y + 12}">development (walk-forward, inspected)</text>')
    c, d = X(dt(R["test_period"][0])), X(dt(R["test_period"][1]))
    o.append(f'<rect fill="var(--accent)" x="{c:.1f}" y="{y}" width="{d - c:.1f}" height="16"/>')
    o.append(f'<text class="mono t12 acc" x="{c - 6:.1f}" y="{y - 6}" text-anchor="end">test, herd window</text>')
    o.append(f'<rect class="band2" x="{x0}" y="{H - 24}" width="24" height="10"/><text class="serif t14 ink" x="{x0 + 32}" y="{H - 15}">training rows (label known before the block)</text>')
    o.append(f'<rect fill="var(--ink)" x="{x0 + 360}" y="{H - 24}" width="24" height="10"/><text class="serif t14 ink" x="{x0 + 392}" y="{H - 15}">91-day test block</text>')
    o.append("</svg>")
    return "".join(o)


def banner_svg(slug="banner"):
    W, H = 1200, 240
    o = [svg_open(slug, W, H, "AI Quant Herding", "Project banner: AI Quant Herding, a forecast and herd agreement strategy for crypto, tested walk-forward.")]
    o.append(f'<text class="mono t14 muted" x="64" y="72" letter-spacing="2">PAPER · WALK-FORWARD · PREREGISTERED</text>')
    o.append(f'<text class="serif ink" x="64" y="140" style="font-size:64px" font-weight="500">AI Quant Herding</text>')
    o.append(f'<line x1="64" x2="1136" y1="168" y2="168" stroke="var(--rule)" stroke-width="1"/>')
    o.append(f'<line x1="64" x2="240" y1="168" y2="168" stroke="var(--accent)" stroke-width="3"/>')
    o.append(f'<text class="serif t26 muted" x="64" y="208">Trade only when a Chronos-Bolt + LightGBM forecast and the top-trader herd agree.</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------------------- tables
def row_metrics(name, m, cls=""):
    tr = m.get("trades")
    ci = m.get("expectancy_R_ci95")
    exp = f'{num(m["expectancy_R"], 2, True)} <span class="ci">[{num(ci[0], 2)}, {num(ci[1], 2)}]</span>' if "expectancy_R" in m else "—"
    return (f'<tr class="{cls}"><th scope="row">{name}</th><td>{pct(m["cagr"], 1, True)}</td><td>{num(m["sharpe"], 2)}</td><td>{pct(m["max_dd"], 1)}</td>'
            f'<td>{pct(m["win_rate"], 0) if "win_rate" in m else "—"}</td><td>{exp}</td><td>{tr if tr is not None else "—"}</td><td>{money(m["final_equity"])}</td></tr>')


def results_table():
    T = R["test"]
    rows = [row_metrics("AI Quant Herding, half-off (H)", T["H"]["metrics"], "focal"),
            row_metrics("AI Quant Herding, full size (N)", T["N"]["metrics"]),
            row_metrics("Buy-and-hold, HYPE + SOL", R["buy_and_hold"]["metrics"]),
            row_metrics("Random direction, median of 200 (H exits)", T["H"]["random"]["median_run"]),
            row_metrics("Ablation: AI only, no herd gate (N)", T["N"]["ai_only"]["metrics"]),
            row_metrics("Ablation: herd only, no AI (N)", T["N"]["herd_only"]["metrics"])]
    return ('<table class="num"><thead><tr><th scope="col">Strategy (out of sample)</th><th>CAGR</th><th>Sharpe</th><th>Max DD</th><th>Win</th>'
            '<th>Expectancy R <span class="ci">[95% CI]</span></th><th>Trades</th><th>End</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


def signal_table():
    rows = []
    for c in ("HYPE", "SOL", "BTC", "ETH"):
        n = R["now"][c]
        side = {1: "long", -1: "short", 0: "no side"}[n["ai_side"]]
        h = n["herd"]
        hs = "no herd data" if n["herd_side"] is None else f'{ {1: "long lean", -1: "short lean", 0: "no lean"}[n["herd_side"]] } ({pct(h["p_long"], 0)} long of {h["holders"]})'
        st = n["state"]
        plan = ""
        if n["plan"]:
            p = n["plan"]
            plan = f'entry {p["entry"]:,.2f}, stop {p["stop"]:,.2f}, T1 {p["t1"]:,.2f}, T2 {p["t2"]:,.2f}, {p["units"]:,.3f} units'
        rows.append(f'<tr><th scope="row">{c}</th><td>{n["close"]:,.2f}</td><td>{num(n["p_up_lgbm"], 2)}</td><td>{pct(n["chronos_med5"], 1, True)}</td>'
                    f'<td>{side}</td><td>{hs}</td><td class="{"focalc" if st in ("LONG", "SHORT") else ""}">{st.lower()}</td><td>{pct(n["atr_pct"], 1)}</td><td>{money(n["stop_dollars_per_25"])}</td></tr>'
                    + (f'<tr><td></td><td colspan="8" class="plan">{plan}</td></tr>' if plan else ""))
    return ('<table class="num"><thead><tr><th scope="col">Coin</th><th>Close</th><th>LightGBM P(up 5d)</th><th>Chronos 5d median</th>'
            '<th>AI side</th><th>Herd (persistent tier)</th><th>Signal</th><th>ATR14</th><th>Size for $25 risk</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


V2 = json.loads((ROOT / "results/v2.json").read_text()) if (ROOT / "results/v2.json").exists() else None
HERD_NOW = json.loads((ROOT / "data/herd/herd_now.json").read_text())


def v2_table():
    if not V2:
        return ""
    S = V2["strategies"]; A = V2["auc"]
    names = [("AQH-M0", "v1 (base + Chronos)", A["M0"]["development"], A["M0"]["test_HYPE_SOL"]),
             ("AQH-M1", "+ funding", A["M1"]["development"], A["M1"]["test_HYPE_SOL"]),
             ("AQH-M2", "+ funding + open interest", A["M2"]["development"], A["M2"]["test_HYPE_SOL"]),
             ("AQH-crowd", "v1 + crowd-crack filter", None, None),
             ("AQH-v1-subwindow", "v1, Mar to Nov 2026 only", None, A["HW"]["M0_same_rows"]),
             ("AQH-HW", "herd-window model, Mar to Nov 2026", None, A["HW"]["herd_window_oos"])]
    rows = []
    for k, label, ad, at in names:
        h, n = S[k]["H"]["metrics"], S[k]["N"]["metrics"]
        rows.append(f'<tr><th scope="row">{label}</th><td>{num(ad, 3) if ad else "—"}</td><td>{num(at, 3) if at else "—"}</td>'
                    f'<td>{h["trades"]}</td><td>{num(h["expectancy_R"], 2, True)}</td><td>{n["trades"]}</td><td>{num(n["expectancy_R"], 2, True)}</td>'
                    f'<td>{num(n["random_p"], 2)}</td><td>{"yes" if (h["pass_rule"] or n["pass_rule"]) else "no"}</td></tr>')
    return ('<table class="num"><thead><tr><th scope="col">Variant</th><th>AUC dev</th><th>AUC test (HYPE, SOL)</th><th>Trades H</th><th>Exp. R, H</th>'
            '<th>Trades N</th><th>Exp. R, N</th><th>Random p (N)</th><th>Pass rule</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


def v2_text():
    if not V2:
        return ""
    hp = V2["helped"]
    imp = ", ".join(list(V2["hw_importance_top10"])[:4])
    return (f'<p><b>Which added data helped?</b> Funding: no (development AUC {num(V2["auc"]["M1"]["development"], 3)} vs {num(V2["auc"]["M0"]["development"], 3)}, and lower test expectancy). '
            f'Open interest: no. Herd-window model: no; its out-of-sample AUC was {num(V2["auc"]["HW"]["herd_window_oos"], 3)}, worse than a coin flip, on about 470 rows (strongest inputs: {imp}). '
            f'The crowd-crack filter met the preregistered "helped" test, but only by removing one losing trade; it is still negative and not meaningful. '
            f'ttwatch events cover only 3 to 6 Dec 2026, too short to test, so they appear only as context below.</p>')


def ttwatch_text():
    t = HERD_NOW.get("ttwatch_24h")
    if not t:
        return ""
    parts = [f'{c}: {v["opens_adds_24h"]:,} opens or adds, {money(v["long_usd"] / 1e6)}M long vs {money(v["short_usd"] / 1e6)}M short' for c, v in t["coins"].items()]
    return f'Context, not a model input: ttwatch saw, in the 24 hours to {t["last_ist"]}, among good and verified wallets, ' + "; ".join(parts) + "."


def main():
    figs = {"equity": equity_svg(), "forecast": fan_svg(), "architecture": arch_svg(), "walkforward": wf_svg(), "banner": banner_svg()}
    for k, v in figs.items():
        (ASSETS / f"{k}.svg").write_text(v)
    shutil.copy(ROOT / "results/results.json", DOCS / "data/results.json")
    T = R["test"]; H_, N_ = T["H"]["metrics"], T["N"]["metrics"]; bh = R["buy_and_hold"]["metrics"]
    ev = R["walkforward"]["eval"]
    asof = R["now"]["BTC"]["as_of_close"]
    verdict_pass = T["H"]["pass"] or T["N"]["pass"]
    verdict = ("It passes the preregistered rule." if verdict_pass else
               "It does not beat the baselines. Neither exit variant passes any of the three preregistered checks.")
    cc = R["crosscheck_hf"]
    tmpl = (ROOT / "scripts/page.html").read_text()
    rep = {
        "{{BUILT}}": esc(R["built_at_ist"]), "{{ASOF}}": esc(asof),
        "{{EQUITY}}": figs["equity"], "{{FORECAST}}": figs["forecast"], "{{ARCH}}": figs["architecture"], "{{WF}}": figs["walkforward"],
        "{{RESULTS_TABLE}}": results_table(), "{{SIGNAL_TABLE}}": signal_table(), "{{VERDICT}}": verdict,
        "{{H_EXP}}": num(H_["expectancy_R"], 2, True), "{{N_EXP}}": num(N_["expectancy_R"], 2, True),
        "{{H_TR}}": str(H_["trades"]), "{{N_TR}}": str(N_["trades"]),
        "{{H_END}}": money(H_["final_equity"]), "{{N_END}}": money(N_["final_equity"]), "{{BH_END}}": money(bh["final_equity"]),
        "{{H_P}}": num(T["H"]["random"]["p_value_total_R"], 2), "{{N_P}}": num(T["N"]["random"]["p_value_total_R"], 2),
        "{{BH_SH}}": num(bh["sharpe"], 2), "{{H_SH}}": num(H_["sharpe"], 2), "{{N_SH}}": num(N_["sharpe"], 2),
        "{{AUC_DEV}}": num(ev["development"]["auc_lgbm"], 3), "{{AUC_TEST}}": num(ev["test"]["auc_lgbm"], 3),
        "{{CAUC_DEV}}": num(ev["development"]["auc_chronos"], 3), "{{CAUC_TEST}}": num(ev["test"]["auc_chronos"], 3),
        "{{FOLDS}}": str(len(R["walkforward"]["folds"])),
        "{{DEV_N_EXP}}": num(R["development"]["N"]["metrics"]["expectancy_R"], 3, True), "{{DEV_H_EXP}}": num(R["development"]["H"]["metrics"]["expectancy_R"], 3, True),
        "{{DEV_N_TR}}": str(R["development"]["N"]["metrics"]["trades"]), "{{DEV_H_TR}}": str(R["development"]["H"]["metrics"]["trades"]),
        "{{CC_BTC}}": num(cc["BTC"]["median_abs_close_diff_pct"], 3), "{{CC_SOL}}": num(cc["SOL"]["median_abs_close_diff_pct"], 3),
        "{{CC_CORR}}": num(min(v["daily_return_corr"] for v in cc.values()), 4),
        "{{AI_N_EXP}}": num(T["N"]["ai_only"]["metrics"]["expectancy_R"], 2, True), "{{HD_N_EXP}}": num(T["N"]["herd_only"]["metrics"]["expectancy_R"], 2, True),
        "{{AI_N_TR}}": str(T["N"]["ai_only"]["metrics"]["trades"]), "{{HD_N_TR}}": str(T["N"]["herd_only"]["metrics"]["trades"]),
        "{{LONG_SHARE}}": pct(sum(1 for t in T["H"]["trades"] if t["side"] == 1) / max(1, len(T["H"]["trades"])), 0),
        "{{BH_CAGR}}": pct(bh["cagr"], 0, True),
        "{{V2_TABLE}}": v2_table(), "{{V2_TEXT}}": v2_text(), "{{TTWATCH}}": esc(ttwatch_text()),
    }
    for k, v in rep.items():
        tmpl = tmpl.replace(k, v)
    assert "{{" not in tmpl, [l for l in tmpl.splitlines() if "{{" in l][:3]
    (DOCS / "index.html").write_text(tmpl)
    (DOCS / ".nojekyll").write_text("")
    print("built docs/index.html", len(tmpl))


if __name__ == "__main__":
    main()
