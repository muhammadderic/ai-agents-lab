"""Helper: deterministic return-window eligibility check with clause/page citation.

[ASSUMPTION: order_verified gating is a router/AgentState-level concern, not a tool
input — DATA_MODEL.md's documented input schema for check_return_window is
order_id/delivery_date/item_skus only (no order_verified or policy_rules field),
and STATE.md's prior next-step note already establishes that order-state gating
(ORDER_CONFLICT/ORDER_NOT_FOUND) is interpreted by the router, not inside the tool.
This tool follows the same precedent: it assumes the router only calls it once
order_verified is True.]
[ASSUMPTION: no TECH_STACK.md/config entry for a policy PDF path — uses an env
var with a local default, mirroring tools/order_lookup.py's ORDER_*_PATH pattern.]
[ASSUMPTION: policy clauses phrase return windows as "<N> day(s)" near the word
"return"; matched via regex. Finer NLP/structured clause parsing deferred to
Phase 4 if real policy docs don't follow this phrasing.]
"""
from __future__ import annotations

import os
import re
from datetime import date

from ingestion.loaders import extract_policy_document_from_pdf
from schemas.contracts import PolicyClause, PolicyDocument, ReturnWindowResult, ToolError, ToolResult

POLICY_PDF_PATH = os.getenv("POLICY_PDF_PATH", "data/policy.pdf")

_WINDOW_PATTERN = re.compile(r"(\d{1,3})\s*-?\s*day", re.IGNORECASE)


def _extract_window_candidates(clauses: list[PolicyClause]) -> list[tuple[int, PolicyClause]]:
    candidates = []
    for clause in clauses:
        if "return" not in clause.text.lower():
            continue
        match = _WINDOW_PATTERN.search(clause.text)
        if match:
            candidates.append((int(match.group(1)), clause))
    return candidates


def resolve_return_window(
    order_id: str,
    delivery_date: date | None,
    item_skus: list[str],
    policy_document: PolicyDocument | None = None,
    policy_pdf_path: str = POLICY_PDF_PATH,
    reference_date: date | None = None,
) -> ToolResult[ReturnWindowResult]:
    if delivery_date is None:
        return ToolResult(ok=False, error=ToolError(code="MISSING_DELIVERY_DATE", message="delivery_date is required"))
    if not item_skus:
        return ToolResult(ok=False, error=ToolError(code="MISSING_ITEM_SKUS", message="item_skus is required"))

    if policy_document is None:
        if not policy_pdf_path or not os.path.exists(policy_pdf_path):
            return ToolResult(ok=False, error=ToolError(code="POLICY_DOCUMENT_UNAVAILABLE", message="No policy document available"))
        extraction = extract_policy_document_from_pdf(policy_pdf_path)
        if not extraction.ok:
            return ToolResult(ok=False, error=extraction.error)
        policy_document = extraction.data

    candidates = _extract_window_candidates(policy_document.clauses)
    if not candidates:
        return ToolResult(ok=False, error=ToolError(code="NO_POLICY_CLAUSE", message="No return-window clause found"))

    distinct_windows = {days for days, _ in candidates}
    if len(distinct_windows) > 1:
        return ToolResult(
            ok=False,
            error=ToolError(code="AMBIGUOUS_CLAUSE", message=f"Conflicting return windows found: {sorted(distinct_windows)}"),
        )

    window_days, clause = candidates[0]
    today = reference_date or date.today()
    elapsed = (today - delivery_date).days
    eligible = elapsed <= window_days
    reason_code = "WITHIN_WINDOW" if eligible else "WINDOW_EXPIRED"

    return ToolResult(
        ok=True,
        data=ReturnWindowResult(eligible=eligible, reason_code=reason_code, clause_id=clause.clause_id, page_number=clause.page_number),
    )