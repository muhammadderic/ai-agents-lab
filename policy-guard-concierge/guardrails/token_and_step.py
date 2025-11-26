from __future__ import annotations

from config.guardrails import GuardrailConfig
from schemas.contracts import AgentState, ToolError


def estimate_tokens(text: str, overhead: int = 32) -> int:
    return (len(text) // 4) + overhead


def check_step_budget(state: AgentState, cfg: GuardrailConfig) -> ToolError | None:
    if state.step_count >= cfg.max_steps:
        return ToolError(code="MAX_STEPS_EXCEEDED", message="Step cap reached", retryable=False)
    return None


def enforce_prompt_budget(
    messages: list[dict[str, object]],
    cfg: GuardrailConfig,
) -> tuple[list[dict[str, object]], int]:
    kept = messages[-(cfg.trim_turns * 2) :]
    total = sum(estimate_tokens(str(m.get("content", ""))) for m in kept)
    while len(kept) > 1 and total > cfg.step_token_cap:
        removed = kept.pop(0)
        total -= estimate_tokens(str(removed.get("content", "")))
    return kept, total