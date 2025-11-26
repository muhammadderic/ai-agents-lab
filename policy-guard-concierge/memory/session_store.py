from __future__ import annotations

import json
from pathlib import Path
from schemas.contracts import AgentState, EscalationTicket


def append_jsonl(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, default=str) + "\n")


def record_escalation(ticket: EscalationTicket, log_path: Path = Path("logs/escalations.jsonl")) -> None:
    append_jsonl(log_path, ticket.model_dump(mode="json"))


def persist_state_snapshot(state: AgentState, store: dict[str, AgentState]) -> None:
    store[state.session_id] = state