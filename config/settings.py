import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# ── MetaTrader 5 ─────────────────────────────────────────────
MT5_LOGIN = int(os.getenv("MT5_LOGIN", "0"))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER = os.getenv("MT5_SERVER", "")
MT5_PATH = os.getenv("MT5_PATH", r"C:\Program Files\MetaTrader 5\terminal64.exe")
MT5_SYMBOL = "XAUUSD"
MT5_TIMEFRAME_NAME = "H4"

# ── Data parameters ──────────────────────────────────────────
CANDLE_LOOKBACK_DAYS = 365
CANDLE_INTERVAL_HOURS = 4
EXPECTED_CANDLES_PER_DAY = 6  # 24 / 4

# ── RSS feeds ────────────────────────────────────────────────
RSS_FEEDS = [
    {
        "name": "Kitco Gold",
        "url": "https://www.kitco.com/feed/rss/news/gold",
    },
    {
        "name": "FXStreet Gold",
        "url": "https://www.fxstreet.com/rss/gold",
    },
    {
        "name": "Investing.com Commodities",
        "url": "https://www.investing.com/rss/news_14.rss",
    },
    {
        "name": "Reuters Commodities",
        "url": "https://news.google.com/rss/search?q=gold+price+XAU+USD&hl=en-US&gl=US&ceid=US:en",
    },
]

# ── Ollama / LLM ─────────────────────────────────────────────
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
LLM_TIMEOUT_SECONDS = 120

# ── Database ──────────────────────────────────────────────────
DB_PATH = os.getenv("DB_PATH", str(BASE_DIR / "data" / "xauusd.db"))

# ── Scheduling ────────────────────────────────────────────────
BOT1_INTERVAL_HOURS = 4
BOT2_INTERVAL_HOURS = 1
STRATEGY_CANDLE_WINDOW = 50
STRATEGY_NEWS_DAYS = 7

# ── Analysis thresholds ──────────────────────────────────────
SWING_LOOKBACK = 5          # candles on each side for swing detection
EQUAL_LEVEL_TOLERANCE = 0.5  # USD tolerance for equal highs/lows
FVG_MIN_GAP_PIPS = 2.0      # minimum gap size to qualify as FVG
IMPULSIVE_BODY_RATIO = 0.65  # body/range ratio threshold for impulsive candle
