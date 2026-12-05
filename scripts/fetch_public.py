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


if __name__ == "__main__":
    main()
