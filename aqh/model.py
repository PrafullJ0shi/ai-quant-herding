"""Walk-forward LightGBM on pooled daily features + Chronos-Bolt features."""
from __future__ import annotations

import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from .config import COINS, HORIZON, LGBM_PARAMS, MODELS, RESULTS, TEST_START, WF_BLOCK_DAYS, WF_START
from .features import FEATURES


def panel(feats: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for i, c in enumerate(COINS):
        f = feats[c].copy()
        f["coin"] = c
        f["coin_id"] = i
        f["y"] = (f["fwd_ret5"] > 0).astype(float).where(f["fwd_ret5"].notna())
        rows.append(f.reset_index().rename(columns={"index": "date"}))
    p = pd.concat(rows, ignore_index=True)
    return p.dropna(subset=["c_sma50", "chr_med5"]).sort_values(["date", "coin"]).reset_index(drop=True)


def walk_forward(p: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    p = p.copy()
    p["p_up"] = np.nan
    p["fold"] = -1
    last = p["date"].max()
    starts = pd.date_range(WF_START, last, freq=f"{WF_BLOCK_DAYS}D")
    folds = []
    for k, s in enumerate(starts):
        e = s + pd.Timedelta(days=WF_BLOCK_DAYS)
        # train: label fully known before the block starts (t + HORIZON < s)
        tr = p[(p["date"] + pd.Timedelta(days=HORIZON) < s) & p["y"].notna()]
        te = (p["date"] >= s) & (p["date"] < e)
        if te.sum() == 0 or len(tr) < 500:
            continue
        m = lgb.LGBMClassifier(**LGBM_PARAMS).fit(tr[FEATURES], tr["y"].astype(int))
        p.loc[te, "p_up"] = m.predict_proba(p.loc[te, FEATURES])[:, 1]
        p.loc[te, "fold"] = k
        folds.append({"fold": k, "test_start": s.strftime("%Y-%m-%d"), "test_end": (e - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
                      "train_rows": int(len(tr)), "train_end": tr["date"].max().strftime("%Y-%m-%d"), "test_rows": int(te.sum())})
    return p, folds


def evaluate(p: pd.DataFrame) -> dict:
    out = {}
    for name, m in {"development": (p["date"] < TEST_START), "test": (p["date"] >= TEST_START)}.items():
        q = p[m & p["p_up"].notna() & p["y"].notna()]
        if len(q) < 50:
            continue
        chr_ok = q["chr_med5"].notna()
        out[name] = {"rows": int(len(q)), "auc_lgbm": round(float(roc_auc_score(q["y"], q["p_up"])), 4),
                     "hit_lgbm": round(float(((q["p_up"] >= 0.5) == (q["y"] == 1)).mean()), 4),
                     "auc_chronos": round(float(roc_auc_score(q.loc[chr_ok, "y"], q.loc[chr_ok, "chr_pup5"])), 4),
                     "hit_chronos": round(float(((q["chr_med5"] > 0) == (q["y"] == 1)).mean()), 4),
                     "base_rate_up": round(float(q["y"].mean()), 4)}
    return out


def fit_final(p: pd.DataFrame) -> lgb.LGBMClassifier:
    tr = p[p["y"].notna()]
    m = lgb.LGBMClassifier(**LGBM_PARAMS).fit(tr[FEATURES], tr["y"].astype(int))
    MODELS.mkdir(exist_ok=True)
    m.booster_.save_model(str(MODELS / "aqh_lgbm.txt"))
    imp = dict(zip(FEATURES, m.booster_.feature_importance("gain").round(1).tolist()))
    meta = {"framework": "lightgbm", "params": LGBM_PARAMS, "features": FEATURES, "train_rows": int(len(tr)),
            "train_start": tr["date"].min().strftime("%Y-%m-%d"), "train_end": tr["date"].max().strftime("%Y-%m-%d"),
            "label": f"close[t+{HORIZON}] > close[t]", "gain_importance": imp}
    (MODELS / "aqh_lgbm.json").write_text(json.dumps(meta, indent=1))
    return m
