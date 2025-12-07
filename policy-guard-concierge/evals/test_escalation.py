"""Unit tests for tools/escalation.py: ticket creation, logging, state persistence, error paths."""
from __future__ import annotations

import json

from schemas.contracts import AgentState
from tools.escalation import resolve_escalation


def test_happy_path_with_state_and_store(tmp_path):
    log_path = tmp_path / "escalations.jsonl"
    state = AgentState(session_id="sess-1", order_id="ORD-1")
    store: dict[str, AgentState] = {}

    result = resolve_escalation("ORD-1", "ORDER_CONFLICT", "Mismatched order data", state=state, session_store=store, log_path=log_path)

    assert result.ok
    assert result.data.reason_code == "ORDER_CONFLICT"
    assert state.escalated and state.needs_manual_review
    assert state.escalation_ticket.ticket_id == result.data.ticket_id
    assert store["sess-1"].escalation_ticket.ticket_id == result.data.ticket_id

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    logged = json.loads(lines[0])
    assert logged["reason_code"] == "ORDER_CONFLICT"


def test_appends_without_overwriting(tmp_path):
    log_path = tmp_path / "escalations.jsonl"
    resolve_escalation("ORD-1", "UNKNOWN_SKU", "First issue", log_path=log_path)
    resolve_escalation("ORD-2", "AMBIGUOUS_CLAUSE", "Second issue", log_path=log_path)
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2


def test_fallback_state_when_none_provided(tmp_path):
    log_path = tmp_path / "escalations.jsonl"
    result = resolve_escalation("ORD-1", "ORDER_NOT_FOUND", "No order on file", log_path=log_path)
    assert result.ok and result.data.state_snapshot["session_id"] == "unknown"


def test_missing_reason_code(tmp_path):
    result = resolve_escalation("ORD-1", "", "summary", log_path=tmp_path / "e.jsonl")
    assert not result.ok and result.error.code == "MISSING_REASON_CODE"


def test_missing_summary(tmp_path):
    result = resolve_escalation("ORD-1", "ORDER_CONFLICT", "", log_path=tmp_path / "e.jsonl")
    assert not result.ok and result.error.code == "MISSING_SUMMARY"


def test_none_order_id_allowed(tmp_path):
    result = resolve_escalation(None, "ORDER_NOT_FOUND", "No order id given", log_path=tmp_path / "e.jsonl")
    assert result.ok and result.data.state_snapshot["order_id"] is None