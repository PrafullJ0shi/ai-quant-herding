from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
MODELS = ROOT / "models"
SITE_DATA = ROOT / "docs" / "data"

COINS = ("BTC", "ETH", "SOL", "HYPE")
HERD_COINS = ("HYPE", "SOL")

HORIZON = 5            # days ahead for label and forecast
CTX = 512              # Chronos context length (days)
CHRONOS_MODEL = "amazon/chronos-bolt-small"
QUANTILES = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]

WF_START = "2021-01-01"
WF_BLOCK_DAYS = 91
TEST_START = "2025-12-18"
TEST_END = "2026-11-17"

LGBM_PARAMS = dict(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=50,
                   subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=7, verbose=-1)

HERD_LONG, HERD_SHORT, HERD_MIN_HOLDERS = 0.70, 0.30, 3

RISK_USD = 25.0
STOP_ATR = 1.5
T1_ATR = 1.0
T2_ATR = 3.0
MAX_HOLD = 5
FEE = 0.00045
START_EQUITY = 1000.0
RANDOM_SEEDS = 200
