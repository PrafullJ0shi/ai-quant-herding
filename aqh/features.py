"""Point-in-time daily features. Row t uses data up to and including the close of day t."""
from __future__ import annotations

import numpy as np
import pandas as pd


def atr14(df: pd.DataFrame) -> pd.Series:
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = df["high"].iloc[0] - df["low"].iloc[0]
    return tr.rolling(14).mean()


def rsi14(c: pd.Series) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).rolling(14).mean()
    dn = (-d.clip(upper=0)).rolling(14).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def build(df: pd.DataFrame) -> pd.DataFrame:
    c = df["close"]
    f = pd.DataFrame(index=df.index)
    for n in (1, 3, 5, 10, 20):
        f[f"ret_{n}"] = c.pct_change(n)
    a = atr14(df)
    f["atr"] = a
    f["atr_pct"] = a / c
    f["atr_pctile"] = f["atr_pct"].rolling(365, min_periods=60).apply(lambda w: (w[:-1] < w[-1]).mean() if len(w) > 1 else np.nan, raw=True)
    for n in (20, 50, 200):
        f[f"c_sma{n}"] = c / c.rolling(n, min_periods=n).mean() - 1
    s50 = c.rolling(50).mean()
    f["sma50_slope10"] = s50 / s50.shift(10) - 1
    hi, lo = df["high"].rolling(20).max(), df["low"].rolling(20).min()
    f["pos20"] = (c - lo) / (hi - lo)
    f["rsi14"] = rsi14(c)
    lv = np.log(df["volume"].replace(0, np.nan))
    f["vol_z20"] = (lv - lv.rolling(20).mean()) / lv.rolling(20).std()
    f["fwd_ret5"] = c.shift(-5) / c - 1                       # label source only, never a feature
    return f


FEATURES = ["ret_1", "ret_3", "ret_5", "ret_10", "ret_20", "atr_pct", "atr_pctile", "c_sma20", "c_sma50",
            "c_sma200", "sma50_slope10", "pos20", "rsi14", "vol_z20",
            "chr_med1", "chr_med5", "chr_spread5", "chr_pup5", "coin_id"]
