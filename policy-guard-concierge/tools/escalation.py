"""Helper: build an EscalationTicket, persist it to session state, and append to logs/escalations.jsonl.

[ASSUMPTION: DATA_MODEL.md's escalate_to_human input schema is order_id/reason_code/
summary only — no session_id or AgentState. Since the router isn't wired yet
(STATE.md next step), this helper accepts the current AgentState explicitly as a
parameter (populated by the caller/router going forward) rather than reading
st.session_state directly, keeping this module Streamlit-agnostic and unit-testable.
If state is omitted (e.g. called before router wiring), a minimal fallback AgentState
is constructed from order_id alone with session_id="unknown".]
[ASSUMPTION: ticket_id is a uuid4 hex string; no ID scheme specified elsewhere.]
[ASSUMPTION: state_snapshot is the full AgentState (mode="json" dict) as it stood
at escalation time, taken BEFORE this escalation's own fields are applied, since
DATA_MODEL.md doesn't specify snapshot timing and a pre-escalation snapshot avoids
self-referential nesting of the ticket inside its own snapshot.]
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from memory.session_store import persist_state_snapshot, record_escalation
from schemas.contracts import AgentState, EscalationTicket, ToolError, ToolResult

DEFAULT_ESCALATION_LOG_PATH = Path("logs/escalations.jsonl")


def resolve_escalation(
    order_id: str | None,
    reason_code: str,
    summary: str,
    state: AgentState | None = None,
    session_store: dict[str, AgentState] | None = None,
    log_path: Path = DEFAULT_ESCALATION_LOG_PATH,
) -> ToolResult[EscalationTicket]:
    if not reason_code:
        return ToolResult(ok=False, error=ToolError(code="MISSING_REASON_CODE", message="reason_code is required"))
    if not summary:
        return ToolResult(ok=False, error=ToolError(code="MISSING_SUMMARY", message="summary is required"))

    if state is None:
        state = AgentState(session_id="unknown", order_id=order_id)  # [ASSUMPTION: fallback when no router-provided state]

    try:
        ticket = EscalationTicket(
            ticket_id=uuid.uuid4().hex,
            reason_code=reason_code,
            state_snapshot=state.model_dump(mode="json"),
            created_at=datetime.now(timezone.utc),
        )
        record_escalation(ticket, log_path=log_path)
    except Exception as exc:
        return ToolResult(ok=False, error=ToolError(code="ESCALATION_WRITE_FAILED", message=str(exc), retryable=True))

    state.escalated = True
    state.escalation_ticket = ticket
    state.needs_manual_review = True
    if session_store is not None:
        persist_state_snapshot(state, session_store)

    return ToolResult(ok=True, data=ticket)