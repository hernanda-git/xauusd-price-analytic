"""Candle classification utilities.

Enriches raw OHLCV data with candle_type, body_size, wick sizes, and full_range.
"""
from __future__ import annotations

from core.models import Candle
from config.settings import IMPULSIVE_BODY_RATIO


def classify_candle(c: Candle) -> Candle:
    """Fill derived scalar fields on a Candle in place and return it."""
    c.full_range = c.high - c.low
    c.body_size = abs(c.close - c.open)

    if c.close > c.open:
        c.candle_type = "bullish"
        c.upper_wick = c.high - c.close
        c.lower_wick = c.open - c.low
    elif c.close < c.open:
        c.candle_type = "bearish"
        c.upper_wick = c.high - c.open
        c.lower_wick = c.close - c.low
    else:
        c.candle_type = "doji"
        c.upper_wick = c.high - c.close
        c.lower_wick = c.close - c.low

    return c


def is_impulsive(candle: Candle) -> bool:
    """An impulsive candle has body >= IMPULSIVE_BODY_RATIO of full_range."""
    if candle.full_range == 0:
        return False
    return (candle.body_size / candle.full_range) >= IMPULSIVE_BODY_RATIO
