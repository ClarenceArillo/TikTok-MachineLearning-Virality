"""Metadata prediction, observed TikTok reach, and uploaded video analysis."""
import asyncio
from contextlib import asynccontextmanager
import logging
import os
import secrets
import hashlib
import sqlite3
import json

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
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
from src.media import GeminiReviewer, probe_video
from src.model import load_bundle
from src.schemas import BenchmarkInput, LinkInput, PredictionInput, PublicationContext
from src.settings import MediaSettings
from src.security import SecuritySettings
from src.security_state import SecurityStore, review_key
from src.tiktok import TikTokInspector, validate_tiktok_url
from src.strategies import COMMERCE_GOALS, strategy_pack, dataset_registry
from src.schemas import CreatorGoal, PerformanceInput, CommerceAnalysisInput
from src.commerce import commerce_report


def authorize(x_api_key: str | None = Header(default=None)):
    expected = os.getenv("VIRALITY_API_KEY")
    if expected and (x_api_key is None or not secrets.compare_digest(x_api_key.encode(), expected.encode())):
        raise HTTPException(status_code=401, detail="A valid X-API-Key header is required")


def require_model(request: Request):
    bundle = request.app.state.bundle
    if bundle is None:
        raise HTTPException(status_code=503, detail="Model unavailable. Train or mount a compatible model artifact; see README.")
    return bundle


def create_app(model_path=None, *, media_settings=None, http_transport=None, gemini_reviewer=None, security_settings=None):
    load_dotenv(ROOT / ".env", override=False)
    selected_path = resolve(model_path or os.getenv("VIRALITY_MODEL_PATH", "models/virality.joblib"))
    settings = media_settings or MediaSettings.from_environment()
    security = security_settings or SecuritySettings.from_environment()
    store = SecurityStore(security.state_path)

    @asynccontextmanager
    async def lifespan(application):
        application.state.bundle = None
        try:
            bundle = load_bundle(selected_path)
            classifier = bundle.pipeline.named_steps.get("model")
            if hasattr(classifier, "n_jobs"):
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
            with threadpool_limits(limits=2):
                yield

    application = FastAPI(title="TikTok Reach Lab", version="1.3.0", lifespan=lifespan, docs_url=None if security.app_env == "production" else "/docs", redoc_url=None if security.app_env == "production" else "/redoc", openapi_url=None if security.app_env == "production" else "/openapi.json")
    application.add_middleware(RequestLimitsMiddleware, upload_bytes=settings.max_upload_bytes, security=security, store=store)
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=list(security.allowed_hosts), www_redirect=False)
    application.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")

    @application.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        details = [{"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]} for item in error.errors()]
        return JSONResponse(status_code=422, content={"detail": details})

    @application.get("/", include_in_schema=False)
    def index():
        return FileResponse(ROOT / "web" / "index.html")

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
        return {**settings.public_info(), "gemini_auth_configured": bool(os.getenv("VIRALITY_API_KEY")), "gemini_daily_call_limit": security.gemini_daily_limit, "durable_review_reuse": True, "api_docs_enabled": security.app_env != "production"}

    @application.get("/api/strategies")
    def strategies(goal: CreatorGoal = "seller", market: str = "PH"):
        if market not in {"PH", "global", "TW"}:
            raise HTTPException(status_code=422, detail="Choose PH, global or TW")
        return strategy_pack(goal, market)

    @application.get("/api/commerce-data")
    def commerce_data():
        return dataset_registry()

    @application.post("/api/commerce-report", dependencies=[Depends(authorize)])
    def analyze_commerce(payload: CommerceAnalysisInput):
        report, _, _ = commerce_report("published", payload.goal, payload.audience, payload.commerce, payload.commerce_snapshot, payload.video_views)
        return {"creator_report": {"mode": "published", "source": "analytics", **report}, "provider_called": False}

    @application.post("/api/predict", dependencies=[Depends(authorize)])
    def predict(payload: PredictionInput, bundle=Depends(require_model)):
        return predict_metadata(payload, bundle)

    @application.post("/api/benchmark", dependencies=[Depends(authorize)])
    def benchmark(payload: PerformanceInput, bundle=Depends(require_model)):
        try:
            comparison = benchmark_snapshot(payload, bundle)
            report, _ = published_analytics(payload, comparison, {}, bundle, payload.goal, payload.audience, payload.commerce, payload.commerce_snapshot)
            return {**comparison, "creator_report": report}
        except ValueError as error:
            if payload.goal in COMMERCE_GOALS:
                report, _ = published_analytics(payload, None, {}, bundle, payload.goal, payload.audience, payload.commerce, payload.commerce_snapshot)
                return {"views": payload.views, "benchmark_status": "unsupported", "benchmark_warning": str(error), "creator_report": report}
            raise HTTPException(status_code=422, detail=str(error)) from error

    @application.post("/api/inspect-link", dependencies=[Depends(authorize)])
    async def inspect_link(payload: LinkInput, request: Request):
        if payload.include_gemini and not payload.consent:
            raise HTTPException(status_code=422, detail="Consent is required before sending caption and performance analytics to Google Gemini")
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
        comparison = None
        bundle = request.app.state.bundle
        if snapshot is not None and bundle is not None:
            try:
                comparison = benchmark_snapshot(snapshot, bundle)
            except ValueError as error:
                inspection["warnings"].append(str(error))
        elif snapshot is not None:
            inspection["warnings"].append("The reference model is unavailable; no benchmark was calculated.")
        report, analytics = published_analytics(snapshot, comparison, {**inspection, "snapshot_source": snapshot_source}, bundle, payload.goal, payload.audience, payload.commerce, payload.commerce_snapshot)
        review = {"status": "not_requested", "message": "Gemini interpretation was not requested. These analytics were calculated locally."}
        if payload.include_gemini:
            review = cloud_unavailable(settings, snapshot is not None)
            if review is None:
                slots = request.app.state.coach_slots
                if slots.locked():
                    review = {"status": "busy", "message": "AI interpretation is busy. Your measured analytics remain available."}
                else:
                    async with slots:
                        review = await run_in_threadpool(durable_snapshot, inspection, analytics, bundle, settings, security, store, request.app.state.reviewer)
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
                review = {"status": "not_requested", "message": "Gemini review was not requested. This video was analyzed locally."}
                if review_flag == "true":
                    review = cloud_unavailable(settings)
                    if review is None:
                        coach_slots = request.app.state.coach_slots
                        if coach_slots.locked():
                            review = {"status": "busy", "message": "AI interpretation is busy. Your local analysis remains available."}
                        else:
                            async with coach_slots:
                                review = await run_in_threadpool(durable_review, video.file, media, publication, settings, security, store, request.app.state.reviewer, analytics, bundle.metadata["run_id"])
                checks = [f"Decoded {media['width']} x {media['height']} {media['orientation']} video, {media['duration']:g} seconds."]
                checks.append("An audio track is present; audibility and music origin need content review." if media["has_audio"] else "No audio track was detected. This may be intentional for a silent video.")
                return {
                    "media": media, "prediction": prediction, "creative_review": review, "local_checks": checks,
                    "creator_report": attach_interpretation(report, review, analytics),
                    "interpretation": "The ML model supplies a limited historical signal and training references. Optional Gemini interpretation uses that evidence and, for uploads, direct video observations to propose focused edits. It cannot change the measured metrics or model prediction.",
                }

    return application


def cloud_unavailable(settings, has_snapshot=True):
    if not has_snapshot:
        return {"status": "needs_snapshot", "message": "Add recorded views and post age before requesting AI interpretation. No Google request was made."}
    if not settings.gemini_key:
        return {"status": "not_configured", "message": "Add GEMINI_API_KEY to enable the optional interpreter. No Google request was made."}
    if not os.getenv("VIRALITY_API_KEY"):
        return {"status": "auth_required", "message": "Set VIRALITY_API_KEY on the server before enabling paid interpretation. No Google request was made."}
    return None


def durable_review(stream, media, publication, settings, security, store, reviewer, analytics=None, run_id=None):
    digest = hashlib.sha256()
    stream.seek(0)
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    stream.seek(0)
    principal = hashlib.sha256(os.getenv("VIRALITY_API_KEY", "local").encode()).hexdigest()
    context = {"version": COACH_VERSION, "kind": "draft", "analytics": analytics, "run_id": run_id} if analytics is not None else None
    identifier = review_key(digest.hexdigest(), publication.caption, settings.gemini_model, principal, context=context)
    invoke = (lambda: reviewer.review(stream, media, publication, analytics)) if analytics is not None else (lambda: reviewer.review(stream, media, publication))
    return reserved_review(identifier, security, store, invoke)


def durable_snapshot(inspection, analytics, bundle, settings, security, store, reviewer):
    identity = inspection.get("video_id") or inspection["url"]
    content_hash = hashlib.sha256(identity.encode()).hexdigest()
    principal = hashlib.sha256(os.getenv("VIRALITY_API_KEY", "local").encode()).hexdigest()
    context = {"version": COACH_VERSION, "kind": "published", "analytics": analytics, "run_id": bundle.metadata["run_id"] if bundle is not None else None}
    identifier = review_key(content_hash, inspection.get("title", ""), settings.gemini_model, principal, context=context)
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
