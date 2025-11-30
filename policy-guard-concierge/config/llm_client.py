from __future__ import annotations

import os
from langchain_groq import ChatGroq
from config.guardrails import GuardrailConfig, load_guardrail_config
from guardrails.token_guard import DEFAULT_OUTPUT_CAP, apply_token_guard


def build_groq_client(
    cfg: GuardrailConfig | None = None,
    *,
    role: str = "reasoning",
    max_tokens: int = DEFAULT_OUTPUT_CAP,
) -> ChatGroq:
    config = cfg or load_guardrail_config()
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set")

    model = (
        config.summarization_model
        if role == "summarization"
        else config.reasoning_model
    )
    guarded = apply_token_guard([], tier=config.token_budget_tier, max_tokens=max_tokens)
    return ChatGroq(
        model=model,
        api_key=api_key,
        timeout=config.groq_timeout_s,
        max_retries=config.groq_max_retries,
        max_tokens=guarded.max_tokens,
    )