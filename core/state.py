from __future__ import annotations

import json
from typing import Optional

from core.database import get_connection


def get_bot_state(bot_name: str) -> dict:
    """Retrieve persisted state for a bot. Returns empty dict if none."""
    conn = get_connection()
    row = conn.execute(
        "SELECT last_processed_timestamp, last_processed_date, metadata "
        "FROM bot_state WHERE bot_name = ?",
        (bot_name,),
    ).fetchone()
    if row is None:
        return {}
    return {
        "last_processed_timestamp": row["last_processed_timestamp"],
        "last_processed_date": row["last_processed_date"],
        "metadata": json.loads(row["metadata"]) if row["metadata"] else {},
    }


def save_bot_state(
    bot_name: str,
    last_processed_timestamp: Optional[str] = None,
    last_processed_date: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> None:
    """Upsert bot state."""
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO bot_state (bot_name, last_processed_timestamp, last_processed_date, metadata)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(bot_name) DO UPDATE SET
            last_processed_timestamp = COALESCE(excluded.last_processed_timestamp, last_processed_timestamp),
            last_processed_date      = COALESCE(excluded.last_processed_date, last_processed_date),
            metadata                 = COALESCE(excluded.metadata, metadata)
        """,
        (
            bot_name,
            last_processed_timestamp,
            last_processed_date,
            json.dumps(metadata) if metadata is not None else None,
        ),
    )
    conn.commit()
