"""First-order Markov model of the next tool (SPEC 2.4): every value is worked out by hand."""
import pytest

from pwarm.agent.trace import Step, TaskTrace
from pwarm.policies.markov import START, MarkovModel

TOOLS = ["a.x", "b.y", "c.z"]


def trace(*tools, ok=True):
    """Tool steps one after another, with an LLM step in front that must be ignored."""
    steps = [Step(0, "planner", "llm", 0.0, 10.0, None, True)]
    for i, t in enumerate(tools):
        steps.append(Step(0, "actor", "tool", 20.0 + 20 * i, 30.0 + 20 * i, t, ok))
    return TaskTrace("t", "app", "q", "m", 0, (), tuple(steps), True, 0, 0, 0.0)


# Training: a.x b.y b.y / a.x c.z. Transitions: START->a.x twice; a.x->b.y once; a.x->c.z once;
# b.y->b.y once. Vocabulary size V = 3, so prob = (count + 1) / (count of the last tool + 3).
TRAIN = [trace("a.x", "b.y", "b.y"), trace("a.x", "c.z")]


def test_probabilities_by_hand():
    m = MarkovModel.fit(TRAIN, TOOLS)
    assert m.prob(START, "a.x") == pytest.approx(3 / 5)
    assert m.prob(START, "b.y") == pytest.approx(1 / 5)
    assert m.prob("a.x", "b.y") == pytest.approx(2 / 5)
    assert m.prob("a.x", "a.x") == pytest.approx(1 / 5)
    assert m.prob("b.y", "b.y") == pytest.approx(2 / 4)
    assert m.prob("b.y", "a.x") == pytest.approx(1 / 4)


def test_unseen_last_tool_is_uniform():
    m = MarkovModel.fit(TRAIN, TOOLS)  # c.z is never followed by anything
    assert [m.prob("c.z", t) for t in TOOLS] == pytest.approx([1 / 3] * 3)


def test_each_row_sums_to_one():
    m = MarkovModel.fit(TRAIN, TOOLS)
    for last in [START, *TOOLS]:
        assert sum(m.prob(last, t) for t in TOOLS) == pytest.approx(1.0)


def test_empty_training_is_uniform():
    m = MarkovModel.fit([], TOOLS)
    assert m.prob(START, "b.y") == pytest.approx(1 / 3)


def test_top_is_the_most_likely_and_ties_go_to_the_smaller_name():
    m = MarkovModel.fit(TRAIN, TOOLS)
    assert m.top(START) == "a.x"
    assert m.top("a.x") == "b.y"   # b.y and c.z tie at 2/5
    assert m.top("c.z") == "a.x"   # all three tie
    assert m.top("b.y") == "b.y"


def test_failed_calls_count_and_llm_steps_do_not():
    m = MarkovModel.fit([trace("a.x", "b.y", ok=False)], TOOLS)
    assert m.prob("a.x", "b.y") == pytest.approx(2 / 4)
    assert m.prob(START, "a.x") == pytest.approx(2 / 4)


def test_training_order_does_not_matter():
    a = MarkovModel.fit(TRAIN, TOOLS)
    b = MarkovModel.fit(TRAIN[::-1], TOOLS)
    assert all(a.prob(s, t) == b.prob(s, t) for s in [START, *TOOLS] for t in TOOLS)


def test_a_tool_outside_the_vocabulary_is_an_error():
    with pytest.raises(ValueError):
        MarkovModel.fit([trace("a.x", "zzz.q")], TOOLS)
    m = MarkovModel.fit(TRAIN, TOOLS)
    with pytest.raises(ValueError):
        m.prob("a.x", "zzz.q")


def test_tie_goes_to_the_smaller_name_not_the_shorter_or_longer_one():
    m = MarkovModel.fit([], ["a.x", "b.yy"])  # no data: both tie, names differ in length
    assert m.top(START) == "a.x"
    m = MarkovModel.fit([], ["a.xx", "b.y"])
    assert m.top(START) == "a.xx"


def test_a_trace_with_no_tool_calls_adds_nothing():
    # Real corpus: report-8 made no calls. It must not break the fit or change any probability.
    with_empty = MarkovModel.fit([*TRAIN, trace()], TOOLS)
    without = MarkovModel.fit(TRAIN, TOOLS)
    assert all(with_empty.prob(s, t) == without.prob(s, t) for s in [START, *TOOLS] for t in TOOLS)
