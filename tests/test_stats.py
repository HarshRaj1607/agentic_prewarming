"""Bootstrap helper tests."""
import math

import numpy as np

from pwarm.analysis.stats import ratio_ci


def test_constant_input_returns_that_constant():
    point, lo, hi = ratio_ci([2, 4, 6], [1, 2, 3], n_resamples=500)  # every cluster has ratio 2
    assert point == lo == hi == 2.0


def test_ratio_is_pooled_not_mean_of_ratios():
    point, _, _ = ratio_ci([1, 9], [1, 99], n_resamples=100)
    assert point == 0.1  # 10 / 100, not the mean of 1.0 and 0.0909


def test_same_seed_same_interval_and_interval_contains_point():
    a = ratio_ci([3, 5, 2, 8, 1], [10, 10, 10, 10, 10], n_resamples=1000, seed=4)
    b = ratio_ci([3, 5, 2, 8, 1], [10, 10, 10, 10, 10], n_resamples=1000, seed=4)
    assert a == b
    assert a[1] <= a[0] <= a[2]


def test_known_two_cluster_case():
    # two clusters with ratios 0 and 1: resamples give 0, 0.5 or 1 (each 25%, 50%, 25%)
    point, lo, hi = ratio_ci([0, 1], [1, 1], n_resamples=20000, seed=1)
    assert point == 0.5 and lo == 0.0 and hi == 1.0


def test_zero_denominator_gives_nan():
    assert all(math.isnan(x) for x in ratio_ci(np.array([0, 0]), np.array([0, 0])))
