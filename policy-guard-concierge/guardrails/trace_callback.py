from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from langchain_core.callbacks import BaseCallbackHandler
from memory.session_store import append_jsonl


class JsonlTraceCallback(BaseCallbackHandler):
    def __init__(self, trace_path: Path = Path("logs/trace.jsonl")) -> None:
        self.trace_path = trace_path

    def _write_event(self, event: str, payload: dict[str, object]) -> None:
        try:
            append_jsonl(
                self.trace_path,
                {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **payload},
            )
        except Exception:
            pass

    def on_chain_start(self, serialized: dict[str, object], inputs: dict[str, object], **kwargs: object) -> None:
        append_jsonl(
            self.trace_path,
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "event": "chain_start",
                "name": serialized.get("name", "lcel_router"),
                "keys": sorted(inputs.keys()),
            },
        )

    def on_chain_end(self, outputs: dict[str, object], **kwargs: object) -> None:
        self._write_event("chain_end", {"keys": sorted(outputs.keys())})

    def on_chain_error(self, error: BaseException, **kwargs: object) -> None:
        self._write_event("chain_error", {"error": type(error).__name__})

    def on_llm_end(self, response: object, **kwargs: object) -> None:
        self._write_event("llm_end", {"response_type": type(response).__name__})