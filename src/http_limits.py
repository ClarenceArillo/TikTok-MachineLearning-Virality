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
    def __init__(self, app, upload_bytes=50 * 1024 * 1024, security=None, store=None):
        self.app = app
        self.upload_bytes = upload_bytes
        self.security = security
        self.store = store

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
                headers.extend([(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"same-origin"), (b"x-frame-options", b"DENY"), (b"permissions-policy", b"camera=(), microphone=(), geolocation=()")])
                if scope["path"] not in {"/docs", "/redoc"}:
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
        if scope["path"].startswith("/api/") and expected and not secrets.compare_digest(headers.get(b"x-api-key", b""), expected.encode()):
            return await JSONResponse({"detail": "A valid X-API-Key header is required"}, status_code=401)(scope, receive, send)
        if scope["path"].startswith("/api/") and not expected:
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
