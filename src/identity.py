"""Minimal server-side OAuth identity for Google OIDC and TikTok Login Kit."""
from dataclasses import dataclass, field
from contextlib import closing
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from urllib.parse import urlencode, urlsplit

import httpx
import requests

from src.config import resolve


SESSION_COOKIE = "reach_session"
TRANSACTION_COOKIE = "reach_oauth_browser"
SESSION_SECONDS = 12 * 60 * 60
TRANSACTION_SECONDS = 10 * 60
MAX_PROVIDER_RESPONSE = 64 * 1024
GOOGLE_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
TIKTOK_AUTHORIZE = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_TOKEN = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_USER_INFO = "https://open.tiktokapis.com/v2/user/info/"


class IdentityError(Exception):
    """An OAuth or session operation failed; messages are safe to display."""


@dataclass(frozen=True)
class IdentitySettings:
    app_env: str = "local"
    public_base_url: str = "http://127.0.0.1:8000"
    state_path: Path = resolve("state/identity.sqlite3")
    google_client_id: str = field(default="", repr=False)
    google_client_secret: str = field(default="", repr=False)
    tiktok_client_key: str = field(default="", repr=False)
    tiktok_client_secret: str = field(default="", repr=False)
    controller_name: str = ""
    privacy_contact_email: str = ""

    @classmethod
    def from_environment(cls):
        return cls(
            app_env=os.getenv("APP_ENV", "local"),
            public_base_url=os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
            state_path=resolve(os.getenv("AUTH_STATE_PATH", "state/identity.sqlite3")),
            google_client_id=os.getenv("GOOGLE_CLIENT_ID", "").strip(),
            google_client_secret=os.getenv("GOOGLE_CLIENT_SECRET", "").strip(),
            tiktok_client_key=os.getenv("TIKTOK_CLIENT_KEY", "").strip(),
            tiktok_client_secret=os.getenv("TIKTOK_CLIENT_SECRET", "").strip(),
            controller_name=os.getenv("CONTROLLER_NAME", "").strip(),
            privacy_contact_email=os.getenv("PRIVACY_CONTACT_EMAIL", "").strip(),
        )

    def __post_init__(self):
        if self.app_env not in {"local", "production"}:
            raise ValueError("APP_ENV must be local or production")
        parsed = urlsplit(self.public_base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path:
            raise ValueError("PUBLIC_BASE_URL must be an origin without credentials, path, query or fragment")
        if self.app_env == "production":
            if parsed.scheme != "https":
                raise ValueError("Production requires PUBLIC_BASE_URL to use HTTPS")
            if not (self.google_client_id and self.google_client_secret and self.tiktok_client_key and self.tiktok_client_secret):
                raise ValueError("Production requires registered Google and TikTok OAuth client credentials")
            if not 2 <= len(self.controller_name) <= 160:
                raise ValueError("Production requires CONTROLLER_NAME for the published privacy notice")
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", self.privacy_contact_email):
                raise ValueError("Production requires a monitored PRIVACY_CONTACT_EMAIL")

    @property
    def secure_cookies(self):
        return self.app_env == "production"

    @property
    def session_cookie_name(self):
        return "__Host-reach_session" if self.secure_cookies else SESSION_COOKIE

    @property
    def transaction_cookie_name(self):
        return "__Host-reach_oauth_browser" if self.secure_cookies else TRANSACTION_COOKIE

    @property
    def auth_required(self):
        return self.app_env == "production"

    def configured(self, provider):
        if provider == "google":
            return bool(self.google_client_id and self.google_client_secret)
        if provider == "tiktok":
            return bool(self.tiktok_client_key and self.tiktok_client_secret)
        return False

    def redirect_uri(self, provider):
        if provider not in {"google", "tiktok"}:
            raise IdentityError("Unknown sign-in provider")
        return f"{self.public_base_url}/auth/callback/{provider}"


class IdentityStore:
    """Private SQLite store for expiring OAuth state and opaque browser sessions."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS oauth_transactions (
                    state_hash TEXT PRIMARY KEY,
                    browser_hash TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    nonce TEXT NOT NULL,
                    verifier TEXT NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS identity_sessions (
                    session_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS identity_sessions_expiry ON identity_sessions(expires_at);
            """)
        if os.name != "nt":
            self.path.chmod(0o600)

    @staticmethod
    def _hash(value):
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def create_transaction(self, provider, browser_id, *, now=None):
        current = int(time.time() if now is None else now)
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        with closing(sqlite3.connect(self.path, timeout=5)) as connection, connection:
            connection.execute("DELETE FROM oauth_transactions WHERE expires_at <= ?", (current,))
            connection.execute("DELETE FROM identity_sessions WHERE expires_at <= ?", (current,))
            connection.execute(
                "INSERT INTO oauth_transactions VALUES(?,?,?,?,?,?)",
                (self._hash(state), self._hash(browser_id), provider, nonce, verifier, current + TRANSACTION_SECONDS),
            )
        return state, nonce, verifier

    def consume_transaction(self, provider, state, browser_id, *, now=None):
        if not state or len(state) > 256 or not browser_id or len(browser_id) > 256:
            return None
        current = int(time.time() if now is None else now)
        connection = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT browser_hash, nonce, verifier, expires_at FROM oauth_transactions WHERE state_hash=? AND provider=?",
                (self._hash(state), provider),
            ).fetchone()
            if row is None or row[3] <= current or not hmac.compare_digest(row[0], self._hash(browser_id)):
                connection.rollback()
                return None
            connection.execute("DELETE FROM oauth_transactions WHERE state_hash=?", (self._hash(state),))
            connection.commit()
        finally:
            connection.close()
        return {"nonce": row[1], "verifier": row[2]}

    def create_session(self, provider, subject, *, now=None):
        if provider not in {"google", "tiktok"} or not subject or len(subject) > 512:
            raise IdentityError("The provider returned an invalid account identity")
        current = int(time.time() if now is None else now)
        session_id = secrets.token_urlsafe(32)
        # A keyed pseudonym scopes cached advice to this account without keeping its
        # provider subject. The same account can reuse its own review after sign-in.
        pepper = os.getenv("VIRALITY_API_KEY") or "local-development-only"
        user_id = hmac.new(pepper.encode("utf-8"), f"{provider}:{subject}".encode("utf-8"), hashlib.sha256).hexdigest()
        with closing(sqlite3.connect(self.path, timeout=5)) as connection, connection:
            connection.execute(
                "INSERT INTO identity_sessions VALUES(?,?,?,?,?)",
                (self._hash(session_id), user_id, provider, current, current + SESSION_SECONDS),
            )
        return session_id

    def session(self, session_id, *, now=None):
        if not session_id or len(session_id) > 256:
            return None
        current = int(time.time() if now is None else now)
        key = self._hash(session_id)
        with closing(sqlite3.connect(self.path, timeout=5)) as connection:
            row = connection.execute(
                "SELECT user_id, provider, expires_at FROM identity_sessions WHERE session_hash=?", (key,)
            ).fetchone()
            if row is None:
                return None
            if row[2] <= current:
                connection.execute("DELETE FROM identity_sessions WHERE session_hash=?", (key,))
                connection.commit()
                return None
        return {"user_id": row[0], "provider": row[1], "expires_at": row[2]}

    def revoke_session(self, session_id):
        if session_id and len(session_id) <= 256:
            with closing(sqlite3.connect(self.path, timeout=5)) as connection, connection:
                connection.execute("DELETE FROM identity_sessions WHERE session_hash=?", (self._hash(session_id),))


class IdentityProvider:
    """Builds provider redirects and validates server-side authorization responses."""

    def __init__(self, settings, store, *, http_transport=None, google_token_verifier=None):
        self.settings = settings
        self.store = store
        self.http_transport = http_transport
        self.google_token_verifier = google_token_verifier

    @staticmethod
    def _s256(verifier):
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        import base64
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")

    def authorization_url(self, provider, browser_id):
        if not self.settings.configured(provider):
            raise IdentityError(f"{provider.title()} sign-in is not configured for this deployment")
        state, nonce, verifier = self.store.create_transaction(provider, browser_id)
        redirect_uri = self.settings.redirect_uri(provider)
        if provider == "google":
            query = {
                "client_id": self.settings.google_client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid profile",
                "state": state,
                "nonce": nonce,
                "code_challenge": self._s256(verifier),
                "code_challenge_method": "S256",
            }
            return f"{GOOGLE_AUTHORIZE}?{urlencode(query)}"
        query = {
            "client_key": self.settings.tiktok_client_key,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "user.info.basic",
            "state": state,
        }
        return f"{TIKTOK_AUTHORIZE}?{urlencode(query)}"

    def _client(self):
        return httpx.Client(
            timeout=httpx.Timeout(8, connect=3),
            follow_redirects=False,
            limits=httpx.Limits(max_connections=4, max_keepalive_connections=2),
            transport=self.http_transport,
            headers={"Accept": "application/json", "User-Agent": "ReachLab/2.0"},
        )

    @staticmethod
    def _json(response):
        chunks = []
        size = 0
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > MAX_PROVIDER_RESPONSE:
                raise IdentityError("The identity provider returned an oversized response")
            chunks.append(chunk)
        try:
            import json
            return json.loads(b"".join(chunks))
        except (ValueError, UnicodeDecodeError):
            raise IdentityError("The identity provider returned an invalid response") from None

    def authenticate(self, provider, code, transaction):
        if not isinstance(code, str) or not 1 <= len(code) <= 4096 or not code.isascii() or not code.isprintable() or any(char.isspace() for char in code):
            raise IdentityError("The identity provider returned an invalid authorization code")
        return self._authenticate_google(code, transaction) if provider == "google" else self._authenticate_tiktok(code)

    def _authenticate_google(self, code, transaction):
        values = {
            "code": code,
            "client_id": self.settings.google_client_id,
            "client_secret": self.settings.google_client_secret,
            "redirect_uri": self.settings.redirect_uri("google"),
            "grant_type": "authorization_code",
            "code_verifier": transaction["verifier"],
        }
        with self._client() as client:
            with client.stream("POST", GOOGLE_TOKEN, data=values) as response:
                if response.status_code != 200:
                    raise IdentityError("Google could not complete sign-in")
                tokens = self._json(response)
        token = tokens.get("id_token") if isinstance(tokens, dict) else None
        if not isinstance(token, str) or len(token) > 16384:
            raise IdentityError("Google did not return a valid sign-in token")
        try:
            if self.google_token_verifier:
                claims = self.google_token_verifier(token, self.settings.google_client_id)
            else:
                from google.auth.transport.requests import Request as GoogleRequest
                from google.oauth2 import id_token
                with requests.Session() as google_session:
                    google_request = GoogleRequest(google_session)

                    def bounded_google_request(url, **kwargs):
                        kwargs["timeout"] = 5
                        return google_request(url, **kwargs)

                    claims = id_token.verify_oauth2_token(token, bounded_google_request, self.settings.google_client_id)
        except Exception:
            raise IdentityError("Google sign-in could not be verified") from None
        if not isinstance(claims, dict) or claims.get("iss") not in {"accounts.google.com", "https://accounts.google.com"}:
            raise IdentityError("Google sign-in could not be verified")
        if not hmac.compare_digest(str(claims.get("nonce", "")), transaction["nonce"]):
            raise IdentityError("Google sign-in could not be verified")
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject or len(subject) > 512:
            raise IdentityError("Google did not return a valid account identity")
        return subject

    def _authenticate_tiktok(self, code):
        redirect_uri = self.settings.redirect_uri("tiktok")
        with self._client() as client:
            with client.stream(
                "POST", TIKTOK_TOKEN,
                data={
                    "client_key": self.settings.tiktok_client_key,
                    "client_secret": self.settings.tiktok_client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                },
            ) as response:
                if response.status_code != 200:
                    raise IdentityError("TikTok could not complete sign-in")
                tokens = self._json(response)
            if not isinstance(tokens, dict) or not isinstance(tokens.get("access_token"), str):
                raise IdentityError("TikTok did not return a valid sign-in token")
            access_token = tokens["access_token"]
            if len(access_token) > 8192:
                raise IdentityError("TikTok did not return a valid sign-in token")
            with client.stream(
                "GET", TIKTOK_USER_INFO, params={"fields": "open_id"},
                headers={"Authorization": f"Bearer {access_token}"},
            ) as response:
                if response.status_code != 200:
                    raise IdentityError("TikTok account identity could not be verified")
                profile = self._json(response)
        try:
            subject = profile["data"]["user"]["open_id"]
            provider_error = profile["error"].get("code", "ok")
        except (KeyError, TypeError):
            raise IdentityError("TikTok returned an invalid account identity") from None
        if provider_error not in {"ok", ""} or not isinstance(subject, str) or not subject or len(subject) > 512:
            raise IdentityError("TikTok returned an invalid account identity")
        return subject
