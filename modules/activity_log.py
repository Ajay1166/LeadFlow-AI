"""Local JSON activity log persistence for LeadFlow AI."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ACTIVITY_LOG_PATH = BASE_DIR / "data" / "activity_log.json"


def load_activity_log(log_path: Path | str | None = None) -> list[dict[str, Any]]:
    """Load persisted activity log entries (newest-first when displayed)."""
    path = Path(log_path) if log_path is not None else DEFAULT_ACTIVITY_LOG_PATH
    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, list):
        return []
    return [dict(item) for item in data]


def _save_activity_log(entries: list[dict[str, Any]], log_path: Path | str | None = None) -> None:
    """Safely write activity log entries to local JSON."""
    path = Path(log_path) if log_path is not None else DEFAULT_ACTIVITY_LOG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(entries, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    tmp_path.replace(path)


def append_activity_log(
    action: str,
    details: str,
    outcome: str,
    actor: str = "User",
    metadata: dict[str, Any] | None = None,
    log_path: Path | str | None = None,
) -> dict[str, Any]:
    """Append an auditable activity entry with timestamp, action, details, and outcome."""
    entries = load_activity_log(log_path=log_path)
    entry: dict[str, Any] = {
        "id": f"LOG-{uuid4().hex[:8].upper()}",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "actor": actor,
        "action": action,
        "details": details,
        "outcome": outcome,
        "metadata": metadata or {},
    }
    entries.insert(0, entry)
    _save_activity_log(entries, log_path=log_path)
    return entry


def clear_activity_log(log_path: Path | str | None = None) -> None:
    """Clear all entries from the activity log."""
    _save_activity_log([], log_path=log_path)
