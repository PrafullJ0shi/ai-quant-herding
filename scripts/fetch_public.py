"""Refresh the public daily candles (no keys).

  python scripts/fetch_public.py
Binance spot klines (BTC, ETH, SOL) and Hyperliquid perp candles (HYPE, plus BTC/ETH/SOL for
cross-checks) are written to data/raw/. The pipeline drops the in-progress UTC day itself.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAY = 86_400_000


def get(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "ai-quant-herding"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def binance(sym: str, start_ms: int):
    out, t = [], start_ms
    while True:
        rows = get(f"https://api.binance.com/api/v3/klines?symbol={sym}&interval=1d&startTime={t}&limit=1000")
        if not rows:
            break
        out += rows
        t = rows[-1][0] + DAY
        if len(rows) < 1000:
            break
        time.sleep(0.3)
    return out


def hyperliquid(coin: str):
    now = int(time.time() * 1000)
    return get("https://api.hyperliquid.xyz/info", {"type": "candleSnapshot", "req": {"coin": coin, "interval": "1d", "startTime": now - 5000 * DAY, "endTime": now}})


def binance_funding(sym: str):
    out, t = [], 1_560_000_000_000
    while True:
        rows = get(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={sym}&startTime={t}&limit=1000")
        if not rows:
            break
        out += [[int(r["fundingTime"]), float(r["fundingRate"])] for r in rows]
        t = int(rows[-1]["fundingTime"]) + 1
        if len(rows) < 1000:
            break
        time.sleep(0.3)
    return out


def hl_funding(coin: str, start_ms: int):
    out, t = [], start_ms
    now = int(time.time() * 1000)
    while t < now:
        rows = get("https://api.hyperliquid.xyz/info", {"type": "fundingHistory", "coin": coin, "startTime": t})
        if not rows:
            break
        out += [[int(r["time"]), float(r["fundingRate"])] for r in rows]
        nt = int(rows[-1]["time"]) + 1
        if nt <= t or len(rows) < 2:
            break
        t = nt
        time.sleep(0.4)
    return out


def main():
    (ROOT / "data/raw/binance").mkdir(parents=True, exist_ok=True)
    (ROOT / "data/raw/hyperliquid").mkdir(parents=True, exist_ok=True)
    for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
        rows = binance(s, 1_500_000_000_000)
        (ROOT / f"data/raw/binance/bn_{s}.json").write_text(json.dumps(rows))
        print(s, len(rows))
    for c in ("HYPE", "BTC", "ETH", "SOL"):
        rows = hyperliquid(c)
        (ROOT / f"data/raw/hyperliquid/hl_{c}.json").write_text(json.dumps(rows))
        print("HL", c, len(rows))
    (ROOT / "data/raw/funding").mkdir(parents=True, exist_ok=True)
    for c in ("BTC", "ETH", "SOL"):          # Binance USDT-M funding, every 8 hours, from 2019/2020
        rows = binance_funding(f"{c}USDT")
        (ROOT / f"data/raw/funding/bn_{c}.json").write_text(json.dumps(rows)); print("funding bn", c, len(rows))
    for c in ("HYPE", "BTC", "ETH", "SOL"):  # Hyperliquid funding, hourly, from listing
        rows = hl_funding(c, 1_683_000_000_000)
        (ROOT / f"data/raw/funding/hl_{c}.json").write_text(json.dumps(rows)); print("funding hl", c, len(rows))


if __name__ == "__main__":
    main()
