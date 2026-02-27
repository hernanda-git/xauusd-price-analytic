from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from config.settings import DB_PATH

_local = threading.local()

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS candles_4h (
    timestamp_open TEXT PRIMARY KEY,
    open           REAL NOT NULL,
    high           REAL NOT NULL,
    low            REAL NOT NULL,
    close          REAL NOT NULL,
    volume         REAL DEFAULT 0,
    candle_type    TEXT,
    body_size      REAL,
    upper_wick     REAL,
    lower_wick     REAL,
    full_range     REAL
);

CREATE TABLE IF NOT EXISTS derived_analysis (
    timestamp_open  TEXT PRIMARY KEY,
    is_swing_high   INTEGER DEFAULT 0,
    is_swing_low    INTEGER DEFAULT 0,
    is_equal_high   INTEGER DEFAULT 0,
    is_equal_low    INTEGER DEFAULT 0,
    bos_type        TEXT,
    choch_type      TEXT,
    liquidity_sweep TEXT,
    is_impulsive    INTEGER DEFAULT 0,
    FOREIGN KEY (timestamp_open) REFERENCES candles_4h(timestamp_open)
);

CREATE TABLE IF NOT EXISTS news_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT NOT NULL,
    time            TEXT,
    headline        TEXT NOT NULL,
    summary         TEXT,
    category        TEXT,
    gold_bias       TEXT DEFAULT 'neutral',
    expected_impact TEXT DEFAULT 'low',
    source_url      TEXT,
    UNIQUE(headline, date)
);

CREATE TABLE IF NOT EXISTS daily_digests (
    date                 TEXT PRIMARY KEY,
    aggregate_bias       TEXT DEFAULT 'neutral',
    key_drivers          TEXT,  -- JSON array
    usd_correlation_notes TEXT
);

CREATE TABLE IF NOT EXISTS bot_state (
    bot_name                TEXT PRIMARY KEY,
    last_processed_timestamp TEXT,
    last_processed_date     TEXT,
    metadata                TEXT  -- JSON
);

CREATE TABLE IF NOT EXISTS strategy_outputs (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at            TEXT NOT NULL,
    market_bias_4h        TEXT,
    bullish_scenario      TEXT,
    bearish_scenario      TEXT,
    key_liquidity_targets TEXT,
    invalidation_levels   TEXT,
    risk_conditions       TEXT,
    raw_llm_output        TEXT
);

CREATE TABLE IF NOT EXISTS predictions (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at           TEXT NOT NULL,
    market_bias          TEXT,
    bullish_scenario     TEXT,
    bearish_scenario     TEXT,
    range_scenario       TEXT,
    entry_zones          TEXT,  -- JSON
    invalidation_levels  TEXT,  -- JSON
    risk_windows         TEXT   -- JSON
);
"""


def get_connection() -> sqlite3.Connection:
    """Return a thread-local SQLite connection."""
    if not hasattr(_local, "conn") or _local.conn is None:
        Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        _local.conn = sqlite3.connect(DB_PATH)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA journal_mode=WAL")
        _local.conn.execute("PRAGMA foreign_keys=ON")
    return _local.conn


def init_db() -> None:
    """Create all tables if they don't exist."""
    conn = get_connection()
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def close_connection() -> None:
    """Close the thread-local connection if open."""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
        _local.conn = None
