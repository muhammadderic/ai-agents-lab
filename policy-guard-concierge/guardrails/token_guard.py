from __future__ import annotations

from dataclasses import dataclass
from langchain_core.messages import BaseMessage, trim_messages

TOKEN_BUDGET_TIERS: dict[str, int] = {
    "1K": 1024,
    "5K": 5120,
    "10K": 10240,
    "50K": 51200,
    "100K": 102400,
}
DEFAULT_OUTPUT_CAP = 1024


@dataclass(frozen=True)
class TokenGuardResult:
    tier: str
    budget_tokens: int
    estimated_tokens: int
    max_tokens: int
    truncated: bool
    items: list[str]


def estimate_tokens(text: str, overhead: int = 32) -> int:
    return (len(text) // 4) + overhead


def resolve_tier_budget(tier: str) -> int:
    key = tier.strip().upper()
    return TOKEN_BUDGET_TIERS.get(key, TOKEN_BUDGET_TIERS["5K"])


def apply_token_guard(
    items: list[str],
    tier: str = "5K",
    max_tokens: int = DEFAULT_OUTPUT_CAP,
) -> TokenGuardResult:
    budget = resolve_tier_budget(tier)
    capped_output = max(1, min(max_tokens, DEFAULT_OUTPUT_CAP))
    kept = list(items)
    total = sum(estimate_tokens(item) for item in kept)
    truncated = False

    while len(kept) > 1 and total > budget:
        removed = kept.pop(0)
        total -= estimate_tokens(removed)
        truncated = True

    return TokenGuardResult(
        tier=tier.strip().upper(),
        budget_tokens=budget,
        estimated_tokens=total,
        max_tokens=capped_output,
        truncated=truncated,
        items=kept,
    )

def trim_history_messages(
    messages: list[BaseMessage | dict[str, object]],
    max_turns: int = 4,
) -> list[BaseMessage | dict[str, object]]:
    limit = max(1, max_turns) * 2
    if not messages:
        return []
    if all(isinstance(m, BaseMessage) for m in messages):
        trimmed = trim_messages(
            messages,  # type: ignore[arg-type]
            max_tokens=limit,
            strategy="last",
            token_counter=len,
            allow_partial=False,
        )
        return list(trimmed)
    return messages[-limit:]