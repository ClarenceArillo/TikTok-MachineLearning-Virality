"""Allowlisted TikTok URL inspection with explicit count provenance and fallbacks."""
import asyncio
import copy
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
import time
from urllib.parse import urljoin, urlsplit

import httpx


HOSTS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}
POST_PATH = re.compile(r"^/@([A-Za-z0-9_.]{1,32})/video/(\d{15,22})/?$")
SHORT_PATH = re.compile(r"^/(?:t/)?[A-Za-z0-9_-]{4,64}/?$")


def validate_tiktok_url(value):
    try:
        parts = urlsplit(value.strip())
        if parts.scheme != "https" or parts.hostname not in HOSTS or parts.port not in (None, 443) or parts.username or parts.password:
            raise ValueError()
    except (ValueError, AttributeError):
        raise ValueError("Use an HTTPS TikTok video link from tiktok.com, vm.tiktok.com, or vt.tiktok.com") from None
    match = POST_PATH.fullmatch(parts.path)
    if match:
        return f"https://www.tiktok.com/@{match[1]}/video/{match[2]}", match[2]
    if parts.hostname in {"vm.tiktok.com", "vt.tiktok.com"} and SHORT_PATH.fullmatch(parts.path):
        return f"https://{parts.hostname}{parts.path}", None
    if parts.hostname in {"www.tiktok.com", "tiktok.com"} and parts.path.startswith("/t/") and SHORT_PATH.fullmatch(parts.path):
        return f"https://www.tiktok.com{parts.path}", None
    raise ValueError("Use a TikTok video post link, or its vm.tiktok.com / vt.tiktok.com share link")


class TikTokScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = None
        self.scripts = {}

    def handle_starttag(self, tag, attrs):
        identifier = dict(attrs).get("id")
        if tag == "script" and identifier in {"__UNIVERSAL_DATA_FOR_REHYDRATION__", "SIGI_STATE"}:
            self.active = identifier
            self.scripts[identifier] = ""

    def handle_data(self, data):
        if self.active:
            self.scripts[self.active] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = None


def parse_public_video(page, video_id):
    parser = TikTokScripts()
    parser.feed(page)
    candidates = []
    for identifier, text in parser.scripts.items():
        try:
            data = json.loads(text)
            if identifier == "SIGI_STATE":
                candidates.append(data.get("ItemModule", {}).get(video_id, {}))
            else:
                candidates.append(data.get("__DEFAULT_SCOPE__", {}).get("webapp.video-detail", {}).get("itemInfo", {}).get("itemStruct", {}))
        except (ValueError, TypeError, AttributeError, RecursionError):
            continue
    return next((item for item in candidates if isinstance(item, dict) and str(item.get("id")) == video_id), {})


def count_value(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and 0 <= value <= 10**12:
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 13 and int(value) <= 10**12:
        return int(value)
    return None


class TikTokInspector:
    def __init__(self, client, token="", ttl=60):
        self.client = client
        self.token = token
        self.ttl = ttl
        self.cache = {}
        self.lock = asyncio.Lock()

    async def _read(self, url, method="GET", **kwargs):
        async with self.client.stream(method, url, **kwargs) as response:
            chunks = []
            size = 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > 4 * 1024 * 1024:
                    raise ValueError("TikTok response exceeded the inspection size limit")
                chunks.append(chunk)
            return response, b"".join(chunks).decode("utf-8", errors="replace")

    async def inspect(self, supplied, *, allow_network=True):
        url, video_id = validate_tiktok_url(supplied)
        async with self.lock:
            cached = self.cache.get(url)
            if cached and time.monotonic() - cached[0] < self.ttl:
                return copy.deepcopy(cached[1])
        if not allow_network:
            return {"url": url, "video_id": video_id, "title": "", "author": "", "counts": {}, "published_at": None, "observed_at": datetime.now(timezone.utc).isoformat(), "source": "user_supplied_link", "warnings": []}
        result = await self._inspect(url, video_id)
        async with self.lock:
            now = time.monotonic()
            self.cache = {key: value for key, value in self.cache.items() if now - value[0] < self.ttl}
            if len(self.cache) >= 128:
                self.cache.pop(next(iter(self.cache)))
            self.cache[url] = (now, copy.deepcopy(result))
        return result

    async def _inspect(self, url, video_id):
        observed = datetime.now(timezone.utc)
        result = {"url": url, "video_id": video_id, "title": "", "author": "", "counts": {}, "published_at": None, "observed_at": observed.isoformat(), "source": "unavailable", "warnings": []}
        try:
            for redirect in range(4):
                if video_id and self.token:
                    result = await self._authorized(result, video_id)
                    if result["counts"].get("views") is not None and result["published_at"]:
                        return result
                response, page = await self._read(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ReachLab/1.0)"})
                if response.status_code in {301, 302, 303, 307, 308}:
                    url, video_id = validate_tiktok_url(urljoin(url, response.headers.get("location", "")))
                    result.update(url=url, video_id=video_id)
                    continue
                if not response.is_success:
                    result["warnings"].append("TikTok did not make this public page available to the server.")
                    break
                if video_id:
                    item = parse_public_video(page, video_id)
                    if item:
                        stats = item.get("stats") or item.get("statsV2") or {}
                        result.update(
                            title=str(item.get("desc", ""))[:10000], author=str((item.get("author") or {}).get("uniqueId", ""))[:100],
                            counts={name: count_value(stats.get(raw)) for name, raw in [("views", "playCount"), ("likes", "diggCount"), ("comments", "commentCount"), ("shares", "shareCount"), ("saves", "collectCount")]},
                            source="tiktok_public_page",
                        )
                        self._publication(result, item.get("createTime"), observed)
                break
            if not video_id:
                result["warnings"].append("The short link could not be resolved; paste the full @creator/video/... link.")
            if not result["title"] and video_id:
                response, text = await self._read("https://www.tiktok.com/oembed", params={"url": result["url"]})
                if response.is_success:
                    embedded = json.loads(text)
                    result["title"] = str(embedded.get("title", ""))[:10000]
                    result["author"] = str(embedded.get("author_name", ""))[:100]
                    if result["source"] == "unavailable":
                        result["source"] = "tiktok_oembed"
        except httpx.HTTPError:
            result["warnings"].append("TikTok could not be reached within the inspection timeout.")
        except (ValueError, TypeError, AttributeError, OverflowError):
            result["warnings"].append("TikTok returned an unsupported response or an unsafe redirect; inspection stopped.")
        if result["counts"].get("views") is None or result["published_at"] is None:
            result["warnings"].append("Verified view count and publication time are unavailable. Enter a same-time snapshot to compare performance. oEmbed alone does not provide performance counts.")
        return result

    def _publication(self, result, timestamp, observed):
        try:
            published = datetime.fromtimestamp(int(timestamp), timezone.utc)
            if datetime(2000, 1, 1, tzinfo=timezone.utc) <= published <= observed:
                result["published_at"] = published.isoformat()
                result["age_days"] = (observed - published).total_seconds() / 86400
        except (ValueError, TypeError, OverflowError, OSError):
            return

    async def _authorized(self, result, video_id):
        try:
            response, text = await self._read(
                "https://open.tiktokapis.com/v2/video/query/", method="POST",
                params={"fields": "id,title,create_time,view_count,like_count,comment_count,share_count"},
                headers={"Authorization": f"Bearer {self.token}"}, json={"filters": {"video_ids": [video_id]}},
            )
            data = json.loads(text) if response.is_success else {}
            videos = data.get("data", {}).get("videos", [])
            item = next((video for video in videos if str(video.get("id")) == video_id), None)
            if item is not None:
                result.update(title=str(item.get("title", ""))[:10000], source="tiktok_display_api", counts={name: count_value(item.get(raw)) for name, raw in [("views", "view_count"), ("likes", "like_count"), ("comments", "comment_count"), ("shares", "share_count")]})
                self._publication(result, item.get("create_time"), datetime.now(timezone.utc))
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            result["warnings"].append("The connected TikTok account could not provide details for this video; trying the public page.")
        return result
