"""Unit tests for ingestion/loaders.py: csv/xlsx loader, json parser, pypdf extractor."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pandas as pd

from ingestion.loaders import (
    extract_policy_document_from_pdf,
    load_order_records_from_json,
    load_order_records_from_tabular,
)

ORDER_ROW = {
    "order_id": "ORD-1", "customer_id": "CUST-1", "item_skus": "SKU-1;SKU-2",
    "delivery_date": "2025-01-01", "payment_status": "paid", "order_total": 42.5,
}


def test_csv_happy_path(tmp_path):
    p = tmp_path / "orders.csv"
    pd.DataFrame([ORDER_ROW]).to_csv(p, index=False)
    result = load_order_records_from_tabular(str(p))
    assert result.ok
    assert result.data[0].item_skus == ["SKU-1", "SKU-2"]


def test_xlsx_happy_path(tmp_path):
    p = tmp_path / "orders.xlsx"
    pd.DataFrame([ORDER_ROW]).to_excel(p, index=False)
    result = load_order_records_from_tabular(str(p))
    assert result.ok and result.data[0].order_total == 42.5


def test_tabular_missing_file():
    result = load_order_records_from_tabular("does_not_exist.csv")
    assert not result.ok and result.error.code == "FILE_NOT_FOUND"


def test_tabular_missing_columns(tmp_path):
    p = tmp_path / "bad.csv"
    pd.DataFrame([{"order_id": "ORD-1"}]).to_csv(p, index=False)
    result = load_order_records_from_tabular(str(p))
    assert not result.ok and result.error.code == "SCHEMA_MISMATCH"


def test_tabular_unsupported_format(tmp_path):
    p = tmp_path / "orders.txt"
    p.write_text("junk")
    result = load_order_records_from_tabular(str(p))
    assert not result.ok and result.error.code == "UNSUPPORTED_FORMAT"


def test_json_happy_path(tmp_path):
    p = tmp_path / "orders.json"
    p.write_text(json.dumps([{**ORDER_ROW, "item_skus": ["SKU-1", "SKU-2"]}]))
    result = load_order_records_from_json(str(p))
    assert result.ok and result.data[0].order_id == "ORD-1"


def test_json_malformed(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not valid json")
    result = load_order_records_from_json(str(p))
    assert not result.ok and result.error.code == "PARSE_ERROR"


def test_json_missing_file():
    result = load_order_records_from_json("nope.json")
    assert not result.ok and result.error.code == "FILE_NOT_FOUND"


def test_pdf_happy_path(tmp_path):
    p = tmp_path / "policy.pdf"
    p.write_bytes(b"%PDF-1.4 fake")
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "Returns are allowed within 30 days."
    with patch("ingestion.loaders.PdfReader") as mock_reader:
        mock_reader.return_value.pages = [mock_page]
        result = extract_policy_document_from_pdf(str(p))
    assert result.ok
    assert result.data.clauses[0].page_number == 1
    assert "30 days" in result.data.clauses[0].text


def test_pdf_empty_text(tmp_path):
    p = tmp_path / "empty.pdf"
    p.write_bytes(b"%PDF-1.4 fake")
    mock_page = MagicMock()
    mock_page.extract_text.return_value = ""
    with patch("ingestion.loaders.PdfReader") as mock_reader:
        mock_reader.return_value.pages = [mock_page]
        result = extract_policy_document_from_pdf(str(p))
    assert not result.ok and result.error.code == "EMPTY_DOCUMENT"


def test_pdf_missing_file():
    result = extract_policy_document_from_pdf("ghost.pdf")
    assert not result.ok and result.error.code == "FILE_NOT_FOUND"