from __future__ import annotations

import streamlit as st

from config.guardrails import load_guardrail_config
from guardrails.trace_callback import JsonlTraceCallback
from schemas.contracts import AgentState


def main() -> None:
    st.set_page_config(page_title="policy-guard-concierge (skeleton)")
    cfg = load_guardrail_config()

    if "agent_state" not in st.session_state:
        st.session_state["agent_state"] = AgentState(session_id="local-smoke")
    if "tracer" not in st.session_state:
        st.session_state["tracer"] = JsonlTraceCallback()

    state: AgentState = st.session_state["agent_state"]
    st.title("Policy Guard Concierge — Phase 2 Smoke Shell")
    st.caption(f"Tier: {cfg.token_budget_tier} | Step cap: {cfg.max_steps} | Model: {cfg.reasoning_model}")
    st.write({"session_id": state.session_id, "step_count": state.step_count, "order_verified": state.order_verified})


if __name__ == "__main__":
    main()