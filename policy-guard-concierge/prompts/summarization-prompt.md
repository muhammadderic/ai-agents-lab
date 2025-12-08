# Summarization Prompt — Escalation & History Compression

Used when `token_guard`/`trim_history_messages` would otherwise drop context
needed for an escalation `summary` or long-running session continuity.

## Instructions
Summarize the provided conversation turns and tool results into 3–5 plain
sentences, preserving:
- The customer's order_id and the specific question or complaint.
- Any tool result already obtained (verified order status, return
  eligibility, restock fee), each with its `clause_id`/`page_number` if
  present.
- The specific reason the conversation needs summarizing (step/token budget
  reached, or an escalation is being filed).

## Constraints
- Do not introduce any fact not present in the source turns or tool
  results.
- Omit greetings, filler, and anything already covered in the system
  prompt.
- Output plain text only — this summary is stored as `EscalationTicket`
  context or re-injected as trimmed history, not shown directly to the
  customer.