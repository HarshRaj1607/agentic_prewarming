"""Percentile bootstrap for ratios of sums (SPEC 2.6: 95% interval, 10,000 resamples).

The unit that is resampled is a cluster (for E0, a task: its repetitions stay together).
A ratio such as coverage is "calls covered / calls made", pooled over the resampled clusters.
"""
import numpy as np
from numpy.random import PCG64, Generator

N_RESAMPLES = 10_000


def ratio_ci(num, den, n_resamples: int = N_RESAMPLES, seed: int = 0, level: float = 0.95):
    """Return (point, low, high) for sum(num) / sum(den) over clusters.

    Same seed gives the same resamples, so results are reproducible and metrics on the same
    clusters share their resamples. Returns NaNs when the denominator is 0."""
    num, den = np.asarray(num, dtype=float), np.asarray(den, dtype=float)
    if den.sum() == 0:
        return float("nan"), float("nan"), float("nan")
    idx = Generator(PCG64(seed)).integers(0, len(num), size=(n_resamples, len(num)))
    n_s, d_s = num[idx].sum(axis=1), den[idx].sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        ratios = np.where(d_s > 0, n_s / d_s, np.nan)
    a = (1 - level) / 2 * 100
    lo, hi = np.nanpercentile(ratios, [a, 100 - a])
    return float(num.sum() / den.sum()), float(lo), float(hi)
