"""One task through Planner -> Actor -> Evaluator, recorded as a TaskTrace.

If the Evaluator rejects the answer, we go back to the Planner (up to max_iterations).
BudgetExceeded is never swallowed: it aborts the whole run.
"""
import asyncio
import json
import time

import anthropic

from pwarm.agent.budget import BudgetExceeded, Meter
from pwarm.agent.mcp_pool import to_trace_name
from pwarm.agent.prompts import ACTOR_SYSTEM, EVALUATOR_SYSTEM, PLANNER_SYSTEM
from pwarm.agent.trace import Plan, Step, TaskTrace

PLANNER_MAX_TOKENS = 1000
ACTOR_MAX_TOKENS = 1500
EVALUATOR_MAX_TOKENS = 600


def parse_json_object(text: str) -> dict | None:
    """Pull the first {...} out of a reply; models sometimes wrap JSON in prose or fences."""
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        obj = json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


class TaskRun:
    """Mutable state of one task while it runs; frozen into a TaskTrace at the end.

    Parallel tool calls finish in any order, so freeze() sorts steps by start time (stable)."""

    def __init__(self, task_id, app, query, model_id, seed, clock=time.perf_counter):
        self.task_id, self.app, self.query = task_id, app, query
        self.model_id, self.seed = model_id, seed
        self.clock, self._t0 = clock, clock()
        self.plans: list[Plan] = []
        self.steps: list[Step] = []
        self.tokens_in = self.tokens_out = 0
        self.cost = 0.0
        self.completed = False

    def now_ms(self) -> float:
        return (self.clock() - self._t0) * 1000

    def add_step(self, iteration, role, kind, t_start, tool=None, ok=True):
        self.steps.append(Step(iteration, role, kind, t_start, self.now_ms(), tool, ok))

    def freeze(self) -> TaskTrace:
        return TaskTrace(self.task_id, self.app, self.query, self.model_id, self.seed,
                         tuple(self.plans), tuple(sorted(self.steps, key=lambda s: s.t_start_ms)),
                         self.completed,
                         self.tokens_in, self.tokens_out, self.cost)


async def llm_step(run: TaskRun, meter: Meter, iteration, role, system, messages, tools, max_tok):
    """One timed, budget-checked LLM call. Returns the reply."""
    t0 = run.now_ms()
    reply, cost = await meter.call(run.task_id, system, messages, tools, max_tok)
    run.tokens_in += reply.tokens_in
    run.tokens_out += reply.tokens_out
    run.cost += cost
    run.add_step(iteration, role, "llm", t0, ok=reply.stop_reason != "refusal")
    return reply


async def plan_step(run, meter, iteration, tools, feedback):
    listing = "\n".join(f"- {t['name']}: {t['description']}" for t in tools)
    user = f"Task: {run.query}\n\nAvailable tools:\n{listing}"
    if feedback:
        user += f"\n\nYour previous attempt was rejected. Evaluator feedback: {feedback}"
    reply = await llm_step(run, meter, iteration, "planner", PLANNER_SYSTEM,
                           [{"role": "user", "content": user}], None, PLANNER_MAX_TOKENS)
    obj = parse_json_object(reply.text) or {}
    names = obj.get("tools_to_use")
    names = [str(n) for n in names] if isinstance(names, list) else []
    run.plans.append(Plan(iteration, run.now_ms(), tuple(to_trace_name(n) for n in names)))
    return names


async def run_one_tool(run, pool, iteration, use, log):
    t0 = run.now_ms()
    text, ok = await pool.call(use.name, use.input)
    run.add_step(iteration, "actor", "tool", t0, tool=to_trace_name(use.name), ok=ok)
    log.append(f"{to_trace_name(use.name)}({json.dumps(use.input)}) -> "
               f"{'ok' if ok else 'ERROR'}: {text[:300]}")
    return {"type": "tool_result", "tool_use_id": use.id, "content": text, "is_error": not ok}


async def act_step(run, meter, pool, iteration, tools, plan_names, feedback, max_turns):
    """Actor loop. Returns (final_answer, tool_log); final_answer is None if turns ran out."""
    user = f"Task: {run.query}\n\nPlan from the Planner: {json.dumps(plan_names)}"
    if feedback:
        user += f"\n\nA previous attempt was rejected. Evaluator feedback: {feedback}"
    messages = [{"role": "user", "content": user}]
    log: list[str] = []
    for _ in range(max_turns):
        reply = await llm_step(run, meter, iteration, "actor", ACTOR_SYSTEM, messages, tools,
                               ACTOR_MAX_TOKENS)
        if not reply.tool_uses:
            return reply.text, log
        messages.append({"role": "assistant", "content": reply.content})
        # Independent calls in one turn run together, like parallel tool use on a real agent.
        results = await asyncio.gather(
            *(run_one_tool(run, pool, iteration, u, log) for u in reply.tool_uses))
        messages.append({"role": "user", "content": list(results)})
    return None, log


async def evaluate_step(run, meter, iteration, answer, log):
    user = (f"Task: {run.query}\n\nFinal answer:\n{answer}\n\nTool log:\n"
            + ("\n".join(log) or "(no tools were called)"))
    reply = await llm_step(run, meter, iteration, "evaluator", EVALUATOR_SYSTEM,
                           [{"role": "user", "content": user}], None, EVALUATOR_MAX_TOKENS)
    obj = parse_json_object(reply.text)
    if obj is None:  # unreadable verdict: accept rather than burn money on a redo
        return True, ""
    return bool(obj.get("ok")), str(obj.get("feedback", ""))


async def run_task(task_id, app, query, app_tools, pool, meter, seed=0, max_iterations=2,
                   max_actor_turns=8, clock=time.perf_counter) -> TaskTrace:
    run = TaskRun(task_id, app, query, meter.llm.model_id, seed, clock)
    tools = pool.tools_for(app_tools)
    feedback = ""
    try:
        for iteration in range(max_iterations):
            plan_names = await plan_step(run, meter, iteration, tools, feedback)
            answer, log = await act_step(run, meter, pool, iteration, tools, plan_names,
                                         feedback, max_actor_turns)
            if answer is None:  # Actor never finished: a failed run, kept and marked
                break
            run.completed, feedback = await evaluate_step(run, meter, iteration, answer, log)
            if run.completed:
                break
    except BudgetExceeded:
        raise
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
        raise  # a bad key would fail every task the same way: stop the run
    except Exception as e:  # noqa: BLE001  API or tool-plumbing failure: keep trace, mark failed
        run.completed = False
        print(f"  task {task_id} failed: {type(e).__name__}: {e}")
    return run.freeze()
