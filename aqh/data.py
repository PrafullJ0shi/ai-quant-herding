"""Load daily OHLCV.

Default sources (public, no key):
  BTC, ETH, SOL  Binance spot daily klines  data/raw/binance/bn_<SYM>USDT.json
  HYPE           Hyperliquid perp daily      data/raw/hyperliquid/hl_HYPE.json

Optional: the gated Hugging Face dataset paperswithbacktest/Cryptocurrencies-Daily-Price
(schema: symbol, date, open, high, low, close, volume). Set HF_TOKEN to an account with
approved access and AQH_SOURCE=pwb to use it for every coin it covers.

Cross-check source: zongowo111/v2-crypto-ohlcv-data (public, MIT) via load_hf_crosscheck().
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import pandas as pd

from .config import DATA

PWB_REPO = "paperswithbacktest/Cryptocurrencies-Daily-Price"
PWB_FILE = "data/train-00000-of-00001.parquet"
CROSS_REPO = "zongowo111/v2-crypto-ohlcv-data"


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _finish(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None).dt.normalize()
    df = df[df["date"] < pd.Timestamp(_today_utc())]          # drop the in-progress UTC day
    df = df.drop_duplicates("date").sort_values("date").set_index("date")
    return df[["open", "high", "low", "close", "volume"]].astype(float)


def load_binance(sym: str) -> pd.DataFrame:
    rows = json.loads((DATA / "raw/binance" / f"bn_{sym}USDT.json").read_text())
    df = pd.DataFrame([{"date": pd.to_datetime(r[0], unit="ms"), "open": r[1], "high": r[2], "low": r[3],
                        "close": r[4], "volume": r[5]} for r in rows])
    return _finish(df)


def load_hyperliquid(coin: str) -> pd.DataFrame:
    rows = json.loads((DATA / "raw/hyperliquid" / f"hl_{coin}.json").read_text())
    df = pd.DataFrame([{"date": pd.to_datetime(r["t"], unit="ms"), "open": r["o"], "high": r["h"], "low": r["l"],
                        "close": r["c"], "volume": r["v"]} for r in rows])
    df = df[df["volume"].astype(float) > 0]
    return _finish(df)


def load_pwb(coin: str) -> pd.DataFrame | None:
    """Gated dataset. Returns None if no token or no access. Never tries to bypass the gate."""
    tok = os.environ.get("HF_TOKEN")
    if not tok:
        return None
    try:
        from huggingface_hub import hf_hub_download
        p = hf_hub_download(PWB_REPO, PWB_FILE, repo_type="dataset", token=tok)
    except Exception as e:  # 401/403 without approved access
        print(f"[data] {PWB_REPO} not available ({type(e).__name__}); using public sources")
        return None
    df = pd.read_parquet(p)
    cands = {coin, f"{coin}USD", f"{coin}-USD", f"{coin}USDT", f"{coin}/USD", f"{coin}-USDT"}
    sub = df[df["symbol"].astype(str).str.upper().isin(cands)]
    return _finish(sub) if len(sub) else None


def load(coin: str) -> pd.DataFrame:
    if os.environ.get("AQH_SOURCE") == "pwb":
        df = load_pwb(coin)
        if df is not None:
            return df
    return load_hyperliquid(coin) if coin == "HYPE" else load_binance(coin)


def load_all(coins) -> dict[str, pd.DataFrame]:
    return {c: load(c) for c in coins}


def load_hf_crosscheck(coin: str) -> pd.DataFrame | None:
    p = DATA / "raw/hf_zongowo" / f"{coin}_1d.parquet"
    if not p.exists():
        try:
            from huggingface_hub import hf_hub_download
            p = hf_hub_download(CROSS_REPO, f"klines/{coin}USDT/{coin}_1d.parquet", repo_type="dataset")
        except Exception:
            return None
    df = pd.read_parquet(p).rename(columns={"open_time": "date"})
    return _finish(df)


def load_herd() -> pd.DataFrame:
    df = pd.read_csv(DATA / "herd/herd_daily.csv", parse_dates=["date"])
    return df
