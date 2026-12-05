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
    sn = json.loads((src / "site/data/signals_now.json").read_text())
    now = {"exported_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "source_built_at_ist": sn.get("built_at_ist"), "coins": {}}
    for coin, c in sn["coins"].items():
        p = c.get("persistent") or {}
        now["coins"][coin] = {"p_long": p.get("p_long"), "holders": p.get("voters"), "long": p.get("long"), "short": p.get("short")}
    (out / "herd_now.json").write_text(json.dumps(now, indent=1))
    print(len(rows), "daily rows;", rows[0], rows[-1]); print(now)


if __name__ == "__main__":
    main()
