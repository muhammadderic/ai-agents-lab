from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class GuardrailConfig:
    reasoning_model: str = "openai/gpt-oss-20b"
    summarization_model: str = "openai/gpt-oss-20b"
    token_budget_tier: str = "5K"
    step_token_cap: int = 1024
    policy_token_cap: int = 2000
    max_steps: int = 6
    trim_turns: int = 4
    tool_timeout_s: int = 10
    tool_max_retries: int = 1
    groq_timeout_s: int = 10
    groq_max_retries: int = 1


def load_guardrail_config() -> GuardrailConfig:
    return GuardrailConfig(
        token_budget_tier=os.getenv("TOKEN_BUDGET_TIER", "5K"),
    )