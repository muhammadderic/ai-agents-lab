from __future__ import annotations

from pathlib import Path

from langchain_core.runnables import RunnableLambda
from langchain_core.messages import SystemMessage
from config.guardrails import GuardrailConfig
from config.llm_client import build_groq_client
from guardrails.token_and_step import check_step_budget, enforce_prompt_budget
from guardrails.token_guard import apply_token_guard, trim_history_messages
from schemas.contracts import AgentState


SYSTEM_PROMPT_PATH = Path("prompts/system-prompt.md")
ROUTING_PROMPT_PATH = Path("prompts/routing-prompt.md")


def _load_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _route_step(state: AgentState, cfg: GuardrailConfig) -> AgentState:
    err = check_step_budget(state, cfg)
    if err is not None:
        return state.model_copy(update={"needs_manual_review": True})
    trimmed_messages, _ = enforce_prompt_budget(state.messages, cfg)
    next_step = state.step_count + 1
    return state.model_copy(update={"step_count": next_step, "messages": trimmed_messages})


def _invoke_routing_llm(state: AgentState, cfg: GuardrailConfig) -> AgentState:
    """Call the Groq reasoning model with system+routing prompts and trimmed history.

    [ASSUMPTION: AgentState.messages is list[MessageLike] (plain dicts per
    schemas/contracts.py), not BaseMessage — trim_history_messages falls back to
    its slice branch, and the resulting dicts are passed to client.invoke as-is;
    LangChain chat models accept OpenAI-style {"role", "content"} dicts directly.]
    """
    if state.needs_manual_review:
        return state  # step/prompt budget already exceeded upstream; skip the LLM call

    system_prompt = _load_prompt(SYSTEM_PROMPT_PATH)
    routing_prompt = _load_prompt(ROUTING_PROMPT_PATH)
    history = trim_history_messages(state.messages, max_turns=4)
    # Enforces the tier token budget across prompt + history text; actual message
    # truncation for the Groq call itself is handled by trim_history_messages above.
    apply_token_guard([system_prompt, routing_prompt] + [str(m) for m in history], tier=cfg.token_budget_tier)

    client = build_groq_client(cfg, role="reasoning")
    system_text = "\n\n".join(part for part in (system_prompt, routing_prompt) if part)
    response = client.invoke([SystemMessage(content=system_text), *history])

    updated_messages = list(state.messages) + [{"role": "assistant", "content": response.content}]
    return state.model_copy(update={"messages": updated_messages})


def build_lcel_skeleton(cfg: GuardrailConfig) -> RunnableLambda:
    def _run(state: AgentState) -> AgentState:
        guarded_state = _route_step(state, cfg)
        return _invoke_routing_llm(guarded_state, cfg)

    return RunnableLambda(_run)
