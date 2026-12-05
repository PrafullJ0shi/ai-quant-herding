"""Zero-shot Chronos-Bolt forecasts, one per coin per day, using only closes up to that day."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import CHRONOS_MODEL, CTX, HORIZON, QUANTILES

_PIPE = None


def pipe():
    global _PIPE
    if _PIPE is None:
        import torch
        from chronos import BaseChronosPipeline
        torch.manual_seed(0)
        _PIPE = BaseChronosPipeline.from_pretrained(CHRONOS_MODEL, device_map="cpu", torch_dtype=torch.float32)
    return _PIPE


def _p_up(q: np.ndarray, levels: np.ndarray, price: float) -> float:
    """P(value > price) from a quantile grid, linear in between, clipped to [0.05, 0.95]."""
    if price <= q[0]:
        return 0.95
    if price >= q[-1]:
        return 0.05
    cdf = np.interp(price, q, levels)
    return float(1 - cdf)


def chronos_features(close: pd.Series, min_ctx: int = 64, batch: int = 256) -> pd.DataFrame:
    import torch
    p = pipe()
    vals = close.values.astype(np.float32)
    idx = list(range(min_ctx - 1, len(vals)))
    out = np.full((len(vals), 4), np.nan)
    qraw = {}
    levels = np.array(QUANTILES)
    for s in range(0, len(idx), batch):
        chunk = idx[s:s + batch]
        ctxs = [torch.tensor(vals[max(0, i - CTX + 1):i + 1]) for i in chunk]
        q, _ = p.predict_quantiles(ctxs, prediction_length=HORIZON, quantile_levels=QUANTILES)
        q = q.numpy()
        for j, i in enumerate(chunk):
            px = float(vals[i]); med = q[j, :, 4]
            out[i] = [med[0] / px - 1, med[-1] / px - 1, (q[j, -1, -1] - q[j, -1, 0]) / px, _p_up(np.sort(q[j, -1, :]), levels, px)]
            qraw[i] = q[j]
    df = pd.DataFrame(out, index=close.index, columns=["chr_med1", "chr_med5", "chr_spread5", "chr_pup5"])
    return df, qraw
