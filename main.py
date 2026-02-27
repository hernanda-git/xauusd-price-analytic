"""Orchestrator -- coordinates all bots with scheduled execution."""
from __future__ import annotations

import argparse
import logging
import signal
import sys
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from core.database import init_db, close_connection
from bots.market_data_bot import MarketDataBot
from bots.news_bot import NewsBot
from bots.strategy_bot import StrategyBot
from synthesis.prediction_engine import PredictionEngine
from config.settings import BOT1_INTERVAL_HOURS, BOT2_INTERVAL_HOURS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("orchestrator")

scheduler = BlockingScheduler()
market_bot = None
news_bot = None
strategy_bot = None
prediction_engine = None
_full_init = False


def run_market_data() -> None:
    """Scheduled job: fetch candles and run derived analysis."""
    updated = market_bot.run(full_init=_full_init)
    if updated:
        run_strategy_and_predict()


def run_news() -> None:
    """Scheduled job: poll RSS feeds and classify news."""
    updated = news_bot.run(full_init=_full_init)
    if updated:
        run_strategy_and_predict()


def run_strategy_and_predict() -> None:
    """Triggered after new data: run strategy analysis then prediction."""
    strategy_bot.run()
    prediction_engine.run()


def graceful_shutdown(signum, frame) -> None:
    logger.info("Received signal %s, shutting down...", signum)
    scheduler.shutdown(wait=False)
    close_connection()
    sys.exit(0)


def main() -> None:
    global market_bot, news_bot, strategy_bot, prediction_engine, _full_init

    parser = argparse.ArgumentParser(
        description="XAU/USD Multi-Agent Price Intelligence System",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Full initialization: backfill 1 year of candle data and all available news",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run one cycle of all bots and exit (no scheduling)",
    )
    args = parser.parse_args()
    _full_init = args.init

    signal.signal(signal.SIGINT, graceful_shutdown)
    signal.signal(signal.SIGTERM, graceful_shutdown)

    logger.info("Initializing database...")
    init_db()

    logger.info("Creating bot instances...")
    market_bot = MarketDataBot()
    news_bot = NewsBot()
    strategy_bot = StrategyBot()
    prediction_engine = PredictionEngine()

    if args.once:
        logger.info("Running single cycle (--once mode)...")
        run_market_data()
        run_news()
        close_connection()
        logger.info("Single cycle complete.")
        return

    # Run initial cycle immediately
    logger.info("Running initial cycle...")
    run_market_data()
    run_news()

    # After initial run, disable full_init for subsequent scheduled runs
    _full_init = False

    # Schedule recurring jobs
    # Bot 1: Every 4 hours, aligned to candle close times (00:00, 04:00, 08:00, ...)
    scheduler.add_job(
        run_market_data,
        CronTrigger(hour="0,4,8,12,16,20", minute=5, timezone="UTC"),
        id="market_data",
        name="Market Data Bot (4H)",
        max_instances=1,
    )

    # Bot 2: Every hour
    scheduler.add_job(
        run_news,
        IntervalTrigger(hours=BOT2_INTERVAL_HOURS),
        id="news_macro",
        name="News & Macro Bot",
        max_instances=1,
    )

    logger.info(
        "Scheduler started. Market data every %dH, News every %dH.",
        BOT1_INTERVAL_HOURS,
        BOT2_INTERVAL_HOURS,
    )
    logger.info("Press Ctrl+C to stop.")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")
    finally:
        close_connection()


if __name__ == "__main__":
    main()
