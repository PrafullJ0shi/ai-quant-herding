# Model card: AI Quant Herding

## Components

| Part | What | Trained here? |
|---|---|---|
| `amazon/chronos-bolt-small` | Pretrained time-series forecaster (Apache-2.0), used zero-shot on daily closes, context up to 512 days, 5-day quantile forecast | No |
| `models/aqh_lgbm.txt` | LightGBM binary classifier: P(close[t+5] > close[t]) | Yes |

## LightGBM

- Inputs (19): returns over 1, 3, 5, 10, 20 days; ATR14 % and its 365-day percentile; close vs SMA20/50/200; SMA50 10-day slope; 20-day range position; RSI14; 20-day volume z-score; Chronos median 1-day and 5-day return, 10–90 spread, P(up); coin id.
- Data: BTC, ETH, SOL (Binance spot) and HYPE (Hyperliquid perp) daily bars, pooled; 9,559 labelled rows to 2026-11-29 for the published weights.
- Parameters: 300 trees, learning rate 0.03, 15 leaves, min 50 rows per leaf, subsample 0.8, colsample 0.8, seed 7. Not tuned.
- Evaluation: 24-fold expanding walk-forward from 2021, 91-day blocks, 5-day embargo. AUC 0.492 (development, 2021 to Dec 2025) and 0.519 (test window). Chronos-Bolt's own P(up): 0.504 and 0.504.

## Intended use

Research and teaching: an example of a preregistered, walk-forward test of a model-plus-crowd rule. Not for trading. The forecasts carry almost no skill on these data.

## Limits

- Five-day direction of crypto prices is close to unpredictable from these inputs; AUCs near 0.5.
- Chronos-Bolt's pretraining data may include older public price series; development-period scores could be flattered by that, the test window cannot.
- The herd is used as a gate, not a model input, because its history is under a year and covers two coins.

Load the weights:

```python
import lightgbm as lgb
booster = lgb.Booster(model_file="models/aqh_lgbm.txt")
```
