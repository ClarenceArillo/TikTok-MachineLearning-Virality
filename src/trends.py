"""Refresh first-party trend sources and match them to creator briefs locally."""
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import re
import time
import unicodedata
from urllib.parse import quote, urlencode
import xml.etree.ElementTree as ET

import httpx

GOOGLE_RSS = "https://trends.google.com/trending/rss"
FEED = GOOGLE_RSS + "?geo=PH"
TIKTOK_DISCOVERY = "https://business-api.tiktok.com/open_api/v1.3/discovery/trending_list/"
CREATIVE_CENTER = "https://ads.tiktok.com/business/creativecenter/"
REGIONS = ("PH", "TW")
INTERVAL = 600
MAX_BYTES = 512 * 1024
NS = {"ht": "https://trends.google.com/trending/rss"}
MATCH_STOP_WORDS = set("this that with about latest today trending trend tiktok video here what your more new now for how and the mga yung para isang ang nang".split())


def traffic_floor(text):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([kmb萬億万亿]?)\s*\+?", unicodedata.normalize("NFKC", text).casefold().replace(",", "").strip())
    if match is None:
        return None
    value, unit = match.groups()
    return int(float(value) * {"": 1, "k": 1000, "m": 10**6, "b": 10**9, "萬": 10**4, "万": 10**4, "億": 10**8, "亿": 10**8}[unit])


def parse_feed(content, market="PH"):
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
        volume = item.findtext("ht:approx_traffic", "", NS)[:30]
        topics.append({"id": "google-" + hashlib.sha256(f"{market}:{title.casefold()}".encode()).hexdigest()[:16],
                       "title": title, "published_at": published,
                       "search_volume": volume, "volume_floor": traffic_floor(volume),
                       "url": "https://trends.google.com/trends/explore?" + urlencode({"geo": market, "q": title, "date": "now 1-d"}),
                       "source": "Google Trends RSS", "signal": "search_interest"})
    return topics


def parse_tiktok(content, market):
    response = json.loads(content)
    data = response.get("data") if isinstance(response, dict) and response.get("code") == 0 else None
    records = data.get("list") if isinstance(data, dict) else None
    if not isinstance(records, list):
        raise ValueError("TikTok did not return a hashtag list")
    topics, seen = [], set()
    for rank, item in enumerate(records[:50], 1):
        name = item.get("hashtag_name") if isinstance(item, dict) else None
        if not isinstance(name, str):
            continue
        name = name.strip().lstrip("#")[:100]
        if not name or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        topics.append({"id": "tiktok-" + hashlib.sha256(f"{market}:{name.casefold()}".encode()).hexdigest()[:16],
                       "title": "#" + name, "published_at": None, "source_rank": rank, "window_days": 7,
                       "url": "https://www.tiktok.com/tag/" + quote(name, safe=""),
                       "source": "TikTok Business Discovery", "signal": "tiktok_hashtag"})
    if records and not topics:
        raise ValueError("TikTok hashtag entries did not contain names")
    return topics


class TrendService:
    def __init__(self, client, interval=INTERVAL, *, market="PH", advertiser_id="", token=""):
        self.client, self.interval = client, interval
        self.market = market
        self.tiktok_enabled = bool(advertiser_id and token)
        self.url = TIKTOK_DISCOVERY if self.tiktok_enabled else GOOGLE_RSS + "?" + urlencode({"geo": market})
        self.source = "TikTok Business Discovery" if self.tiktok_enabled else "Google Trends RSS"
        self.params = {"advertiser_id": advertiser_id, "discovery_type": "HASHTAG", "country_code": market,
                       "category_name": "ALL", "date_range": "7DAY"} if self.tiktok_enabled else None
        self.headers = {"Access-Token": token, "Accept": "application/json"} if self.tiktok_enabled else {
            "Accept": "application/rss+xml", "User-Agent": "ReachLab/1.5 (Google Trends RSS reader)"}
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
                async with self.client.stream("GET", self.url, params=self.params, headers=self.headers) as response:
                    response.raise_for_status()
                    content = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=16384):
                        content.extend(chunk)
                        if len(content) > MAX_BYTES:
                            raise ValueError("Oversized trend response")
                parsed = (parse_tiktok if self.tiktok_enabled else parse_feed)(bytes(content), self.market)
                fetched_at = datetime.now(timezone.utc).isoformat()
                prior = {topic["id"]: topic for topic in self.topics}
                for topic in parsed:
                    value = topic.get("volume_floor")
                    observations = prior.get(topic["id"], {}).get("observations", [])
                    if value is not None:
                        observations = [*observations[-17:], {"fetched_at": fetched_at, "volume_floor": value}]
                        previous = observations[-2]["volume_floor"] if len(observations) > 1 else None
                        topic["volume_change"] = ("first_seen" if previous is None else
                                                  "higher" if value > previous else "lower" if value < previous else "same")
                        topic["observations"] = observations
                self.topics, self.fetched_at = parsed, fetched_at
                self.last_success = time.monotonic()
                self.error = None
            except (httpx.HTTPError, ValueError, ET.ParseError):
                self.error = f"{self.source} could not be refreshed. The server will try again at the next update."

    async def run(self):
        while True:
            await self.refresh()
            await asyncio.sleep(self.interval)

    def snapshot(self):
        stale = self.error is not None or self.last_success is None or time.monotonic() - self.last_success > self.interval * 2
        return {"market": self.market, "source": self.source, "source_url": CREATIVE_CENTER if self.tiktok_enabled else self.url,
                "status": "stale" if self.fetched_at and stale else "unavailable" if stale else "fresh",
                "fetched_at": self.fetched_at, "refresh_interval_seconds": self.interval,
                "message": self.error, "topics": deepcopy(self.topics),
                "scope": "TikTok hashtag rankings over seven days." if self.tiktok_enabled else "Google Search interest and approximate volume buckets."}

    def attach(self, analytics):
        market = analytics.get("market", analytics.get("commerce_context", {}).get("market", "PH"))
        snapshot = self.snapshot() if market == self.market else {"market": market, "status": "market_unavailable", "topics": []}
        attach_topics(analytics, snapshot, "")


class TrendHub:
    def __init__(self, client, *, advertiser_id="", token=""):
        self.google = {market: TrendService(client, market=market) for market in REGIONS}
        self.tiktok = {market: TrendService(client, market=market, advertiser_id=advertiser_id, token=token)
                       for market in REGIONS} if advertiser_id and token else {}

    async def run(self):
        await asyncio.gather(*(feed.run() for feed in [*self.google.values(), *self.tiktok.values()]))

    def snapshot(self, market="PH"):
        if market not in self.google:
            return {"market": market, "status": "market_unavailable", "topics": [], "feeds": []}
        google = self.google[market].snapshot()
        tiktok = self.tiktok[market].snapshot() if market in self.tiktok else {
            "source": "TikTok Business Discovery", "status": "requires_approved_access", "source_url": CREATIVE_CENTER,
            "topics": [], "message": "Connect an approved TikTok for Business advertiser to live hashtag rankings.",
            "fetched_at": None,
        }
        topics = [{**topic, "status": feed["status"], "fetched_at": feed["fetched_at"]}
                  for feed in (google, tiktok) for topic in feed["topics"]]
        return {**google, "topics": topics,
                "feeds": [{key: value for key, value in feed.items() if key != "topics"} for feed in (google, tiktok)],
                "tiktok": {"status": tiktok["status"], "url": CREATIVE_CENTER, "message": tiktok["message"]}}

    def attach(self, analytics, caption="", selected_topic=None):
        attach_topics(analytics, self.snapshot(analytics["market"]), caption, selected_topic)


def match_terms(text):
    text = unicodedata.normalize("NFKC", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)).casefold()
    words = set(re.findall(r"[^\W\d_]{3,}", text)) - MATCH_STOP_WORDS
    for word in re.findall(r"[\u3400-\u9fff]{2,}", text):
        words.update(word[index:index + 2] for index in range(len(word) - 1))
    return words


def attach_topics(analytics, snapshot, caption, selected_topic=None):
    market = snapshot["market"]
    brief = analytics.get("commerce_context", {})
    subject = match_terms(" ".join([caption, *(brief.get(key, "") for key in ("product_name", "category", "benefit"))]))
    audience = match_terms(analytics.get("audience", ""))
    now = datetime.now(timezone.utc)
    ranked = []
    for topic in snapshot["topics"]:
        if topic.get("status", snapshot["status"]) != "fresh":
            continue
        if topic["signal"] == "search_interest" and (not topic["published_at"] or
                not now - timedelta(hours=48) <= datetime.fromisoformat(topic["published_at"]) <= now + timedelta(minutes=15)):
            continue
        words = match_terms(topic["title"])
        overlap = words & subject
        audience_overlap = words & audience
        chosen = topic["id"] == selected_topic
        if chosen or overlap or len(audience_overlap) >= 2:
            match = "creator_selected" if chosen else "topic_overlap" if overlap else "audience_overlap"
            ranked.append((int(chosen), len(overlap), len(audience_overlap), topic, match))
    ranked.sort(key=lambda record: record[:3], reverse=True)
    topics = [{**{key: value for key, value in topic.items() if key != "observations"}, "match": match}
              for _, _, _, topic, match in ranked[:5]]
    feeds = snapshot.get("feeds", [snapshot])
    status = "fresh" if any(feed["status"] == "fresh" for feed in feeds) else snapshot["status"]
    analytics["trend_context"] = {"status": status, "market": market, "topics": topics}
    for topic in topics:
        signal = (f"Google Search topic, reported volume bucket {topic['search_volume'] or 'unknown'}, started {topic['published_at']}."
                  if topic["signal"] == "search_interest" else "TikTok Business seven-day hashtag ranking.")
        analytics["facts"][topic["id"]] = f"{market} · {topic['title']}. {signal}"


def stable_review_analytics(analytics):
    """Live refreshes must not invalidate a previously paid review reservation."""
    if not analytics or "trend_context" not in analytics:
        return analytics
    clean = {key: value for key, value in analytics.items() if key != "trend_context"}
    clean["facts"] = {key: value for key, value in analytics["facts"].items() if not key.startswith(("google-", "tiktok-"))}
    measurements = clean.get("measurements", {})
    if "reach" in measurements and "growth" not in measurements:
        reach = {key: value for key, value in measurements["reach"].items() if key != "age_days"}
        clean["measurements"] = {**measurements, "reach": reach}
    return clean
