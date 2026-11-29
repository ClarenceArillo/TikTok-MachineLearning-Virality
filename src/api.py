"""Metadata prediction, observed TikTok reach, and uploaded video analysis."""
import asyncio
from contextlib import asynccontextmanager, suppress
import logging
import os
import secrets
import hashlib
import ipaddress
from html import escape as html_escape
import sqlite3
import json
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import httpx
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware
from threadpoolctl import threadpool_limits

from src.config import ROOT, resolve
from src.creator_analytics import attach_interpretation, draft_analytics, published_analytics
from src.creator_coach import COACH_VERSION
from src.http_limits import RequestLimitsMiddleware
from src.inference import benchmark_snapshot, predict_metadata
from src.identity import IdentityError, IdentityProvider, IdentitySettings, IdentityStore
from src.media import GeminiReviewer, probe_video
from src.model import ProbabilityBlend, load_bundle
from src.schemas import BenchmarkInput, LinkInput, Market, PredictionInput, PublicationContext, validate_snapshot_history
from src.settings import MediaSettings
from src.security import SecuritySettings
from src.security_state import SecurityStore, review_key
from src.tiktok import TikTokInspector, validate_tiktok_url
from src.strategies import COMMERCE_GOALS, strategy_pack, dataset_registry
from src.trends import TrendHub, stable_review_analytics
from src.schemas import CreatorGoal, PerformanceInput, CommerceAnalysisInput


def authorize(request: Request, x_api_key: str | None = Header(default=None)):
    expected = os.getenv("VIRALITY_API_KEY")
    if expected and x_api_key is not None and secrets.compare_digest(x_api_key.encode(), expected.encode()):
        request.state.principal = "api:" + hashlib.sha256(x_api_key.encode()).hexdigest()
        return
    identity = getattr(request.state, "authenticated_user", None)
    if identity is None:
        try:
            identity = request.app.state.identity_store.session(request.cookies.get(request.app.state.identity_settings.session_cookie_name))
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="Identity state is unavailable; try again later") from None
    if identity is not None:
        request.state.principal = "user:" + identity["user_id"]
        return
    client_host = request.client.host if request.client else ""
    local_preview = request.app.state.identity_settings.app_env == "local" and _is_loopback(client_host)
    if not local_preview and (expected or request.app.state.identity_settings.auth_required):
        raise HTTPException(status_code=401, detail="Sign in or provide an authorized API key")
    request.state.principal = "local"


def _is_loopback(host):
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def review_principal(principal):
    """Keep the pre-login API-key cache scope stable while scoping OAuth users."""
    if isinstance(principal, str) and principal.startswith("api:"):
        return principal.removeprefix("api:")
    source = principal or os.getenv("VIRALITY_API_KEY", "local")
    return hashlib.sha256(source.encode()).hexdigest()


def require_model(request: Request):
    bundle = getattr(request.app.state, "bundle", None)
    if bundle is None:
        raise HTTPException(status_code=503, detail="Model unavailable. Train or mount a compatible model artifact; see README.")
    return bundle


class PublicAssets(StaticFiles):
    """Serve browser assets only; do not expose auth-gated HTML through /assets."""

    allowed = frozenset({"app.js", "analytics.js", "style.css", "favicon.svg"})

    async def get_response(self, path, scope):
        if path not in self.allowed:
            raise HTTPException(status_code=404, detail="Not found")
        return await super().get_response(path, scope)


def create_app(model_path=None, *, media_settings=None, http_transport=None, gemini_reviewer=None, security_settings=None, identity_settings=None, identity_http_transport=None, google_token_verifier=None, trend_http_transport=None):
    load_dotenv(ROOT / ".env", override=False)
    selected_path = resolve(model_path or os.getenv("VIRALITY_MODEL_PATH", "models/virality.joblib"))
    settings = media_settings or MediaSettings.from_environment()
    security = security_settings or SecuritySettings.from_environment()
    identity_config = identity_settings or IdentitySettings.from_environment()
    if security.app_env != identity_config.app_env:
        raise ValueError("Security and identity APP_ENV settings must match")
    public_host = urlsplit(identity_config.public_base_url).hostname.lower()
    if security.app_env == "production" and public_host not in {host.lower() for host in security.allowed_hosts}:
        raise ValueError("PUBLIC_BASE_URL hostname must be included in ALLOWED_HOSTS")
    identity_store = IdentityStore(identity_config.state_path)
    identity_provider = IdentityProvider(identity_config, identity_store, http_transport=identity_http_transport, google_token_verifier=google_token_verifier)
    store = SecurityStore(security.state_path)

    @asynccontextmanager
    async def lifespan(application):
        application.state.bundle = None
        try:
            bundle = load_bundle(selected_path)
            pipelines = [bundle.pipeline]
            while pipelines:
                classifier = pipelines.pop().named_steps.get("model")
                if isinstance(classifier, ProbabilityBlend):
                    pipelines.extend(classifier.estimators)
                elif hasattr(classifier, "n_jobs"):
                    classifier.n_jobs = 1
            application.state.bundle = bundle
        except Exception as error:
            logging.getLogger(__name__).error("Model load failed (%s); train or mount a compatible artifact", type(error).__name__)
        application.state.video_slots = asyncio.Semaphore(2)
        application.state.link_slots = asyncio.Semaphore(8)
        application.state.coach_slots = asyncio.Semaphore(2)
        application.state.reviewer = gemini_reviewer or GeminiReviewer(settings)
        application.state.security_store = store
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(8, connect=3), follow_redirects=False,
            limits=httpx.Limits(max_connections=12, max_keepalive_connections=6), transport=http_transport,
        ) as client:
            application.state.inspector = TikTokInspector(client, token=settings.tiktok_token)
            async with httpx.AsyncClient(timeout=httpx.Timeout(10, connect=3), follow_redirects=False,
                                         transport=trend_http_transport, limits=httpx.Limits(max_connections=4)) as trend_client:
                application.state.trends = TrendHub(
                    trend_client, advertiser_id=os.getenv("TIKTOK_DISCOVERY_ADVERTISER_ID", "").strip(),
                    token=os.getenv("TIKTOK_DISCOVERY_ACCESS_TOKEN", "").strip(),
                )
                enabled = os.getenv("TRENDS_ENABLED", "true").lower() == "true"
                task = asyncio.create_task(application.state.trends.run()) if enabled else None
                try:
                    with threadpool_limits(limits=2):
                        yield
                finally:
                    if task:
                        task.cancel()
                        with suppress(asyncio.CancelledError):
                            await task

    application = FastAPI(title="TikTok Reach Lab", version="1.5.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    application.add_middleware(RequestLimitsMiddleware, upload_bytes=settings.max_upload_bytes, security=security, store=store, identity_store=identity_store, session_cookie_name=identity_config.session_cookie_name)
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=list(security.allowed_hosts), www_redirect=False)
    application.mount("/assets", PublicAssets(directory=ROOT / "web"), name="assets")

    @application.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        details = [{"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]} for item in error.errors()]
        return JSONResponse(status_code=422, content={"detail": details})

    application.state.identity_store = identity_store
    application.state.identity_settings = identity_config
    application.state.identity_provider = identity_provider

    @application.get("/", include_in_schema=False)
    def landing():
        return FileResponse(ROOT / "web" / "landing.html", headers={"Cache-Control": "no-store"})

    def read_public_page(name):
        return (ROOT / "web" / name).read_text(encoding="utf-8")

    def browser_identity(request):
        try:
            return identity_store.session(request.cookies.get(identity_config.session_cookie_name))
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="Identity state is unavailable; try again later") from None

    @application.get("/login", include_in_schema=False)
    def login(request: Request, error: str | None = None):
        if identity_config.auth_required and browser_identity(request):
            return RedirectResponse("/dashboard", status_code=303, headers={"Cache-Control": "no-store"})
        page = read_public_page("login.html")
        for provider, label, symbol in (
            ("google", "Continue with Google", "G"),
            ("tiktok", "Continue with TikTok", "♪"),
        ):
            placeholder = f"__{provider.upper()}_BUTTON__"
            if identity_config.configured(provider):
                button = f'<a class="provider-button" href="/auth/login/{provider}"><span class="provider-symbol" aria-hidden="true">{symbol}</span><span>{label}</span><span class="provider-arrow" aria-hidden="true">→</span></a>'
            else:
                button = f'<div class="provider-button is-unavailable" aria-disabled="true"><span class="provider-symbol" aria-hidden="true">{symbol}</span><span>{label}<small>Not configured on this server</small></span></div>'
            page = page.replace(placeholder, button)
        notices = {
            "provider": "Sign-in could not be completed. Try again or choose the other provider.",
            "unavailable": "That sign-in option is not configured on this server yet.",
        }
        page = page.replace("__LOGIN_NOTICE__", f'<p class="login-notice" role="alert">{notices.get(error or "", "")}</p>' if error in notices else "")
        if not identity_config.auth_required:
            page = page.replace("__LOCAL_PREVIEW__", '<a class="text-link" href="/dashboard">Open the local workspace without signing in <span aria-hidden="true">→</span></a>')
        else:
            page = page.replace("__LOCAL_PREVIEW__", "")
        return HTMLResponse(page, headers={"Cache-Control": "no-store"})

    @application.get("/dashboard", include_in_schema=False)
    def dashboard(request: Request):
        if identity_config.auth_required and not browser_identity(request):
            return RedirectResponse("/login", status_code=303, headers={"Cache-Control": "no-store"})
        return FileResponse(ROOT / "web" / "index.html", headers={"Cache-Control": "no-store"})

    @application.get("/privacy", include_in_schema=False)
    def privacy():
        return public_policy("privacy.html")

    @application.get("/terms", include_in_schema=False)
    def terms():
        return public_policy("terms.html")

    def public_policy(name):
        page = read_public_page(name)
        controller = html_escape(identity_config.controller_name or "the local development operator", quote=True)
        page = page.replace("the configured service operator", controller)
        if identity_config.privacy_contact_email:
            contact = html_escape(identity_config.privacy_contact_email, quote=True)
            replacement = f'<a href="mailto:{contact}">{contact}</a>'
        else:
            replacement = "the service operator through its configured contact channel"
        page = page.replace("the service operator's privacy contact", replacement)
        return HTMLResponse(page, headers={"Cache-Control": "no-store"})

    @application.get("/api/session", include_in_schema=False)
    def current_session(request: Request):
        identity = browser_identity(request)
        return {"authenticated": identity is not None, "provider": identity["provider"] if identity else None, "auth_required": identity_config.auth_required}

    @application.get("/auth/login/{provider}", include_in_schema=False)
    def start_sign_in(provider: str, request: Request):
        transaction_cookie = identity_config.transaction_cookie_name
        browser_id = request.cookies.get(transaction_cookie) or secrets.token_urlsafe(32)
        try:
            destination = identity_provider.authorization_url(provider, browser_id)
        except IdentityError:
            return RedirectResponse("/login?error=unavailable", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="Identity state is unavailable; try again later") from None
        response = RedirectResponse(destination, status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        response.set_cookie(transaction_cookie, browser_id, max_age=600, httponly=True, secure=identity_config.secure_cookies, samesite="lax", path="/")
        return response

    def failed_sign_in():
        response = RedirectResponse("/login?error=provider", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        response.delete_cookie(identity_config.transaction_cookie_name, path="/", secure=identity_config.secure_cookies, httponly=True, samesite="lax")
        return response

    @application.get("/auth/callback/{provider}", include_in_schema=False)
    def finish_sign_in(provider: str, request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
        if provider not in {"google", "tiktok"}:
            return failed_sign_in()
        try:
            transaction = identity_store.consume_transaction(provider, state, request.cookies.get(identity_config.transaction_cookie_name))
            if transaction is None or error or not code:
                raise IdentityError("Sign-in transaction could not be verified")
            subject = identity_provider.authenticate(provider, code, transaction)
            session_id = identity_store.create_session(provider, subject)
        except (IdentityError, sqlite3.Error, httpx.HTTPError):
            return failed_sign_in()
        response = RedirectResponse("/dashboard", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        response.set_cookie(identity_config.session_cookie_name, session_id, max_age=12 * 60 * 60, httponly=True, secure=identity_config.secure_cookies, samesite="lax", path="/")
        response.delete_cookie(identity_config.transaction_cookie_name, path="/", secure=identity_config.secure_cookies, httponly=True, samesite="lax")
        return response

    @application.post("/auth/logout", include_in_schema=False)
    def logout(request: Request):
        identity_store.revoke_session(request.cookies.get(identity_config.session_cookie_name))
        response = RedirectResponse("/login", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        response.delete_cookie(identity_config.session_cookie_name, path="/", secure=identity_config.secure_cookies, httponly=True, samesite="lax")
        return response

    @application.get("/health/live")
    def live():
        return {"status": "alive"}

    @application.get("/health/ready")
    def ready(bundle=Depends(require_model)):
        return {"status": "ready", "run_id": bundle.metadata["run_id"]}

    @application.get("/api/model")
    def model_info(bundle=Depends(require_model)):
        return bundle.metadata

    @application.get("/api/capabilities")
    def capabilities():
        return {**settings.public_info(), "gemini_auth_configured": bool(os.getenv("VIRALITY_API_KEY")), "gemini_daily_call_limit": security.gemini_daily_limit, "durable_review_reuse": True, "api_docs_enabled": security.app_env != "production", "auth_required": identity_config.auth_required}

    @application.get("/api/strategies")
    def strategies(goal: CreatorGoal = "seller", market: str = "PH"):
        if market not in {"PH", "global", "TW"}:
            raise HTTPException(status_code=422, detail="Choose PH, global or TW")
        return strategy_pack(goal, market)

    @application.get("/api/trends")
    def trends(request: Request, market: Market = "PH"):
        return JSONResponse(request.app.state.trends.snapshot(market), headers={"Cache-Control": "no-store"})

    @application.get("/api/commerce-data")
    def commerce_data():
        return dataset_registry()

    async def published_review(request, include, analytics, inspection, bundle, has_data=True):
        trends = getattr(request.app.state, "trends", None)
        if trends is not None:
            trends.attach(analytics, inspection.get("title", ""))
        if not include:
            return {"status": "not_requested", "message": "Your analytics were calculated locally."}
        unavailable = cloud_unavailable(settings, has_data)
        if unavailable is not None:
            return unavailable
        slots = getattr(request.app.state, "coach_slots", None)
        if slots is None:
            return {"status": "busy", "message": "AI interpretation is starting. Your measured analytics are ready."}
        if slots.locked():
            return {"status": "busy", "message": "AI interpretation is busy. Your measured analytics remain available."}
        async with slots:
            return await run_in_threadpool(durable_snapshot, inspection, analytics, bundle, settings, security, store,
                                           request.app.state.reviewer, request.state.principal)

    @application.post("/api/commerce-report", dependencies=[Depends(authorize)])
    async def analyze_commerce(payload: CommerceAnalysisInput, request: Request):
        require_coaching_consent(payload)
        report, analytics = published_analytics(None, None, {}, None, payload.goal, payload.audience, payload.commerce,
                                               payload.commerce_snapshot, watch=payload.watch, video_views=payload.video_views)
        review = await published_review(request, payload.include_gemini, analytics,
                                        {"video_id": "manual-commerce", "title": payload.caption}, None)
        return {"creator_report": attach_interpretation(report, review, analytics), "ai_interpretation": review,
                "provider_called": review.get("cache_hit") is False}

    @application.post("/api/predict", dependencies=[Depends(authorize)])
    def predict(payload: PredictionInput, bundle=Depends(require_model)):
        return predict_metadata(payload, bundle)

    @application.post("/api/benchmark", dependencies=[Depends(authorize)])
    async def benchmark(payload: PerformanceInput, request: Request):
        require_coaching_consent(payload)
        bundle = getattr(request.app.state, "bundle", None)
        needs_benchmark = payload.goal not in COMMERCE_GOALS and not (payload.prior_snapshots or payload.watch)
        if bundle is None and needs_benchmark:
            require_model(request)
        comparison = None
        warning = "The historical reference model is unavailable."
        if bundle is not None:
            try:
                comparison = benchmark_snapshot(payload, bundle)
            except ValueError as error:
                if needs_benchmark:
                    raise HTTPException(status_code=422, detail=str(error)) from error
                warning = str(error)
        report, analytics = published_analytics(payload, comparison, {}, bundle, payload.goal, payload.audience, payload.commerce,
                                               payload.commerce_snapshot, market=payload.market,
                                               prior_snapshots=payload.prior_snapshots, watch=payload.watch)
        review = await published_review(request, payload.include_gemini, analytics,
                                        {"video_id": "manual-performance", "title": payload.caption}, bundle)
        comparison = comparison or {"views": payload.views, "benchmark_status": "unsupported", "benchmark_warning": warning}
        return {**comparison, "creator_report": attach_interpretation(report, review, analytics), "ai_interpretation": review}

    @application.post("/api/inspect-link", dependencies=[Depends(authorize)])
    async def inspect_link(payload: LinkInput, request: Request):
        require_coaching_consent(payload)
        try:
            validate_tiktok_url(payload.url)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        if payload.snapshot is not None:
            inspection = await request.app.state.inspector.inspect(payload.url, allow_network=False)
        else:
            slots = request.app.state.link_slots
            if slots.locked():
                raise HTTPException(status_code=429, detail="Link inspection is busy. Try again shortly.")
            async with slots:
                try:
                    async with asyncio.timeout(25):
                        inspection = await request.app.state.inspector.inspect(payload.url)
                except TimeoutError:
                    raise HTTPException(status_code=504, detail="TikTok inspection timed out. Try a full video link or enter a snapshot manually.") from None
        snapshot = payload.snapshot
        snapshot_source = "user_supplied" if snapshot is not None else inspection["source"]
        if snapshot is None and inspection["counts"].get("views") is not None and inspection.get("age_days") is not None:
            try:
                snapshot = BenchmarkInput(age_days=inspection["age_days"], **inspection["counts"])
            except ValidationError:
                inspection["warnings"].append("The available counts/age are outside the supported comparison range.")
        try:
            validate_snapshot_history(payload.prior_snapshots, snapshot)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        comparison = None
        bundle = request.app.state.bundle
        if snapshot is not None and bundle is not None:
            try:
                comparison = benchmark_snapshot(snapshot, bundle)
            except ValueError as error:
                inspection["warnings"].append(str(error))
        elif snapshot is not None:
            inspection["warnings"].append("The reference model is unavailable; no benchmark was calculated.")
        report, analytics = published_analytics(snapshot, comparison, {**inspection, "snapshot_source": snapshot_source}, bundle,
                                               payload.goal, payload.audience, payload.commerce, payload.commerce_snapshot,
                                               market=payload.market, prior_snapshots=payload.prior_snapshots, watch=payload.watch)
        review = await published_review(request, payload.include_gemini, analytics,
                                        {**inspection, "title": payload.caption or inspection.get("title") or ""},
                                        bundle, snapshot is not None)
        return {
            "status": "complete" if comparison is not None else "needs_snapshot" if snapshot is None else "benchmark_unavailable",
            "inspection": inspection, "comparison": comparison, "snapshot_source": snapshot_source,
            "creator_report": attach_interpretation(report, review, analytics), "ai_interpretation": review,
        }

    @application.post(
        "/api/video", dependencies=[Depends(authorize)],
        openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
            "type": "object", "required": ["video", "context"], "properties": {
                "video": {"type": "string", "format": "binary"},
                "context": {"type": "string", "description": "PublicationContext JSON, excluding duration; duration is decoded from the file"},
                "include_gemini": {"type": "boolean", "default": False},
                "consent": {"type": "boolean", "default": False},
            },
        }}}}},
    )
    async def analyze_video(request: Request, bundle=Depends(require_model)):
        slots = request.app.state.video_slots
        if slots.locked():
            raise HTTPException(status_code=429, detail="Both video analysis slots are busy. Try again shortly.")
        async with slots:
            async with request.form(max_files=1, max_fields=3, max_part_size=65536) as form:
                if set(form.keys()) - {"video", "context", "include_gemini", "consent"}:
                    raise HTTPException(status_code=422, detail="Unexpected video upload fields")
                video = form.get("video")
                if not isinstance(video, UploadFile) or video.size is None or video.size == 0:
                    raise HTTPException(status_code=422, detail="Select a nonempty video file")
                if video.size > settings.max_upload_bytes:
                    raise HTTPException(status_code=413, detail="Video exceeds the 50 MiB upload limit")
                try:
                    publication = PublicationContext.model_validate_json(form.get("context", "{}"))
                except (ValidationError, TypeError):
                    raise HTTPException(status_code=422, detail="context must be valid publication metadata JSON with a timezone-aware scheduled_at; duration and outcomes are not allowed") from None
                review_flag = form.get("include_gemini", "false")
                consent_flag = form.get("consent", "false")
                if review_flag not in {"true", "false"} or consent_flag not in {"true", "false"}:
                    raise HTTPException(status_code=422, detail="include_gemini and consent must be true or false")
                if review_flag == "true" and consent_flag != "true":
                    raise HTTPException(status_code=422, detail="Consent is required before sending your video to Google Gemini")
                try:
                    media = await run_in_threadpool(probe_video, video.file, settings.max_video_seconds)
                except ValueError as error:
                    raise HTTPException(status_code=422, detail=str(error)) from error
                payload = PredictionInput(duration=media["duration"], **publication.model_dump())
                prediction = await run_in_threadpool(predict_metadata, payload, bundle)
                report, analytics = draft_analytics(media, publication, prediction, bundle)
                if publication.trend_id:
                    analytics["selected_trend"] = publication.trend_id
                trend_subject = " ".join([publication.caption, *publication.challenges])[:15000]
                request.app.state.trends.attach(analytics, trend_subject, publication.trend_id)
                review = {"status": "not_requested", "message": "Gemini review was not requested. This video was analyzed locally."}
                if review_flag == "true":
                    review = cloud_unavailable(settings)
                    if review is None:
                        coach_slots = request.app.state.coach_slots
                        if coach_slots.locked():
                            review = {"status": "busy", "message": "AI interpretation is busy. Your local analysis remains available."}
                        else:
                            async with coach_slots:
                                review = await run_in_threadpool(durable_review, video.file, media, publication, settings, security, store, request.app.state.reviewer, analytics, bundle.metadata["run_id"], request.state.principal)
                checks = [f"Decoded {media['width']} x {media['height']} {media['orientation']} video, {media['duration']:g} seconds."]
                checks.append("An audio track is present; audibility and music origin need content review." if media["has_audio"] else "No audio track was detected. This may be intentional for a silent video.")
                return {
                    "media": media, "prediction": prediction, "creative_review": review, "local_checks": checks,
                    "creator_report": attach_interpretation(report, review, analytics),
                    "interpretation": "The ML model supplies a limited historical signal and training references. Optional Gemini interpretation uses that evidence and, for uploads, direct video observations to propose focused edits. It cannot change the measured metrics or model prediction.",
                }

    return application


def require_coaching_consent(payload):
    if payload.include_gemini and not payload.consent:
        raise HTTPException(status_code=422, detail="Consent is required before sending caption and performance analytics to Google Gemini")


def cloud_unavailable(settings, has_snapshot=True):
    if not has_snapshot:
        return {"status": "needs_snapshot", "message": "Add recorded views and post age before requesting AI interpretation. No Google request was made."}
    if not settings.gemini_key:
        return {"status": "not_configured", "message": "Add GEMINI_API_KEY to enable the optional interpreter. No Google request was made."}
    if not os.getenv("VIRALITY_API_KEY"):
        return {"status": "auth_required", "message": "Set VIRALITY_API_KEY on the server before enabling paid interpretation. No Google request was made."}
    return None


def durable_review(stream, media, publication, settings, security, store, reviewer, analytics=None, run_id=None, principal=None):
    digest = hashlib.sha256()
    stream.seek(0)
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    stream.seek(0)
    review_principal_id = review_principal(principal)
    context = {"version": COACH_VERSION, "kind": "draft", "analytics": stable_review_analytics(analytics), "run_id": run_id} if analytics is not None else None
    identifier = review_key(digest.hexdigest(), publication.caption, settings.gemini_model, review_principal_id, context=context)
    invoke = (lambda: reviewer.review(stream, media, publication, analytics)) if analytics is not None else (lambda: reviewer.review(stream, media, publication))
    return reserved_review(identifier, security, store, invoke)


def durable_snapshot(inspection, analytics, bundle, settings, security, store, reviewer, principal=None):
    identity = inspection.get("video_id") or inspection["url"]
    content_hash = hashlib.sha256(identity.encode()).hexdigest()
    review_principal_id = review_principal(principal)
    context = {"version": COACH_VERSION, "kind": "published", "analytics": stable_review_analytics(analytics), "run_id": bundle.metadata["run_id"] if bundle is not None else None}
    identifier = review_key(content_hash, inspection.get("title", ""), settings.gemini_model, review_principal_id, context=context)
    return reserved_review(identifier, security, store, lambda: reviewer.interpret(analytics, inspection.get("title", "")))


def reserved_review(identifier, security, store, invoke):
    """Reserve durably before any provider work; failures never trigger automatic retries."""
    try:
        reservation = store.claim_review(identifier, security.gemini_daily_limit)
        if reservation["state"] == "cached":
            return {**reservation["result"], "cache_hit": True, "review_id": identifier, "reuse_notice": "Saved review reused. No new Gemini request was made."}
        messages = {
            "pending": "This review is running or a previous attempt was interrupted. It will not be retried automatically because the provider may already have processed it.",
            "budget_exhausted": "The daily Gemini attempt limit has been reached. No new Google request was made.",
            "storage_full": "The durable review store is full. An operator must manage stored reviews before new paid requests can run.",
        }
        if reservation["state"] != "claimed":
            return {"status": reservation["state"], "message": messages[reservation["state"]], "review_id": identifier}
        try:
            result = invoke()
        except Exception:
            result = {"status": "failed", "message": "The review attempt failed. The reservation is retained to prevent an automatic paid retry."}
        store.finish_review(identifier, result)
        return {**result, "cache_hit": False, "review_id": identifier}
    except (sqlite3.Error, ValueError):
        return {"status": "state_unavailable", "message": "Durable review state could not be saved. Automatic provider retries are blocked; contact the operator."}


app = create_app()
