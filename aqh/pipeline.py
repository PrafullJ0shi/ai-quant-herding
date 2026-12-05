"""End-to-end run.  python -m aqh.pipeline [--stage dev|all]"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from . import backtest as B
from . import data as D
from .config import (COINS, HERD_COINS, HERD_LONG, HERD_MIN_HOLDERS, HERD_SHORT, MODELS, QUANTILES, RANDOM_SEEDS, RESULTS,
                     ROOT, TEST_END, TEST_START, WF_START, CHRONOS_MODEL)
from .features import FEATURES, build
from .forecast import chronos_features
from .model import evaluate, fit_final, panel, walk_forward

IST = timezone(timedelta(hours=5, minutes=30))


def ist_now() -> str:
    return datetime.now(IST).strftime("%d %b %Y, %H:%M IST")


def crosscheck(dfs) -> dict:
    out = {}
    for c in ("BTC", "ETH", "SOL"):
        x = D.load_hf_crosscheck(c)
        if x is None:
            continue
        j = dfs[c][["close"]].join(x[["close"]], rsuffix="_hf", how="inner")
        diff = (j["close_hf"] / j["close"] - 1).abs()
        rc = j["close"].pct_change().corr(j["close_hf"].pct_change())
        out[c] = {"overlap_days": int(len(j)), "from": j.index[0].strftime("%Y-%m-%d"), "to": j.index[-1].strftime("%Y-%m-%d"),
                  "median_abs_close_diff_pct": round(float(diff.median() * 100), 4), "p99_abs_close_diff_pct": round(float(diff.quantile(0.99) * 100), 4),
                  "daily_return_corr": round(float(rc), 5)}
    return out


def features_all(dfs):
    cache = RESULTS / "chronos_features.parquet"
    cached = pd.read_parquet(cache) if cache.exists() else None
    feats, latest_q = {}, {}
    for c in COINS:
        f = build(dfs[c])
        if cached is not None and c in set(cached["coin"]) and cached[cached.coin == c]["date"].max() >= dfs[c].index[-1]:
            ch = cached[cached.coin == c].set_index("date")[["chr_med1", "chr_med5", "chr_spread5", "chr_pup5"]]
            _, q = chronos_features(dfs[c]["close"].iloc[-600:])
            latest_q[c] = q[max(q)]
        else:
            ch, q = chronos_features(dfs[c]["close"])
            latest_q[c] = q[max(q)]
        feats[c] = f.join(ch)
    allch = pd.concat([feats[c][["chr_med1", "chr_med5", "chr_spread5", "chr_pup5"]].assign(coin=c).reset_index().rename(columns={"index": "date"}) for c in COINS])
    allch.to_parquet(cache, index=False)
    return feats, latest_q


def herd_side(h: pd.DataFrame, coin: str) -> pd.Series:
    x = h[h.coin == coin].set_index("date")
    s = pd.Series(0, index=x.index)
    ok = x["holders"] >= HERD_MIN_HOLDERS
    s[ok & (x["p_long"] >= HERD_LONG)] = 1
    s[ok & (x["p_long"] <= HERD_SHORT)] = -1
    return s


def ai_side(p: pd.DataFrame, coin: str) -> pd.Series:
    q = p[p.coin == coin].set_index("date")
    s = pd.Series(0, index=q.index)
    s[(q["p_up"] >= 0.5) & (q["chr_med5"] > 0)] = 1
    s[(q["p_up"] < 0.5) & (q["chr_med5"] < 0)] = -1
    return s[q["p_up"].notna()]


def run_strategy(dfs, feats, sigs: dict[str, pd.Series], start, end, half, seed=None):
    eqs, poss = [], []
    rng = np.random.default_rng(seed) if seed is not None else None
    for c, s in sigs.items():
        s = s.loc[start:end]
        if rng is not None:
            s = s.where(s == 0, rng.choice([-1, 1], size=len(s)))
        hi = (pd.Timestamp(end) + pd.Timedelta(days=8)).strftime("%Y-%m-%d")
        df = dfs[c].join(feats[c][["atr_pct"]]).loc[start:hi]
        eq, tr = B.run_one(df, s, half)
        eqs.append(eq)
        poss.append(B.positions(tr, c))
    pos = pd.concat(poss, ignore_index=True) if poss else pd.DataFrame()
    eq = B.combine(eqs)
    return eq, pos


def weekly(eq: pd.Series) -> list:
    w = eq.resample("W").last().dropna()
    if eq.index[-1] not in w.index:
        w.loc[eq.index[-1]] = eq.iloc[-1]
    return [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in w.items()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["dev", "all"])
    a = ap.parse_args()
    t0 = time.time()
    RESULTS.mkdir(exist_ok=True)
    dfs = D.load_all(COINS)
    data_info = {c: {"from": d.index[0].strftime("%Y-%m-%d"), "to": d.index[-1].strftime("%Y-%m-%d"), "rows": int(len(d)),
                     "source": "Hyperliquid perp" if c == "HYPE" else "Binance spot"} for c, d in dfs.items()}
    cc = crosscheck(dfs)
    print("crosscheck", cc, flush=True)
    feats, latest_q = features_all(dfs)
    print("features done", round(time.time() - t0), flush=True)
    p = panel(feats)
    p, folds = walk_forward(p)
    ev = evaluate(p)
    print("eval", ev, flush=True)
    model = fit_final(p)
    p[["date", "coin", "p_up", "fold", "chr_med1", "chr_med5", "chr_spread5", "chr_pup5", "y"]].to_parquet(RESULTS / "walkforward_predictions.parquet", index=False)

    herd = D.load_herd()
    ai = {c: ai_side(p, c) for c in COINS}
    hs = {c: herd_side(herd, c) for c in HERD_COINS}

    # development-period context: AI-only on all four coins (no herd history before the test window)
    dev_end = (pd.Timestamp(TEST_START) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    dev = {}
    for half in (True, False):
        eq, pos = run_strategy(dfs, feats, {c: ai[c] for c in COINS}, WF_START, dev_end, half)
        dev["H" if half else "N"] = {"metrics": B.metrics(eq, pos), "equity": weekly(eq)}
    bh_dev = B.buy_and_hold({c: dfs[c] for c in COINS if dfs[c].index[0] <= pd.Timestamp(WF_START)}, WF_START, dev_end)
    dev["buy_and_hold_BTC_ETH_SOL"] = {"metrics": B.metrics(bh_dev), "equity": weekly(bh_dev)}
    print("dev", {k: v["metrics"] for k, v in dev.items()}, flush=True)
    if a.stage == "dev":
        (RESULTS / "dev.json").write_text(json.dumps({"eval": ev, "dev": dev, "folds": folds}, indent=1, default=str))
        return

    # ------------------------------------------------------------------ test period (preregistered)
    agree = {c: (ai[c].where(ai[c].reindex(hs[c].index).eq(hs[c]).reindex(ai[c].index).fillna(False), 0)).loc[TEST_START:TEST_END] for c in HERD_COINS}
    for c in HERD_COINS:      # herd value must exist that day
        agree[c] = agree[c].where(hs[c].reindex(agree[c].index).notna(), 0)
    ai_only = {c: ai[c].loc[TEST_START:TEST_END] for c in HERD_COINS}
    herd_only = {c: hs[c].loc[TEST_START:TEST_END] for c in HERD_COINS}
    test = {}
    bh = B.buy_and_hold({c: dfs[c] for c in HERD_COINS}, TEST_START, TEST_END)
    bh_m = B.metrics(bh)
    for half in (True, False):
        k = "H" if half else "N"
        eq, pos = run_strategy(dfs, feats, agree, TEST_START, TEST_END, half)
        m = B.metrics(eq, pos)
        rand_tot, rand_exp, rand_sh = [], [], []
        rand_eq = []
        for sd in range(RANDOM_SEEDS):
            req, rpos = run_strategy(dfs, feats, agree, TEST_START, TEST_END, half, seed=1000 + sd)
            rm = B.metrics(req, rpos)
            rand_tot.append(rm.get("total_R", 0.0)); rand_exp.append(rm.get("expectancy_R", 0.0)); rand_sh.append(rm["sharpe"])
            rand_eq.append(req)
        rand_tot = np.array(rand_tot)
        med_i = int(np.argsort(rand_tot)[len(rand_tot) // 2])
        pval = float((np.sum(rand_tot >= m.get("total_R", 0.0)) + 1) / (len(rand_tot) + 1))
        lo = m.get("expectancy_R_ci95", [0, 0])[0]
        passed = bool(m.get("expectancy_R", 0) > 0 and lo > 0 and pval < 0.05 and m["sharpe"] > bh_m["sharpe"])
        e_ai, p_ai = run_strategy(dfs, feats, ai_only, TEST_START, TEST_END, half)
        e_hd, p_hd = run_strategy(dfs, feats, herd_only, TEST_START, TEST_END, half)
        test[k] = {"metrics": m, "equity": weekly(eq), "trades": pos.assign(entry=pos["entry"].astype(str), exit=pos["exit"].astype(str)).round(4).to_dict("records"),
                   "random": {"seeds": RANDOM_SEEDS, "median_total_R": round(float(np.median(rand_tot)), 3), "p95_total_R": round(float(np.percentile(rand_tot, 95)), 3),
                              "median_expectancy_R": round(float(np.median(rand_exp)), 4), "median_sharpe": round(float(np.median(rand_sh)), 3),
                              "p_value_total_R": round(pval, 4), "median_run": B.metrics(rand_eq[med_i]), "median_equity": weekly(rand_eq[med_i])},
                   "ai_only": {"metrics": B.metrics(e_ai, p_ai), "equity": weekly(e_ai)},
                   "herd_only": {"metrics": B.metrics(e_hd, p_hd), "equity": weekly(e_hd)},
                   "pass": passed,
                   "pass_checks": {"expectancy_positive_ci": bool(m.get("expectancy_R", 0) > 0 and lo > 0), "beats_random_p05": bool(pval < 0.05),
                                   "sharpe_above_buy_and_hold": bool(m["sharpe"] > bh_m["sharpe"])}}
        print(k, m, test[k]["random"]["p_value_total_R"], flush=True)
    # AI-only, all four coins, test period
    ai4 = {}
    for half in (True, False):
        eq, pos = run_strategy(dfs, feats, {c: ai[c].loc[TEST_START:TEST_END] for c in COINS}, TEST_START, TEST_END, half)
        ai4["H" if half else "N"] = B.metrics(eq, pos)
    bh4 = B.metrics(B.buy_and_hold({c: dfs[c] for c in COINS}, TEST_START, TEST_END))

    # ------------------------------------------------------------------ current state
    herd_now = json.loads((ROOT / "data/herd/herd_now.json").read_text())
    now = {}
    last = p.groupby("coin")["date"].max()
    for c in COINS:
        row = p[(p.coin == c) & (p.date == last[c])].iloc[0]
        pu = float(model.predict_proba(row[FEATURES].to_frame().T.astype(float))[:, 1][0])
        aside = 1 if (pu >= 0.5 and row["chr_med5"] > 0) else -1 if (pu < 0.5 and row["chr_med5"] < 0) else 0
        px = float(dfs[c]["close"].iloc[-1]); atr = float(feats[c]["atr"].iloc[-1])
        q = latest_q[c]
        hn = herd_now["coins"].get(c)
        hside = None
        if hn and hn.get("p_long") is not None and (hn.get("holders") or 0) >= HERD_MIN_HOLDERS:
            hside = 1 if hn["p_long"] >= HERD_LONG else -1 if hn["p_long"] <= HERD_SHORT else 0
        state = "NO HERD DATA" if hside is None else ("LONG" if aside == 1 and hside == 1 else "SHORT" if aside == -1 and hside == -1 else "STAND ASIDE")
        plan = None
        if state in ("LONG", "SHORT"):
            d = 1 if state == "LONG" else -1
            plan = {"entry": px, "stop": px - d * 1.5 * atr, "t1": px + d * atr, "t2": px + d * 3 * atr, "units": 25 / (1.5 * atr), "notional": 25 / (1.5 * atr) * px}
        now[c] = {"as_of_close": last[c].strftime("%Y-%m-%d"), "close": px, "atr": round(atr, 4), "atr_pct": round(atr / px, 4),
                  "p_up_lgbm": round(pu, 4), "chronos_med5": round(float(row["chr_med5"]), 4), "chronos_pup5": round(float(row["chr_pup5"]), 4),
                  "chronos_spread5": round(float(row["chr_spread5"]), 4), "ai_side": aside, "herd": hn, "herd_side": hside, "state": state, "plan": plan,
                  "quantiles": {"levels": QUANTILES, "days": [[round(float(v), 4) for v in q[h]] for h in range(q.shape[0])]},
                  "history": [[d.strftime("%Y-%m-%d"), round(float(v), 4)] for d, v in dfs[c]["close"].iloc[-60:].items()],
                  "stop_dollars_per_25": round(25 / (1.5 * atr) * px, 2)}
    out = {"built_at_ist": ist_now(), "prereg": "PREREGISTRATION.md", "chronos_model": CHRONOS_MODEL, "data": data_info, "crosscheck_hf": cc,
           "walkforward": {"folds": folds, "eval": ev}, "test_period": [TEST_START, TEST_END], "buy_and_hold": {"metrics": bh_m, "equity": weekly(bh)},
           "test": test, "ai_only_4coins_test": ai4, "buy_and_hold_4coins_test": bh4, "development": dev, "now": now,
           "model_meta": json.loads((MODELS / "aqh_lgbm.json").read_text()), "seconds": round(time.time() - t0)}
    (RESULTS / "results.json").write_text(json.dumps(out, indent=1, default=str))
    print("done", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
