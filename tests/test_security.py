from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from src.api import create_app
from src.security import SecuritySettings
from src.security_state import SecurityStore, review_key
import test_pipeline as pipeline_fixtures


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class SecurityStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "security.sqlite3"
        self.store = SecurityStore(self.path)
        self.settings = SecuritySettings(
            state_path=self.path, api_rate_limit=3, global_rate_limit=100,
            video_rate_limit=2, link_rate_limit=2, gemini_daily_limit=2,
        )
        self.now = 1800000001

    def test_client_rate_limit_and_window_recovery(self):
        for count in range(3):
            self.assertEqual(self.store.consume_rate("client-one", "/api/predict", self.settings, now=self.now), 0)
        self.assertGreater(self.store.consume_rate("client-one", "/api/predict", self.settings, now=self.now), 0)
        self.assertEqual(self.store.consume_rate("client-two", "/api/predict", self.settings, now=self.now), 0)
        self.assertEqual(self.store.consume_rate("client-one", "/api/predict", self.settings, now=self.now + 61), 0)

    def test_global_limit_applies_across_client_identities(self):
        settings = SecuritySettings(state_path=self.path, api_rate_limit=100, global_rate_limit=2)
        self.assertEqual(self.store.consume_rate("one", "/api/predict", settings, now=self.now), 0)
        self.assertEqual(self.store.consume_rate("two", "/api/predict", settings, now=self.now), 0)
        self.assertGreater(self.store.consume_rate("three", "/api/predict", settings, now=self.now), 0)

    def test_video_hour_budget_cannot_be_reset_by_minute_window(self):
        self.assertEqual(self.store.consume_rate("one", "/api/video", self.settings, now=self.now), 0)
        self.assertEqual(self.store.consume_rate("one", "/api/video", self.settings, now=self.now + 61), 0)
        self.assertGreater(self.store.consume_rate("one", "/api/video", self.settings, now=self.now + 122), 0)

    def test_link_limit_is_more_restrictive_than_general_api_limit(self):
        self.assertEqual(self.store.consume_rate("one", "/api/inspect-link", self.settings, now=self.now), 0)
        self.assertEqual(self.store.consume_rate("one", "/api/inspect-link", self.settings, now=self.now), 0)
        self.assertGreater(self.store.consume_rate("one", "/api/inspect-link", self.settings, now=self.now), 0)

    def test_completed_review_survives_store_recreation(self):
        key = digest("same uploaded video and caption")
        self.assertEqual(self.store.claim_review(key, 2, now=self.now)["state"], "claimed")
        result = {"status": "complete", "summary": "Visible title", "observations": [], "limitations": []}
        self.store.finish_review(key, result)
        restarted = SecurityStore(self.path)
        cached = restarted.claim_review(key, 2, now=self.now + 7 * 86400)
        self.assertEqual(cached["state"], "cached")
        self.assertEqual(cached["result"], result)

    def test_pending_review_never_automatically_recharges_after_restart(self):
        key = digest("potentially charged interrupted request")
        self.assertEqual(self.store.claim_review(key, 1, now=self.now)["state"], "claimed")
        restarted = SecurityStore(self.path)
        self.assertEqual(restarted.claim_review(key, 1, now=self.now + 30 * 86400)["state"], "pending")

    def test_failed_attempt_is_reused_instead_of_retrying_provider(self):
        key = digest("failed provider attempt")
        self.assertEqual(self.store.claim_review(key, 1, now=self.now)["state"], "claimed")
        failure = {"status": "failed", "message": "Provider timed out after an uncertain attempt"}
        self.store.finish_review(key, failure)
        cached = SecurityStore(self.path).claim_review(key, 1, now=self.now)
        self.assertEqual(cached["state"], "cached")
        self.assertEqual(cached["result"], failure)

    def test_daily_call_budget_resets_without_charging_cache_hits(self):
        first = digest("first")
        second = digest("second")
        third = digest("third")
        self.assertEqual(self.store.claim_review(first, 2, now=self.now)["state"], "claimed")
        self.store.finish_review(first, {"status": "complete", "summary": "Already paid"})
        self.assertEqual(self.store.claim_review(second, 2, now=self.now)["state"], "claimed")
        self.assertEqual(self.store.claim_review(first, 2, now=self.now)["state"], "cached")
        self.assertEqual(self.store.claim_review(third, 2, now=self.now)["state"], "budget_exhausted")
        self.assertEqual(self.store.claim_review(third, 2, now=self.now + 86400)["state"], "claimed")

    def test_concurrent_identical_requests_claim_at_most_one_attempt(self):
        key = digest("concurrent identical upload")
        with ThreadPoolExecutor(max_workers=6) as executor:
            states = list(executor.map(lambda unused: SecurityStore(self.path).claim_review(key, 10, now=self.now)["state"], range(12)))
        self.assertEqual(states.count("claimed"), 1)
        self.assertEqual(states.count("pending"), 11)

    def test_concurrent_distinct_requests_cannot_overspend_daily_budget(self):
        with ThreadPoolExecutor(max_workers=6) as executor:
            states = list(executor.map(lambda number: SecurityStore(self.path).claim_review(digest(str(number)), 3, now=self.now)["state"], range(12)))
        self.assertEqual(states.count("claimed"), 3)
        self.assertEqual(states.count("budget_exhausted"), 9)

    def test_sql_metacharacters_are_stored_as_values(self):
        hostile = "'; DROP TABLE reviews; --"
        key = digest(hostile)
        self.assertEqual(self.store.consume_rate(hostile, "/api/predict", self.settings, now=self.now), 0)
        self.assertEqual(self.store.claim_review(key, 2, now=self.now)["state"], "claimed")
        result = {"status": "complete", "summary": hostile}
        self.store.finish_review(key, result)
        self.assertEqual(self.store.claim_review(key, 2, now=self.now)["result"]["summary"], hostile)
        self.assertEqual(self.store.claim_review(digest("another valid review"), 2, now=self.now)["state"], "claimed")

    def test_review_identity_depends_on_actual_provider_inputs(self):
        file_hash = digest("video bytes")
        first = review_key(file_hash, "Proposed caption", "model-one", "owner-one")
        self.assertEqual(first, review_key(file_hash, "Proposed caption", "model-one", "owner-one"))
        for arguments in [
            (digest("different video"), "Proposed caption", "model-one", "owner-one"),
            (file_hash, "Changed caption", "model-one", "owner-one"),
            (file_hash, "Proposed caption", "model-two", "owner-one"),
            (file_hash, "Proposed caption", "model-one", "owner-two"),
        ]:
            self.assertNotEqual(first, review_key(*arguments))


class ApiSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pipeline_fixtures.ApiTests.setUpClass()

    @classmethod
    def tearDownClass(cls):
        pipeline_fixtures.ApiTests.tearDownClass()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.environment = patch.dict("os.environ", {"VIRALITY_API_KEY": ""})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.clock = patch("src.security_state.time.time", return_value=1800000001)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.settings = SecuritySettings(
            state_path=Path(self.temporary.name) / "state.sqlite3",
            api_rate_limit=3, global_rate_limit=100,
        )
        self.payload = {"duration": 30, "scheduled_at": "2026-11-17T18:00:00+08:00"}

    def client(self):
        return TestClient(create_app(pipeline_fixtures.ApiTests.model_path, security_settings=self.settings))

    def test_untrusted_host_is_rejected(self):
        with self.client() as client:
            response = client.get("/api/capabilities", headers={"Host": "attacker.example"})
        self.assertEqual(response.status_code, 400)

    def test_cross_origin_video_request_is_rejected_before_parsing(self):
        with self.client() as client:
            response = client.post("/api/video", content=b"not multipart", headers={"Origin": "https://attacker.example", "Content-Type": "multipart/form-data; boundary=missing"})
        self.assertEqual(response.status_code, 403, response.text)

    def test_valid_same_origin_request_remains_usable(self):
        with self.client() as client:
            response = client.post("/api/predict", json=self.payload, headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(response.status_code, 200, response.text)

    def test_production_configuration_requires_an_explicit_strong_key(self):
        with self.assertRaises(ValueError):
            SecuritySettings(state_path=self.settings.state_path, app_env="production")

    def test_fetch_metadata_cross_site_request_is_rejected(self):
        with self.client() as client:
            response = client.post("/api/predict", json=self.payload, headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(response.status_code, 403)

    def test_forged_forwarded_headers_cannot_rotate_rate_limit_identity(self):
        with self.client() as client:
            for number in range(3):
                response = client.post("/api/predict", json=self.payload, headers={"X-Forwarded-For": f"192.0.2.{number}"})
                self.assertEqual(response.status_code, 200, response.text)
            limited = client.post("/api/predict", json=self.payload, headers={"X-Forwarded-For": "198.51.100.99"})
        self.assertEqual(limited.status_code, 429)
        self.assertGreater(int(limited.headers["Retry-After"]), 0)

    def test_rate_limit_survives_application_restart(self):
        with self.client() as client:
            for number in range(3):
                self.assertEqual(client.post("/api/predict", json=self.payload).status_code, 200)
        with self.client() as restarted:
            response = restarted.post("/api/predict", json=self.payload)
        self.assertEqual(response.status_code, 429)

    def test_page_refresh_reads_never_start_provider_review(self):
        reviewer = MagicMock()
        settings = replace(self.settings, api_rate_limit=30)
        application = create_app(pipeline_fixtures.ApiTests.model_path, security_settings=settings, gemini_reviewer=reviewer)
        with TestClient(application) as client:
            for refresh in range(5):
                self.assertEqual(client.get("/").status_code, 200)
                self.assertEqual(client.get("/api/capabilities").status_code, 200)
                self.assertEqual(client.get("/api/model").status_code, 200)
        reviewer.review.assert_not_called()


if __name__ == "__main__":
    unittest.main()
