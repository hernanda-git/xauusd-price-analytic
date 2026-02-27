# XAU/USD Multi-Agent Price Intelligence System

A continuously updating, self-synchronizing, multi-agent analysis system that produces high-confidence gold price predictions using 4H candlestick market structure, daily structured news, and Smart Money Concept (SMC) frameworks.

## Prerequisites

- **Windows OS** (required for MetaTrader 5)
- **Python 3.10+**
- **MetaTrader 5** installed with a broker account (demo or live)
- **Ollama** installed locally with a model pulled:
  ```bash
  ollama pull llama3
  ```

## Setup

1. Clone the repository and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and fill in your credentials:
   ```bash
   copy .env.example .env
   ```

3. Ensure MetaTrader 5 is running and logged in.

4. Ensure Ollama is running:
   ```bash
   ollama serve
   ```

## Usage

**First run** (full 1-year backfill):
```bash
python main.py --init
```

**Subsequent runs** (resume from last state):
```bash
python main.py
```

## Architecture

| Component | Role |
|---|---|
| **Bot 1 - Market Data** | Fetches 4H XAU/USD candles from MT5, computes swing structure, BOS/CHoCH, liquidity zones |
| **Bot 2 - News & Macro** | Polls RSS feeds for gold news, classifies via LLM, builds daily digests |
| **Bot 3 - Strategy** | Synthesizes candle data + news into SMC/price-action analysis via LLM |
| **Prediction Engine** | Generates unified prediction with entry zones, invalidation levels, and risk windows |

All bots are stateful and resumable. Data persists in SQLite (`data/xauusd.db`).
