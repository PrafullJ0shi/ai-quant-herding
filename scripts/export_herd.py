"""Export the point-in-time herd lean from the herd-of-top-traders project.

Source: herd-of-top-traders/data/wf/scalp_bias.npz (15-minute grid, persistent-tier
long share among holders, rebuilt each day from the prior 30 days only) and
site/data/signals_now.json (the live persistent-tier reading).

Writes:
  data/herd/herd_daily.csv  date (UTC day d), coin, p_long, holders
      the value is the last 15-minute reading before 00:00 UTC that closes day d,
      so it is known at the daily close used for the decision.
  data/herd/herd_now.json   the live reading at export time.

  python scripts/export_herd.py --src /path/to/herd-of-top-traders
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
M15 = 900_000
B0 = 1_959_360  # first 15-minute bar index of the grid (bar open time = index * 15 min)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="/workspace/herd-of-top-traders")
    a = ap.parse_args()
    src = Path(a.src)
    B = np.load(src / "data/wf/scalp_bias.npz")
    out = ROOT / "data/herd"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for coin in ("HYPE", "SOL"):
        pp, n = B[f"{coin}_pp"], B[f"{coin}_nvp"]
        # value at index i is known at the close of bar i: (B0 + i + 1) * 15 min
        known = (B0 + np.arange(len(pp)) + 1) * M15
        day = known // 86_400_000
        for d in np.unique(day):
            idx = np.nonzero((day == d) & ~np.isnan(pp))[0]
            if len(idx) == 0:
                continue
            i = idx[-1]
            ds = datetime.fromtimestamp(int(d) * 86400, timezone.utc).strftime("%Y-%m-%d")
            rows.append((ds, coin, round(float(pp[i]), 4), int(n[i])))
    rows.sort()
    with open(out / "herd_daily.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "coin", "p_long", "holders"])
        w.writerows(rows)
    # ---- extra herd-window features (same 15-minute grid, value known at the close of each bar)
    V = np.load(src / "data/wf/meter_v2_hist.npz")
    import pandas as pd
    feats = []
    for coin in ("HYPE", "SOL"):
        n = len(B[f"{coin}_pp"])
        known = (B0 + np.arange(n) + 1) * M15
        df = pd.DataFrame({"t": known, "p_long_all": B[f"{coin}_pa"], "holders_all": B[f"{coin}_nva"]})
        for k in ("persistent_size", "verified_size", "top_ranked", "herd_flow_4h", "ofi_1h"):
            df[k] = V[f"{coin}__{k}"]
        df["date"] = pd.to_datetime(df["t"] // 86_400_000 * 86_400_000, unit="ms")
        last = df.dropna(subset=["p_long_all"]).groupby("date")[["p_long_all", "holders_all", "persistent_size", "verified_size", "top_ranked"]].last()
        mean = df.groupby("date")[["herd_flow_4h", "ofi_1h"]].mean()
        g = last.join(mean, how="left")
        g["coin"] = coin
        feats.append(g.reset_index())
    F = pd.concat(feats)
    L = pd.read_parquet(src / "data/wf/meter_liq.parquet")
    L["date"] = pd.to_datetime(L["hr"] * 3_600_000 // 86_400_000 * 86_400_000, unit="ms")
    lq = L.groupby(["coin", "date"])[["long_liq", "short_liq"]].sum().reset_index()
    lq["liq_skew"] = (lq["short_liq"] - lq["long_liq"]) / (lq["short_liq"] + lq["long_liq"]).replace(0, np.nan)
    F = F.merge(lq[["coin", "date", "liq_skew", "long_liq", "short_liq"]], on=["coin", "date"], how="left")
    F = F[F["date"] >= "2025-12-18"].sort_values(["date", "coin"])
    F["date"] = F["date"].dt.strftime("%Y-%m-%d")
    F.round(5).to_csv(out / "herd_features_daily.csv", index=False)
    print("herd features", F.shape)
    # ---- Hyperliquid open interest, hourly snapshots -> last reading of each UTC day
    import glob
    oi = pd.concat([pd.read_parquet(f, columns=["timestamp", "coin", "dex", "open_interest", "open_interest_usd"]) for f in sorted(glob.glob(str(src / "data/research_sources/raw/oi_*.parquet")))])
    oi = oi[oi["coin"].isin(["BTC", "ETH", "SOL", "HYPE"]) & (oi["dex"].isna() | (oi["dex"] == "hyperliquid") | (oi["dex"] == ""))]
    oi["date"] = oi["timestamp"].dt.tz_localize(None).dt.normalize()
    od = oi.sort_values("timestamp").groupby(["coin", "date"])[["open_interest", "open_interest_usd"]].last().reset_index()
    od["date"] = od["date"].dt.strftime("%Y-%m-%d")
    (ROOT / "data/raw").mkdir(exist_ok=True)
    od.to_csv(ROOT / "data/raw/hl_oi_daily.csv", index=False)
    print("oi", od.groupby("coin")["date"].agg(["min", "max", "count"]))
    sn = json.loads((src / "site/data/signals_now.json").read_text())
    now = {"exported_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "source_built_at_ist": sn.get("built_at_ist"), "coins": {}}
    for coin, c in sn["coins"].items():
        p = c.get("persistent") or {}
        now["coins"][coin] = {"p_long": p.get("p_long"), "holders": p.get("voters"), "long": p.get("long"), "short": p.get("short")}
    tt = Path("/workspace/ttwatch/events.jsonl")
    if tt.exists():
        ev = [json.loads(l) for l in tt.read_text().splitlines() if l.strip()]
        t_end = max(e["ts_unix"] for e in ev); win = [e for e in ev if e["ts_unix"] >= t_end - 86400 and e.get("tier") in ("good", "verified")]
        agg = {}
        for c in ("HYPE", "SOL"):
            opens = [e for e in win if e["coin"] == c and e["action"] in ("open", "add", "flip")]
            lu = sum(abs(e["notional"] or 0) for e in opens if e["side"] == "long"); su = sum(abs(e["notional"] or 0) for e in opens if e["side"] == "short")
            agg[c] = {"opens_adds_24h": len(opens), "long_usd": round(lu), "short_usd": round(su)}
        now["ttwatch_24h"] = {"events_total": len(ev), "first_ist": ev[0]["ts_ist"], "last_ist": ev[-1]["ts_ist"], "tiers": "good + verified", "coins": agg}
    (out / "herd_now.json").write_text(json.dumps(now, indent=1))
    print(len(rows), "daily rows;", rows[0], rows[-1]); print(now)


if __name__ == "__main__":
    main()
