import numpy as np
import pytest

from pwarm.emu.synthetic import make_traces
from pwarm.emu.workloads import gaps_s, load_workloads, make_arrivals

TOOLS = ("calc.add", "chart.bar")
BURSTS = {"process": "bursts", "burst_size": 10, "within_gap_s": 1, "between_gap_s": 300}
POISSON = {"process": "poisson", "mean_gap_s": 20}


def traces():
    return make_traces(5, np.random.default_rng(1), TOOLS)


def test_config_has_the_three_workloads_and_200_tasks():
    cfg = load_workloads()
    assert set(cfg["workloads"]) == {"steady", "sparse", "bursty"}
    assert cfg["tasks_per_replication"] == 200
    assert cfg["workloads"]["sparse"]["mean_gap_s"] == 600


def test_same_seed_same_arrivals():
    a = make_arrivals(traces(), POISSON, 50, seed=3)
    b = make_arrivals(traces(), POISSON, 50, seed=3)
    assert a == b
    assert a != make_arrivals(traces(), POISSON, 50, seed=4)


def test_arrivals_increase_and_count():
    out = make_arrivals(traces(), POISSON, 50, seed=0)
    assert len(out) == 50
    times = [a.arrival_ms for a in out]
    assert times == sorted(times) and times[0] > 0


def test_poisson_mean_gap_is_close_to_spec():
    g = gaps_s(POISSON, 20_000, np.random.default_rng(0))
    assert g.mean() == pytest.approx(20, rel=0.05)


def test_bursts_have_a_long_gap_before_each_burst_only():
    g = gaps_s(BURSTS, 20_000, np.random.default_rng(0))
    first = g[::10]
    rest = np.delete(g, np.arange(0, len(g), 10))
    assert first.mean() == pytest.approx(300, rel=0.05)
    assert rest.mean() == pytest.approx(1, rel=0.05)


def test_unknown_process_and_empty_traces_fail():
    with pytest.raises(ValueError):
        gaps_s({"process": "weekly"}, 3, np.random.default_rng(0))
    with pytest.raises(ValueError):
        make_arrivals([], POISSON, 3, seed=0)
