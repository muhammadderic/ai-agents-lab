"""Helper: deterministic restock fee calculation with order/SKU verification + policy clause citation.

[ASSUMPTION: "unknown SKU" (per DATA_MODEL.md fallback) means a requested item_sku
is not a member of the order's own item_skus list — verified via resolve_order_summary,
same order-lookup dependency used by check_return_window's sibling tools.]
[ASSUMPTION: order verification failure (ORDER_NOT_FOUND/ORDER_CONFLICT) and unknown-SKU
are both treated as "skip" conditions at the tool level — the tool returns a structured
ToolError and leaves the actual escalate_to_human call to the router, same deferred-
escalation precedent as check_return_window/fetch_order_summary in this session.]
[ASSUMPTION: restock fee is expressed in the policy PDF as a flat percentage of
order_total (e.g. "15% restocking fee"), matched via regex on clauses containing
"restock" — mirrors tools/return_window.py's day-window regex pattern. `condition`
is accepted and passed through but not yet used to pick a tiered fee schedule;
condition-based tiering noted as a Phase 4 refactor item to avoid scope creep.]
"""
from __future__ import annotations

import os
import re

from ingestion.loaders import extract_policy_document_from_pdf
from schemas.contracts import OrderSummary, PolicyClause, PolicyDocument, RestockFeeResult, ToolError, ToolResult
from tools.order_lookup import resolve_order_summary

POLICY_PDF_PATH = os.getenv("POLICY_PDF_PATH", "data/policy.pdf")

_FEE_PATTERN = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%.{0,20}?restock", re.IGNORECASE)


def _extract_fee_candidates(clauses: list[PolicyClause]) -> list[tuple[float, PolicyClause]]:
    candidates = []
    for clause in clauses:
        match = _FEE_PATTERN.search(clause.text)
        if match:
            candidates.append((float(match.group(1)), clause))
    return candidates


def resolve_restock_fee(
    order_id: str,
    item_skus: list[str],
    order_total: float,
    condition: str | None = None,
    order_summary: OrderSummary | None = None,
    policy_document: PolicyDocument | None = None,
    policy_pdf_path: str = POLICY_PDF_PATH,
) -> ToolResult[RestockFeeResult]:
    if not item_skus:
        return ToolResult(ok=False, error=ToolError(code="MISSING_ITEM_SKUS", message="item_skus is required"))
    if order_total is None or order_total <= 0:
        return ToolResult(ok=False, error=ToolError(code="INVALID_ORDER_TOTAL", message="order_total must be positive"))

    if order_summary is None:
        lookup = resolve_order_summary(order_id)
        if not lookup.ok:
            return ToolResult(ok=False, error=lookup.error)
        order_summary = lookup.data

    unknown = [sku for sku in item_skus if sku not in order_summary.item_skus]
    if unknown:
        return ToolResult(ok=False, error=ToolError(code="UNKNOWN_SKU", message=f"SKUs not on order: {unknown}"))

    if policy_document is None:
        if not policy_pdf_path or not os.path.exists(policy_pdf_path):
            return ToolResult(ok=False, error=ToolError(code="POLICY_DOCUMENT_UNAVAILABLE", message="No policy document available"))
        extraction = extract_policy_document_from_pdf(policy_pdf_path)
        if not extraction.ok:
            return ToolResult(ok=False, error=extraction.error)
        policy_document = extraction.data

    candidates = _extract_fee_candidates(policy_document.clauses)
    if not candidates:
        return ToolResult(ok=False, error=ToolError(code="NO_POLICY_CLAUSE", message="No restock fee clause found"))

    distinct_rates = {rate for rate, _ in candidates}
    if len(distinct_rates) > 1:
        return ToolResult(
            ok=False,
            error=ToolError(code="AMBIGUOUS_CLAUSE", message=f"Conflicting restock fee rates found: {sorted(distinct_rates)}"),
        )

    rate, clause = candidates[0]
    fee_amount = round(order_total * rate / 100, 2)
    return ToolResult(
        ok=True,
        data=RestockFeeResult(fee_amount=fee_amount, currency="USD", clause_id=clause.clause_id, page_number=clause.page_number),
    )