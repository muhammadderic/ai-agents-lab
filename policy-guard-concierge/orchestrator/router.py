from __future__ import annotations

from langchain_core.runnables import RunnableLambda
from config.guardrails import GuardrailConfig
from guardrails.token_and_step import check_step_budget, enforce_prompt_budget
from schemas.contracts import AgentState


def _route_step(state: AgentState, cfg: GuardrailConfig) -> AgentState:
    err = check_step_budget(state, cfg)
    if err is not None:
        return state.model_copy(update={"needs_manual_review": True})
    trimmed_messages, _ = enforce_prompt_budget(state.messages, cfg)
    next_step = state.step_count + 1
    return state.model_copy(update={"step_count": next_step, "messages": trimmed_messages})


def build_lcel_skeleton(cfg: GuardrailConfig) -> RunnableLambda:
    return RunnableLambda(lambda state: _route_step(state, cfg))