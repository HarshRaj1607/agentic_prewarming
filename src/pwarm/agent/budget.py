"""Hard spend cap. The cap is total across runs: spend is kept in a ledger file.

Before every LLM call we check: already spent + worst case of this call <= cap. The worst
case is a deliberately high input-token guess plus max_tokens at the output price, so the
real cost can only be lower. If the check fails we raise before calling the API.
"""
import json
import time
from pathlib import Path

import yaml

CONSTANTS = Path(__file__).resolve().parents[3] / "config" / "constants.yaml"
# Haiku 5.5 costs 5x more above 100K prompt tokens. Our prompts are tiny, so refuse instead.
MAX_PROMPT_TOKENS_EST = 90_000
CHARS_PER_TOKEN_GUESS = 3  # real text is nearer 4, so this over-estimates on purpose


class BudgetExceeded(RuntimeError):
    pass


def load_prices(model_id: str, path: Path = CONSTANTS) -> tuple[float, float]:
    """USD per 1M tokens: (input, output). Fails loudly for a model with no price row."""
    rows = yaml.safe_load(path.read_text(encoding="utf-8"))["constants"]
    try:
        return (rows[f"llm_price_input_usd_per_1m_tokens__{model_id}"]["value"],
                rows[f"llm_price_output_usd_per_1m_tokens__{model_id}"]["value"])
    except KeyError:
        raise KeyError(f"no price row for model {model_id!r} in constants.yaml") from None


def cost_usd(prices: tuple[float, float], tokens_in: int, tokens_out: int) -> float:
    return (tokens_in * prices[0] + tokens_out * prices[1]) / 1_000_000


class Budget:
    def __init__(self, cap_usd: float, ledger_path: str | Path):
        self.cap_usd = cap_usd
        self.ledger = Path(ledger_path)
        self.spent_usd = self._read_spent()

    def _read_spent(self) -> float:
        if not self.ledger.exists():
            return 0.0
        rows = [json.loads(x) for x in self.ledger.read_text(encoding="utf-8").splitlines() if x]
        return sum(r["cost_usd"] for r in rows)

    def check(self, worst_case_usd: float) -> None:
        if self.spent_usd + worst_case_usd > self.cap_usd:
            raise BudgetExceeded(
                f"spent {self.spent_usd:.4f} + worst case {worst_case_usd:.4f} "
                f"would exceed the cap of {self.cap_usd:.2f} USD")

    def record(self, model_id: str, task_id: str, cost: float) -> None:
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        row = {"t_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "model_id": model_id, "task_id": task_id, "cost_usd": cost}
        with self.ledger.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        self.spent_usd += cost


class Meter:
    """Wraps an LLM so every call is budget-checked before and recorded after."""

    def __init__(self, llm, budget: Budget, prices: tuple[float, float]):
        self.llm, self.budget, self.prices = llm, budget, prices

    async def call(self, task_id: str, system: str, messages: list, tools: list | None,
                   max_tokens: int):
        """Return (reply, cost_usd). Raises BudgetExceeded before touching the API."""
        est_in = len(json.dumps([system, messages, tools], default=str)) // CHARS_PER_TOKEN_GUESS
        if est_in > MAX_PROMPT_TOKENS_EST:
            raise BudgetExceeded(f"prompt estimate {est_in} tokens is over the safe limit")
        self.budget.check(cost_usd(self.prices, est_in, max_tokens))
        reply = await self.llm.complete(system, messages, tools, max_tokens)
        cost = cost_usd(self.prices, reply.tokens_in, reply.tokens_out)
        self.budget.record(self.llm.model_id, task_id, cost)
        return reply, cost
