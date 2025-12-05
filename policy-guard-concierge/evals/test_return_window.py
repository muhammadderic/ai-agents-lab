"""Unit tests for tools/return_window.py: eligibility, citation, and error paths."""
from __future__ import annotations

from datetime import date

from schemas.contracts import PolicyClause, PolicyDocument
from tools.return_window import resolve_return_window

POLICY_30_DAY = PolicyDocument(
    source_filename="policy.pdf",
    raw_text="...",
    clauses=[PolicyClause(clause_id="policy-p1", page_number=1, text="Items may be returned within 30 days of delivery.")],
)

POLICY_AMBIGUOUS = PolicyDocument(
    source_filename="policy.pdf",
    raw_text="...",
    clauses=[
        PolicyClause(clause_id="policy-p1", page_number=1, text="Returns accepted within 30 days."),
        PolicyClause(clause_id="policy-p2", page_number=2, text="Returns accepted within 60 days for members."),
    ],
)

POLICY_NO_CLAUSE = PolicyDocument(source_filename="policy.pdf", raw_text="...", clauses=[PolicyClause(clause_id="policy-p1", page_number=1, text="Shipping is free.")])


def test_within_window():
    result = resolve_return_window(
        "ORD-1", date(2025, 1, 1), ["SKU-1"], policy_document=POLICY_30_DAY, reference_date=date(2025, 1, 15)
    )
    assert result.ok and result.data.eligible and result.data.clause_id == "policy-p1" and result.data.page_number == 1


def test_window_expired():
    result = resolve_return_window(
        "ORD-1", date(2025, 1, 1), ["SKU-1"], policy_document=POLICY_30_DAY, reference_date=date(2025, 3, 1)
    )
    assert result.ok and not result.data.eligible and result.data.reason_code == "WINDOW_EXPIRED"


def test_missing_delivery_date():
    result = resolve_return_window("ORD-1", None, ["SKU-1"], policy_document=POLICY_30_DAY)
    assert not result.ok and result.error.code == "MISSING_DELIVERY_DATE"


def test_missing_item_skus():
    result = resolve_return_window("ORD-1", date(2025, 1, 1), [], policy_document=POLICY_30_DAY)
    assert not result.ok and result.error.code == "MISSING_ITEM_SKUS"


def test_no_policy_clause():
    result = resolve_return_window("ORD-1", date(2025, 1, 1), ["SKU-1"], policy_document=POLICY_NO_CLAUSE)
    assert not result.ok and result.error.code == "NO_POLICY_CLAUSE"


def test_ambiguous_clause():
    result = resolve_return_window("ORD-1", date(2025, 1, 1), ["SKU-1"], policy_document=POLICY_AMBIGUOUS)
    assert not result.ok and result.error.code == "AMBIGUOUS_CLAUSE"


def test_policy_document_unavailable():
    result = resolve_return_window("ORD-1", date(2025, 1, 1), ["SKU-1"], policy_pdf_path="missing.pdf")
    assert not result.ok and result.error.code == "POLICY_DOCUMENT_UNAVAILABLE"