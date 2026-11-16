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


# ---------- duplicate ids: a replay must fail loudly (Haiku and Sonnet share 48 trace ids) ----------

def test_emulator_refuses_two_arrivals_with_the_same_task_id():
    from emu_helpers import CFG, build, llm, single_fn, tool
    from pwarm.emu import Arrival, NullPolicy, emulate
    t = build("x", [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)])
    arrivals = [Arrival("task1", t, 0.0), Arrival("task2", t, 5.0), Arrival("task1", t, 9.0)]
    with pytest.raises(ValueError, match="task1"):
        emulate(arrivals, single_fn(), NullPolicy(), CFG)


def test_emulator_accepts_the_same_trace_under_different_task_ids():
    from emu_helpers import CFG, build, llm, single_fn, tool
    from pwarm.emu import Arrival, NullPolicy, emulate
    t = build("x", [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)])
    r = emulate([Arrival("task1", t, 0.0), Arrival("task2", t, 5.0)], single_fn(), NullPolicy(), CFG)
    assert r.n_tasks == 2


def test_make_arrivals_refuses_a_pool_with_duplicate_trace_ids():
    import dataclasses
    pool = traces()
    pool.append(dataclasses.replace(pool[0], model_id="other-model"))  # same trace id, other model
    with pytest.raises(ValueError, match=pool[0].task_id):
        make_arrivals(pool, POISSON, 5, seed=0)


def test_the_real_corpus_has_48_shared_ids_so_mixing_models_is_refused_and_one_model_is_fine():
    from collections import Counter
    from pathlib import Path

    from pwarm.agent.trace import load_traces
    corpus = load_traces(Path(__file__).resolve().parents[1] / "data" / "traces" / "main")
    counts = Counter(t.task_id for t in corpus)
    assert sum(1 for n in counts.values() if n > 1) == 48
    with pytest.raises(ValueError, match="duplicate"):
        make_arrivals(corpus, POISSON, 5, seed=0)
    haiku = [t for t in corpus if "haiku" in t.model_id]
    sonnet = [t for t in corpus if "sonnet" in t.model_id]
    assert len(make_arrivals(haiku, POISSON, 5, seed=0)) == 5
    assert len(make_arrivals(sonnet, POISSON, 5, seed=0)) == 5
