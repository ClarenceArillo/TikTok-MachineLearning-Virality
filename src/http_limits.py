"""Streaming body limits without buffering uploaded videos in application memory."""
import secrets
import os
import ipaddress
import sqlite3
from urllib.parse import urlsplit

from starlette.responses import JSONResponse
from starlette.formparsers import MultiPartException
from starlette.concurrency import run_in_threadpool


class BodyLimitExceeded(MultiPartException):
    pass


class RequestLimitsMiddleware:
    def __init__(self, app, upload_bytes=50 * 1024 * 1024, security=None, store=None, identity_store=None, session_cookie_name="reach_session"):
        self.app = app
        self.upload_bytes = upload_bytes
        self.security = security
        self.store = store
        self.identity_store = identity_store
        self.session_cookie_name = session_cookie_name

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        original_send = send
        exceeded = False
        limit_body_sent = False
        limit_response = b'{"detail":"Request body exceeds the endpoint size limit"}'

        async def send_with_headers(message):
            nonlocal limit_body_sent
            if exceeded:
                if message["type"] == "http.response.start":
                    message = {**message, "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(limit_response)).encode())]}
                elif message["type"] == "http.response.body":
                    if limit_body_sent:
                        return
                    limit_body_sent = True
                    message = {"type": "http.response.body", "body": limit_response, "more_body": False}
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {key.lower() for key, _ in headers}
                defaults = [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"), (b"x-frame-options", b"DENY"), (b"permissions-policy", b"camera=(), microphone=(), geolocation=()")]
                headers.extend((key, value) for key, value in defaults if key not in present)
                if scope["path"] not in set() and b"content-security-policy" not in present:
                    headers.append((b"content-security-policy", b"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'; connect-src 'self'"))
                if scope.get("scheme") == "https":
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                if scope["path"].startswith("/api/"):
                    headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": headers}
            await original_send(message)

        send = send_with_headers
        headers = dict(scope["headers"])
        client = scope.get("client") or ("unknown", 0)
        if self.store is not None and scope["path"] not in {"/health/live", "/health/ready"}:
            try:
                retry = await run_in_threadpool(self.store.consume_rate, str(client[0]), scope["path"], self.security)
            except sqlite3.Error:
                return await JSONResponse({"detail": "Security state is unavailable; try again later"}, status_code=503)(scope, receive, send)
            if retry:
                return await JSONResponse({"detail": "Request rate limit exceeded. Wait before retrying."}, status_code=429, headers={"Retry-After": str(retry)})(scope, receive, send)
        if scope["method"] not in {"POST", "PUT", "PATCH"}:
            return await self.app(scope, receive, send)
        origin = headers.get(b"origin")
        host = headers.get(b"host", b"").decode("latin-1").lower()
        if headers.get(b"sec-fetch-site") == b"cross-site":
            return await JSONResponse({"detail": "Cross-site requests are not allowed"}, status_code=403)(scope, receive, send)
        if origin:
            try:
                parsed = urlsplit(origin.decode("latin-1"))
                valid_origin = parsed.scheme in {"http", "https"} and parsed.scheme == scope.get("scheme", "http") and parsed.netloc.lower() == host and not parsed.path and not parsed.query and not parsed.fragment
            except ValueError:
                valid_origin = False
            if not valid_origin:
                return await JSONResponse({"detail": "Request origin is not allowed"}, status_code=403)(scope, receive, send)
        expected = os.getenv("VIRALITY_API_KEY", "")
        authenticated_user = None
        if scope["path"].startswith("/api/") and scope["method"] in {"POST", "PUT", "PATCH"} and self.identity_store is not None:
            try:
                from http.cookies import SimpleCookie
                cookies = SimpleCookie()
                cookies.load(headers.get(b"cookie", b"").decode("latin-1"))
                morsel = cookies.get(self.session_cookie_name)
                if morsel is not None:
                    authenticated_user = await run_in_threadpool(self.identity_store.session, morsel.value)
            except sqlite3.Error:
                return await JSONResponse({"detail": "Identity state is unavailable; try again later"}, status_code=503)(scope, receive, send)
            if authenticated_user is not None:
                scope.setdefault("state", {})["authenticated_user"] = authenticated_user
        api_key_valid = bool(expected and secrets.compare_digest(headers.get(b"x-api-key", b""), expected.encode()))
        try:
            local_loopback = ipaddress.ip_address(client[0]).is_loopback
        except ValueError:
            local_loopback = client[0] == "testclient"
        local_preview = self.security is not None and self.security.app_env == "local" and local_loopback
        if scope["path"].startswith("/api/") and expected and not api_key_valid and authenticated_user is None and not local_preview:
            return await JSONResponse({"detail": "Sign in or provide an authorized API key"}, status_code=401)(scope, receive, send)
        if scope["path"].startswith("/api/") and not expected and self.security is not None and self.security.app_env == "production" and authenticated_user is None:
            return await JSONResponse({"detail": "Sign in to use this workspace"}, status_code=401)(scope, receive, send)
        if scope["path"].startswith("/api/") and not expected and (self.security is None or self.security.app_env != "production"):
            try:
                local = ipaddress.ip_address(client[0]).is_loopback
            except ValueError:
                local = client[0] == "testclient"
            if not local:
                return await JSONResponse({"detail": "A server access key is required for non-loopback API clients"}, status_code=401)(scope, receive, send)
        maximum = self.upload_bytes + 65536 if scope["path"] == "/api/video" else 65536
        length = headers.get(b"content-length")
        if length and (len(length) > 12 or not length.isdigit() or int(length) > maximum):
            return await JSONResponse({"detail": "Request body exceeds the endpoint's size limit"}, status_code=413)(scope, receive, send)
        received = 0

        async def limited_receive():
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > maximum:
                    exceeded = True
                    raise BodyLimitExceeded("Request body exceeds the endpoint size limit")
            return message

        try:
            await self.app(scope, limited_receive, send)
        except BodyLimitExceeded:
            await JSONResponse({"detail": "Request body exceeds the endpoint's size limit"}, status_code=413)(scope, receive, send)
