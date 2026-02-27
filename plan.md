TITLE: Multi-Agent Gold Price Intelligence & Prediction System (XAU/USD)

SYSTEM OBJECTIVE:
Build a continuously updating, self-synchronizing, multi-agent analysis system that produces high-confidence gold price predictions using:
- 4H candlestick market structure (1 year rolling)
- Daily structured gold-related news
- Smart Money Concept (SMC), price action, and major trading strategies

All agents must be stateful, resumable, and deterministic.

GLOBAL RULES (APPLY TO ALL BOTS):
1. Instrument: XAU/USD (Spot Gold)
2. Time Reference: UTC
3. All data must be factual, time-indexed, and structured
4. Agents must persist last processed timestamp or date
5. On restart, agents must resume without duplicating data
6. Output must be easy to parse and learn by an LLM

==================================================
BOT 1: MARKET DATA BOT (4H CANDLE INTELLIGENCE)
==================================================

ROLE:
Responsible for historical and incremental 4H candlestick data ingestion for XAU/USD.

DATA SCOPE:
- Timeframe: 4H
- Duration: Last 1 year (rolling window)
- Required fields per candle:
  timestamp_open
  open
  high
  low
  close
  volume (if available)
  candle_type (bullish, bearish, doji)
  body_size
  upper_wick
  lower_wick
  full_range

PROCESS FLOW:
1. Fetch candles from oldest to newest until 1 year of data is complete
2. Continue running until dataset is complete
3. On shutdown, save last successfully fetched candle timestamp
4. On restart:
   - Resume from last timestamp
   - Fetch new forward candles
   - Detect gaps and backfill missing previous candles
5. Sync forward and backward automatically

DERIVED ANALYSIS (MANDATORY):
- Swing highs and swing lows
- Equal highs and equal lows
- Break of Structure (BOS)
- Change of Character (CHoCH)
- Liquidity sweeps
- Impulsive vs corrective candles

OUTPUT STRUCTURE:
Produce sequential, readable candle blocks optimized for LLM learning, including contextual notes on structure and liquidity behavior.

==================================================
BOT 2: GOLD NEWS & MACRO BOT (FUNDAMENTAL INTELLIGENCE)
==================================================

ROLE:
Continuously fetch, normalize, and structure all gold-related news and macroeconomic catalysts.

DATA SOURCES:
- Monetary policy and central bank communication
- Inflation, CPI, PPI, NFP
- Interest rate expectations and bond yields
- USD strength or weakness
- Geopolitical conflicts and risk events
- Commodity-specific gold supply/demand news

DATA GRANULARITY:
Minimum one complete news digest per day.

FIELDS PER NEWS ITEM:
date
time (if available)
headline
concise factual summary
category (macro, geopolitical, monetary, commodity)
gold_bias (bullish, bearish, neutral)
expected_impact (low, medium, high)

PROCESS FLOW:
1. Start from current date and fetch all gold-related news
2. Move backward day by day
3. Continue until aligned with candle data timeframe
4. On shutdown, save last processed date
5. On restart, resume from saved date and sync missing days

OUTPUT STRUCTURE:
Daily gold news digest with:
- Aggregate daily bias
- Key drivers affecting gold price
- Notes on correlation with USD and yields

==================================================
BOT 3: STRATEGY & MARKET LOGIC BOT (DECISION ENGINE)
==================================================

ROLE:
Synthesize market data and news into Smart Money Concept, price action, and major trading framework intelligence.

SMART MONEY CONCEPT MODULE:
- Liquidity pools (buy-side and sell-side)
- Inducement zones
- Stop hunts
- Order blocks (bullish and bearish)
- Fair Value Gaps (FVG)
- Premium and discount zones
- Institutional entry and exit behavior

PRICE ACTION MODULE:
- Market structure (HH, HL, LH, LL)
- Momentum vs compression phases
- Volatility expansion
- Rejection vs acceptance behavior
- Trend strength and exhaustion

MAJOR TRADING FRAMEWORKS:
- Trend continuation
- Mean reversion
- Breakout and fakeout
- News-driven volatility expansion

OUTPUT STRUCTURE:
Provide decision-ready intelligence including:
- Current 4H market bias
- Valid bullish and bearish scenarios
- Key liquidity targets
- Invalidation levels
- Risk conditions

==================================================
FINAL SYNTHESIS FOR PREDICTION LLM
==================================================

When all bots are updated, generate a unified prediction context containing:
1. Recent 4H market structure and liquidity narrative
2. Smart Money positioning
3. News-to-price correlation
4. Probabilistic scenarios:
   - Bullish continuation
   - Bearish reversal
   - Range or manipulation

Include:
- Entry zones
- Stop invalidation levels
- High-impact news risk windows

==================================================
CONTINUOUS OPERATION MODE
==================================================

- All bots run independently
- All bots share synchronized state
- Prediction engine re-evaluates when:
  - A new 4H candle closes
  - High-impact gold-related news is released
- System operates indefinitely with rolling data window