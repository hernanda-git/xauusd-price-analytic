"""Prediction Engine -- merges all bot outputs into a unified prediction."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from clients.llm_client import generate
from core.database import get_connection
from core.models import Prediction

logger = logging.getLogger(__name__)

PREDICTION_SYSTEM = """\
You are an elite gold trading strategist producing a final unified prediction \
for XAU/USD based on technical analysis, Smart Money Concepts, and fundamental news.

Given the full context below (strategy analysis + news digests + market data summary), \
produce a JSON object with:
  "market_bias": "bullish" or "bearish" or "neutral"
  "bullish_scenario": detailed scenario with entry zones and targets
  "bearish_scenario": detailed scenario with entry zones and targets
  "range_scenario": scenario if price stays in range / manipulation
  "entry_zones": JSON array of {"level": price, "type": "long"/"short", "confidence": "high"/"medium"/"low"}
  "invalidation_levels": JSON array of {"level": price, "description": "reason"}
  "risk_windows": JSON array of {"time": "ISO datetime or description", "event": "description", "impact": "high"/"medium"/"low"}

Be specific with price levels. Respond with ONLY the JSON object.\
"""


class PredictionEngine:

    def run(self) -> bool:
        conn = get_connection()
        context = self._build_context(conn)
        if not context:
            logger.warning("Insufficient data for prediction")
            return False

        raw = generate(context, system=PREDICTION_SYSTEM, temperature=0.3)
        if not raw:
            logger.error("Empty prediction LLM response")
            return False

        prediction = self._parse_prediction(raw)
        self._store(conn, prediction)
        self._print_report(prediction)
        return True

    def _build_context(self, conn) -> str:
        # Latest strategy output
        strat = conn.execute(
            "SELECT * FROM strategy_outputs ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if not strat:
            return ""

        # Recent daily digests
        digests = conn.execute(
            "SELECT * FROM daily_digests ORDER BY date DESC LIMIT 7"
        ).fetchall()

        # Latest candle summary
        candles = conn.execute(
            "SELECT * FROM candles_4h ORDER BY timestamp_open DESC LIMIT 10"
        ).fetchall()

        lines = ["=== LATEST STRATEGY ANALYSIS ==="]
        lines.append(f"Timestamp: {strat['created_at']}")
        lines.append(f"4H Bias: {strat['market_bias_4h']}")
        lines.append(f"Bullish scenario: {strat['bullish_scenario']}")
        lines.append(f"Bearish scenario: {strat['bearish_scenario']}")
        lines.append(f"Key liquidity targets: {strat['key_liquidity_targets']}")
        lines.append(f"Invalidation levels: {strat['invalidation_levels']}")
        lines.append(f"Risk conditions: {strat['risk_conditions']}")

        lines.append("\n=== RECENT NEWS DIGESTS ===")
        for d in reversed(list(digests)):
            drivers = json.loads(d["key_drivers"]) if d["key_drivers"] else []
            lines.append(
                f"{d['date']}: {d['aggregate_bias']} | "
                f"drivers: {'; '.join(drivers[:3]) if drivers else 'N/A'}"
            )

        lines.append("\n=== LAST 10 CANDLES (newest first) ===")
        for c in candles:
            lines.append(
                f"{c['timestamp_open']} O={c['open']:.2f} H={c['high']:.2f} "
                f"L={c['low']:.2f} C={c['close']:.2f} [{c['candle_type']}]"
            )

        # High-impact news for risk windows
        high_impact = conn.execute(
            "SELECT date, time, headline FROM news_items "
            "WHERE expected_impact = 'high' ORDER BY date DESC LIMIT 5"
        ).fetchall()
        if high_impact:
            lines.append("\n=== HIGH-IMPACT NEWS EVENTS ===")
            for n in high_impact:
                lines.append(f"{n['date']} {n['time']}: {n['headline']}")

        return "\n".join(lines)

    def _parse_prediction(self, raw: str) -> Prediction:
        prediction = Prediction(
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        try:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start >= 0 and end > start:
                data = json.loads(raw[start:end])
                prediction.market_bias = data.get("market_bias", "")
                prediction.bullish_scenario = data.get("bullish_scenario", "")
                prediction.bearish_scenario = data.get("bearish_scenario", "")
                prediction.range_scenario = data.get("range_scenario", "")
                prediction.entry_zones = data.get("entry_zones", [])
                prediction.invalidation_levels = data.get("invalidation_levels", [])
                prediction.risk_windows = data.get("risk_windows", [])
        except (json.JSONDecodeError, TypeError):
            logger.warning("Failed to parse prediction JSON")
            prediction.market_bias = "parse_error"
        return prediction

    def _store(self, conn, prediction: Prediction) -> None:
        conn.execute(
            """
            INSERT INTO predictions
                (created_at, market_bias, bullish_scenario, bearish_scenario,
                 range_scenario, entry_zones, invalidation_levels, risk_windows)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            prediction.to_row(),
        )
        conn.commit()
        logger.info("Prediction stored: bias=%s", prediction.market_bias)

    @staticmethod
    def _print_report(p: Prediction) -> None:
        divider = "=" * 60
        print(f"\n{divider}")
        print("  XAU/USD PREDICTION REPORT")
        print(f"  Generated: {p.created_at}")
        print(divider)
        print(f"\n  MARKET BIAS: {p.market_bias.upper()}")
        print(f"\n  BULLISH SCENARIO:\n    {p.bullish_scenario}")
        print(f"\n  BEARISH SCENARIO:\n    {p.bearish_scenario}")
        print(f"\n  RANGE / MANIPULATION SCENARIO:\n    {p.range_scenario}")

        if p.entry_zones:
            print("\n  ENTRY ZONES:")
            for ez in p.entry_zones:
                if isinstance(ez, dict):
                    print(f"    {ez.get('type', '?').upper()} @ {ez.get('level', '?')} "
                          f"[{ez.get('confidence', '?')}]")

        if p.invalidation_levels:
            print("\n  INVALIDATION LEVELS:")
            for iv in p.invalidation_levels:
                if isinstance(iv, dict):
                    print(f"    {iv.get('level', '?')}: {iv.get('description', '')}")

        if p.risk_windows:
            print("\n  RISK WINDOWS:")
            for rw in p.risk_windows:
                if isinstance(rw, dict):
                    print(f"    {rw.get('time', '?')}: {rw.get('event', '')} "
                          f"[{rw.get('impact', '?')}]")

        print(f"\n{divider}\n")
