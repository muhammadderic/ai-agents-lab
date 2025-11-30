from __future__ import annotations

from datetime import date, datetime
from typing import Generic, TypeAlias, TypeVar
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")
MessageLike: TypeAlias = dict[str, object]


class ToolError(BaseModel):
    model_config = ConfigDict(strict=True)
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    retryable: bool = False


class ToolResult(BaseModel, Generic[T]):
    ok: bool
    data: T | None = None
    error: ToolError | None = None


class OrderSummary(BaseModel):
    order_id: str
    customer_id: str
    item_skus: list[str] = Field(default_factory=list)
    delivery_date: date | None = None
    payment_status: str
    order_total: float


class OrderRecord(BaseModel):
    order_id: str
    customer_id: str
    item_skus: list[str] = Field(default_factory=list)
    delivery_date: date | None = None
    payment_status: str
    order_total: float


class PolicyClause(BaseModel):
    clause_id: str
    page_number: int
    text: str


class PolicyDocument(BaseModel):
    source_filename: str
    raw_text: str
    clauses: list[PolicyClause] = Field(default_factory=list)


class ReturnWindowResult(BaseModel):
    eligible: bool
    reason_code: str
    clause_id: str | None = None
    page_number: int | None = None


class RestockFeeResult(BaseModel):
    fee_amount: float
    currency: str = "USD"
    clause_id: str | None = None
    page_number: int | None = None


class EscalationTicket(BaseModel):
    ticket_id: str
    reason_code: str
    state_snapshot: dict[str, object]
    created_at: datetime


class AgentState(BaseModel):
    session_id: str
    order_id: str | None = None
    order_verified: bool = False
    order_summary: OrderSummary | None = None
    return_eligibility: ReturnWindowResult | None = None
    restock_fee_result: RestockFeeResult | None = None
    needs_manual_review: bool = False
    escalated: bool = False
    escalation_ticket: EscalationTicket | None = None
    step_count: int = 0
    messages: list[MessageLike] = Field(default_factory=list)
    policy_rules: PolicyDocument | None = None