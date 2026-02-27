"""Bot 3: Strategy & Market Logic Bot -- SMC + Price Action analysis via LLM."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from bots.base import BaseBot
from clients.llm_client import generate, is_available
from core.database import get_connection
from core.models import Candle, DerivedAnalysis, StrategyOutput
from analysis.smc import build_smc_state
from analysis.price_action import build_price_action_state
from config.settings import STRATEGY_CANDLE_WINDOW, STRATEGY_NEWS_DAYS

logger = logging.getLogger(__name__)

STRATEGY_SYSTEM = """\
You are an expert institutional gold trader specializing in Smart Money Concepts (SMC) \
and price action analysis on XAU/USD 4H charts.

Given the market data context below, produce a structured JSON analysis with these fields:
  "market_bias_4h": "bullish" or "bearish" or "neutral"
  "bullish_scenario": detailed description of the bullish case
  "bearish_scenario": detailed description of the bearish case
  "key_liquidity_targets": comma-separated price levels
  "invalidation_levels": comma-separated levels that would invalidate the bias
  "risk_conditions": description of current risks (news events, volatility, etc.)

Respond with ONLY the JSON object. Be specific about price levels.\
"""


class StrategyBot(BaseBot):
    name = "strategy"

    def run_cycle(self, full_init: bool = False) -> bool:
        if not is_available():
            logger.error("Ollama not available -- cannot run strategy analysis")
            return False

        conn = get_connection()
        context = self._build_context(conn)
        if not context:
            logger.warning("Insufficient data for strategy analysis")
            return False

        raw = generate(context, system=STRATEGY_SYSTEM, temperature=0.3)
        if not raw:
            logger.error("Empty LLM response")
            return False

        output = self._parse_output(raw)
        self._store_output(conn, output)

        self.save_state(
            last_processed_timestamp=datetime.now(timezone.utc).isoformat(),
        )
        return True

    def _build_context(self, conn) -> str:
        """Assemble the prompt context from candle data, derived analysis, and news."""
        candle_rows = conn.execute(
            "SELECT * FROM candles_4h ORDER BY timestamp_open DESC LIMIT ?",
            (STRATEGY_CANDLE_WINDOW,),
        ).fetchall()

        if len(candle_rows) < 10:
            return ""

        candle_rows = list(reversed(candle_rows))
        candles = [
            Candle(
                timestamp_open=datetime.fromisoformat(r["timestamp_open"]),
                open=r["open"], high=r["high"], low=r["low"], close=r["close"],
                volume=r["volume"], candle_type=r["candle_type"],
                body_size=r["body_size"], upper_wick=r["upper_wick"],
                lower_wick=r["lower_wick"], full_range=r["full_range"],
            )
            for r in candle_rows
        ]

        ts_list = [r["timestamp_open"] for r in candle_rows]
        placeholders = ",".join("?" for _ in ts_list)
        da_rows = conn.execute(
            f"SELECT * FROM derived_analysis WHERE timestamp_open IN ({placeholders}) "
            "ORDER BY timestamp_open",
            ts_list,
        ).fetchall()

        analyses = []
        da_map = {r["timestamp_open"]: r for r in da_rows}
        for c in candles:
            ts_key = c.timestamp_open.isoformat()
            if ts_key in da_map:
                r = da_map[ts_key]
                analyses.append(DerivedAnalysis(
                    timestamp_open=c.timestamp_open,
                    is_swing_high=bool(r["is_swing_high"]),
                    is_swing_low=bool(r["is_swing_low"]),
                    is_equal_high=bool(r["is_equal_high"]),
                    is_equal_low=bool(r["is_equal_low"]),
                    bos_type=r["bos_type"],
                    choch_type=r["choch_type"],
                    liquidity_sweep=r["liquidity_sweep"],
                    is_impulsive=bool(r["is_impulsive"]),
                ))
            else:
                analyses.append(DerivedAnalysis(timestamp_open=c.timestamp_open))

        smc_state = build_smc_state(candles, analyses)
        pa_state = build_price_action_state(candles, analyses)

        # Build candle table
        candle_lines = ["=== RECENT 4H CANDLES (oldest to newest) ==="]
        for c, a in zip(candles, analyses):
            flags = []
            if a.is_swing_high:
                flags.append("SWING_HIGH")
            if a.is_swing_low:
                flags.append("SWING_LOW")
            if a.bos_type:
                flags.append(f"BOS_{a.bos_type.upper()}")
            if a.choch_type:
                flags.append(f"CHoCH_{a.choch_type.upper()}")
            if a.liquidity_sweep:
                flags.append(f"SWEEP_{a.liquidity_sweep.upper()}")
            if a.is_impulsive:
                flags.append("IMPULSIVE")
            flag_str = " | " + ", ".join(flags) if flags else ""

            candle_lines.append(
                f"{c.timestamp_open.strftime('%Y-%m-%d %H:%M')} "
                f"O={c.open:.2f} H={c.high:.2f} L={c.low:.2f} C={c.close:.2f} "
                f"[{c.candle_type}]{flag_str}"
            )

        # SMC summary
        smc_lines = ["\n=== SMART MONEY CONCEPTS ==="]
        smc_lines.append(f"Order Blocks (active): {len(smc_state.order_blocks)}")
        for ob in smc_state.order_blocks[-5:]:
            smc_lines.append(f"  {ob.type.upper()} OB @ {ob.low:.2f}-{ob.high:.2f} ({ob.timestamp})")
        smc_lines.append(f"Fair Value Gaps: {len(smc_state.fair_value_gaps)}")
        for fvg in smc_state.fair_value_gaps[-5:]:
            smc_lines.append(f"  {fvg.type.upper()} FVG @ {fvg.low:.2f}-{fvg.high:.2f}")
        smc_lines.append(f"Liquidity Pools: {len(smc_state.liquidity_pools)}")
        for lp in smc_state.liquidity_pools:
            smc_lines.append(f"  {lp.side}: {lp.level:.2f}")
        if smc_state.premium_zone:
            smc_lines.append(f"Premium Zone: {smc_state.premium_zone[0]:.2f} - {smc_state.premium_zone[1]:.2f}")
        if smc_state.discount_zone:
            smc_lines.append(f"Discount Zone: {smc_state.discount_zone[0]:.2f} - {smc_state.discount_zone[1]:.2f}")

        # Price action summary
        pa_lines = ["\n=== PRICE ACTION ==="]
        pa_lines.append(f"Structure: {' -> '.join(pa_state.structure_sequence[-10:])}")
        pa_lines.append(f"Trend: {pa_state.trend} ({pa_state.trend_strength})")
        pa_lines.append(f"Phase: {pa_state.phase}")
        pa_lines.append(f"Exhaustion: {'YES' if pa_state.exhaustion_detected else 'NO'}")

        # News digests
        news_lines = ["\n=== RECENT NEWS DIGESTS ==="]
        digests = conn.execute(
            "SELECT * FROM daily_digests ORDER BY date DESC LIMIT ?",
            (STRATEGY_NEWS_DAYS,),
        ).fetchall()
        for d in reversed(list(digests)):
            drivers = json.loads(d["key_drivers"]) if d["key_drivers"] else []
            drivers_str = "; ".join(drivers[:3]) if drivers else "N/A"
            news_lines.append(
                f"{d['date']}: bias={d['aggregate_bias']} | drivers: {drivers_str}"
            )
            if d["usd_correlation_notes"]:
                news_lines.append(f"  USD note: {d['usd_correlation_notes']}")

        return "\n".join(candle_lines + smc_lines + pa_lines + news_lines)

    def _parse_output(self, raw: str) -> StrategyOutput:
        output = StrategyOutput(
            created_at=datetime.now(timezone.utc).isoformat(),
            raw_llm_output=raw,
        )
        try:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start >= 0 and end > start:
                data = json.loads(raw[start:end])
                output.market_bias_4h = data.get("market_bias_4h", "")
                output.bullish_scenario = data.get("bullish_scenario", "")
                output.bearish_scenario = data.get("bearish_scenario", "")
                output.key_liquidity_targets = data.get("key_liquidity_targets", "")
                output.invalidation_levels = data.get("invalidation_levels", "")
                output.risk_conditions = data.get("risk_conditions", "")
        except (json.JSONDecodeError, TypeError):
            logger.warning("Failed to parse strategy LLM output as JSON")
        return output

    def _store_output(self, conn, output: StrategyOutput) -> None:
        conn.execute(
            """
            INSERT INTO strategy_outputs
                (created_at, market_bias_4h, bullish_scenario, bearish_scenario,
                 key_liquidity_targets, invalidation_levels, risk_conditions,
                 raw_llm_output)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            output.to_row(),
        )
        conn.commit()
        logger.info("Strategy output stored: bias=%s", output.market_bias_4h)
