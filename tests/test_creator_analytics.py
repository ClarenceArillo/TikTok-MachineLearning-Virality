"""Creator decisions, evidence grounding, and opt-in/reuse of paid interpretation."""
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import httpx

from scripts.create_sample_video import make_sample_video
from src.api import create_app
from src.creator_analytics import attach_interpretation, draft_analytics, published_analytics
from src.creator_coach import validate_coaching
from src.media import GeminiReviewer
from src.schemas import BenchmarkInput, PublicationContext
from src.security import SecuritySettings
from src.settings import MediaSettings
import test_pipeline as fixtures


URL = "https://www.tiktok.com/@example/video/6718335390845095173"


def coaching(mode="published"):
    evidence_id = "video_content" if mode == "draft" else "shares"
    priority = {"title": "Bring the useful result forward", "why": "This is one experiment to compare.", "action": "Open with the finished result before the explanation.", "evidence": "A supplied observation.", "evidence_ids": [evidence_id], "confidence": "suggested"}
    if mode == "draft":
        priority.update(start_seconds=0, end_seconds=1)
    return {"headline": "Try a clearer opening", "summary": "Preserve the topic and test one change.", "strengths": [], "priorities": [priority], "next_test": {"change": "Show the result first", "watch": "Shares per 1,000 views", "success_signal": "Compare with a similar post at the same age."}, "limitations": ["A single result cannot establish a cause."]}


def reference_bundle():
    rates = {name: {"p25": 1, "p50": 4, "p75": 8, "p90": 15} for name in ("likes", "comments", "shares", "saves")}
    return SimpleNamespace(metadata={"run_id": "fixture", "selected_model": "content_logistic_c03", "validation_probability_quantiles": {"p25": .02, "p50": .04, "p75": .06, "p90": .1}, "creator_reference": {"age_bands": {"7-30d": {"rows": 200, "views": {"p25": 5000, "p75": 20000, "p90": 50000}, "engagement_per_1000": rates}}, "engagement_groups": {"7-30d|10k_100k": {"rows": 100, "engagement_per_1000": {"shares": {"p25": .1, "p50": .2, "p75": .3, "p90": .4}}}}}})


class CreatorAnalyticsTests(unittest.TestCase):
    def test_reach_and_response_can_point_in_different_directions(self):
        snapshot = BenchmarkInput(views=1000, age_days=10, shares=20, saves=0)
        report, _ = published_analytics(snapshot, None, {}, reference_bundle(), "shares")
        self.assertEqual(report["metrics"][0]["tone"], "attention")
        self.assertEqual(report["metrics"][1]["tone"], "positive")
        self.assertTrue(any("Shares" in text for text in report["strengths"]))
        self.assertLessEqual(len(report["priorities"]), 3)
        self.assertFalse(any("viral" in text.lower() for text in report["strengths"]))

    def test_view_size_group_is_preferred_to_broad_age_reference(self):
        report, analytics = published_analytics(BenchmarkInput(views=10000, age_days=10, shares=10), None, {}, reference_bundle(), "shares")
        self.assertEqual(report["metrics"][1]["tone"], "positive")
        self.assertIn("similar age and view count", analytics["facts"]["shares"])

    def test_missing_counts_zero_views_and_small_samples_are_not_failures(self):
        report, _ = published_analytics(BenchmarkInput(views=0, age_days=10, shares=0), None, {}, reference_bundle())
        self.assertEqual(report["metrics"][1]["value"], "—")
        self.assertEqual(report["metrics"][1]["tone"], "neutral")
        self.assertEqual(report["priorities"][0]["confidence"], "limited")
        report, analytics = published_analytics(BenchmarkInput(views=50, age_days=10), None, {}, reference_bundle())
        self.assertNotIn("shares", analytics["facts"])
        self.assertTrue(any("Add viewer response" == item["title"] for item in report["priorities"]))

    def test_tied_zero_reference_does_not_claim_strong_response(self):
        bundle = reference_bundle()
        bundle.metadata["creator_reference"]["age_bands"]["7-30d"]["engagement_per_1000"]["shares"] = {key: 0 for key in ("p25", "p50", "p75", "p90")}
        report, _ = published_analytics(BenchmarkInput(views=1000, age_days=10, shares=0), None, {}, bundle)
        self.assertEqual(report["metrics"][1]["tone"], "neutral")

    def test_plan_checks_strategy_category_and_displays_facts(self):
        snapshot = BenchmarkInput(views=10000, age_days=10, shares=12)
        _, analytics = published_analytics(snapshot, None, {}, reference_bundle())
        payload = coaching()
        item = {"action": "Show the result", "rationale": "Clarify the goal", "watch": "Completion",
                "evidence_ids": ["shares"], "strategy_ids": ["answer_curiosity"]}
        payload["creative_plan"] = {
            "hook": item, "retention": {**item, "strategy_ids": ["visible_progress"]},
            "engagement": {**item, "strategy_ids": ["useful_takeaway"]},
        }
        plan = validate_coaching(json.dumps(payload), analytics)["creative_plan"]
        self.assertEqual(plan["hook"]["evidence"], analytics["facts"]["shares"])
        self.assertTrue(plan["hook"]["sources"])
        payload["creative_plan"]["retention"]["strategy_ids"] = ["specific_reply"]
        with self.assertRaises(ValueError):
            validate_coaching(json.dumps(payload), analytics)

    def test_draft_uses_limited_historical_signal_without_a_view_forecast(self):
        publication = PublicationContext(scheduled_at="2026-11-17T00:00:00Z", goal="saves", audience="Home cooks")
        report, analytics = draft_analytics({"duration": 20, "has_audio": False, "orientation": "portrait"}, publication, {"historical_probability": .08}, reference_bundle())
        self.assertEqual(report["metrics"][0]["value"], "Stronger historical signal")
        self.assertEqual(analytics["audience"], "Home cooks")
        self.assertEqual(analytics["goal"], "saves")
        self.assertNotIn("0.08", json.dumps(report))
        self.assertEqual(len(report["metrics"]), 2)

    def test_interpreter_cannot_add_facts_metrics_or_link_timestamps(self):
        analytics = {"mode": "published", "facts": {"shares": "Shares: 10; 1 per 1,000 views."}, "goal": "reach"}
        payload = coaching()
        validated = validate_coaching(json.dumps(payload), analytics)
        self.assertEqual(validated["priorities"][0]["evidence"], analytics["facts"]["shares"])
        for replacement in [{"evidence_ids": ["retention"]}, {"start_seconds": 0, "end_seconds": 1}]:
            invalid = coaching()
            invalid["priorities"][0].update(replacement)
            with self.assertRaises(ValueError):
                validate_coaching(json.dumps(invalid), analytics)
        payload["metrics"] = [{"views": 999999}]
        with self.assertRaises(ValueError):
            validate_coaching(json.dumps(payload), analytics)
        merged = attach_interpretation({"metrics": ["server value"], "caution": "server scope"}, {"status": "complete", "coaching": {**validated, "metrics": ["fabricated"]}}, analytics)
        self.assertEqual(merged["metrics"], ["server value"])
        self.assertEqual(merged["caution"], "server scope")

    def test_uploaded_video_advice_requires_valid_evidence_and_times(self):
        analytics = {"mode": "draft", "facts": {"video_content": "Uploaded clip"}, "goal": "reach"}
        self.assertTrue(validate_coaching(json.dumps(coaching("draft")), analytics, duration=3))
        with self.assertRaises(ValueError):
            validate_coaching(json.dumps(coaching("draft")), analytics, duration=.5)


class CreatorWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.ApiTests.setUpClass()
        cls.temporary = tempfile.TemporaryDirectory()
        cls.clip = make_sample_video(Path(cls.temporary.name) / "clip.mp4").read_bytes()

    @classmethod
    def tearDownClass(cls):
        fixtures.ApiTests.tearDownClass()
        cls.temporary.cleanup()

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.security = SecuritySettings(state_path=Path(self.directory.name) / "security.sqlite3", gemini_daily_limit=1)
        self.environment = patch.dict("os.environ", {"VIRALITY_API_KEY": "server-test-key"})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.provider = MagicMock()
        self.provider.files.upload.return_value = SimpleNamespace(name="files/clip", state=SimpleNamespace(name="ACTIVE"))

    def client(self):
        reviewer = GeminiReviewer(MediaSettings(gemini_key="provider-test-key"), client_factory=MagicMock(return_value=self.provider))
        return TestClient(create_app(fixtures.ApiTests.model_path, media_settings=reviewer.settings, gemini_reviewer=reviewer, security_settings=self.security, http_transport=httpx.MockTransport(lambda _: httpx.Response(403))), headers={"X-API-Key": "server-test-key"})

    def test_published_interpretation_reuses_across_restart_without_upload(self):
        self.provider.models.generate_content.return_value = SimpleNamespace(text=json.dumps(coaching()))
        payload = {"url": URL, "snapshot": {"views": 10000, "age_days": 10, "shares": 10}, "goal": "shares", "audience": "New home cooks", "include_gemini": True, "consent": True}
        with self.client() as client:
            first = client.post("/api/inspect-link", json=payload)
            self.assertEqual(first.status_code, 200, first.text)
            client.get("/")
            client.get("/api/capabilities")
        with self.client() as client:
            payload["snapshot"]["age_days"] = 10.001
            second = client.post("/api/inspect-link", json=payload).json()
            changed = client.post("/api/inspect-link", json={**payload, "audience": "Experienced chefs"}).json()
        self.assertEqual(first.json()["creator_report"]["source"], "gemini")
        self.assertTrue(second["ai_interpretation"]["cache_hit"])
        self.assertEqual(changed["ai_interpretation"]["status"], "budget_exhausted")
        self.provider.models.generate_content.assert_called_once()
        self.provider.files.upload.assert_not_called()
        sent = self.provider.models.generate_content.call_args.kwargs["contents"][0]
        self.assertIn("New home cooks", sent)
        self.assertIn("not independently verified", sent)

    def test_published_ai_needs_consent_and_snapshot_and_is_opt_in(self):
        with self.client() as client:
            no_consent = client.post("/api/inspect-link", json={"url": URL, "include_gemini": True})
            no_snapshot = client.post("/api/inspect-link", json={"url": URL, "include_gemini": True, "consent": True})
            local = client.post("/api/inspect-link", json={"url": URL, "snapshot": {"views": 100, "age_days": 10}})
        self.assertEqual(no_consent.status_code, 422)
        self.assertEqual(no_snapshot.json()["ai_interpretation"]["status"], "needs_snapshot")
        self.assertEqual(local.json()["creator_report"]["source"], "analytics")
        self.provider.models.generate_content.assert_not_called()

    def test_manual_readings_report_growth_explain_projection_and_gate_ai(self):
        payload = {"views": 900, "age_days": 1, "shares": 8, "caption": "Lunch recipes",
                   "prior_snapshots": [{"age_days": age, "views": views} for age, views in [(0, 0), (.25, 200), (.5, 450), (.75, 700)]],
                   "watch": {"average_watch_seconds": 12.5, "completion_rate": .31}}
        self.provider.models.generate_content.return_value = SimpleNamespace(text=json.dumps(coaching()))
        with self.client() as client:
            local = client.post("/api/benchmark", json=payload)
            self.assertEqual(local.status_code, 200, local.text)
            stats = local.json()["creator_report"]["statistics"]
            self.assertEqual(stats["growth"]["view_change"], 900)
            self.assertIsNone(stats["growth"]["relative_change"])
            self.assertEqual(stats["growth"]["projection"]["views"], 1800)
            self.assertEqual(stats["retention"]["completion_rate"], .31)
            self.assertEqual(client.post("/api/benchmark", json={**payload, "include_gemini": True}).status_code, 422)
            self.provider.models.generate_content.assert_not_called()
            coached = client.post("/api/benchmark", json={**payload, "include_gemini": True, "consent": True})
            self.assertEqual(coached.json()["ai_interpretation"]["status"], "complete")
            sent = json.loads(self.provider.models.generate_content.call_args.kwargs["contents"][0])
            self.assertEqual(sent["measurements"]["growth"]["projection"]["horizon_hours"], 24)
            self.assertIn("retention", sent["trusted_facts"])
            payload["prior_snapshots"][-1]["views"] = 1000
            revised = client.post("/api/benchmark", json=payload).json()["creator_report"]["statistics"]["growth"]
            self.assertTrue(revised["count_decreased"])
            self.assertNotIn("projection", revised)
            payload["prior_snapshots"][-1]["age_days"] = 1
            self.assertEqual(client.post("/api/benchmark", json=payload).status_code, 422)

    def test_uploaded_coaching_receives_analytics_and_cleans_remote_file(self):
        self.provider.models.generate_content.return_value = SimpleNamespace(text=json.dumps(coaching("draft")))
        context = {"caption": "Three useful cooking tips", "scheduled_at": "2026-11-17T00:00:00Z", "goal": "saves", "audience": "Beginner cooks"}
        with self.client() as client:
            result = client.post("/api/video", files={"video": ("clip.mp4", self.clip, "video/mp4")}, data={"context": json.dumps(context), "include_gemini": "true", "consent": "true"})
        self.assertEqual(result.status_code, 200, result.text)
        payload = result.json()
        self.assertEqual(payload["creator_report"]["source"], "gemini")
        self.assertEqual(payload["creator_report"]["priorities"][0]["start_seconds"], 0)
        sent = self.provider.models.generate_content.call_args.kwargs["contents"][1]
        self.assertIn("trusted_facts", sent)
        self.assertIn("model_signal", sent)
        self.assertIn("Beginner cooks", sent)
        self.assertIn("saves", sent)
        self.provider.files.delete.assert_called_once_with(name="files/clip")

    def test_invalid_ai_output_falls_back_and_is_not_retried(self):
        payload = coaching()
        payload["priorities"][0]["evidence_ids"] = ["made_up_watch_time"]
        self.provider.models.generate_content.return_value = SimpleNamespace(text=json.dumps(payload))
        request = {"url": URL, "snapshot": {"views": 10000, "age_days": 10, "shares": 10}, "include_gemini": True, "consent": True}
        with self.client() as client:
            first = client.post("/api/inspect-link", json=request).json()
            second = client.post("/api/inspect-link", json=request).json()
        self.assertEqual(first["creator_report"]["source"], "analytics")
        self.assertEqual(first["ai_interpretation"]["status"], "failed")
        self.assertTrue(second["ai_interpretation"]["cache_hit"])
        self.provider.models.generate_content.assert_called_once()


if __name__ == "__main__":
    unittest.main()
