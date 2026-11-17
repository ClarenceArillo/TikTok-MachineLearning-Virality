import asyncio
from datetime import datetime, timedelta, timezone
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
from src.media import GeminiReviewer, inspect_video
from src.schemas import PublicationContext
from src.settings import MediaSettings
from src.security import SecuritySettings
from src.tiktok import validate_tiktok_url
import test_pipeline as pipeline_fixtures


VIDEO_ID = "6718335390845095173"
VIDEO_URL = f"https://www.tiktok.com/@example/video/{VIDEO_ID}"


def public_page(views=10000):
    created = int((datetime.now(timezone.utc) - timedelta(days=10)).timestamp())
    return '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">' + json.dumps({
        "__DEFAULT_SCOPE__": {"webapp.video-detail": {"itemInfo": {"itemStruct": {
            "id": VIDEO_ID, "createTime": created, "desc": "Example caption", "author": {"uniqueId": "example"},
            "stats": {"playCount": views, "diggCount": 500, "commentCount": 30, "shareCount": 50, "collectCount": 20},
        }}}},
    }) + "</script>"


class MediaAndLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pipeline_fixtures.ApiTests.setUpClass()
        cls.temporary = tempfile.TemporaryDirectory()
        cls.video_path = make_sample_video(Path(cls.temporary.name) / "fixture.mp4")
        cls.video_bytes = cls.video_path.read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()
        pipeline_fixtures.ApiTests.tearDownClass()

    def setUp(self):
        self.security_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.security_dir.cleanup)
        self.security = SecuritySettings(state_path=Path(self.security_dir.name) / "security.sqlite3")
        self.environment = patch.dict("os.environ", {"VIRALITY_API_KEY": ""})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.context = {"scheduled_at": "2026-11-16T18:00:00+08:00", "caption": "A video draft"}

    def client(self, handler=None, settings=None, reviewer=None):
        transport = httpx.MockTransport(handler or (lambda request: httpx.Response(403)))
        return TestClient(create_app(pipeline_fixtures.ApiTests.model_path, media_settings=settings or MediaSettings(), http_transport=transport, gemini_reviewer=reviewer, security_settings=self.security))

    def test_identical_paid_review_reused_after_datetime_change_and_app_restart(self):
        reviewer = MagicMock()
        reviewer.review.return_value = {"status": "complete", "summary": "Saved fixture review", "observations": [], "limitations": []}
        settings = MediaSettings(gemini_key="provider-test-key")
        with patch.dict("os.environ", {"VIRALITY_API_KEY": "server-test-key"}):
            with self.client(settings=settings, reviewer=reviewer) as client:
                client.headers["X-API-Key"] = "server-test-key"
                first = self.upload(client, include_gemini="true", consent="true")
            self.context["scheduled_at"] = "2026-11-17T12:00:00+08:00"
            with self.client(settings=settings, reviewer=reviewer) as client:
                client.headers["X-API-Key"] = "server-test-key"
                second = self.upload(client, include_gemini="true", consent="true")
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 200, second.text)
        self.assertFalse(first.json()["creative_review"]["cache_hit"])
        self.assertTrue(second.json()["creative_review"]["cache_hit"])
        reviewer.review.assert_called_once()

    def upload(self, client, **fields):
        data = {"context": json.dumps(self.context), **fields}
        return client.post("/api/video", files={"video": ("fixture.mp4", self.video_bytes, "video/mp4")}, data=data)

    def test_real_video_above_old_json_limit_is_decoded_and_scored(self):
        self.assertGreater(len(self.video_bytes), 65536)
        with self.client() as client:
            response = self.upload(client)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertAlmostEqual(result["media"]["duration"], 3, places=2)
        self.assertEqual((result["media"]["width"], result["media"]["height"]), (128, 224))
        self.assertFalse(result["media"]["has_audio"])
        self.assertEqual(result["creative_review"]["status"], "not_requested")
        self.assertGreaterEqual(result["prediction"]["historical_probability"], 0)

    def test_filename_and_mime_cannot_disguise_non_video(self):
        with self.client() as client:
            response = client.post("/api/video", files={"video": ("draft.mp4", b"not a video", "video/mp4")}, data={"context": json.dumps(self.context)})
        self.assertEqual(response.status_code, 422)

    def test_probe_keeps_writable_spooled_upload_unchanged(self):
        with tempfile.SpooledTemporaryFile(max_size=1048576) as stream:
            stream.write(self.video_bytes)
            metadata = inspect_video(stream)
            self.assertEqual(metadata["duration"], 3)
            self.assertEqual(stream.read(), self.video_bytes)

    def test_duration_and_upload_limits(self):
        with self.client(settings=MediaSettings(max_video_seconds=1)) as client:
            self.assertEqual(self.upload(client).status_code, 422)
        with self.client(settings=MediaSettings(max_upload_bytes=1000)) as client:
            self.assertEqual(self.upload(client).status_code, 413)

    def test_predictor_context_rejects_outcomes_and_supplied_duration(self):
        with self.client() as client:
            for extra in [{"play_count": 1000}, {"duration": 999}]:
                response = self.upload(client, context=json.dumps({**self.context, **extra}))
                self.assertEqual(response.status_code, 422)

    def test_external_review_requires_explicit_consent(self):
        reviewer = MagicMock()
        with self.client(reviewer=reviewer) as client:
            response = self.upload(client, include_gemini="true", consent="false")
        self.assertEqual(response.status_code, 422)
        reviewer.review.assert_not_called()

    def test_no_gemini_key_preserves_local_prediction(self):
        with self.client() as client:
            response = self.upload(client, include_gemini="true", consent="true")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["creative_review"]["status"], "not_configured")

    def test_public_link_counts_create_age_adjusted_comparison_and_cache(self):
        visited = []
        def handler(request):
            visited.append(str(request.url))
            return httpx.Response(200, text=public_page())
        with self.client(handler) as client:
            first = client.post("/api/inspect-link", json={"url": VIDEO_URL}).json()
            second = client.post("/api/inspect-link", json={"url": VIDEO_URL}).json()
        self.assertEqual(first["status"], "complete")
        self.assertEqual(first["comparison"]["views"], 10000)
        self.assertEqual(first["snapshot_source"], "tiktok_public_page")
        self.assertEqual(len(visited), 1)
        self.assertEqual(first["inspection"]["observed_at"], second["inspection"]["observed_at"])

    def test_blocked_link_never_invents_counts_and_accepts_manual_snapshot(self):
        with self.client() as client:
            unavailable = client.post("/api/inspect-link", json={"url": VIDEO_URL}).json()
            manual = client.post("/api/inspect-link", json={"url": VIDEO_URL, "snapshot": {"views": 10000, "age_days": 10}}).json()
        self.assertEqual(unavailable["status"], "needs_snapshot")
        self.assertIsNone(unavailable["comparison"])
        self.assertEqual(manual["snapshot_source"], "user_supplied")
        self.assertEqual(manual["status"], "complete")

    def test_abbreviated_counts_remain_unknown_instead_of_guessed(self):
        with self.client(lambda request: httpx.Response(200, text=public_page("1.2M"))) as client:
            result = client.post("/api/inspect-link", json={"url": VIDEO_URL}).json()
        self.assertEqual(result["status"], "needs_snapshot")
        self.assertIsNone(result["inspection"]["counts"]["views"])

    def test_manual_snapshot_does_not_wait_for_live_tiktok_requests(self):
        handler = MagicMock(return_value=httpx.Response(403))
        with self.client(handler) as client:
            response = client.post("/api/inspect-link", json={"url": VIDEO_URL, "snapshot": {"views": 10000, "age_days": 10}})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "complete")
        self.assertEqual(response.json()["inspection"]["source"], "user_supplied_link")
        handler.assert_not_called()

    def test_unsafe_urls_are_rejected_before_network(self):
        handler = MagicMock(return_value=httpx.Response(403))
        urls = ["http://127.0.0.1/video", "https://www.tiktok.com.attacker.test/@a/video/123456789012345", "https://user:pass@www.tiktok.com/@a/video/123456789012345", "https://www.tiktok.com:8443/@a/video/123456789012345"]
        with self.client(handler) as client:
            for url in urls:
                self.assertEqual(client.post("/api/inspect-link", json={"url": url}).status_code, 422)
        handler.assert_not_called()

    def test_short_link_cannot_redirect_to_private_service(self):
        visited = []
        def handler(request):
            visited.append(str(request.url))
            return httpx.Response(302, headers={"location": "http://127.0.0.1:8000/private"})
        with self.client(handler) as client:
            response = client.post("/api/inspect-link", json={"url": "https://vm.tiktok.com/Abc12345/"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(visited), 1)
        self.assertIsNone(response.json()["comparison"])

    def test_authorized_account_can_provide_counts_without_page_scraping(self):
        def handler(request):
            self.assertEqual(request.url.host, "open.tiktokapis.com")
            self.assertEqual(request.headers["authorization"], "Bearer test-token")
            created = int((datetime.now(timezone.utc) - timedelta(days=10)).timestamp())
            return httpx.Response(200, json={"data": {"videos": [{"id": VIDEO_ID, "create_time": created, "title": "Own post", "view_count": 10000, "like_count": 200}]}})
        with self.client(handler, MediaSettings(tiktok_token="test-token")) as client:
            response = client.post("/api/inspect-link", json={"url": VIDEO_URL})
        self.assertEqual(response.json()["snapshot_source"], "tiktok_display_api")
        self.assertEqual(response.json()["status"], "complete")

    def test_keys_are_not_exposed_and_json_stream_limit_still_applies(self):
        settings = MediaSettings(gemini_key="private-google-key", tiktok_token="private-tiktok-key")
        with self.client(settings=settings) as client:
            response = client.get("/api/capabilities")
            self.assertNotIn("private-", response.text)
            self.assertTrue(response.json()["gemini_configured"])
            overflow = client.post("/api/predict", content=iter([b"x" * 40000, b"x" * 40000]), headers={"content-type": "application/json"})
            self.assertEqual(overflow.status_code, 413)


class GeminiLifecycleTests(unittest.TestCase):
    def setup_client(self):
        client = MagicMock()
        client.files.upload.return_value = SimpleNamespace(name="files/test-video", state=SimpleNamespace(name="ACTIVE"))
        response = {"summary": "A visible opening scene", "observations": [{"start_seconds": 0, "end_seconds": 1, "aspect": "hook", "evidence": "The scene begins before the title appears.", "suggestion": "Consider showing the title earlier."}], "limitations": ["Sampled frames cannot establish causality."]}
        client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(response))
        return client

    def test_review_success_and_failure_both_delete_remote_upload(self):
        for failure in [False, True]:
            client = self.setup_client()
            if failure:
                client.models.generate_content.side_effect = RuntimeError("upstream error containing private details")
            reviewer = GeminiReviewer(MediaSettings(gemini_key="test-key"), client_factory=MagicMock(return_value=client))
            result = reviewer.review(io.BytesIO(b"video"), {"mime_type": "video/mp4", "duration": 3}, PublicationContext(scheduled_at="2026-11-16T00:00:00Z"))
            self.assertEqual(result["status"], "failed" if failure else "complete")
            self.assertEqual(result["remote_file_cleanup"], "deleted")
            self.assertNotIn("private details", json.dumps(result))
            client.files.delete.assert_called_once_with(name="files/test-video")
            client.close.assert_called_once()

    def test_out_of_range_timestamps_rejected_and_upload_still_deleted(self):
        client = self.setup_client()
        data = json.loads(client.models.generate_content.return_value.text)
        data["observations"][0]["end_seconds"] = 999
        client.models.generate_content.return_value.text = json.dumps(data)
        result = GeminiReviewer(MediaSettings(gemini_key="test-key"), client_factory=MagicMock(return_value=client)).review(io.BytesIO(b"video"), {"mime_type": "video/mp4", "duration": 3}, PublicationContext(scheduled_at="2026-11-16T00:00:00Z"))
        self.assertEqual(result["status"], "failed")
        client.files.delete.assert_called_once()

    def test_remote_deletion_failure_is_reported_without_discarding_review(self):
        client = self.setup_client()
        client.files.delete.side_effect = RuntimeError("private error text")
        result = GeminiReviewer(MediaSettings(gemini_key="test-key"), client_factory=MagicMock(return_value=client)).review(io.BytesIO(b"video"), {"mime_type": "video/mp4", "duration": 3}, PublicationContext(scheduled_at="2026-11-16T00:00:00Z"))
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["remote_file_cleanup"], "deletion_failed")
        self.assertIn("cleanup_notice", result)
        self.assertNotIn("private error text", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
