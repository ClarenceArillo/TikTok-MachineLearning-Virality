import hashlib
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from urllib.parse import parse_qs, parse_qsl, urlsplit
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from src.api import create_app
from src.identity import IdentitySettings, IdentityStore
from src.security import SecuritySettings


class IdentityStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = IdentityStore(Path(self.directory.name) / "identity.sqlite3")

    def test_oauth_state_is_provider_and_browser_bound_and_one_time(self):
        state, nonce, verifier = self.store.create_transaction("google", "browser-one", now=100)
        self.assertIsNone(self.store.consume_transaction("google", state, "browser-two", now=101))
        transaction = self.store.consume_transaction("google", state, "browser-one", now=101)
        self.assertEqual(transaction, {"nonce": nonce, "verifier": verifier})
        self.assertIsNone(self.store.consume_transaction("google", state, "browser-one", now=101))

    def test_oauth_state_expires_at_its_ten_minute_deadline(self):
        state, _, _ = self.store.create_transaction("tiktok", "browser", now=100)
        self.assertIsNone(self.store.consume_transaction("tiktok", state, "browser", now=100 + 600))

    def test_session_stores_no_provider_subject_or_token_and_expires(self):
        session_id = self.store.create_session("tiktok", "provider-open-id", now=100)
        self.assertEqual(self.store.session(session_id, now=101)["provider"], "tiktok")
        same_account = self.store.create_session("tiktok", "provider-open-id", now=102)
        self.assertEqual(self.store.session(session_id, now=103)["user_id"], self.store.session(same_account, now=103)["user_id"])
        self.assertIsNone(self.store.session(session_id, now=100 + 12 * 60 * 60))
        with closing(sqlite3.connect(self.store.path)) as connection:
            values = str(connection.execute("SELECT * FROM identity_sessions").fetchall())
            columns = {row[1] for row in connection.execute("PRAGMA table_info(identity_sessions)")}
        self.assertNotIn("provider-open-id", values)
        self.assertNotIn("access_token", values)
        self.assertEqual(columns, {"session_hash", "user_id", "provider", "created_at", "expires_at"})


class IdentityFlowTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.key = "local-test-key-that-is-at-least-thirty-two-chars"
        with patch.dict(os.environ, {"VIRALITY_API_KEY": self.key}):
            self.security = SecuritySettings(
                state_path=Path(self.directory.name) / "security.sqlite3",
                app_env="production", allowed_hosts=("reach.test",),
            )
        self.identity = IdentitySettings(
            app_env="production", public_base_url="https://reach.test",
            state_path=Path(self.directory.name) / "identity.sqlite3",
            google_client_id="google-client-id", google_client_secret="google-client-secret",
            tiktok_client_key="tiktok-client-key", tiktok_client_secret="tiktok-client-secret",
            controller_name="Reach Lab Example, Inc.",
            privacy_contact_email="privacy@example.test",
        )

    def client(self, transport, verifier=None):
        env = {"APP_ENV": "production", "VIRALITY_API_KEY": self.key, "ALLOWED_HOSTS": "reach.test"}
        self.environment = patch.dict(os.environ, env)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        app = create_app(
            Path(self.directory.name) / "no-model.joblib",
            security_settings=self.security,
            identity_settings=self.identity,
            identity_http_transport=transport,
            google_token_verifier=verifier,
        )
        client = TestClient(app, base_url="https://reach.test", follow_redirects=False)
        self.addCleanup(client.close)
        return client, app

    @staticmethod
    def transaction_nonce(store, state):
        state_hash = hashlib.sha256(state.encode()).hexdigest()
        with closing(sqlite3.connect(store.path)) as connection:
            row = connection.execute("SELECT nonce FROM oauth_transactions WHERE state_hash=?", (state_hash,)).fetchone()
        return row[0]

    def test_google_code_flow_pkce_nonce_cookie_and_protected_dashboard(self):
        nonce = []

        def provider(request):
            self.assertEqual(request.url.host, "oauth2.googleapis.com")
            form = dict(parse_qsl(request.content.decode()))
            self.assertEqual(form["redirect_uri"], "https://reach.test/auth/callback/google")
            self.assertEqual(form["grant_type"], "authorization_code")
            self.assertTrue(form["code_verifier"])
            return httpx.Response(200, json={"id_token": "signed-id-token-from-mock"})

        verifier = lambda token, audience: {"iss": "https://accounts.google.com", "sub": "google-account-subject", "nonce": nonce[0]}
        client, app = self.client(httpx.MockTransport(provider), verifier)

        self.assertEqual(client.get("/dashboard").status_code, 303)
        login_page = client.get("/login").text
        self.assertIn('href="/auth/login/google"', login_page)
        self.assertIn('href="/auth/login/tiktok"', login_page)
        self.assertIn("Continue with TikTok", login_page)
        start = client.get("/auth/login/google")
        self.assertEqual(start.status_code, 303)
        self.assertIn("accounts.google.com", start.headers["location"])
        query = parse_qs(urlsplit(start.headers["location"]).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["scope"], ["openid profile"])
        nonce.append(self.transaction_nonce(app.state.identity_store, query["state"][0]))
        transaction_cookie = start.headers["set-cookie"].lower()
        self.assertIn("__host-reach_oauth_browser", transaction_cookie)
        self.assertIn("httponly", transaction_cookie)
        self.assertIn("secure", transaction_cookie)
        self.assertIn("samesite=lax", transaction_cookie)

        callback = client.get(f"/auth/callback/google?code=authorization-code&state={query['state'][0]}")
        self.assertEqual(callback.status_code, 303)
        self.assertEqual(callback.headers["location"], "/dashboard")
        self.assertEqual(callback.headers["referrer-policy"], "no-referrer")
        self.assertIn("Cache-Control", callback.headers)
        self.assertIn("secure", callback.headers["set-cookie"].lower())
        self.assertIn("__host-reach_session", callback.headers["set-cookie"].lower())
        self.assertEqual(client.get("/dashboard").status_code, 200)
        self.assertEqual(client.get("/api/session").json(), {"authenticated": True, "provider": "google", "auth_required": True})
        self.assertEqual(client.get("/assets/index.html").status_code, 404)
        privacy_page = client.get("/privacy").text
        self.assertIn("privacy@example.test", privacy_page)
        self.assertIn("Reach Lab Example, Inc.", privacy_page)

        commerce = client.post("/api/commerce-report", json={"goal": "seller", "commerce": {"product_name": "A product"}})
        self.assertEqual(commerce.status_code, 200, commerce.text)
        logout = client.post("/auth/logout", headers={"Origin": "https://reach.test"})
        self.assertEqual(logout.status_code, 303)
        self.assertEqual(client.get("/dashboard").status_code, 303)
        self.assertEqual(client.post("/api/commerce-report", json={"goal": "seller"}).status_code, 401)
        with closing(sqlite3.connect(app.state.identity_store.path)) as connection:
            stored = str(connection.execute("SELECT * FROM identity_sessions").fetchall())
        self.assertNotIn("google-account-subject", stored)
        self.assertNotIn("signed-id-token-from-mock", stored)

    def test_tiktok_web_login_uses_state_and_minimal_profile_without_storing_token(self):
        calls = []

        def provider(request):
            calls.append(request)
            if request.url.host == "open.tiktokapis.com" and request.url.path == "/v2/oauth/token/":
                form = dict(parse_qsl(request.content.decode()))
                self.assertEqual(form["client_key"], "tiktok-client-key")
                self.assertEqual(form["redirect_uri"], "https://reach.test/auth/callback/tiktok")
                return httpx.Response(200, json={"access_token": "ephemeral-user-token", "scope": "user.info.basic"})
            self.assertEqual(request.url.path, "/v2/user/info/")
            self.assertEqual(request.url.params["fields"], "open_id")
            self.assertEqual(request.headers["authorization"], "Bearer ephemeral-user-token")
            return httpx.Response(200, json={"data": {"user": {"open_id": "tiktok-account-id"}}, "error": {"code": "ok"}})

        client, app = self.client(httpx.MockTransport(provider))
        start = client.get("/auth/login/tiktok")
        query = parse_qs(urlsplit(start.headers["location"]).query)
        self.assertEqual(query["scope"], ["user.info.basic"])
        self.assertNotIn("code_challenge", query)  # TikTok's web flow currently uses state; PKCE is for public clients.
        callback = client.get(f"/auth/callback/tiktok?code=code-with-star*allowed&state={query['state'][0]}")
        self.assertEqual(callback.status_code, 303)
        self.assertEqual(len(calls), 2)
        self.assertEqual(client.get("/api/session").json()["provider"], "tiktok")
        with closing(sqlite3.connect(app.state.identity_store.path)) as connection:
            stored = str(connection.execute("SELECT * FROM identity_sessions").fetchall())
        self.assertNotIn("tiktok-account-id", stored)
        self.assertNotIn("ephemeral-user-token", stored)

    def test_tampered_oauth_state_and_untrusted_logout_origin_fail_closed(self):
        client, _ = self.client(httpx.MockTransport(lambda request: httpx.Response(500)))
        start = client.get("/auth/login/google")
        query = parse_qs(urlsplit(start.headers["location"]).query)
        callback = client.get(f"/auth/callback/google?code=code&state=attacker-state")
        self.assertEqual(callback.status_code, 303)
        self.assertEqual(client.get("/api/session").json()["authenticated"], False)
        denied = client.post("/auth/logout", headers={"Origin": "https://evil.test"})
        self.assertEqual(denied.status_code, 403)
        self.assertTrue(query["state"][0])


class IdentityConfigurationTests(unittest.TestCase):
    def test_production_requires_https_registered_provider_clients_and_contact(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            IdentitySettings(app_env="production", public_base_url="http://reach.test")
        with self.assertRaisesRegex(ValueError, "OAuth client credentials"):
            IdentitySettings(app_env="production", public_base_url="https://reach.test")
        with self.assertRaisesRegex(ValueError, "CONTROLLER_NAME"):
            IdentitySettings(
                app_env="production", public_base_url="https://reach.test",
                google_client_id="id", google_client_secret="secret", tiktok_client_key="key", tiktok_client_secret="secret",
            )

    def test_local_landing_and_provider_setup_are_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            identity = IdentitySettings(state_path=Path(directory) / "identity.sqlite3")
            security = SecuritySettings(state_path=Path(directory) / "security.sqlite3")
            with patch.dict(os.environ, {"APP_ENV": "local", "VIRALITY_API_KEY": ""}):
                with TestClient(create_app(identity_settings=identity, security_settings=security), base_url="http://localhost", follow_redirects=False) as client:
                    self.assertIn("Make your next post", client.get("/").text)
                    self.assertIn("Not configured on this server", client.get("/login").text)
                    self.assertEqual(client.get("/dashboard").status_code, 200)
                    self.assertEqual(client.get("/assets/index.html").status_code, 404)
                    self.assertIn("configured contact channel", client.get("/privacy").text)


if __name__ == "__main__":
    unittest.main()
