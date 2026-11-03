"""Agent runner tests. All use FakeLLM and a fake tool pool: no API key, no network."""
import asyncio
import json
import os

import pytest

from pwarm.agent.budget import Budget, BudgetExceeded, Meter, cost_usd, load_prices
from pwarm.agent.env import load_env
from pwarm.agent.llm import FakeLLM, text_reply, tool_reply
from pwarm.agent.loop import parse_json_object, run_task
from pwarm.agent.trace import to_json_line, validate

PRICES = (0.10, 0.50)


class FakePool:
    """Stands in for McpPool: two tools, calls are logged, one tool always fails."""

    def __init__(self):
        self.calls = []

    def tools_for(self, names):
        return [{"name": n.replace(".", "__"), "description": "d", "input_schema": {}}
                for n in names]

    async def call(self, api_name, args):
        self.calls.append(api_name)
        await asyncio.sleep(0)
        return ("boom", False) if api_name == "calc__bad" else ("result", True)


def make_meter(llm, tmp_path, cap=10.0):
    return Meter(llm, Budget(cap, tmp_path / "ledger.jsonl"), PRICES)


def run(coro):
    return asyncio.run(coro)


PLAN = '{"tools_to_use": ["calc__add", "calc__mul"], "approach": "x"}'


def happy_script():
    return [
        text_reply(PLAN),                                         # planner
        tool_reply([("t1", "calc__add", {})]),                    # actor turn 1
        tool_reply([("t2", "calc__mul", {}), ("t3", "calc__bad", {})]),  # turn 2, parallel
        text_reply("final answer"),                               # actor ends
        text_reply('{"ok": true, "feedback": ""}'),               # evaluator
    ]


def test_full_task_produces_valid_trace(tmp_path):
    llm, pool = FakeLLM(happy_script()), FakePool()
    trace = run(run_task("t.r0", "app", "q", ["calc.add", "calc.mul", "calc.bad"], pool,
                         make_meter(llm, tmp_path)))
    obj = json.loads(to_json_line(trace))
    validate(obj)  # schema, monotonic starts, has a plan
    assert trace.completed
    assert trace.plans[0].tools == ("calc.add", "calc.mul")  # trace uses dotted names
    tools = [s.tool for s in trace.steps if s.kind == "tool"]
    assert tools == ["calc.add", "calc.mul", "calc.bad"]
    assert [s.ok for s in trace.steps if s.kind == "tool"] == [True, True, False]
    roles = [s.role for s in trace.steps if s.kind == "llm"]
    assert roles == ["planner", "actor", "actor", "actor", "evaluator"]
    assert trace.llm_tokens_in == 500 and trace.llm_tokens_out == 250
    assert trace.llm_cost_usd == pytest.approx(cost_usd(PRICES, 500, 250))


def test_evaluator_rejection_goes_back_to_planner(tmp_path):
    script = [text_reply(PLAN), text_reply("bad answer"),
              text_reply('{"ok": false, "feedback": "missing the units"}'),
              text_reply(PLAN), text_reply("better"), text_reply('{"ok": true}')]
    llm = FakeLLM(script)
    trace = run(run_task("t.r0", "app", "q", ["calc.add"], FakePool(), make_meter(llm, tmp_path)))
    assert trace.completed and len(trace.plans) == 2
    # the second planner call must have seen the feedback
    assert "missing the units" in llm.calls[3]["messages"][0]["content"]


def test_rejected_at_last_iteration_is_marked_failed(tmp_path):
    reject = '{"ok": false, "feedback": "no"}'
    llm = FakeLLM([text_reply(PLAN), text_reply("a"), text_reply(reject),
                   text_reply(PLAN), text_reply("b"), text_reply(reject)])
    trace = run(run_task("t.r0", "app", "q", [], FakePool(), make_meter(llm, tmp_path)))
    assert not trace.completed
    validate(json.loads(to_json_line(trace)))


def test_unparseable_plan_still_gives_a_plan(tmp_path):
    llm = FakeLLM([text_reply("no json here"), text_reply("a"), text_reply('{"ok": true}')])
    trace = run(run_task("t.r0", "app", "q", [], FakePool(), make_meter(llm, tmp_path)))
    assert trace.plans[0].tools == ()
    validate(json.loads(to_json_line(trace)))


def test_actor_out_of_turns_is_failed_run(tmp_path):
    script = [text_reply(PLAN)] + [tool_reply([("t", "calc__add", {})])] * 3
    trace = run(run_task("t.r0", "app", "q", ["calc.add"], FakePool(),
                         make_meter(FakeLLM(script), tmp_path), max_actor_turns=3))
    assert not trace.completed


def test_budget_aborts_before_calling_api(tmp_path):
    llm = FakeLLM([text_reply(PLAN)])
    meter = make_meter(llm, tmp_path, cap=0.0001)  # worst case of one planner call is higher
    with pytest.raises(BudgetExceeded):
        run(run_task("t.r0", "app", "q", [], FakePool(), meter))
    assert llm.calls == []  # the API was never called


def test_budget_total_is_cumulative_across_runs(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    b1 = Budget(1.0, ledger)
    b1.record("m", "t", 0.95)
    b2 = Budget(1.0, ledger)  # a fresh process reads the ledger
    assert b2.spent_usd == pytest.approx(0.95)
    with pytest.raises(BudgetExceeded):
        b2.check(0.10)
    b2.check(0.04)  # still fits


def test_budget_stops_mid_task_when_cap_is_reached(tmp_path):
    # cap fits the first call (worst case 1000*0.5/1e6 = 0.0005) plus a bit, not the second
    llm = FakeLLM([text_reply(PLAN, 100, 50), text_reply("a")])
    meter = make_meter(llm, tmp_path, cap=0.0006)
    with pytest.raises(BudgetExceeded):
        run(run_task("t.r0", "app", "q", [], FakePool(), meter))
    assert len(llm.calls) == 1


def test_price_lookup_and_missing_model():
    assert load_prices("claude-haiku-5-5") == (0.10, 0.50)
    assert load_prices("claude-sonnet-5-5") == (2.0, 10.0)
    with pytest.raises(KeyError):
        load_prices("no-such-model")


def test_parse_json_object_variants():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object("Sure! {\"a\": 1} done") == {"a": 1}
    assert parse_json_object("no braces") is None
    assert parse_json_object("{broken") is None


def test_env_loader_strips_space_and_respects_real_env(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("# c\nPW_A= spaced\nPW_B=\"quoted\"\nPW_C=fromfile\n", encoding="utf-8")
    monkeypatch.setenv("PW_C", "fromenv")
    for k in ("PW_A", "PW_B"):
        monkeypatch.delenv(k, raising=False)
    load_env(f)
    assert os.environ["PW_A"] == "spaced"
    assert os.environ["PW_B"] == "quoted"
    assert os.environ["PW_C"] == "fromenv"
    for k in ("PW_A", "PW_B"):
        monkeypatch.delenv(k, raising=False)


def test_parallel_tools_finishing_out_of_order_still_give_monotonic_trace(tmp_path):
    class SlowFirstPool(FakePool):
        async def call(self, api_name, args):
            await asyncio.sleep(0.05 if api_name == "calc__add" else 0)  # first call ends last
            return "r", True

    script = [text_reply(PLAN), tool_reply([("a", "calc__add", {}), ("b", "calc__mul", {})]),
              text_reply("done"), text_reply('{"ok": true}')]
    trace = run(run_task("t.r0", "app", "q", [], SlowFirstPool(), make_meter(FakeLLM(script), tmp_path)))
    validate(json.loads(to_json_line(trace)))  # raises if starts are not sorted
    assert [s.tool for s in trace.steps if s.kind == "tool"] == ["calc.add", "calc.mul"]
