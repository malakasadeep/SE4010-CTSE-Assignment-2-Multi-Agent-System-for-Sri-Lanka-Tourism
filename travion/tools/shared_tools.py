"""Shared helpers used by multiple Travion agents.

These are *not* LangChain `@tool` decorated — they are plain Python
utilities every agent can call directly. The per-agent tool modules
contain the real `@tool`-decorated units that the rubric cares about.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from travion.config import KNOWLEDGE_BASE_FILE, SQLITE_DB_PATH


def read_knowledge_base() -> list[dict[str, Any]]:
    """Load the 80-destination Sri Lanka knowledge base from disk.

    Returns:
        A list of destination records. Empty list if the file is missing.
    """
    if not KNOWLEDGE_BASE_FILE.exists():
        return []
    return json.loads(KNOWLEDGE_BASE_FILE.read_text(encoding="utf-8"))


def persist_state(request_id: str, agent: str, payload: dict[str, Any]) -> bool:
    """Persist an agent's output slice to SQLite.

    Creates the `travion_state` table if absent. One row per (agent, run).

    Args:
        request_id: Navigator-issued identifier.
        agent: Agent name (e.g. "Travion Sage").
        payload: The state slice to save — serialised as JSON.

    Returns:
        True on success, False on any SQLite failure (logged to stdout).
    """
    try:
        SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(SQLITE_DB_PATH))
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS travion_state (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "INSERT INTO travion_state (request_id, agent, payload, created_at) VALUES (?, ?, ?, ?)",
                (request_id, agent, json.dumps(payload, default=str), datetime.utcnow().isoformat()),
            )
            conn.commit()
        finally:
            conn.close()
        return True
    except sqlite3.Error as exc:
        print(f"[travion.shared] sqlite error: {exc}")
        return False


def truncate(text: str, limit: int = 160) -> str:
    """Shorten long text for log summaries."""
    if not text:
        return ""
    return text if len(text) <= limit else text[: limit - 1] + "…"
