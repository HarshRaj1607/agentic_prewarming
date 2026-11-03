"""LLM interface: the real Claude client and a scripted fake for tests."""
from dataclasses import dataclass, field


@dataclass
class ToolUse:
    id: str
    name: str
    input: dict


@dataclass
class LLMReply:
    text: str
    tool_uses: list[ToolUse]
    stop_reason: str
    tokens_in: int
    tokens_out: int
    content: list = field(default_factory=list)  # raw assistant content, sent back as history


class ClaudeLLM:
    """Claude Messages API. No thinking or sampling settings, so the same code works for
    Haiku 5.5 and Sonnet 5.5 (Sonnet rejects `thinking: disabled` and custom temperature).
    Effort is low to keep thinking tokens, and cost, small."""

    def __init__(self, model_id: str):
        import os

        import anthropic  # imported here so tests need no key
        key = os.environ.get("LLM_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise SystemExit("no API key: set LLM_API_KEY in .env (see .env.example)")
        self.model_id = model_id
        self.client = anthropic.AsyncAnthropic(api_key=key)

    async def complete(self, system, messages, tools, max_tokens) -> LLMReply:
        kwargs = {"model": self.model_id, "max_tokens": max_tokens, "system": system,
                  "messages": messages, "output_config": {"effort": "low"}}
        if tools:
            kwargs["tools"] = tools
        r = await self.client.messages.create(**kwargs)
        text = "".join(b.text for b in r.content if b.type == "text")
        uses = [ToolUse(b.id, b.name, dict(b.input)) for b in r.content if b.type == "tool_use"]
        return LLMReply(text, uses, r.stop_reason, r.usage.input_tokens,
                        r.usage.output_tokens, list(r.content))


class FakeLLM:
    """Plays back scripted replies in order. Records every call for assertions."""

    def __init__(self, replies: list[LLMReply], model_id: str = "claude-haiku-5-5"):
        self.model_id = model_id
        self.replies = list(replies)
        self.calls: list[dict] = []

    async def complete(self, system, messages, tools, max_tokens) -> LLMReply:
        self.calls.append({"system": system, "messages": list(messages), "tools": tools})
        return self.replies.pop(0)


def text_reply(text: str, tokens_in: int = 100, tokens_out: int = 50) -> LLMReply:
    return LLMReply(text, [], "end_turn", tokens_in, tokens_out,
                    [{"type": "text", "text": text}])


def tool_reply(uses: list[tuple[str, str, dict]], tokens_in: int = 100,
               tokens_out: int = 50) -> LLMReply:
    tool_uses = [ToolUse(i, n, a) for i, n, a in uses]
    content = [{"type": "tool_use", "id": i, "name": n, "input": a} for i, n, a in uses]
    return LLMReply("", tool_uses, "tool_use", tokens_in, tokens_out, content)
