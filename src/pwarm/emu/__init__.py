"""Deterministic emulator of MCP tool functions on FaaS. All results from it are emulated."""
from pwarm.emu.engine import emulate
from pwarm.emu.types import (
    Arrival,
    CallRecord,
    EmuConfig,
    EmuView,
    Event,
    FunctionSpec,
    Layout,
    NullPolicy,
    Policy,
    Prewarm,
    Result,
    p95_ms,
    result_to_json,
)

__all__ = ["Arrival", "CallRecord", "EmuConfig", "EmuView", "Event", "FunctionSpec", "Layout",
           "NullPolicy", "Policy", "Prewarm", "Result", "emulate", "p95_ms", "result_to_json"]
