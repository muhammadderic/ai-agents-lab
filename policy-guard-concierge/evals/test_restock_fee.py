"""Unit tests for tools/restock_fee.py: fee calc, SKU verification, and error paths."""
from __future__ import annotations

from schemas.contracts import OrderSummary, PolicyClause, PolicyDocument
from tools.restock_fee import resolve_restock_fee

ORDER = OrderSummary(
    order_id="ORD-1", customer_id="CUST-1", item_skus=["SKU-1", "SKU-2"],
    delivery_date=None, payment_status="paid", order_total=200.0,
)

POLICY_15 = PolicyDocument(
    source_filename="policy.pdf", raw_text="...",
    clauses=[PolicyClause(clause_id="policy-p1", page_number=1, text="A 15% restocking fee applies to all returns.")],
)

POLICY_AMBIGUOUS = PolicyDocument(
    source_filename="policy.pdf", raw_text="...",
    clauses=[
        PolicyClause(clause_id="policy-p1", page_number=1, text="10% restocking fee for standard returns."),
        PolicyClause(clause_id="policy-p2", page_number=2, text="25% restocking fee for bulk returns."),
    ],
)

POLICY_NO_CLAUSE = PolicyDocument(source_filename="policy.pdf", raw_text="...", clauses=[PolicyClause(clause_id="policy-p1", page_number=1, text="Shipping is free.")])


def test_happy_path():
    result = resolve_restock_fee("ORD-1", ["SKU-1"], 200.0, order_summary=ORDER, policy_document=POLICY_15)
    assert result.ok and result.data.fee_amount == 30.0 and result.data.clause_id == "policy-p1"


def test_unknown_sku():
    result = resolve_restock_fee("ORD-1", ["SKU-9"], 200.0, order_summary=ORDER, policy_document=POLICY_15)
    assert not result.ok and result.error.code == "UNKNOWN_SKU"


def test_missing_item_skus():
    result = resolve_restock_fee("ORD-1", [], 200.0, order_summary=ORDER, policy_document=POLICY_15)
    assert not result.ok and result.error.code == "MISSING_ITEM_SKUS"


def test_invalid_order_total():
    result = resolve_restock_fee("ORD-1", ["SKU-1"], 0, order_summary=ORDER, policy_document=POLICY_15)
    assert not result.ok and result.error.code == "INVALID_ORDER_TOTAL"


def test_no_policy_clause():
    result = resolve_restock_fee("ORD-1", ["SKU-1"], 200.0, order_summary=ORDER, policy_document=POLICY_NO_CLAUSE)
    assert not result.ok and result.error.code == "NO_POLICY_CLAUSE"


def test_ambiguous_clause():
    result = resolve_restock_fee("ORD-1", ["SKU-1"], 200.0, order_summary=ORDER, policy_document=POLICY_AMBIGUOUS)
    assert not result.ok and result.error.code == "AMBIGUOUS_CLAUSE"


def test_order_lookup_failure_propagates(tmp_path):
    result = resolve_restock_fee("ORD-404", ["SKU-1"], 200.0, policy_document=POLICY_15)
    assert not result.ok and result.error.code == "ORDER_NOT_FOUND"