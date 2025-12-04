"""Unit tests for tools/order_lookup.py: csv/xlsx precedence + conflict detection."""
from __future__ import annotations

import json

import pandas as pd

from tools.order_lookup import resolve_order_summary

ROW_A = {
    "order_id": "ORD-1", "customer_id": "CUST-1", "item_skus": "SKU-1;SKU-2",
    "delivery_date": "2025-01-01", "payment_status": "paid", "order_total": 42.5,
}
ROW_CONFLICT = {**ROW_A, "order_total": 99.0}


def test_csv_only_happy_path(tmp_path):
    csv_path = tmp_path / "orders.csv"
    pd.DataFrame([ROW_A]).to_csv(csv_path, index=False)
    result = resolve_order_summary("ORD-1", csv_path=str(csv_path), xlsx_path="missing.xlsx", json_path="missing.json")
    assert result.ok and result.data.order_id == "ORD-1"


def test_xlsx_takes_precedence_when_both_present(tmp_path):
    csv_path = tmp_path / "orders.csv"
    xlsx_path = tmp_path / "orders.xlsx"
    pd.DataFrame([ROW_CONFLICT]).to_csv(csv_path, index=False)
    pd.DataFrame([ROW_A]).to_excel(xlsx_path, index=False)
    result = resolve_order_summary("ORD-1", csv_path=str(csv_path), xlsx_path=str(xlsx_path), json_path="missing.json")
    assert result.ok and result.data.order_total == 42.5


def test_tabular_authoritative_over_json_no_conflict(tmp_path):
    csv_path = tmp_path / "orders.csv"
    json_path = tmp_path / "orders.json"
    pd.DataFrame([ROW_A]).to_csv(csv_path, index=False)
    json_path.write_text(json.dumps([{**ROW_A, "item_skus": ["SKU-1", "SKU-2"]}]))
    result = resolve_order_summary("ORD-1", csv_path=str(csv_path), xlsx_path="missing.xlsx", json_path=str(json_path))
    assert result.ok and result.data.order_total == 42.5


def test_conflict_between_tabular_and_json(tmp_path):
    csv_path = tmp_path / "orders.csv"
    json_path = tmp_path / "orders.json"
    pd.DataFrame([ROW_A]).to_csv(csv_path, index=False)
    json_path.write_text(json.dumps([{**ROW_CONFLICT, "item_skus": ["SKU-1", "SKU-2"]}]))
    result = resolve_order_summary("ORD-1", csv_path=str(csv_path), xlsx_path="missing.xlsx", json_path=str(json_path))
    assert not result.ok and result.error.code == "ORDER_CONFLICT"


def test_order_not_found(tmp_path):
    csv_path = tmp_path / "orders.csv"
    pd.DataFrame([ROW_A]).to_csv(csv_path, index=False)
    result = resolve_order_summary("ORD-404", csv_path=str(csv_path), xlsx_path="missing.xlsx", json_path="missing.json")
    assert not result.ok and result.error.code == "ORDER_NOT_FOUND"


def test_no_sources_available():
    result = resolve_order_summary("ORD-1", csv_path="missing.csv", xlsx_path="missing.xlsx", json_path="missing.json")
    assert not result.ok and result.error.code == "ORDER_NOT_FOUND"