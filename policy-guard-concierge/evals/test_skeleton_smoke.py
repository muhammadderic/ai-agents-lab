from __future__ import annotations

from config.guardrails import GuardrailConfig
from orchestrator.router import build_lcel_skeleton
from schemas.contracts import AgentState
from tools.contracts import fetch_order_summary


def test_lcel_skeleton_increments_step() -> None:
    cfg = GuardrailConfig()
    chain = build_lcel_skeleton(cfg)
    state = AgentState(session_id="sess-smoke")
    out = chain.invoke(state)
    assert out.step_count == 1
    assert out.needs_manual_review is False


def test_order_lookup_stub_returns_not_implemented() -> None:
    res = fetch_order_summary("ORD-1")
    assert res.ok is False
    assert res.error is not None
    assert res.error.code == "NOT_IMPLEMENTED"