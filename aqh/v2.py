"""v2 (exploratory, see PREREGISTRATION.md addendum): more data, same gate and exits.

  python -m aqh.v2
"""
from __future__ import annotations

import json
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from . import backtest as B
from . import data as D
from .config import COINS, HERD_COINS, HORIZON, RANDOM_SEEDS, RESULTS, TEST_END, TEST_START
from .extdata import HERD_FEATS, add_ext, herd_window
from .features import FEATURES, build
from .model import panel, walk_forward
from .pipeline import herd_side, run_strategy, weekly
import aqh.model as MODEL

F_FUND = ["fund_1d", "fund_7d", "fund_pct30", "crowd"]
F_OI = ["oi_chg1", "oi_chg7"]
SETS = {"M0": FEATURES, "M1": FEATURES + F_FUND, "M2": FEATURES + F_FUND + F_OI}
HW_START = "2026-03-18"
HW_PARAMS = dict(n_estimators=100, learning_rate=0.05, num_leaves=7, min_child_samples=20, subsample=0.8, subsample_freq=1,
                 colsample_bytree=0.8, random_state=7, verbose=-1)


def auc(q, col):
    q = q[q[col].notna() & q["y"].notna()]
    return round(float(roc_auc_score(q["y"], q[col])), 4) if len(q) > 50 and q["y"].nunique() == 2 else None


def side(q: pd.DataFrame, pcol: str) -> pd.Series:
    s = pd.Series(0, index=q["date"].values)
    s[((q[pcol] >= 0.5) & (q["chr_med5"] > 0)).values] = 1
    s[((q[pcol] < 0.5) & (q["chr_med5"] < 0)).values] = -1
    return s[q[pcol].notna().values]


def gate(ai: pd.Series, hs: pd.Series, start, end) -> pd.Series:
    a = ai.loc[start:end]
    h = hs.reindex(a.index)
    return a.where(h.notna() & (a == h), 0).astype(int)


def strat(dfs, feats, sigs, start, end, seeds=RANDOM_SEEDS, bh_sharpe=None):
    out = {}
    for half in (True, False):
        eq, pos = run_strategy(dfs, feats, sigs, start, end, half)
        m = B.metrics(eq, pos)
        rt = []
        for sd in range(seeds):
            req, rpos = run_strategy(dfs, feats, sigs, start, end, half, seed=1000 + sd)
            rt.append(B.metrics(req, rpos).get("total_R", 0.0))
        rt = np.array(rt)
        p = float((np.sum(rt >= m.get("total_R", 0.0)) + 1) / (len(rt) + 1))
        lo = m.get("expectancy_R_ci95", [0, 0])[0]
        m["random_p"] = round(p, 4)
        m["pass_rule"] = bool(m.get("expectancy_R", 0) > 0 and lo > 0 and p < 0.05 and (bh_sharpe is None or m["sharpe"] > bh_sharpe))
        out["H" if half else "N"] = {"metrics": m, "equity": weekly(eq)}
    return out


def main():
    t0 = time.time()
    dfs = D.load_all(COINS)
    ch = pd.read_parquet(RESULTS / "chronos_features.parquet")
    feats = {}
    for c in COINS:
        f = build(dfs[c]).join(ch[ch.coin == c].set_index("date")[["chr_med1", "chr_med5", "chr_spread5", "chr_pup5"]])
        feats[c] = add_ext(f, c)
    p0 = panel(feats)
    preds = {}
    folds_ref = None
    for name, cols in SETS.items():
        MODEL.FEATURES = cols  # walk_forward reads model.FEATURES
        import aqh.model as mm
        mm.FEATURES = cols
        q, folds = mm.walk_forward(p0.copy())
        preds[name] = q["p_up"].values
        folds_ref = folds
    p0["p_M0"], p0["p_M1"], p0["p_M2"] = preds["M0"], preds["M1"], preds["M2"]
    dev = p0["date"] < TEST_START
    test = (p0["date"] >= TEST_START) & (p0["date"] <= TEST_END)
    aucs = {k: {"development": auc(p0[dev], f"p_{k}"), "test": auc(p0[test], f"p_{k}"),
                "test_HYPE_SOL": auc(p0[test & p0.coin.isin(HERD_COINS)], f"p_{k}")} for k in SETS}
    print("AUC", aucs, flush=True)

    # herd-window model (HYPE + SOL, monthly expanding walk-forward inside the herd window)
    hw = []
    for c in HERD_COINS:
        q = p0[p0.coin == c].set_index("date").join(herd_window(c))
        hw.append(q.reset_index())
    hw = pd.concat(hw, ignore_index=True)
    hw = hw[(hw["date"] >= TEST_START) & (hw["date"] <= TEST_END)].copy()
    cols = SETS["M2"] + HERD_FEATS
    hw["p_HW"] = np.nan
    s = pd.Timestamp(HW_START)
    hw_folds = []
    while s <= pd.Timestamp(TEST_END):
        e = s + pd.Timedelta(days=30)
        tr = hw[(hw["date"] + pd.Timedelta(days=HORIZON) < s) & hw["y"].notna()]
        te = (hw["date"] >= s) & (hw["date"] < e)
        if te.sum() and len(tr) >= 100:
            m = lgb.LGBMClassifier(**HW_PARAMS).fit(tr[cols], tr["y"].astype(int))
            hw.loc[te, "p_HW"] = m.predict_proba(hw.loc[te, cols])[:, 1]
            hw_folds.append({"test_start": s.strftime("%Y-%m-%d"), "train_rows": int(len(tr)), "test_rows": int(te.sum())})
        s = e
    hw_eval = hw[hw["date"] >= HW_START]
    aucs["HW"] = {"herd_window_oos": auc(hw_eval, "p_HW"), "M0_same_rows": auc(hw_eval, "p_M0"), "M2_same_rows": auc(hw_eval, "p_M2")}
    imp_m = lgb.LGBMClassifier(**HW_PARAMS).fit(hw[hw.y.notna()][cols], hw[hw.y.notna()]["y"].astype(int))
    hw_imp = dict(sorted(zip(cols, imp_m.booster_.feature_importance("gain").round(1).tolist()), key=lambda x: -x[1])[:10])
    print("HW", aucs["HW"], flush=True)

    herd = D.load_herd()
    hs = {c: herd_side(herd, c) for c in HERD_COINS}
    bh = B.metrics(B.buy_and_hold({c: dfs[c] for c in HERD_COINS}, TEST_START, TEST_END))
    strategies = {}
    for k in ("M0", "M1", "M2"):
        sig = {c: gate(side(p0[p0.coin == c], f"p_{k}"), hs[c], TEST_START, TEST_END) for c in HERD_COINS}
        strategies[f"AQH-{k}"] = strat(dfs, feats, sig, TEST_START, TEST_END, bh_sharpe=bh["sharpe"])
        print(k, {v: strategies[f"AQH-{k}"][v]["metrics"] for v in "HN"}, flush=True)
    # crowd filter on v1
    sig = {}
    for c in HERD_COINS:
        g = gate(side(p0[p0.coin == c], "p_M0"), hs[c], TEST_START, TEST_END)
        cr = feats[c]["crowd"].reindex(g.index)
        g = g.where(~(((g == 1) & (cr >= 0.5)) | ((g == -1) & (cr <= -0.5))), 0)
        sig[c] = g
    strategies["AQH-crowd"] = strat(dfs, feats, sig, TEST_START, TEST_END, bh_sharpe=bh["sharpe"])
    print("crowd", {v: strategies["AQH-crowd"][v]["metrics"] for v in "HN"}, flush=True)
    # herd-window model vs v1 on the same sub-window
    bh_hw = B.metrics(B.buy_and_hold({c: dfs[c] for c in HERD_COINS}, HW_START, TEST_END))
    sig_hw = {c: gate(side(hw[hw.coin == c], "p_HW"), hs[c], HW_START, TEST_END) for c in HERD_COINS}
    sig_v1 = {c: gate(side(p0[p0.coin == c], "p_M0"), hs[c], HW_START, TEST_END) for c in HERD_COINS}
    strategies["AQH-HW"] = strat(dfs, feats, sig_hw, HW_START, TEST_END, bh_sharpe=bh_hw["sharpe"])
    strategies["AQH-v1-subwindow"] = strat(dfs, feats, sig_v1, HW_START, TEST_END, bh_sharpe=bh_hw["sharpe"])
    print("HW strat", {v: strategies["AQH-HW"][v]["metrics"] for v in "HN"}, {v: strategies["AQH-v1-subwindow"][v]["metrics"] for v in "HN"}, flush=True)

    helped = {}
    for k in ("M1", "M2"):
        d_auc = (aucs[k]["development"] or 0) > (aucs["M0"]["development"] or 0)
        d_exp = {v: strategies[f"AQH-{k}"][v]["metrics"].get("expectancy_R", -9) > strategies["AQH-M0"][v]["metrics"].get("expectancy_R", -9) for v in "HN"}
        helped[k] = {"dev_auc_up": bool(d_auc), "test_expectancy_up": d_exp, "helped": bool(d_auc and all(d_exp.values()))}
    d_exp = {v: strategies["AQH-crowd"][v]["metrics"].get("expectancy_R", -9) > strategies["AQH-M0"][v]["metrics"].get("expectancy_R", -9) for v in "HN"}
    helped["crowd"] = {"test_expectancy_up": d_exp, "helped": bool(all(d_exp.values()))}
    d_exp = {v: strategies["AQH-HW"][v]["metrics"].get("expectancy_R", -9) > strategies["AQH-v1-subwindow"][v]["metrics"].get("expectancy_R", -9) for v in "HN"}
    helped["HW"] = {"auc_up_vs_M2": bool((aucs["HW"]["herd_window_oos"] or 0) > (aucs["HW"]["M2_same_rows"] or 0)), "test_expectancy_up": d_exp,
                    "helped": bool((aucs["HW"]["herd_window_oos"] or 0) > (aucs["HW"]["M2_same_rows"] or 0) and all(d_exp.values()))}
    out = {"status": "exploratory: the test window was already seen by v1", "auc": aucs, "hw_folds": hw_folds, "hw_importance_top10": hw_imp,
           "buy_and_hold_test": bh, "buy_and_hold_hw_window": bh_hw, "strategies": strategies, "helped": helped,
           "coverage": {"funding": {c: [str(feats[c]["fund_1d"].first_valid_index())[:10], str(feats[c]["fund_1d"].last_valid_index())[:10]] for c in COINS},
                        "oi": {c: [str(feats[c]["oi_chg1"].first_valid_index())[:10], str(feats[c]["oi_chg1"].last_valid_index())[:10]] for c in COINS},
                        "herd_window": [TEST_START, TEST_END], "hw_model_oos_from": HW_START},
           "now_ext": {c: {k: (None if pd.isna(feats[c][k].iloc[-1]) else round(float(feats[c][k].iloc[-1]), 5)) for k in F_FUND} for c in COINS},
           "seconds": round(time.time() - t0)}
    (RESULTS / "v2.json").write_text(json.dumps(out, indent=1, default=str))
    print("helped", helped, "done", round(time.time() - t0))


if __name__ == "__main__":
    main()
