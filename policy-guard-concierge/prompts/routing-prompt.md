# Routing Prompt — Next-Step Tool Selection

Given the current `AgentState` and conversation so far, decide the single
next action. Respond with exactly one of:

- `CALL_TOOL: <tool_name>` — when a required tool has not yet been called,
  or needs to be re-called with corrected/confirmed arguments.
- `ASK_CUSTOMER: <question>` — when required input (order_id, delivery_date,
  item_skus, condition) is missing and cannot be inferred from conversation.
- `RESPOND: <final answer>` — when all needed tool results are already in
  state and the customer's question can be answered directly.
- `ESCALATE: <reason_code>` — when `needs_manual_review` is true, a tool
  returned `ok: false`, or policy is ambiguous.

## Decision Order
1. If `order_verified` is false, the only valid action is `CALL_TOOL:
   fetch_order_summary` or `ASK_CUSTOMER` for a missing order_id.
2. Only call `check_return_window` or `calculate_restock_fee` once
   `order_verified` is true.
3. If `needs_manual_review` or `escalated` is true, always choose
   `ESCALATE`, even if other steps look incomplete.
4. Never choose `CALL_TOOL` for a tool whose required inputs are not yet
   known — choose `ASK_CUSTOMER` instead.

Output only the single decision line, with no additional commentary.