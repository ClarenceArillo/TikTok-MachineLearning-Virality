import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
import time
import unittest
import httpx
from src.trends import TrendHub, TrendService, parse_feed, stable_review_analytics, MAX_BYTES
from src.creator_coach import coach_context, validate_coaching

FEED = b'''<rss xmlns:ht="https://trends.google.com/trending/rss"><channel><item><title>Lunch recipes</title><pubDate>Thu, 19 Nov 2026 00:10:00 -0800</pubDate><ht:approx_traffic>100+</ht:approx_traffic></item><item><title>Lunch recipes</title></item></channel></rss>'''


class TrendTests(unittest.IsolatedAsyncioTestCase):
    async def test_refresh_is_bounded_and_coalesces_concurrent_visitors(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(200, content=FEED)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = TrendService(client)
            await asyncio.gather(*(service.refresh() for _ in range(10)))
            self.assertEqual(len(calls), 1)
            self.assertEqual(str(calls[0].url), 'https://trends.google.com/trending/rss?geo=PH')
            snapshot = service.snapshot()
            self.assertEqual(snapshot['status'], 'fresh')
            self.assertEqual(len(snapshot['topics']), 1)
            snapshot['topics'].clear()
            self.assertEqual(len(service.snapshot()['topics']), 1)

    async def test_failure_retains_stale_topics_but_excludes_them_from_ai(self):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(429))) as client:
            service = TrendService(client)
            service.topics = parse_feed(FEED)
            service.fetched_at = '2026-11-19T08:00:00+00:00'
            service.last_success = time.monotonic()
            await service.refresh()
            self.assertEqual(service.snapshot()['status'], 'stale')
            analytics = {'facts': {}}
            service.attach(analytics)
            self.assertEqual(analytics['trend_context']['topics'], [])
            self.assertFalse(analytics['facts'])

    async def test_redirect_is_not_accepted_as_feed(self):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(302, headers={'Location':'http://127.0.0.1/secret'}))) as client:
            service = TrendService(client)
            await service.refresh()
            self.assertEqual(service.snapshot()['status'], 'unavailable')

    async def test_market_and_source_feeds_supply_only_recent_relevant_topics(self):
        now = datetime.now(timezone.utc)
        recent = format_datetime(now - timedelta(minutes=15)).encode()
        old = format_datetime(now - timedelta(days=3)).encode()
        rss = (b'<rss xmlns:ht="https://trends.google.com/trending/rss"><channel>'
               b'<item><title>Lunch recipes</title><pubDate>' + recent + b'</pubDate><ht:approx_traffic>100+</ht:approx_traffic></item>'
               b'<item><title>Lunch news</title><pubDate>' + old + b'</pubDate></item>'
               b'<item><title>Election news</title><pubDate>' + recent + b'</pubDate></item></channel></rss>')
        calls = []

        def handle(request):
            calls.append(request)
            if request.url.host == "trends.google.com":
                return httpx.Response(200, content=rss)
            return httpx.Response(200, json={"code": 0, "data": {"list": [{"hashtag_name": "LunchIdeas"}]}})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            hub = TrendHub(client, advertiser_id="1234", token="fixture-token")
            await asyncio.gather(hub.google["TW"].refresh(), hub.tiktok["TW"].refresh())
            self.assertEqual({call.url.host for call in calls}, {"trends.google.com", "business-api.tiktok.com"})
            google = next(call for call in calls if call.url.host == "trends.google.com")
            tiktok = next(call for call in calls if call.url.host == "business-api.tiktok.com")
            self.assertEqual(google.url.params["geo"], "TW")
            self.assertNotIn("Access-Token", google.headers)
            self.assertEqual(tiktok.url.params["country_code"], "TW")
            self.assertEqual(tiktok.headers["Access-Token"], "fixture-token")
            analytics = {"market": "TW", "facts": {}}
            hub.attach(analytics, "An easy lunch for work")
            self.assertEqual({topic["title"] for topic in analytics["trend_context"]["topics"]}, {"Lunch recipes", "#LunchIdeas"})
            self.assertFalse(hub.snapshot("PH")["topics"])
            self.assertEqual(stable_review_analytics(analytics), {"market": "TW", "facts": {}})

    async def test_bucket_change_is_based_on_successive_feed_readings(self):
        readings = iter([FEED, FEED.replace(b"100+", b"200+")])
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=next(readings)))) as client:
            service = TrendService(client)
            await service.refresh()
            self.assertEqual(service.snapshot()["topics"][0]["volume_change"], "first_seen")
            service.last_attempt -= service.interval
            await service.refresh()
            topic = service.snapshot()["topics"][0]
            self.assertEqual(topic["volume_change"], "higher")
            self.assertEqual([point["volume_floor"] for point in topic["observations"]], [100, 200])

    def test_xml_entities_oversize_and_html_are_rejected(self):
        for content in (b'<!DOCTYPE rss [<!ENTITY x "test">]><rss/>', '<!DOCTYPE rss><rss/>'.encode('utf-16'), b'x'*(MAX_BYTES+1), b'<html/>'):
            with self.assertRaises(ValueError):
                parse_feed(content)

    def test_trend_updates_do_not_change_paid_review_identity(self):
        base = {'facts': {'views': '200 views'}, 'mode':'published', 'goal':'reach'}
        enriched = deepcopy(base)
        enriched['facts']['google-123'] = 'External topic'
        enriched['trend_context'] = {'topics': [{'id':'google-123'}]}
        self.assertEqual(stable_review_analytics(enriched), base)
        self.assertIn('google-123', enriched['facts'])

    def test_market_mismatch_has_no_ph_topics(self):
        service = TrendService(None)
        service.last_success = time.monotonic()
        service.topics = parse_feed(FEED)
        analytics = {'facts': {}, 'commerce_context': {'market':'TW'}}
        service.attach(analytics)
        self.assertEqual(analytics['trend_context']['status'], 'market_unavailable')
        self.assertEqual(analytics['facts'], {})

    def test_cited_trends_are_in_provider_context_and_rendered_sources(self):
        topic = parse_feed(FEED)[0]
        analytics = {'mode':'published', 'facts': {'views':'200 views', topic['id']:'Search interest'}, 'goal':'reach', 'trend_context':{'topics':[topic]}}
        self.assertEqual(json.loads(coach_context(analytics, 'Lunch'))['trend_context']['topics'][0]['id'], topic['id'])
        result = {'headline':'Try a relevant topic', 'summary':'An experiment.', 'strengths':[], 'priorities':[{'title':'Test a recipe opening','why':'Fits lunch','action':'Show the recipe','evidence':'Search interest','evidence_ids':['views',topic['id']],'confidence':'suggested'}], 'next_test':{'change':'Opening','watch':'Saves','success_signal':'Compare rates'}, 'limitations':[]}
        coaching = validate_coaching(json.dumps(result), analytics)
        self.assertEqual(coaching['priorities'][0]['sources'][0]['url'], topic['url'])
        result['priorities'][0]['evidence_ids'] = ['google-invented']
        with self.assertRaises(ValueError):
            validate_coaching(json.dumps(result), analytics)
