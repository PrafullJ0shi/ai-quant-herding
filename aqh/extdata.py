"""Funding, open interest and herd-window features, aligned to daily rows (known at the day-t close)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .config import DATA


def _pct_rank(s: pd.Series, n: int = 30) -> pd.Series:
    return s.rolling(n, min_periods=n).apply(lambda w: ((w[:-1] < w[-1]).sum() + 0.5 * (w[:-1] == w[-1]).sum()) / (len(w) - 1), raw=True)


def funding_daily(coin: str) -> pd.Series:
    """Daily mean funding as an 8-hour rate. Binance for BTC/ETH/SOL, Hyperliquid for HYPE."""
    if coin == "HYPE":
        rows = json.loads((DATA / "raw/funding/hl_HYPE.json").read_text()); mult = 8.0
    else:
        rows = json.loads((DATA / "raw/funding/bn_" f"{coin}.json").read_text()); mult = 1.0
    s = pd.Series([r[1] for r in rows], index=pd.to_datetime([r[0] for r in rows], unit="ms"))
    # a funding print at 00:00 UTC belongs to the day that just closed
    d = ((s.index - pd.Timedelta(milliseconds=1)).normalize())
    return (s.groupby(d).mean() * mult).rename("funding")


def oi_daily(coin: str) -> pd.Series:
    df = pd.read_csv(DATA / "raw/hl_oi_daily.csv", parse_dates=["date"])
    return df[df.coin == coin].set_index("date")["open_interest"]


def add_ext(f: pd.DataFrame, coin: str) -> pd.DataFrame:
    f = f.copy()
    fu = funding_daily(coin).reindex(f.index)
    f["fund_1d"] = fu
    f["fund_7d"] = fu.rolling(7, min_periods=5).mean()
    f["fund_pct30"] = _pct_rank(fu.ffill(), 30)
    rp = _pct_rank(f["ret_1"], 30)
    f["crowd"] = ((2 * f["fund_pct30"] - 1) + (2 * rp - 1)) / 2
    oi = oi_daily(coin).reindex(f.index)
    f["oi_chg1"] = oi.pct_change(1, fill_method=None)
    f["oi_chg7"] = oi.pct_change(7, fill_method=None)
    return f


HERD_FEATS = ["h_p_long", "h_p_long_all", "persistent_size", "verified_size", "top_ranked", "herd_flow_4h", "ofi_1h", "liq_skew"]


def herd_window(coin: str) -> pd.DataFrame:
    a = pd.read_csv(DATA / "herd/herd_daily.csv", parse_dates=["date"])
    b = pd.read_csv(DATA / "herd/herd_features_daily.csv", parse_dates=["date"])
    a = a[a.coin == coin].set_index("date").rename(columns={"p_long": "h_p_long"})[["h_p_long"]]
    b = b[b.coin == coin].set_index("date").rename(columns={"p_long_all": "h_p_long_all"})
    return a.join(b[[c for c in HERD_FEATS if c != "h_p_long"]], how="outer")
