"""Backtests on backtesting.py (kernc/backtesting.py, AGPL-3.0), with his trade rules."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from backtesting import Strategy
from backtesting.lib import FractionalBacktest

from .config import FEE, MAX_HOLD, RISK_USD, START_EQUITY, STOP_ATR, T1_ATR, T2_ATR

warnings.filterwarnings("ignore")
FU = 1e-8  # fractional unit; inside the engine, size x scaled price move = dollars


class AIQuantHerding(Strategy):
    half = True

    def init(self):
        self.legs = 0
        self.moved = False

    def next(self):
        i = len(self.data) - 1
        if self.trades:
            first = min(t.entry_bar for t in self.trades)
            if i - first + 1 >= MAX_HOLD:
                for t in self.trades:
                    t.close()
            elif self.half and self.legs == 2 and len(self.trades) == 1 and not self.moved:
                t = self.trades[0]
                t.sl = t.entry_price          # T1 filled: stop on the rest to entry
                self.moved = True
            return
        if self.orders:
            return
        s = self.data.Sig[-1]
        ap = self.data.ATRp[-1]
        if s == 0 or not np.isfinite(ap) or ap <= 0:
            return
        c = self.data.Close[-1]
        a = ap * c
        size = int(RISK_USD / (STOP_ATR * a))
        if size < 2:
            return
        d = 1 if s > 0 else -1
        sl = c - d * STOP_ATR * a
        go = self.buy if d > 0 else self.sell
        self.moved = False
        if self.half:
            go(size=size // 2, sl=sl, tp=c + d * T1_ATR * a, tag="T1")
            go(size=size - size // 2, sl=sl, tp=c + d * T2_ATR * a, tag="T2")
            self.legs = 2
        else:
            go(size=size, sl=sl, tp=c + d * T2_ATR * a, tag="FULL")
            self.legs = 1


def run_one(df: pd.DataFrame, sig: pd.Series, half: bool) -> tuple[pd.Series, pd.DataFrame]:
    """df: daily OHLCV + atr_pct, sig: +1/-1/0 at each day's close. Returns equity and trades."""
    data = pd.DataFrame({"Open": df["open"], "High": df["high"], "Low": df["low"], "Close": df["close"],
                         "Volume": df["volume"], "ATRp": df["atr_pct"], "Sig": sig.reindex(df.index).fillna(0)})
    bt = FractionalBacktest(data, AIQuantHerding, cash=START_EQUITY, commission=FEE, margin=0.1,
                            trade_on_close=False, hedging=False, exclusive_orders=False,
                            finalize_trades=True, fractional_unit=FU)
    r = bt.run(half=half)
    eq = r["_equity_curve"]["Equity"]
    tr = r["_trades"].copy()
    return eq, tr


def positions(tr: pd.DataFrame, coin: str) -> pd.DataFrame:
    """Group the legs of one entry into one position; R = net P&L / $25."""
    if tr.empty:
        return pd.DataFrame(columns=["coin", "entry", "exit", "side", "pnl", "R"])
    g = tr.groupby("EntryTime").agg(exit=("ExitTime", "max"), side=("Size", lambda s: 1 if s.iloc[0] > 0 else -1), pnl=("PnL", "sum"))
    g = g.reset_index().rename(columns={"EntryTime": "entry"})
    g["coin"] = coin
    g["R"] = g["pnl"] / RISK_USD
    return g[["coin", "entry", "exit", "side", "pnl", "R"]]


def combine(eqs: list[pd.Series]) -> pd.Series:
    idx = sorted(set().union(*[e.index for e in eqs]))
    tot = pd.Series(START_EQUITY, index=pd.DatetimeIndex(idx))
    for e in eqs:
        tot = tot + (e.reindex(tot.index).ffill().bfill() - START_EQUITY)
    return tot


def metrics(eq: pd.Series, pos: pd.DataFrame | None = None, rng_seed: int = 11) -> dict:
    days = (eq.index[-1] - eq.index[0]).days or 1
    end = float(eq.iloc[-1])
    cagr = (end / float(eq.iloc[0])) ** (365 / days) - 1 if end > 0 else -1.0
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0
    dd = float((eq / eq.cummax() - 1).min())
    out = {"start": eq.index[0].strftime("%Y-%m-%d"), "end": eq.index[-1].strftime("%Y-%m-%d"), "final_equity": round(end, 2),
           "total_return": round(end / float(eq.iloc[0]) - 1, 4), "cagr": round(cagr, 4), "sharpe": round(sharpe, 3), "max_dd": round(dd, 4)}
    if pos is not None:
        R = pos["R"].values.astype(float)
        out["trades"] = int(len(R))
        if len(R):
            rng = np.random.default_rng(rng_seed)
            bs = rng.choice(R, size=(2000, len(R)), replace=True).mean(1)
            out.update({"win_rate": round(float((R > 0).mean()), 4), "expectancy_R": round(float(R.mean()), 4),
                        "expectancy_R_ci95": [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)],
                        "total_R": round(float(R.sum()), 3), "pnl_usd": round(float(pos["pnl"].sum()), 2)})
    return out


def buy_and_hold(dfs: dict[str, pd.DataFrame], start: str, end: str) -> pd.Series:
    n = len(dfs)
    parts = []
    for c, df in dfs.items():
        d = df.loc[start:end]
        alloc = START_EQUITY / n
        units = alloc * (1 - FEE) / d["open"].iloc[0]
        v = units * d["close"]
        v.iloc[-1] *= (1 - FEE)
        parts.append(v)
    eq = sum(parts)
    first = pd.Series([START_EQUITY], index=[eq.index[0] - pd.Timedelta(days=1)])
    return pd.concat([first, eq])
