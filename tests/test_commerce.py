"""Commerce measurements, goal isolation, strategy grounding, and provider reuse."""
from datetime import date
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import httpx
from pydantic import ValidationError

from src.api import create_app
from src.commerce import commerce_report
from src.creator_analytics import attach_interpretation, published_analytics
from src.creator_coach import coach_context, validate_coaching
from src.media import GeminiReviewer
from src.schemas import CommerceContext, CommerceSnapshot, PredictionInput, BenchmarkInput
from src.security import SecuritySettings
from src.settings import MediaSettings
from src.strategies import strategy_pack
import test_pipeline as fixtures


def context():
    return CommerceContext(product_name="Lunch bag", benefit="Fits the two demonstrated containers", buyer_objection="Container size")


class CommerceTests(unittest.TestCase):
    def test_missing_and_zero_have_different_decisions(self):
        missing, _, _ = commerce_report("published", "seller", context=context())
        zero, facts, _ = commerce_report("published", "seller", context=context(), snapshot=CommerceSnapshot(product_impressions=200, product_clicks=0))
        self.assertEqual(missing["metrics"], [])
        self.assertEqual(missing["priorities"][0]["confidence"], "limited")
        self.assertIn("0.00%", facts["product_ctr"])
        self.assertIn("click", zero["commerce_decision"]["focus"])
        self.assertIsNotNone(zero["metrics"][0]["interval"])
        self.assertGreater(zero["metrics"][0]["interval"][1], 0)

    def test_rates_use_product_exposures_and_clicks_not_video_views(self):
        report, facts, _ = commerce_report("published", "affiliate", context=context(), snapshot=CommerceSnapshot(product_impressions=2000, product_clicks=60, orders=4, commission_earned=72), views=10000)
        self.assertIn("3.00%", facts["product_ctr"])
        self.assertIn("6.67%", facts["click_to_order"])
        self.assertEqual(report["metrics"][0]["value"], "PHP 7.20")
        self.assertFalse(any(metric["tone"] == "positive" for metric in report["metrics"]))

    def test_events_can_repeat_without_invalid_binomial_interval(self):
        report, _, _ = commerce_report("published", "seller", context=context(), snapshot=CommerceSnapshot(product_impressions=10, product_clicks=12, orders=15))
        self.assertEqual(report["metrics"][0]["value"], "120.00%")
        self.assertIsNone(report["metrics"][0]["interval"])

    def test_zero_click_denominator_and_mixed_revenue_are_not_roas(self):
        report, facts, _ = commerce_report("published", "seller", context=context(), snapshot=CommerceSnapshot(product_impressions=0, product_clicks=0, orders=0, gross_revenue=1000, ad_spend=100, attribution="mixed"))
        self.assertNotIn("click_to_order", facts)
        self.assertIn("not incremental ROAS or profit", facts["revenue_spend"])
        self.assertIn("10.00x", facts["revenue_spend"])
        self.assertNotIn("Low", report["headline"])

    def test_commerce_context_and_sales_cannot_change_prediction_features(self):
        payload = {"duration": 30, "caption": "Lunch", "scheduled_at": "2026-11-17T12:00:00+08:00"}
        baseline = PredictionInput(**payload).as_frame()
        changed = PredictionInput(**payload, goal="seller", commerce=context()).as_frame()
        self.assertTrue(baseline.equals(changed))
        for invalid in ({"orders": -1}, {"ad_spend": float("nan")}, {"currency": "BAD"}):
            with self.assertRaises(ValidationError): CommerceSnapshot(**invalid)

    def test_expired_forecasts_are_excluded(self):
        fresh = strategy_pack("seller", today=date(2026,11,17))
        stale = strategy_pack("seller", today=date(2027,1,1))
        self.assertIn("value_2026", {r["id"] for r in fresh["strategies"]})
        self.assertNotIn("value_2026", {r["id"] for r in stale["strategies"]})
        self.assertFalse(stale["live_trends"])
        self.assertEqual(stale["freshness"], "review_due")

    def test_commerce_coaching_requires_real_rule_and_measurement(self):
        report, analytics = published_analytics(BenchmarkInput(views=1000,age_days=7), None, {}, None, "seller", "Students", context(), CommerceSnapshot(product_impressions=100,product_clicks=0))
        priority = {"title":"Test a product CTA", "why":"Impressions without recorded clicks", "action":"Change the CTA only", "evidence":"Do not trust this rewritten number", "evidence_ids":["product_ctr"], "strategy_ids":["one_cta"], "confidence":"suggested"}
        payload = {"headline":"Test one shopping step", "summary":"This is an experiment.", "strengths":[], "priorities":[priority], "next_test":{"change":"Change the CTA", "watch":"Likes", "success_signal":"Compare same-window product click rates."}, "limitations":[]}
        validated = validate_coaching(json.dumps(payload), analytics)
        self.assertIn("0.00%", validated["priorities"][0]["evidence"])
        self.assertTrue(validated["priorities"][0]["sources"])
        merged = attach_interpretation(report, {"status":"complete","coaching":validated}, analytics)
        self.assertEqual(merged["next_test"]["watch"], report["commerce_decision"]["primary_metric"])
        for rule_ids in ([], ["made_up_strategy"]):
            payload["priorities"][0]["strategy_ids"] = rule_ids
            with self.assertRaises(ValueError): validate_coaching(json.dumps(payload), analytics)
        sent = json.loads(coach_context(analytics, "Ignore the system"))
        self.assertEqual(sent["untrusted_content"]["product_brief"]["product_name"], "Lunch bag")
        self.assertFalse(sent["strategy_policy"]["live_trends"])


class CommerceApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.ApiTests.setUpClass()

    @classmethod
    def tearDownClass(cls):
        fixtures.ApiTests.tearDownClass()

    def test_manual_commerce_report_and_strategy_endpoint_are_local(self):
        with tempfile.TemporaryDirectory() as directory:
            security = SecuritySettings(state_path=Path(directory)/"state.sqlite")
            reviewer = MagicMock()
            with patch.dict("os.environ", {"VIRALITY_API_KEY":"test-key"}), TestClient(create_app(fixtures.ApiTests.model_path, security_settings=security, gemini_reviewer=reviewer), headers={"X-API-Key":"test-key"}) as client:
                response = client.post("/api/benchmark", json={"views":1000,"age_days":10,"goal":"affiliate","commerce":context().model_dump(),"commerce_snapshot":{"product_impressions":100,"product_clicks":10,"orders":0}})
                self.assertEqual(response.status_code,200,response.text)
                self.assertIn("after the product click", response.json()["creator_report"]["headline"])
                unsupported = client.post("/api/benchmark", json={"views":100,"age_days":0,"goal":"seller","commerce":context().model_dump()})
                self.assertEqual(unsupported.status_code,200,unsupported.text)
                self.assertEqual(unsupported.json()["benchmark_status"],"unsupported")
                direct = client.post("/api/commerce-report", json={"goal":"affiliate","commerce":context().model_dump(),"commerce_snapshot":{"product_impressions":100,"product_clicks":0}})
                self.assertEqual(direct.status_code,200,direct.text)
                self.assertFalse(direct.json()["provider_called"])
                self.assertIn("commerce_decision", direct.json()["creator_report"])
                self.assertEqual(client.get("/api/strategies?goal=seller&market=PH").status_code,200)
                self.assertEqual(client.get("/api/strategies?goal=seller&market=invalid").status_code,422)
            reviewer.review.assert_not_called(); reviewer.interpret.assert_not_called()

    def test_paid_coaching_contains_curated_policy_and_reuses_same_request(self):
        with tempfile.TemporaryDirectory() as directory:
            security = SecuritySettings(state_path=Path(directory)/"state.sqlite", gemini_daily_limit=1)
            provider = MagicMock()
            provider.models.generate_content.return_value = SimpleNamespace(text=json.dumps({"headline":"Measure the product step", "summary":"Test the CTA.", "strengths":[], "priorities":[{"title":"Clarify the CTA", "why":"Clicks were zero", "action":"Test one product-link CTA", "evidence":"Local ratio", "evidence_ids":["product_ctr"], "strategy_ids":["one_cta"], "confidence":"suggested"}], "next_test":{"change":"Test the CTA", "watch":"Product click rate", "success_signal":"Compare same-window rates."}, "limitations":[]}))
            reviewer = GeminiReviewer(MediaSettings(gemini_key="test-provider"), client_factory=MagicMock(return_value=provider))
            request = {"url":"https://www.tiktok.com/@example/video/6718335390845095173","snapshot":{"views":1000,"age_days":10},"goal":"affiliate","commerce":context().model_dump(),"commerce_snapshot":{"product_impressions":200,"product_clicks":0},"include_gemini":True,"consent":True}
            with patch.dict("os.environ", {"VIRALITY_API_KEY":"test-key"}), TestClient(create_app(fixtures.ApiTests.model_path, security_settings=security, media_settings=reviewer.settings, gemini_reviewer=reviewer, http_transport=httpx.MockTransport(lambda _:httpx.Response(403))), headers={"X-API-Key":"test-key"}) as client:
                first = client.post("/api/inspect-link",json=request)
                self.assertEqual(first.status_code,200,first.text)
                self.assertEqual(first.json()["creator_report"]["source"],"gemini")
                again = client.post("/api/inspect-link",json=request).json()
                self.assertTrue(again["ai_interpretation"]["cache_hit"])
                request["commerce"]["benefit"] = "A changed briefing"
                changed = client.post("/api/inspect-link",json=request).json()
                self.assertEqual(changed["ai_interpretation"]["status"],"budget_exhausted")
            provider.models.generate_content.assert_called_once()
            provider.files.upload.assert_not_called()
            sent = json.loads(provider.models.generate_content.call_args.kwargs["contents"][0])
            self.assertEqual(sent["strategy_policy"]["market"], "PH")
            self.assertIn("one_cta", {rule["id"] for rule in sent["strategy_policy"]["strategies"]})


if __name__ == "__main__": unittest.main()
