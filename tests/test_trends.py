import asyncio
from copy import deepcopy
import json
import time
import unittest
import httpx
from src.trends import TrendService, parse_feed, stable_review_analytics, MAX_BYTES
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
