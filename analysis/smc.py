"""Smart Money Concept analysis.

Detects order blocks, fair value gaps, liquidity pools, premium/discount zones,
and liquidity sweeps.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.models import Candle, DerivedAnalysis
from analysis.candle_utils import is_impulsive
from config.settings import FVG_MIN_GAP_PIPS, EQUAL_LEVEL_TOLERANCE


@dataclass
class OrderBlock:
    timestamp: str
    type: str          # bullish / bearish
    high: float
    low: float
    mitigated: bool = False


@dataclass
class FairValueGap:
    timestamp: str
    type: str          # bullish / bearish
    high: float
    low: float
    filled: bool = False


@dataclass
class LiquidityPool:
    level: float
    side: str          # buy_side / sell_side
    touch_count: int = 1


@dataclass
class SMCState:
    order_blocks: list[OrderBlock] = field(default_factory=list)
    fair_value_gaps: list[FairValueGap] = field(default_factory=list)
    liquidity_pools: list[LiquidityPool] = field(default_factory=list)
    premium_zone: Optional[tuple[float, float]] = None
    discount_zone: Optional[tuple[float, float]] = None


def detect_order_blocks(candles: list[Candle]) -> list[OrderBlock]:
    """An order block is the last opposing candle before an impulsive move.

    Bullish OB: last bearish candle before a strong bullish impulse.
    Bearish OB: last bullish candle before a strong bearish impulse.
    """
    obs: list[OrderBlock] = []
    for i in range(1, len(candles)):
        curr = candles[i]
        prev = candles[i - 1]

        if is_impulsive(curr) and curr.candle_type == "bullish" and prev.candle_type == "bearish":
            obs.append(OrderBlock(
                timestamp=prev.timestamp_open.isoformat(),
                type="bullish",
                high=prev.high,
                low=prev.low,
            ))
        elif is_impulsive(curr) and curr.candle_type == "bearish" and prev.candle_type == "bullish":
            obs.append(OrderBlock(
                timestamp=prev.timestamp_open.isoformat(),
                type="bearish",
                high=prev.high,
                low=prev.low,
            ))
    return obs


def detect_fair_value_gaps(candles: list[Candle]) -> list[FairValueGap]:
    """A FVG is a 3-candle pattern where candle[0].high < candle[2].low (bullish)
    or candle[0].low > candle[2].high (bearish), leaving a gap around candle[1].
    """
    fvgs: list[FairValueGap] = []
    for i in range(2, len(candles)):
        c0, c1, c2 = candles[i - 2], candles[i - 1], candles[i]

        # Bullish FVG: gap between c0 high and c2 low
        if c2.low > c0.high and (c2.low - c0.high) >= FVG_MIN_GAP_PIPS:
            fvgs.append(FairValueGap(
                timestamp=c1.timestamp_open.isoformat(),
                type="bullish",
                high=c2.low,
                low=c0.high,
            ))

        # Bearish FVG: gap between c2 high and c0 low
        if c0.low > c2.high and (c0.low - c2.high) >= FVG_MIN_GAP_PIPS:
            fvgs.append(FairValueGap(
                timestamp=c1.timestamp_open.isoformat(),
                type="bearish",
                high=c0.low,
                low=c2.high,
            ))

    return fvgs


def detect_liquidity_pools(
    candles: list[Candle],
    analyses: list[DerivedAnalysis],
) -> list[LiquidityPool]:
    """Cluster swing highs and swing lows into liquidity pools.

    Multiple swing points near the same price level form a liquidity pool
    where stop losses accumulate.
    """
    pools: list[LiquidityPool] = []
    swing_highs = [c.high for c, a in zip(candles, analyses) if a.is_swing_high]
    swing_lows = [c.low for c, a in zip(candles, analyses) if a.is_swing_low]

    for level in _cluster_levels(swing_highs):
        pools.append(LiquidityPool(level=level, side="buy_side"))
    for level in _cluster_levels(swing_lows):
        pools.append(LiquidityPool(level=level, side="sell_side"))

    return pools


def _cluster_levels(
    levels: list[float],
    tolerance: float = EQUAL_LEVEL_TOLERANCE,
) -> list[float]:
    """Group nearby price levels and return their averages."""
    if not levels:
        return []
    sorted_levels = sorted(levels)
    clusters: list[list[float]] = [[sorted_levels[0]]]
    for lv in sorted_levels[1:]:
        if abs(lv - clusters[-1][-1]) <= tolerance:
            clusters[-1].append(lv)
        else:
            clusters.append([lv])
    return [sum(cl) / len(cl) for cl in clusters if len(cl) >= 2]


def compute_premium_discount(
    candles: list[Candle],
) -> tuple[Optional[tuple[float, float]], Optional[tuple[float, float]]]:
    """Premium zone is the upper half and discount zone the lower half
    of the recent swing range.
    """
    if len(candles) < 2:
        return None, None
    recent = candles[-50:] if len(candles) >= 50 else candles
    swing_high = max(c.high for c in recent)
    swing_low = min(c.low for c in recent)
    mid = (swing_high + swing_low) / 2
    premium = (mid, swing_high)
    discount = (swing_low, mid)
    return premium, discount


def detect_liquidity_sweeps(
    candles: list[Candle],
    analyses: list[DerivedAnalysis],
) -> list[DerivedAnalysis]:
    """A liquidity sweep occurs when price briefly exceeds a swing level
    then reverses (wick beyond, close back inside).
    """
    swing_highs = [(i, candles[i].high) for i, a in enumerate(analyses) if a.is_swing_high]
    swing_lows = [(i, candles[i].low) for i, a in enumerate(analyses) if a.is_swing_low]

    for i, c in enumerate(candles):
        for sh_idx, sh_val in swing_highs:
            if sh_idx >= i:
                continue
            if c.high > sh_val and c.close < sh_val:
                analyses[i].liquidity_sweep = "buy_side"
                break

        if analyses[i].liquidity_sweep:
            continue

        for sl_idx, sl_val in swing_lows:
            if sl_idx >= i:
                continue
            if c.low < sl_val and c.close > sl_val:
                analyses[i].liquidity_sweep = "sell_side"
                break

    return analyses


def build_smc_state(
    candles: list[Candle],
    analyses: list[DerivedAnalysis],
) -> SMCState:
    """Build the full SMC state from candles and structure analysis."""
    order_blocks = detect_order_blocks(candles)
    fvgs = detect_fair_value_gaps(candles)
    pools = detect_liquidity_pools(candles, analyses)
    premium, discount = compute_premium_discount(candles)
    analyses = detect_liquidity_sweeps(candles, analyses)

    return SMCState(
        order_blocks=order_blocks,
        fair_value_gaps=fvgs,
        liquidity_pools=pools,
        premium_zone=premium,
        discount_zone=discount,
    )
