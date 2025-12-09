from __future__ import annotations

from pathlib import Path
import streamlit as st

from config.guardrails import load_guardrail_config
from guardrails.trace_callback import JsonlTraceCallback
from schemas.contracts import AgentState
from orchestrator.router import build_lcel_skeleton
from ingestion.loaders import (
    extract_policy_document_from_pdf,
    load_order_records_from_json,
    load_order_records_from_tabular,
)
from tools.order_lookup import ORDER_CSV_PATH, ORDER_JSON_PATH, ORDER_XLSX_PATH
from tools.return_window import POLICY_PDF_PATH


_UPLOAD_TARGETS = {"csv": ORDER_CSV_PATH, "xlsx": ORDER_XLSX_PATH, "json": ORDER_JSON_PATH, "pdf": POLICY_PDF_PATH}


def _save_and_validate(uploaded_file, kind: str) -> None:
    """Persist an upload to its tool-facing path (ORDER_*_PATH/POLICY_PDF_PATH) and show status.

    [ASSUMPTION: single shared local file per kind (no per-session storage), matching
    this skeleton's local-smoke scope — saved to the exact defaults tools/order_lookup.py,
    tools/return_window.py and tools/restock_fee.py already read from.]
    """
    target_path = Path(_UPLOAD_TARGETS[kind])
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(uploaded_file.getvalue())

    if kind in ("csv", "xlsx"):
        result = load_order_records_from_tabular(str(target_path))
    elif kind == "json":
        result = load_order_records_from_json(str(target_path))
    else:
        result = extract_policy_document_from_pdf(str(target_path))

    if result.ok:
        count = len(result.data) if isinstance(result.data, list) else 1
        st.success(f"{uploaded_file.name}: parsed OK ({count} record(s)).")
    else:
        st.error(f"{uploaded_file.name}: {result.error.code} — {result.error.message}")


def _render_uploaders() -> None:
    st.subheader("Data Sources")
    col1, col2 = st.columns(2)
    with col1:
        csv_file = st.file_uploader("Orders (.csv)", type="csv", key="upload_csv")
        if csv_file is not None:
            _save_and_validate(csv_file, "csv")
        xlsx_file = st.file_uploader("Orders (.xlsx)", type="xlsx", key="upload_xlsx")
        if xlsx_file is not None:
            _save_and_validate(xlsx_file, "xlsx")
    with col2:
        json_file = st.file_uploader("Orders (.json)", type="json", key="upload_json")
        if json_file is not None:
            _save_and_validate(json_file, "json")
        pdf_file = st.file_uploader("Policy (.pdf)", type="pdf", key="upload_pdf")
        if pdf_file is not None:
            _save_and_validate(pdf_file, "pdf")


def _render_chat(cfg) -> None:
    st.subheader("Concierge Chat")
    state: AgentState = st.session_state["agent_state"]

    for msg in state.messages:
        role = msg.get("role", "assistant") if isinstance(msg, dict) else "assistant"
        content = msg.get("content", "") if isinstance(msg, dict) else str(msg)
        with st.chat_message(role):
            st.write(content)

    st.session_state.setdefault("restock_condition", "")
    st.text_input(
        "Item condition (optional, used for calculate_restock_fee)",
        key="restock_condition",
        help=(
            "[ASSUMPTION: not yet consumed by the router — stored in session_state "
            "until tool-calling is wired into build_lcel_skeleton, at which point "
            "this value is passed as calculate_restock_fee's condition argument.]"
        ),
    )

    user_input = st.chat_input("Ask about an order, return, or restock fee...")
    if user_input:
        updated_messages = list(state.messages) + [{"role": "user", "content": user_input}]
        pending_state = state.model_copy(update={"messages": updated_messages})
        chain = build_lcel_skeleton(cfg)
        try:
            new_state: AgentState = chain.invoke(pending_state)
        except Exception as exc:
            st.error(f"Router error: {exc}")
            new_state = pending_state.model_copy(update={"needs_manual_review": True})
        st.session_state["agent_state"] = new_state
        st.rerun()
    st.title("Policy Guard Concierge")
    _render_uploaders()
    st.divider()
    _render_chat(cfg)


def main() -> None:
    st.set_page_config(page_title="policy-guard-concierge (skeleton)")
    cfg = load_guardrail_config()

    if "agent_state" not in st.session_state:
        st.session_state["agent_state"] = AgentState(session_id="local-smoke")
    if "tracer" not in st.session_state:
        st.session_state["tracer"] = JsonlTraceCallback()

    state: AgentState = st.session_state["agent_state"]
    st.title("Policy Guard Concierge")
    st.caption(f"Tier: {cfg.token_budget_tier} | Step cap: {cfg.max_steps} | Model: {cfg.reasoning_model}")
    st.write({"session_id": state.session_id, "step_count": state.step_count, "order_verified": state.order_verified})

    _render_uploaders()
    st.divider()
    _render_chat(cfg)


if __name__ == "__main__":
    main()
