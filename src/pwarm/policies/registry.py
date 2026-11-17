"""Build any of the eight v1 policies (and plan_width and two specbox_style variants, v2) by name, with parameters from config/policies.yaml.

The E1 runner uses this, so every policy is built the same way: `build_policy(name, ...)`, then
`policy.layout(tools, train)` with the training traces, then `emulate(...)`. Build a fresh policy
for each run.
"""
from pathlib import Path

import yaml

from pwarm.policies.fusion_rule import FusionRule
from pwarm.policies.history_only import HistoryOnly
from pwarm.policies.keep_warm import KeepWarm
from pwarm.policies.plan_score import PlanScore, PlanScoreParams
from pwarm.policies.plan_width import PlanWidth
from pwarm.policies.simple import AllMerged, AllSeparate, Oracle, PlanAll
from pwarm.policies.specbox_style import SpecBoxStyleServer, SpecBoxStyleTool

POLICIES_YAML = Path(__file__).resolve().parents[3] / "config" / "policies.yaml"
POLICY_NAMES = ("all_separate", "all_merged", "fusion_rule", "keep_warm", "history_only",
                "plan_all", "plan_score", "oracle")
V2_POLICY_NAMES = (*POLICY_NAMES, "plan_width", "specbox_style_tool", "specbox_style_server")
# prereg-v2 adds three; v1 stays eight


def load_params(path: Path = POLICIES_YAML) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def build_policy(name: str, server_memory_mb: dict[str, int], app_tools: dict[str, list[str]],
                 keep_alive_s: float, params: dict | None = None):
    """keep_alive_s is the cell's keep-alive (E1 sweeps it); only keep_warm uses it.
    params overrides config/policies.yaml (used by the ablations)."""
    params = load_params() if params is None else params
    if name == "all_separate":
        return AllSeparate(server_memory_mb)
    if name == "all_merged":
        return AllMerged(server_memory_mb, app_tools)
    if name == "fusion_rule":
        return FusionRule(server_memory_mb, **params["fusion_rule"])
    if name == "keep_warm":
        return KeepWarm(server_memory_mb, keep_alive_s, **params["keep_warm"])
    if name == "history_only":
        if params["history_only"]["smoothing"] != 1:
            raise ValueError("history_only: markov.py is fixed at add-one smoothing (smoothing: 1)")
        return HistoryOnly(server_memory_mb)
    if name == "plan_all":
        return PlanAll(server_memory_mb)
    if name == "plan_score":
        return PlanScore(PlanScoreParams(**params["plan_score"]), server_memory_mb)
    if name == "specbox_style_tool":
        return SpecBoxStyleTool(server_memory_mb)
    if name == "specbox_style_server":
        return SpecBoxStyleServer(server_memory_mb)
    if name == "plan_width":
        return PlanWidth(server_memory_mb)
    if name == "oracle":
        return Oracle(server_memory_mb)
    raise ValueError(f"unknown policy: {name}")
