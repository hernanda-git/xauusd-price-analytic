"""Bot 2: Gold News & Macro Bot -- RSS polling, LLM classification, daily digests."""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime, timezone

from bots.base import BaseBot
from clients.rss_client import fetch_all_feeds, RSSEntry
from clients.llm_client import generate, is_available
from core.database import get_connection
from core.models import NewsItem, DailyDigest

logger = logging.getLogger(__name__)

CLASSIFICATION_SYSTEM = (
    "You are a gold market analyst. For each news headline and summary, "
    "respond with EXACTLY one JSON object (no extra text) containing:\n"
    '  "category": one of "macro", "geopolitical", "monetary", "commodity"\n'
    '  "gold_bias": one of "bullish", "bearish", "neutral"\n'
    '  "expected_impact": one of "low", "medium", "high"\n'
    "Base your assessment on how the news affects XAU/USD spot gold price."
)

DIGEST_SYSTEM = (
    "You are a gold market analyst. Given the following news items for a single day, "
    "produce a JSON object with:\n"
    '  "aggregate_bias": "bullish" or "bearish" or "neutral"\n'
    '  "key_drivers": a JSON array of concise driver strings\n'
    '  "usd_correlation_notes": a brief note on USD/yield correlation\n'
    "Respond with ONLY the JSON object, no other text."
)


class NewsBot(BaseBot):
    name = "news_macro"

    def run_cycle(self, full_init: bool = False) -> bool:
        entries = fetch_all_feeds()
        if not entries:
            logger.warning("No RSS entries fetched")
            return False

        llm_ok = is_available()
        if not llm_ok:
            logger.warning("Ollama unavailable; storing news without classification")

        conn = get_connection()
        last_date = self.state.get("last_processed_date")
        new_items = 0

        for entry in entries:
            pub_date = entry.published or datetime.now(timezone.utc)
            date_str = pub_date.strftime("%Y-%m-%d")
            time_str = pub_date.strftime("%H:%M:%S")

            if not full_init and last_date and date_str < last_date:
                continue

            item = NewsItem(
                date=date_str,
                time=time_str,
                headline=entry.title,
                summary=entry.summary,
                source_url=entry.link,
            )

            if llm_ok:
                item = self._classify(item)

            try:
                conn.execute(
                    """
                    INSERT INTO news_items
                        (date, time, headline, summary, category, gold_bias,
                         expected_impact, source_url)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    item.to_row(),
                )
                new_items += 1
            except Exception:
                pass  # duplicate headline+date, skip

        conn.commit()
        logger.info("Stored %d new news items", new_items)

        if new_items > 0:
            self._build_daily_digests(conn, llm_ok)

        dates = [
            (e.published or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
            for e in entries
        ]
        if dates:
            self.save_state(last_processed_date=max(dates))

        return new_items > 0

    def _classify(self, item: NewsItem) -> NewsItem:
        prompt = (
            f"Headline: {item.headline}\n"
            f"Summary: {item.summary}\n"
        )
        raw = generate(prompt, system=CLASSIFICATION_SYSTEM, temperature=0.1)
        try:
            data = json.loads(raw)
            item.category = data.get("category", "macro")
            item.gold_bias = data.get("gold_bias", "neutral")
            item.expected_impact = data.get("expected_impact", "low")
        except (json.JSONDecodeError, TypeError):
            logger.warning("LLM classification parse failed: %s", raw[:200])
        return item

    def _build_daily_digests(self, conn, llm_ok: bool) -> None:
        rows = conn.execute(
            "SELECT DISTINCT date FROM news_items ORDER BY date"
        ).fetchall()

        for row in rows:
            date = row["date"]
            items = conn.execute(
                "SELECT headline, summary, category, gold_bias, expected_impact "
                "FROM news_items WHERE date = ?",
                (date,),
            ).fetchall()

            if not items:
                continue

            if llm_ok:
                digest = self._generate_digest(date, items)
            else:
                digest = self._simple_digest(date, items)

            conn.execute(
                """
                INSERT INTO daily_digests
                    (date, aggregate_bias, key_drivers, usd_correlation_notes)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(date) DO UPDATE SET
                    aggregate_bias=excluded.aggregate_bias,
                    key_drivers=excluded.key_drivers,
                    usd_correlation_notes=excluded.usd_correlation_notes
                """,
                digest.to_row(),
            )
        conn.commit()

    def _generate_digest(self, date: str, items) -> DailyDigest:
        items_text = "\n".join(
            f"- [{r['gold_bias']}] {r['headline']}: {r['summary'][:150]}"
            for r in items
        )
        prompt = f"Date: {date}\nNews items:\n{items_text}"
        raw = generate(prompt, system=DIGEST_SYSTEM, temperature=0.2)

        try:
            data = json.loads(raw)
            return DailyDigest(
                date=date,
                aggregate_bias=data.get("aggregate_bias", "neutral"),
                key_drivers=data.get("key_drivers", []),
                usd_correlation_notes=data.get("usd_correlation_notes", ""),
            )
        except (json.JSONDecodeError, TypeError):
            logger.warning("Digest parse failed for %s", date)
            return self._simple_digest(date, items)

    @staticmethod
    def _simple_digest(date: str, items) -> DailyDigest:
        """Fallback digest without LLM -- majority vote on bias."""
        bias_counts = defaultdict(int)
        drivers = []
        for r in items:
            bias_counts[r["gold_bias"]] += 1
            if r["expected_impact"] in ("medium", "high"):
                drivers.append(r["headline"])

        aggregate = max(bias_counts, key=bias_counts.get) if bias_counts else "neutral"
        return DailyDigest(
            date=date,
            aggregate_bias=aggregate,
            key_drivers=drivers[:5],
            usd_correlation_notes="",
        )
