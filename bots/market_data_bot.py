"""Bot 1: Market Data Bot -- 4H candle ingestion and derived analysis."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import pandas as pd

from bots.base import BaseBot
from clients.mt5_client import connect, disconnect, fetch_candles, detect_gaps
from core.database import get_connection
from core.models import Candle, DerivedAnalysis
from analysis.candle_utils import classify_candle, is_impulsive
from analysis.market_structure import run_structure_analysis
from analysis.smc import build_smc_state, detect_liquidity_sweeps
from config.settings import CANDLE_LOOKBACK_DAYS

logger = logging.getLogger(__name__)


class MarketDataBot(BaseBot):
    name = "market_data"

    def run_cycle(self, full_init: bool = False) -> bool:
        if not connect():
            return False

        try:
            return self._fetch_and_store(full_init)
        finally:
            disconnect()

    def _fetch_and_store(self, full_init: bool) -> bool:
        now = datetime.now(timezone.utc)
        conn = get_connection()

        if full_init or not self.state:
            start = now - timedelta(days=CANDLE_LOOKBACK_DAYS)
            logger.info("Full backfill from %s", start)
        else:
            last_ts = self.state.get("last_processed_timestamp")
            start = datetime.fromisoformat(last_ts) if last_ts else now - timedelta(days=CANDLE_LOOKBACK_DAYS)
            logger.info("Incremental fetch from %s", start)

        df = fetch_candles(start, now)
        if df.empty:
            logger.warning("No new candles returned")
            return False

        new_count = self._upsert_candles(conn, df)
        logger.info("Upserted %d candles", new_count)

        self._run_gap_detection(conn, start, now)
        self._run_derived_analysis(conn)

        last_ts = df["time"].max().isoformat()
        self.save_state(last_processed_timestamp=last_ts)
        return new_count > 0

    def _upsert_candles(self, conn, df: pd.DataFrame) -> int:
        count = 0
        for _, row in df.iterrows():
            candle = Candle(
                timestamp_open=row["time"].to_pydatetime(),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row.get("tick_volume", 0)),
            )
            candle = classify_candle(candle)
            conn.execute(
                """
                INSERT INTO candles_4h
                    (timestamp_open, open, high, low, close, volume,
                     candle_type, body_size, upper_wick, lower_wick, full_range)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(timestamp_open) DO UPDATE SET
                    open=excluded.open, high=excluded.high, low=excluded.low,
                    close=excluded.close, volume=excluded.volume,
                    candle_type=excluded.candle_type, body_size=excluded.body_size,
                    upper_wick=excluded.upper_wick, lower_wick=excluded.lower_wick,
                    full_range=excluded.full_range
                """,
                candle.to_row(),
            )
            count += 1
        conn.commit()
        return count

    def _run_gap_detection(self, conn, start: datetime, end: datetime) -> None:
        rows = conn.execute(
            "SELECT timestamp_open FROM candles_4h ORDER BY timestamp_open"
        ).fetchall()
        existing = [datetime.fromisoformat(r["timestamp_open"]) for r in rows]
        gaps = detect_gaps(existing, start, end)
        if not gaps:
            return

        logger.info("Detected %d gaps, backfilling...", len(gaps))
        for gap_start, gap_end in gaps:
            gap_df = fetch_candles(gap_start, gap_end)
            if not gap_df.empty:
                self._upsert_candles(conn, gap_df)

    def _run_derived_analysis(self, conn) -> None:
        """Run market structure + SMC analysis over all stored candles."""
        rows = conn.execute(
            "SELECT * FROM candles_4h ORDER BY timestamp_open"
        ).fetchall()
        if not rows:
            return

        candles = [
            Candle(
                timestamp_open=datetime.fromisoformat(r["timestamp_open"]),
                open=r["open"],
                high=r["high"],
                low=r["low"],
                close=r["close"],
                volume=r["volume"],
                candle_type=r["candle_type"],
                body_size=r["body_size"],
                upper_wick=r["upper_wick"],
                lower_wick=r["lower_wick"],
                full_range=r["full_range"],
            )
            for r in rows
        ]

        analyses = run_structure_analysis(candles)

        # Mark impulsive candles
        for a, c in zip(analyses, candles):
            a.is_impulsive = is_impulsive(c)

        # Detect liquidity sweeps (updates analyses in place)
        detect_liquidity_sweeps(candles, analyses)

        for a in analyses:
            conn.execute(
                """
                INSERT INTO derived_analysis
                    (timestamp_open, is_swing_high, is_swing_low,
                     is_equal_high, is_equal_low, bos_type, choch_type,
                     liquidity_sweep, is_impulsive)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(timestamp_open) DO UPDATE SET
                    is_swing_high=excluded.is_swing_high,
                    is_swing_low=excluded.is_swing_low,
                    is_equal_high=excluded.is_equal_high,
                    is_equal_low=excluded.is_equal_low,
                    bos_type=excluded.bos_type,
                    choch_type=excluded.choch_type,
                    liquidity_sweep=excluded.liquidity_sweep,
                    is_impulsive=excluded.is_impulsive
                """,
                a.to_row(),
            )
        conn.commit()
        logger.info("Derived analysis updated for %d candles", len(analyses))
