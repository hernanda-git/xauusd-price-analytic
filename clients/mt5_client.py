from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import MetaTrader5 as mt5
import pandas as pd

from config.settings import (
    MT5_LOGIN,
    MT5_PASSWORD,
    MT5_SERVER,
    MT5_PATH,
    MT5_SYMBOL,
    CANDLE_INTERVAL_HOURS,
)

logger = logging.getLogger(__name__)

TIMEFRAME = mt5.TIMEFRAME_H4


def connect() -> bool:
    """Initialize and log in to MetaTrader 5."""
    if not mt5.initialize(path=MT5_PATH):
        logger.error("MT5 initialize() failed: %s", mt5.last_error())
        return False

    if MT5_LOGIN:
        authorized = mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER)
        if not authorized:
            logger.error("MT5 login failed: %s", mt5.last_error())
            mt5.shutdown()
            return False

    info = mt5.terminal_info()
    if info is not None:
        logger.info("Connected to MT5 build %s", info.build)
    return True


def disconnect() -> None:
    mt5.shutdown()


def fetch_candles(
    start: datetime,
    end: Optional[datetime] = None,
) -> pd.DataFrame:
    """Fetch 4H candles between *start* and *end* (UTC).

    Returns a DataFrame with columns:
    time, open, high, low, close, tick_volume, spread, real_volume
    """
    if end is None:
        end = datetime.now(timezone.utc)

    start = start.replace(tzinfo=timezone.utc) if start.tzinfo is None else start
    end = end.replace(tzinfo=timezone.utc) if end.tzinfo is None else end

    rates = mt5.copy_rates_range(MT5_SYMBOL, TIMEFRAME, start, end)
    if rates is None or len(rates) == 0:
        logger.warning("No candle data returned for %s -> %s", start, end)
        return pd.DataFrame()

    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    return df


def detect_gaps(
    existing_timestamps: list[datetime],
    start: datetime,
    end: datetime,
) -> list[tuple[datetime, datetime]]:
    """Compare expected 4H candle timestamps against existing ones.

    Returns list of (gap_start, gap_end) pairs that need backfilling.
    Skips weekends (Sat/Sun) since forex markets are closed.
    """
    expected = set()
    current = start.replace(minute=0, second=0, microsecond=0)
    while current <= end:
        if current.weekday() < 5:  # Mon-Fri
            expected.add(current)
        current += timedelta(hours=CANDLE_INTERVAL_HOURS)

    existing_set = set(existing_timestamps)
    missing = sorted(expected - existing_set)

    if not missing:
        return []

    gaps: list[tuple[datetime, datetime]] = []
    gap_start = missing[0]
    prev = missing[0]
    for ts in missing[1:]:
        if (ts - prev) > timedelta(hours=CANDLE_INTERVAL_HOURS):
            gaps.append((gap_start, prev))
            gap_start = ts
        prev = ts
    gaps.append((gap_start, prev))
    return gaps
