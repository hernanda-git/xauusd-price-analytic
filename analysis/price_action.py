"""Price action analysis: HH/HL/LH/LL sequences, momentum, compression, exhaustion."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.models import Candle, DerivedAnalysis


@dataclass
class PriceActionState:
    structure_sequence: list[str] = field(default_factory=list)  # e.g. ["HH","HL","HH","HL"]
    trend: str = "neutral"              # bullish / bearish / neutral
    trend_strength: str = "moderate"    # strong / moderate / weak
    phase: str = "unknown"              # impulsive / corrective / compression / ranging
    exhaustion_detected: bool = False


def classify_structure_points(
    candles: list[Candle],
    analyses: list[DerivedAnalysis],
) -> list[str]:
    """Build the HH/HL/LH/LL sequence from swing points."""
    sequence: list[str] = []
    last_swing_high: Optional[float] = None
    last_swing_low: Optional[float] = None

    for c, a in zip(candles, analyses):
        if a.is_swing_high:
            if last_swing_high is not None:
                if c.high > last_swing_high:
                    sequence.append("HH")
                else:
                    sequence.append("LH")
            last_swing_high = c.high

        if a.is_swing_low:
            if last_swing_low is not None:
                if c.low > last_swing_low:
                    sequence.append("HL")
                else:
                    sequence.append("LL")
            last_swing_low = c.low

    return sequence


def determine_trend(sequence: list[str]) -> tuple[str, str]:
    """Infer trend direction and strength from the last several structure points."""
    if len(sequence) < 2:
        return "neutral", "weak"

    recent = sequence[-6:]
    hh_count = recent.count("HH")
    hl_count = recent.count("HL")
    lh_count = recent.count("LH")
    ll_count = recent.count("LL")

    bullish = hh_count + hl_count
    bearish = lh_count + ll_count

    if bullish > bearish:
        trend = "bullish"
    elif bearish > bullish:
        trend = "bearish"
    else:
        trend = "neutral"

    dominance = max(bullish, bearish)
    total = bullish + bearish
    ratio = dominance / total if total > 0 else 0

    if ratio >= 0.8:
        strength = "strong"
    elif ratio >= 0.6:
        strength = "moderate"
    else:
        strength = "weak"

    return trend, strength


def detect_phase(candles: list[Candle], window: int = 10) -> str:
    """Classify the recent price phase.

    - impulsive: large directional moves, high body/range ratios
    - corrective: alternating direction, smaller bodies
    - compression: decreasing range (converging)
    - ranging: price stays within a band
    """
    if len(candles) < window:
        return "unknown"

    recent = candles[-window:]
    ranges = [c.full_range for c in recent if c.full_range > 0]
    bodies = [c.body_size for c in recent]

    if not ranges:
        return "unknown"

    avg_body_ratio = sum(
        c.body_size / c.full_range for c in recent if c.full_range > 0
    ) / len(ranges)

    range_trend = ranges[-1] / ranges[0] if ranges[0] > 0 else 1.0
    direction_changes = sum(
        1 for i in range(1, len(recent))
        if recent[i].candle_type != recent[i - 1].candle_type
    )

    if avg_body_ratio >= 0.65 and direction_changes <= 3:
        return "impulsive"
    if range_trend < 0.6:
        return "compression"
    if direction_changes >= window * 0.6:
        return "corrective"
    return "ranging"


def detect_exhaustion(candles: list[Candle], window: int = 5) -> bool:
    """Exhaustion: large wicks relative to body on the last few candles
    in the direction of the trend, signaling reversal potential.
    """
    if len(candles) < window:
        return False

    recent = candles[-window:]
    wick_ratio_sum = 0.0
    count = 0
    for c in recent:
        if c.full_range == 0:
            continue
        total_wick = c.upper_wick + c.lower_wick
        wick_ratio_sum += total_wick / c.full_range
        count += 1

    if count == 0:
        return False
    avg_wick_ratio = wick_ratio_sum / count
    return avg_wick_ratio >= 0.7


def build_price_action_state(
    candles: list[Candle],
    analyses: list[DerivedAnalysis],
) -> PriceActionState:
    """Assemble full price action analysis."""
    sequence = classify_structure_points(candles, analyses)
    trend, strength = determine_trend(sequence)
    phase = detect_phase(candles)
    exhaustion = detect_exhaustion(candles)

    return PriceActionState(
        structure_sequence=sequence,
        trend=trend,
        trend_strength=strength,
        phase=phase,
        exhaustion_detected=exhaustion,
    )
