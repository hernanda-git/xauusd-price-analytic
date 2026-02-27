from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional


@dataclass
class Candle:
    timestamp_open: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    candle_type: str = ""       # bullish / bearish / doji
    body_size: float = 0.0
    upper_wick: float = 0.0
    lower_wick: float = 0.0
    full_range: float = 0.0

    def to_row(self) -> tuple:
        return (
            self.timestamp_open.isoformat(),
            self.open,
            self.high,
            self.low,
            self.close,
            self.volume,
            self.candle_type,
            self.body_size,
            self.upper_wick,
            self.lower_wick,
            self.full_range,
        )


@dataclass
class DerivedAnalysis:
    timestamp_open: datetime
    is_swing_high: bool = False
    is_swing_low: bool = False
    is_equal_high: bool = False
    is_equal_low: bool = False
    bos_type: Optional[str] = None    # bullish / bearish / None
    choch_type: Optional[str] = None  # bullish / bearish / None
    liquidity_sweep: Optional[str] = None  # buy_side / sell_side / None
    is_impulsive: bool = False

    def to_row(self) -> tuple:
        return (
            self.timestamp_open.isoformat(),
            int(self.is_swing_high),
            int(self.is_swing_low),
            int(self.is_equal_high),
            int(self.is_equal_low),
            self.bos_type,
            self.choch_type,
            self.liquidity_sweep,
            int(self.is_impulsive),
        )


@dataclass
class NewsItem:
    id: Optional[int] = None
    date: str = ""
    time: str = ""
    headline: str = ""
    summary: str = ""
    category: str = ""          # macro / geopolitical / monetary / commodity
    gold_bias: str = "neutral"  # bullish / bearish / neutral
    expected_impact: str = "low"  # low / medium / high
    source_url: str = ""

    def to_row(self) -> tuple:
        return (
            self.date,
            self.time,
            self.headline,
            self.summary,
            self.category,
            self.gold_bias,
            self.expected_impact,
            self.source_url,
        )


@dataclass
class DailyDigest:
    date: str
    aggregate_bias: str = "neutral"
    key_drivers: list = field(default_factory=list)
    usd_correlation_notes: str = ""

    def to_row(self) -> tuple:
        return (
            self.date,
            self.aggregate_bias,
            json.dumps(self.key_drivers),
            self.usd_correlation_notes,
        )


@dataclass
class Prediction:
    id: Optional[int] = None
    created_at: str = ""
    market_bias: str = ""
    bullish_scenario: str = ""
    bearish_scenario: str = ""
    range_scenario: str = ""
    entry_zones: list = field(default_factory=list)
    invalidation_levels: list = field(default_factory=list)
    risk_windows: list = field(default_factory=list)

    def to_row(self) -> tuple:
        return (
            self.created_at or datetime.utcnow().isoformat(),
            self.market_bias,
            self.bullish_scenario,
            self.bearish_scenario,
            self.range_scenario,
            json.dumps(self.entry_zones),
            json.dumps(self.invalidation_levels),
            json.dumps(self.risk_windows),
        )

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class StrategyOutput:
    id: Optional[int] = None
    created_at: str = ""
    market_bias_4h: str = ""
    bullish_scenario: str = ""
    bearish_scenario: str = ""
    key_liquidity_targets: str = ""
    invalidation_levels: str = ""
    risk_conditions: str = ""
    raw_llm_output: str = ""

    def to_row(self) -> tuple:
        return (
            self.created_at or datetime.utcnow().isoformat(),
            self.market_bias_4h,
            self.bullish_scenario,
            self.bearish_scenario,
            self.key_liquidity_targets,
            self.invalidation_levels,
            self.risk_conditions,
            self.raw_llm_output,
        )
