"""Helper: resolve an OrderSummary from .csv/.xlsx (authoritative) vs .json, with conflict detection.

[ASSUMPTION: no TECH_STACK.md/config module provided for data source paths — uses
env vars with local defaults via os.getenv, not a shared config file, to avoid
scope creep into config/.]
[ASSUMPTION: when both .xlsx and .csv are present, .xlsx is checked first
(DATA_MODEL.md states tabular > json but does not order csv vs xlsx).]
"""
from __future__ import annotations

import os

from ingestion.loaders import load_order_records_from_json, load_order_records_from_tabular
from schemas.contracts import OrderSummary, ToolError, ToolResult

ORDER_CSV_PATH = os.getenv("ORDER_CSV_PATH", "data/orders.csv")
ORDER_XLSX_PATH = os.getenv("ORDER_XLSX_PATH", "data/orders.xlsx")
ORDER_JSON_PATH = os.getenv("ORDER_JSON_PATH", "data/orders.json")


def resolve_order_summary(
    order_id: str,
    csv_path: str = ORDER_CSV_PATH,
    xlsx_path: str = ORDER_XLSX_PATH,
    json_path: str = ORDER_JSON_PATH,
) -> ToolResult[OrderSummary]:
    tabular_record = None
    for path in (xlsx_path, csv_path):
        if path and os.path.exists(path):
            result = load_order_records_from_tabular(path)
            if not result.ok:
                return ToolResult(ok=False, error=result.error)
            tabular_record = next((r for r in result.data if r.order_id == order_id), None)
            if tabular_record:
                break

    json_record = None
    if json_path and os.path.exists(json_path):
        result = load_order_records_from_json(json_path)
        if not result.ok:
            return ToolResult(ok=False, error=result.error)
        json_record = next((r for r in result.data if r.order_id == order_id), None)

    if tabular_record is None and json_record is None:
        return ToolResult(ok=False, error=ToolError(code="ORDER_NOT_FOUND", message=f"No order found for {order_id}"))

    if tabular_record and json_record and tabular_record.model_dump() != json_record.model_dump():
        return ToolResult(
            ok=False,
            error=ToolError(code="ORDER_CONFLICT", message="Mismatched order data between tabular and json sources"),
        )

    authoritative = tabular_record or json_record  # tabular wins precedence per DATA_MODEL.md
    return ToolResult(ok=True, data=OrderSummary(**authoritative.model_dump()))