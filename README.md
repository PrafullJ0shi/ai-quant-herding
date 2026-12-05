<p align="center"><img src="docs/assets/banner.svg" alt="AI Quant Herding" width="100%"></p>

<p align="center">
  <a href="https://prafullj0shi.github.io/ai-quant-herding/"><img alt="Live report" src="https://img.shields.io/badge/report-live-1F4E8C"></a>
  <a href="PREREGISTRATION.md"><img alt="Preregistered" src="https://img.shields.io/badge/rules-preregistered-5E5D58"></a>
  <a href="#result"><img alt="Edge" src="https://img.shields.io/badge/edge-not%20shown-5E5D58"></a>
  <a href="MODEL_CARD.md"><img alt="Model" src="https://img.shields.io/badge/model-Chronos--Bolt%20%2B%20LightGBM-5E5D58"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-5E5D58"></a>
</p>

# AI Quant Herding: a crypto strategy that trades only when an AI forecast and the top-trader herd agree

**A daily long/short rule for HYPE and SOL, tested walk-forward with preregistered rules. Out of sample it does not beat buy-and-hold or random direction, and this README says so.**

Each day at the 00:00 UTC close the project:

1. forecasts the next five days for BTC, ETH, SOL and HYPE with the pretrained Hugging Face model [`amazon/chronos-bolt-small`](https://huggingface.co/amazon/chronos-bolt-small) (zero-shot);
2. scores the chance of a higher close in five days with a LightGBM classifier trained only on the past (walk-forward, 5-day embargo);
3. reads the lean of Hyperliquid's persistent top traders from [herd-of-top-traders](https://github.com/PrafullJ0shi/herd-of-top-traders);
4. trades only when the AI side and the herd side agree, with $25 risk, a 1.5 × ATR stop, and either half off at +1 ATR (stop to entry) or full size to +3 ATR;
5. backtests the whole thing on [backtesting.py](https://github.com/kernc/backtesting.py) against buy-and-hold and 200 random-direction runs.

**Live report:** https://prafullj0shi.github.io/ai-quant-herding/

<p align="center"><a href="https://prafullj0shi.github.io/ai-quant-herding/"><img src="docs/assets/screenshot.png" alt="The live report: verdict, equity curves against baselines and the results table" width="860"></a></p>

## Result

Test window 18 Dec 2025 to 17 Nov 2026 (the whole herd history), HYPE + SOL, $1,000 account, $25 risk per trade, fees 0.045% per side. Out of sample only.

| Strategy | CAGR | Sharpe | Max DD | Win rate | Expectancy (R) [95% CI] | Trades | End equity |
|---|---:|---:|---:|---:|---:|---:|---:|
| **AI Quant Herding, half-off (H)** | −12.4% | −0.97 | −13.8% | 51% | −0.13 [−0.35, +0.09] | 35 | $883 |
| AI Quant Herding, full size (N) | −10.1% | −0.70 | −11.2% | 50% | −0.11 [−0.34, +0.14] | 34 | $905 |
| Buy-and-hold, HYPE + SOL | +82.1% | 1.18 | −35.3% | | | | $1,733 |
| Random direction, median of 200 | −0.1% | 0.04 | −9.6% | | | | $999 |

**Verdict: it does not beat the baselines.** None of the three preregistered checks pass for either exit variant (expectancy CI above zero; total R above the 95th percentile of random direction, p = 0.90 for H and 0.85 for N; Sharpe above buy-and-hold). Walk-forward AUC was 0.49 in development and 0.52 in the test window, close to a coin flip. Holding full size again did a little better than taking half at T1, as in the earlier daily lab, but daily bars cannot settle that question.

<p align="center"><img src="docs/assets/equity.svg" alt="Equity curves in the test window: both AQH variants drift to about $900, random direction stays near $1,000, buy-and-hold ends at $1,733" width="100%"></p>

### Adding more data (v2, exploratory)

After the v1 test, a second preregistration ([addendum](PREREGISTRATION.md#addendum-v2-more-data-written-6-dec-2026-0300-ist-before-any-v2-number-was-computed)) added Binance and Hyperliquid funding, Hyperliquid open interest, the crowding score from [crowd-crack](https://github.com/PrafullJ0shi/crowd-crack), and eight herd-window features from herd-of-top-traders (persistent and all-tracked long share, size leans, top-ranked lean, 4 h herd flow, order-flow imbalance, liquidation skew). The test window had already been seen, so these results are exploratory.

| Added | Dev AUC | Test expectancy, N (R) | Helped? |
|---|---:|---:|---|
| nothing (v1) | 0.492 | −0.11 | |
| funding | 0.491 | −0.19 | no |
| funding + open interest | 0.490 | −0.14 | no |
| crowd-crack filter | | −0.10 | one losing trade removed; still negative, not meaningful |
| herd-window model (Mar to Nov 2026) | OOS AUC 0.444 | −0.15 (v1 on same window −0.09) | no |

Full numbers: [`results/v2.json`](results/v2.json). ttwatch events cover only 3 to 6 Dec 2026, too short to test; the report shows them only as context.

## How it works

<p align="center"><img src="docs/assets/architecture.svg" alt="Pipeline: daily candles to Chronos-Bolt and LightGBM, the agreement gate with the herd lean, then backtesting.py and the report" width="100%"></p>

- **No lookahead.** Features use data up to the day-t close; entries happen at the next open. LightGBM is refit 24 times (one per 91-day block from January 2021) on rows whose 5-day label was complete before the block. Chronos sees only past closes.
- **Fixed rules.** Every threshold, parameter and pass rule is in [PREREGISTRATION.md](PREREGISTRATION.md), committed before the test run. Nothing was tuned.
- **Baselines.** Buy-and-hold of the same coins, and the same entries with coin-flip directions (200 seeds).

## Data

| Source | Use |
|---|---|
| [`paperswithbacktest/Cryptocurrencies-Daily-Price`](https://huggingface.co/datasets/paperswithbacktest/Cryptocurrencies-Daily-Price) | **Not used: gated behind a paid subscription (HTTP 401).** The loader supports it; see below. |
| Binance spot daily klines (BTC, ETH from 2017; SOL from 2020) | prices |
| Hyperliquid perp daily candles (HYPE from Dec 2024) | prices |
| [`zongowo111/v2-crypto-ohlcv-data`](https://huggingface.co/datasets/zongowo111/v2-crypto-ohlcv-data) (MIT, ungated) | independent price check: median close gap 0.03 to 0.08%, daily-return correlation ≥ 0.997 |
| herd-of-top-traders `scalp_bias` / `meter_v2_hist` rebuilds | herd lean and herd-window features, HYPE and SOL, 18 Dec 2025 to 17 Nov 2026 |
| Binance USDT-M funding, Hyperliquid `fundingHistory`, Hyperliquid OI snapshots | v2 features |

### Using the gated dataset

If you have an approved Papers With Backtest account, the same schema (`symbol, date, open, high, low, close, volume`) drops in:

```bash
export HF_TOKEN=hf_...          # account with approved access
export AQH_SOURCE=pwb
python -m aqh.pipeline
```

Without access the loader prints that the dataset is unavailable and falls back to the public sources. It never tries to get around the gate.

## Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/fetch_public.py      # refresh candles and funding (public APIs, no keys)
python scripts/export_herd.py --src ../herd-of-top-traders   # optional: refresh herd data
python -m aqh.pipeline              # v1: features, Chronos, walk-forward, backtests -> results/results.json
python -m aqh.v2                    # v2 exploratory run -> results/v2.json
python scripts/build_site.py        # docs/index.html and figures
```

A full run takes about two minutes on a laptop CPU after the first Chronos download.

## Model

The trained LightGBM weights are in [`models/aqh_lgbm.txt`](models/aqh_lgbm.txt) with metadata in [`models/aqh_lgbm.json`](models/aqh_lgbm.json). See [MODEL_CARD.md](MODEL_CARD.md) for inputs, training window, evaluation and limits.

## Limits

- Under a year of test data and about 35 trades; intervals are wide.
- Herd history exists only for HYPE and SOL since December 2025.
- Daily bars: intraday order of stop and target is unknown; trades are held up to five days, so this does not follow a flat-by-night rule.
- No funding cost or slippage in the simulation.

## Credits

- [backtesting.py](https://github.com/kernc/backtesting.py) by Zach Lûster (AGPL-3.0), installed as a dependency; it runs every simulation.
- [Chronos](https://github.com/amazon-science/chronos-forecasting) and [`amazon/chronos-bolt-small`](https://huggingface.co/amazon/chronos-bolt-small) (Apache-2.0).
- [LightGBM](https://github.com/microsoft/LightGBM), scikit-learn, pandas.
- Reused from related projects: [herd-of-top-traders](https://github.com/PrafullJ0shi/herd-of-top-traders) (herd lean, herd-window features, OI and liquidation history, the ttwatch feed) and [crowd-crack](https://github.com/PrafullJ0shi/crowd-crack) (crowding score). The earlier daily-bar lab supplied the exit rules being tested.

Paper / untested, not financial advice. Read-only research; it places no orders and holds no keys.
