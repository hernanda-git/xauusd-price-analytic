"""RSS feed fetcher and parser."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import feedparser
from email.utils import parsedate_to_datetime

from config.settings import RSS_FEEDS

logger = logging.getLogger(__name__)


@dataclass
class RSSEntry:
    title: str
    summary: str
    published: Optional[datetime]
    link: str
    source_name: str


def fetch_all_feeds() -> list[RSSEntry]:
    """Fetch entries from all configured RSS feeds."""
    entries: list[RSSEntry] = []
    for feed_cfg in RSS_FEEDS:
        try:
            feed_entries = fetch_feed(feed_cfg["url"], feed_cfg["name"])
            entries.extend(feed_entries)
            logger.info("Fetched %d entries from %s", len(feed_entries), feed_cfg["name"])
        except Exception:
            logger.exception("Failed to fetch %s", feed_cfg["name"])
    return entries


def fetch_feed(url: str, source_name: str) -> list[RSSEntry]:
    """Parse a single RSS feed URL."""
    parsed = feedparser.parse(url)
    entries: list[RSSEntry] = []

    for entry in parsed.entries:
        published = _parse_date(entry)
        summary = entry.get("summary", "") or entry.get("description", "")
        # Strip HTML tags for a cleaner summary
        summary = _strip_html(summary)
        if len(summary) > 500:
            summary = summary[:500] + "..."

        entries.append(RSSEntry(
            title=entry.get("title", ""),
            summary=summary,
            published=published,
            link=entry.get("link", ""),
            source_name=source_name,
        ))

    return entries


def _parse_date(entry) -> Optional[datetime]:
    """Try multiple date fields to extract a datetime."""
    for field_name in ("published", "updated", "created"):
        raw = entry.get(field_name)
        if raw:
            try:
                return parsedate_to_datetime(raw)
            except Exception:
                pass
        parsed_field = entry.get(f"{field_name}_parsed")
        if parsed_field:
            try:
                from time import mktime
                return datetime.utcfromtimestamp(mktime(parsed_field))
            except Exception:
                pass
    return None


def _strip_html(text: str) -> str:
    """Minimal HTML tag stripping."""
    import re
    clean = re.sub(r"<[^>]+>", "", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean
