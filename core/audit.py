"""Append-only audit trail. Every money action is logged with reason + before/after state."""
import json
import os
import time
from datetime import datetime, timezone

AUDIT_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "audit_log.jsonl")


def _now():
    return datetime.now(timezone.utc).isoformat()


def log_event(action: str, reason: str, details: dict, status: str = "ok", gated: bool = False):
    """Write one immutable audit record."""
    record = {
        "ts": _now(),
        "epoch": time.time(),
        "action": action,
        "reason": reason,           # WHY the agent did this — explainability
        "status": status,           # ok | blocked | failed | pending_approval
        "gated": gated,             # was human approval required?
        "details": details,
    }
    os.makedirs(os.path.dirname(AUDIT_FILE), exist_ok=True)
    with open(AUDIT_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return record


def read_audit(limit: int = 200):
    if not os.path.exists(AUDIT_FILE):
        return []
    rows = []
    with open(AUDIT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows[-limit:][::-1]  # newest first


def clear_audit():
    if os.path.exists(AUDIT_FILE):
        os.remove(AUDIT_FILE)
