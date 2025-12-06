from __future__ import annotations

from datetime import date
from langchain_core.tools import tool
from schemas.contracts import (
    EscalationTicket,
    OrderSummary,
    RestockFeeResult,
    ReturnWindowResult,
    ToolError,
    ToolResult,
)
from tools.order_lookup import resolve_order_summary
from tools.return_window import resolve_return_window
from tools.restock_fee import resolve_restock_fee


@tool
def fetch_order_summary(order_id: str) -> ToolResult[OrderSummary]:
    """Fetch a verified OrderSummary, preferring .csv/.xlsx over .json, flagging conflicts."""
    return resolve_order_summary(order_id)


def check_return_window(
    order_id: str, delivery_date: date, item_skus: list[str]
) -> ToolResult[ReturnWindowResult]:
    """Check return eligibility against policy clauses, citing clause_id/page_number."""
    return resolve_return_window(order_id, delivery_date, item_skus)


@tool
def calculate_restock_fee(
    order_id: str, item_skus: list[str], order_total: float, condition: str | None = None
) -> ToolResult[RestockFeeResult]:
    """Calculate restock fee after verifying order/SKUs, citing policy clause_id/page_number."""
    return resolve_restock_fee(order_id, item_skus, order_total, condition)


def escalate_to_human(
    order_id: str | None, reason_code: str, summary: str
) -> ToolResult[EscalationTicket]:
    return ToolResult(ok=False, error=ToolError(code="NOT_IMPLEMENTED", message="Stub only", retryable=False))