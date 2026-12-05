# Preregistration: AI Quant Herding

Written and committed before the test-period backtest was run. Nothing below is changed after
seeing test results; any later change is logged at the bottom with a date and a reason.

Locked: 6 Dec 2026, 02:35 IST (UTC+5:30).

## Question

Does a daily long/short rule that trades **only when an AI forecast and the top-trader herd lean
agree** beat buy-and-hold and a random-direction baseline, out of sample, after fees?

## Data

- Binance spot daily klines: BTCUSDT, ETHUSDT (from 2017-08-17), SOLUSDT (from 2020-08-11).
- Hyperliquid perp daily candles: HYPE (from 2024-12-05; zero-volume rows dropped).
- Second source, cross-check only (not a model input): Hugging Face dataset
  `zongowo111/v2-crypto-ohlcv-data` (MIT, Binance USDT-M daily for BTC/ETH/SOL to 2026-03-14).
- The requested dataset `paperswithbacktest/Cryptocurrencies-Daily-Price` is gated behind a paid
  subscription (HTTP 401 without approval). It is not used. The loader accepts it with `HF_TOKEN`.
- Herd lean: persistent-tier long share among holders, from the herd-of-top-traders project,
  rebuilt point in time each day from the prior 30 days only. HYPE and SOL, 2025-12-18 to
  2026-11-17. The value for day d is the last 15-minute reading before 00:00 UTC closing day d.
- The in-progress UTC day is always dropped. Daily bars close at 00:00 UTC (05:30 IST).

## Model (no hyperparameter tuning; values fixed here)

1. **Chronos-Bolt (amazon/chronos-bolt-small), zero-shot.** At each day t, context = the last up
   to 512 daily closes ending at t. Forecast 5 days ahead, quantiles 0.1 to 0.9. Features:
   median 1-day and 5-day return, 10-90 spread at day 5 as a share of price, and P(close[t+5] >
   close[t]) read off the quantile grid by linear interpolation.
2. **LightGBM classifier** trained by us. Label: 1 if close[t+5] > close[t]. Features: returns
   over 1, 3, 5, 10, 20 days; ATR14 as % of price and its percentile over the prior 365 days;
   close vs SMA20, SMA50, SMA200; SMA50 slope over 10 days; 20-day high/low position; 14-day
   RSI; 20-day volume z-score; the four Chronos features; coin id. Fixed parameters:
   300 trees, learning rate 0.03, 15 leaves, min 50 rows per leaf, row and column subsample 0.8,
   seed 7.
3. **Walk-forward.** Pooled over the four coins. Test blocks of 91 days from 2021-01-01 to the
   last labelled day. Each block's model is trained only on rows whose label is fully known
   before the block starts (t + 5 days < block start, i.e. a 5-day embargo). No row of a test
   block is ever used to fit the model that predicts it.

Development period: walk-forward predictions before 2025-12-18 (may be inspected).
**Test period: 2025-12-18 to 2026-11-17** (the whole herd window), not inspected before this file
was committed.

## Signals at the close of day t

- AI long: LightGBM P(up) >= 0.50 **and** Chronos median 5-day return > 0.
- AI short: LightGBM P(up) < 0.50 **and** Chronos median 5-day return < 0.
- Herd long lean: p_long >= 0.70 with at least 3 holders. Herd short lean: p_long <= 0.30 with
  at least 3 holders. Anything else: no lean. (Same 70/30 bar as the herd-of-top-traders page.)
- **AI Quant Herding** trades only when the AI side and the herd lean side agree.

## Trade rules (his rules)

- Entry at the open of day t+1. One position per coin at a time.
- Risk $25 per trade. Units = 25 / (1.5 x ATR14 at day t). Stop = 1.5 x ATR14 from entry.
- Variant **H (half-off)**: half closes at T1 = +1 ATR, then the stop on the rest moves to entry
  (at the close of the bar where T1 filled; the backtest engine cannot move it inside that bar);
  the rest targets T2 = +3 ATR.
- Variant **N (no half-off)**: full size, target +3 ATR.
- Time exit: close any open part after 5 daily bars at the next open.
- Fees 0.045% per side on notional. No slippage, no funding (stated as a limit).
- If stop and target fall in the same daily bar, the engine (backtesting.py) resolves it; we
  report this as a limit of daily bars.
- Account: $1,000 starting equity per strategy, profit and loss of all coins summed.

## Baselines

- **Buy-and-hold**: $1,000 split equally across the same coins, bought at the first test-day open,
  held to the last test-day close, no fees beyond one entry and one exit.
- **Random direction**: the same entry days and the same exits as the strategy, but each trade's
  direction is a coin flip. 200 seeds. We report the median and where the strategy falls.
- Ablations (reported, not claims): AI-only (no herd gate) and herd-only (no AI) on HYPE and SOL
  in the test period; AI-only on all four coins over the development period.

## Metrics (test period only for the headline)

CAGR, annualised Sharpe of daily equity changes (sqrt 365), max drawdown, win rate, expectancy
in R (net P&L / $25), trade count, with a 2,000-resample bootstrap 95% interval on expectancy.

## Pass rule (decided now)

A variant "beats the baselines" only if all three hold in the test period:
1. Expectancy in R > 0 and the bootstrap 95% lower bound > 0.
2. Total R above the 95th percentile of the 200 random-direction runs (one-sided p < 0.05).
3. Sharpe above buy-and-hold Sharpe.

Otherwise the page and README say plainly that it does not beat the baselines.

## Change log

- 6 Dec 2026, 02:50 IST, clarification after the run, no rule changed: strategy equity is measured
  until the last trade entered by 2026-11-17 has exited (2026-11-25), so open positions are not
  cut off; buy-and-hold ends at the 2026-11-17 close. The walk-forward classification scores
  (AUC, hit rate) for the test period were printed in the same run as the development scores,
  before the test backtest; nothing was tuned on them.

---

# Addendum v2: more data (written 6 Dec 2026, 03:00 IST, before any v2 number was computed)

**Status, stated up front:** the v1 test above has already been run and seen. Everything in v2 is
therefore *exploratory*: it reuses the same test window, so even a pass would not count as a clean
out-of-sample result. A clean verdict needs forward data after 2026-12-06.

## Added data

- Funding: Binance USDT-M funding (every 8 h, BTC/ETH/SOL from 2019/2020) and Hyperliquid
  `fundingHistory` (hourly; HYPE from listing). Daily mean, scaled to an 8-hour rate.
- Open interest: Hyperliquid hourly OI snapshots (from the herd-of-top-traders research sources),
  last reading per UTC day, 2024-08-01 to 2026-07-31 only.
- Herd-window features (HYPE, SOL, 2025-12-18 to 2026-11-17, point in time, from
  herd-of-top-traders): persistent-tier long share, all-tracked long share, persistent and
  verified size lean, top-ranked lean, 4 h herd flow (daily mean), 1 h order-flow imbalance
  (daily mean), liquidation skew of the day.
- ttwatch events (3 to 6 Dec 2026 only): too short for any test; shown on the page as context.

## Added features (all known at the day-t close)

- F (funding): daily funding, 7-day mean, 30-day percentile of daily funding, and the
  crowd-crack crowding score = mean(2 x funding pct30 - 1, 2 x 1-day-return pct30 - 1).
- O (open interest): 1-day and 7-day % change in OI (NaN outside the OI coverage).

## Models

- M0 = v1. M1 = M0 + F. M2 = M0 + F + O. Same pooled walk-forward, same fixed LightGBM params.
- HW (herd-window model): HYPE + SOL only, M2 features + the herd-window features. Expanding
  walk-forward inside the herd window: 30-day test blocks from 2026-03-18, 5-day embargo,
  LightGBM 100 trees, 7 leaves, min 20 rows per leaf, learning rate 0.05, seed 7.

## Strategies (same gate, exits, fees, baselines and pass rule as v1)

- AQH-M1, AQH-M2: AI side from M1/M2 + Chronos, must agree with the herd lean (test window).
- AQH-crowd: v1 signal, skipped when the crowding score is stretched in the trade's direction
  (>= +0.5 for a long, <= -0.5 for a short), the crowd-crack fade logic used as a filter.
- AQH-HW: HW P(up) side + Chronos side + herd lean all agree; window 2026-03-18 to 2026-11-17,
  compared with v1 on the same sub-window.

## "Helped" means

Higher walk-forward AUC than M0 in the development period **and** higher test expectancy in R
than v1 for the same exit variant. Anything else is reported as "did not help".
