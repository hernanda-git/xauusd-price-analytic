"""Market structure detection: swing points, BOS, CHoCH, equal highs/lows."""
from __future__ import annotations

from typing import Optional

from core.models import Candle, DerivedAnalysis
from config.settings import SWING_LOOKBACK, EQUAL_LEVEL_TOLERANCE


def detect_swing_points(
    candles: list[Candle],
    lookback: int = SWING_LOOKBACK,
) -> list[DerivedAnalysis]:
    """Identify swing highs and swing lows.

    A swing high at index *i* requires that the high at *i* is strictly
    greater than the highs of all *lookback* candles on each side.
    Mirror logic for swing low.
    """
    results: list[DerivedAnalysis] = []
    for i, c in enumerate(candles):
        da = DerivedAnalysis(timestamp_open=c.timestamp_open)

        left_start = max(0, i - lookback)
        right_end = min(len(candles), i + lookback + 1)
        left_highs = [candles[j].high for j in range(left_start, i)]
        right_highs = [candles[j].high for j in range(i + 1, right_end)]

        if left_highs and right_highs:
            if c.high > max(left_highs) and c.high > max(right_highs):
                da.is_swing_high = True

        left_lows = [candles[j].low for j in range(left_start, i)]
        right_lows = [candles[j].low for j in range(i + 1, right_end)]

        if left_lows and right_lows:
            if c.low < min(left_lows) and c.low < min(right_lows):
                da.is_swing_low = True

        results.append(da)
    return results


def detect_equal_levels(
    analyses: list[DerivedAnalysis],
    candles: list[Candle],
    tolerance: float = EQUAL_LEVEL_TOLERANCE,
) -> list[DerivedAnalysis]:
    """Mark equal highs / equal lows among detected swing points."""
    swing_highs = [
        (i, candles[i].high) for i, a in enumerate(analyses) if a.is_swing_high
    ]
    swing_lows = [
        (i, candles[i].low) for i, a in enumerate(analyses) if a.is_swing_low
    ]

    for idx in range(len(swing_highs)):
        for jdx in range(idx + 1, len(swing_highs)):
            if abs(swing_highs[idx][1] - swing_highs[jdx][1]) <= tolerance:
                analyses[swing_highs[idx][0]].is_equal_high = True
                analyses[swing_highs[jdx][0]].is_equal_high = True

    for idx in range(len(swing_lows)):
        for jdx in range(idx + 1, len(swing_lows)):
            if abs(swing_lows[idx][1] - swing_lows[jdx][1]) <= tolerance:
                analyses[swing_lows[idx][0]].is_equal_low = True
                analyses[swing_lows[jdx][0]].is_equal_low = True

    return analyses


def detect_bos_choch(
    analyses: list[DerivedAnalysis],
    candles: list[Candle],
) -> list[DerivedAnalysis]:
    """Detect Break of Structure (BOS) and Change of Character (CHoCH).

    BOS: continuation break -- price breaks a swing level in the direction of the
    prevailing trend.
    CHoCH: reversal break -- price breaks a swing level *against* the prevailing trend.
    """
    swing_high_val: Optional[float] = None
    swing_low_val: Optional[float] = None
    trend: Optional[str] = None  # "bullish" or "bearish"

    for i, (a, c) in enumerate(zip(analyses, candles)):
        if a.is_swing_high:
            prev_high = swing_high_val
            swing_high_val = c.high

            if prev_high is not None and swing_high_val > prev_high:
                if trend == "bullish":
                    a.bos_type = "bullish"
                elif trend == "bearish":
                    a.choch_type = "bullish"
                trend = "bullish"

        if a.is_swing_low:
            prev_low = swing_low_val
            swing_low_val = c.low

            if prev_low is not None and swing_low_val < prev_low:
                if trend == "bearish":
                    a.bos_type = "bearish"
                elif trend == "bullish":
                    a.choch_type = "bearish"
                trend = "bearish"

    return analyses


def run_structure_analysis(candles: list[Candle]) -> list[DerivedAnalysis]:
    """Full pipeline: swing points -> equal levels -> BOS/CHoCH."""
    analyses = detect_swing_points(candles)
    analyses = detect_equal_levels(analyses, candles)
    analyses = detect_bos_choch(analyses, candles)
    return analyses
