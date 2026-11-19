"""Bounded official Google Trends RSS ingestion; no scraping or user data sent."""
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import re
import time
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

import httpx

FEED = "https://trends.google.com/trending/rss?geo=PH"
INTERVAL = 600
MAX_BYTES = 512 * 1024
NS = {"ht": "https://trends.google.com/trending/rss"}


def parse_feed(content):
    if len(content) > MAX_BYTES or b"\x00" in content or re.search(br"<!\s*(DOCTYPE|ENTITY)", content, re.I):
        raise ValueError("Unsafe or oversized trend feed")
    root = ET.fromstring(content)
    if root.tag != "rss":
        raise ValueError("Expected RSS")
    topics, seen = [], set()
    for item in root.findall("./channel/item")[:50]:
        title = (item.findtext("title") or "").strip()[:160]
        if not title or title.casefold() in seen:
            continue
        seen.add(title.casefold())
        try:
            published = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError):
            published = None
        topics.append({"id": "google-" + hashlib.sha256(title.casefold().encode()).hexdigest()[:16],
                       "title": title, "published_at": published,
                       "search_volume": (item.findtext("ht:approx_traffic", "", NS))[:30],
                       "url": "https://trends.google.com/trends/explore?" + urlencode({"geo": "PH", "q": title, "date": "now 1-d"}),
                       "source": "Google Trends RSS", "signal": "search_interest"})
    return topics


class TrendService:
    def __init__(self, client, interval=INTERVAL):
        self.client, self.interval = client, interval
        self.lock = asyncio.Lock()
        self.topics, self.fetched_at, self.last_success = [], None, None
        self.last_attempt = None
        self.error = None

    async def refresh(self):
        async with self.lock:
            if self.last_attempt is not None and time.monotonic() - self.last_attempt < self.interval:
                return
            self.last_attempt = time.monotonic()
            try:
                async with self.client.stream("GET", FEED, headers={"Accept": "application/rss+xml", "User-Agent": "ReachLab/1.4 (Google Trends RSS reader)"}) as response:
                    response.raise_for_status()
                    content = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=16384):
                        content.extend(chunk)
                        if len(content) > MAX_BYTES:
                            raise ValueError("Oversized trend response")
                self.topics = parse_feed(bytes(content))
                self.fetched_at = datetime.now(timezone.utc).isoformat()
                self.last_success = time.monotonic()
                self.error = None
            except (httpx.HTTPError, ValueError, ET.ParseError):
                self.error = "Google Trends could not be refreshed. Retrying at the next scheduled update."

    async def run(self):
        while True:
            await self.refresh()
            await asyncio.sleep(self.interval)

    def snapshot(self):
        stale = self.error is not None or self.last_success is None or time.monotonic() - self.last_success > self.interval * 2
        return {"market": "PH", "source": "Google Trends RSS", "source_url": FEED,
                "status": "stale" if self.fetched_at and stale else "unavailable" if stale else "fresh",
                "fetched_at": self.fetched_at, "refresh_interval_seconds": self.interval,
                "message": self.error, "topics": deepcopy(self.topics),
                "scope": "Philippine Google search interest; not TikTok popularity, purchase intent or proof of an effective creative technique.",
                "tiktok": {"status": "requires_approved_access", "url": "https://ads.tiktok.com/business/creativecenter/",
                           "message": "Browse TikTok Creative Center for current hashtags, sounds and styles. Automated TikTok Discovery access requires an approved Business API integration; Login Kit does not grant it."}}

    def attach(self, analytics):
        snapshot = self.snapshot()
        if snapshot["status"] != "fresh":
            analytics["trend_context"] = {"status": snapshot["status"], "topics": [], "market": "PH"}
            return
        market = analytics.get("commerce_context", {}).get("market", "PH")
        if market != "PH":
            analytics["trend_context"] = {"status": "market_unavailable", "topics": [], "market": market}
            return
        analytics["trend_context"] = {key: snapshot[key] for key in ("status", "market", "source", "source_url", "topics", "scope")}
        for topic in snapshot["topics"]:
            analytics["facts"][topic["id"]] = f"Google Trends PH search topic: {topic['title']}; started {topic['published_at'] or 'unknown'}. Search interest only, not TikTok or creative-effectiveness evidence."


def stable_review_analytics(analytics):
    """Live refreshes must not invalidate a previously paid review reservation."""
    if not analytics or "trend_context" not in analytics:
        return analytics
    clean = {key: value for key, value in analytics.items() if key != "trend_context"}
    clean["facts"] = {key: value for key, value in analytics["facts"].items() if not key.startswith("google-")}
    return clean
