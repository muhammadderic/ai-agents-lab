from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from langchain_core.callbacks import BaseCallbackHandler
from memory.session_store import append_jsonl


class JsonlTraceCallback(BaseCallbackHandler):
    def __init__(self, trace_path: Path = Path("logs/trace.jsonl")) -> None:
        self.trace_path = trace_path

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