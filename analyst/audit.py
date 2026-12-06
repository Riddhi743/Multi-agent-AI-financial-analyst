import json
import time
from pathlib import Path


class AuditLog:
    """Records every request: allowed, blocked, routing_failed or error."""

    def __init__(self, path="outputs/audit.jsonl"):
        self.path = Path(path) if path else None
        self.entries = []

    def record(self, question, status, source, sql=None, detail=""):
        entry = {
            "time": time.strftime("%H:%M:%S"),
            "question": question,
            "status": status,
            "source": source,
            "sql": " ".join(sql.split()) if sql else None,
            "detail": detail,
        }
        self.entries.append(entry)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")