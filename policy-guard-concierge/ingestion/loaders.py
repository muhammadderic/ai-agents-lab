"""Ingestion helpers: .csv/.xlsx loader, .json parser, pypdf extractor.

[ASSUMPTION: TECH_STACK.md not provided — uses pandas for .csv/.xlsx parsing
and pypdf for PDF text extraction (pypdf is explicitly named in DATA_MODEL.md;
pandas is the conventional pairing and not independently verified against an
approved stack list).]
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

from schemas.contracts import OrderRecord, PolicyClause, PolicyDocument, ToolError, ToolResult

_REQUIRED_ORDER_COLUMNS = {
    "order_id", "customer_id", "item_skus", "delivery_date", "payment_status", "order_total",
}


def _row_to_order_record(row: dict) -> OrderRecord:
    skus = row.get("item_skus", [])
    if isinstance(skus, str):
        skus = [s.strip() for s in skus.split(";") if s.strip()]  # [ASSUMPTION: ';'-delimited SKU column]
    return OrderRecord(
        order_id=str(row["order_id"]),
        customer_id=str(row["customer_id"]),
        item_skus=skus,
        delivery_date=row.get("delivery_date") or None,
        payment_status=str(row["payment_status"]),
        order_total=float(row["order_total"]),
    )


def load_order_records_from_tabular(file_path: str) -> ToolResult[list[OrderRecord]]:
    """Load OrderRecords from a `.csv` or `.xlsx` file (authoritative per DATA_MODEL.md)."""
    path = Path(file_path)
    if not path.exists():
        return ToolResult(ok=False, error=ToolError(code="FILE_NOT_FOUND", message=f"{file_path} not found"))
    try:
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
        elif path.suffix.lower() == ".xlsx":
            df = pd.read_excel(path)
        else:
            return ToolResult(ok=False, error=ToolError(code="UNSUPPORTED_FORMAT", message=f"Unsupported extension: {path.suffix}"))
    except Exception as exc:
        return ToolResult(ok=False, error=ToolError(code="PARSE_ERROR", message=str(exc)))

    missing = _REQUIRED_ORDER_COLUMNS - set(df.columns)
    if missing:
        return ToolResult(ok=False, error=ToolError(code="SCHEMA_MISMATCH", message=f"Missing columns: {sorted(missing)}"))

    try:
        records = [_row_to_order_record(row) for row in df.to_dict(orient="records")]
    except (KeyError, ValueError, TypeError) as exc:
        return ToolResult(ok=False, error=ToolError(code="VALIDATION_ERROR", message=str(exc)))
    return ToolResult(ok=True, data=records)


def load_order_records_from_json(file_path: str) -> ToolResult[list[OrderRecord]]:
    """Parse OrderRecords from a `.json` file (non-authoritative vs `.csv`/`.xlsx` per DATA_MODEL.md)."""
    path = Path(file_path)
    if not path.exists():
        return ToolResult(ok=False, error=ToolError(code="FILE_NOT_FOUND", message=f"{file_path} not found"))
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return ToolResult(ok=False, error=ToolError(code="PARSE_ERROR", message=str(exc)))

    rows = raw if isinstance(raw, list) else [raw]
    try:
        records = [OrderRecord(**row) for row in rows]
    except Exception as exc:
        return ToolResult(ok=False, error=ToolError(code="VALIDATION_ERROR", message=str(exc)))
    return ToolResult(ok=True, data=records)


def extract_policy_document_from_pdf(file_path: str) -> ToolResult[PolicyDocument]:
    """Extract raw text + per-page clauses from a policy PDF via `pypdf`."""
    path = Path(file_path)
    if not path.exists():
        return ToolResult(ok=False, error=ToolError(code="FILE_NOT_FOUND", message=f"{file_path} not found"))
    try:
        reader = PdfReader(str(path))
        pages_text = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:
        return ToolResult(ok=False, error=ToolError(code="PARSE_ERROR", message=str(exc)))

    if not any(t.strip() for t in pages_text):
        return ToolResult(ok=False, error=ToolError(code="EMPTY_DOCUMENT", message="No extractable text found"))

    clauses = [
        PolicyClause(clause_id=f"{path.stem}-p{i + 1}", page_number=i + 1, text=text.strip())
        for i, text in enumerate(pages_text) if text.strip()
    ]  # [ASSUMPTION: one clause per page; finer segmentation deferred to a later task]
    doc = PolicyDocument(source_filename=path.name, raw_text="\n".join(pages_text), clauses=clauses)
    return ToolResult(ok=True, data=doc)