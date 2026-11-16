"""FastAPI service with the same input contract and pipeline used in training."""
from contextlib import asynccontextmanager
from datetime import datetime
import logging
import math
import os
import secrets
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator
from threadpoolctl import threadpool_limits

from src.config import ROOT, resolve
from src.data import AGE_EDGES, AGE_LABELS
from src.model import load_bundle


class PredictionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    duration: float = Field(gt=0, le=3600)
    caption: str = Field(default="", max_length=10000)
    challenges: list[Annotated[str, Field(max_length=100)]] = Field(default_factory=list, max_length=50)
    scheduled_at: datetime
    music_duration: float | None = Field(default=None, gt=0, le=7200)
    music_original: Literal["original", "licensed", "unknown"] = "unknown"
    poi_category: str | None = Field(default=None, max_length=120)
    poi_type: str | None = Field(default=None, max_length=120)

    @field_validator("scheduled_at")
    @classmethod
    def timezone_required(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("scheduled_at needs a timezone, for example +08:00 or Z")
        return value

    def as_frame(self):
        return pd.DataFrame([{
            "create_time": self.scheduled_at.timestamp(), "duration": self.duration,
            "desc": self.caption, "challenges": self.challenges, "music_duration": self.music_duration,
            "music_original": {"original": "t", "licensed": "f", "unknown": "UNKNOWN"}[self.music_original],
            "poi_category": self.poi_category, "poi_tt_type_name_super": self.poi_type,
        }])


class BenchmarkInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    views: int = Field(ge=0, le=10**12)
    age_days: float = Field(ge=0, le=10000)
    likes: int | None = Field(default=None, ge=0, le=10**12)
    comments: int | None = Field(default=None, ge=0, le=10**12)
    shares: int | None = Field(default=None, ge=0, le=10**12)
    saves: int | None = Field(default=None, ge=0, le=10**12)


def authorize(x_api_key: Annotated[str | None, Header()] = None):
    expected = os.getenv("VIRALITY_API_KEY")
    if expected and (x_api_key is None or not secrets.compare_digest(x_api_key.encode(), expected.encode())):
        raise HTTPException(status_code=401, detail="A valid X-API-Key header is required")


def require_model(request: Request):
    bundle = request.app.state.bundle
    if bundle is None:
        raise HTTPException(status_code=503, detail="Model unavailable. Train or mount a compatible model artifact; see README.")
    return bundle


def create_app(model_path=None):
    selected_path = resolve(model_path or os.getenv("VIRALITY_MODEL_PATH", "models/virality.joblib"))

    @asynccontextmanager
    async def lifespan(application):
        application.state.bundle = None
        try:
            application.state.bundle = load_bundle(selected_path)
        except (FileNotFoundError, ValueError, ImportError) as error:
            logging.getLogger(__name__).error("Model could not be loaded: %s", error)
        yield

    application = FastAPI(title="TikTok Reach Lab", version="1.0.0", lifespan=lifespan)
    application.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")

    @application.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        details = [{"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]} for item in error.errors()]
        return JSONResponse(status_code=422, content={"detail": details})

    @application.middleware("http")
    async def headers_and_limits(request, call_next):
        length = request.headers.get("content-length")
        if length and (not length.isdigit() or int(length) > 65536):
            return JSONResponse(status_code=413, content={"detail": "Request body exceeds 64 KiB"})
        if request.method == "POST":
            received = 0
            chunks = []
            async for chunk in request.stream():
                received += len(chunk)
                if received > 65536:
                    return JSONResponse(status_code=413, content={"detail": "Request body exceeds 64 KiB"})
                chunks.append(chunk)
            request._body = b"".join(chunks)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.url.path not in ["/docs", "/redoc"]:
            response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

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

    @application.post("/api/predict", dependencies=[Depends(authorize)])
    def predict(payload: PredictionInput, bundle=Depends(require_model)):
        with threadpool_limits(limits=2):
            probability = float(bundle.predict(payload.as_frame())[0])
        warnings = [
            "Historical metadata estimate; it does not assess the video's pixels, audio, hook, or editing.",
            "No follower counts or measured growth series are available to this model.",
        ]
        trained_start, trained_end = bundle.metadata["training_post_range"]
        if not pd.Timestamp(trained_start) <= payload.scheduled_at <= pd.Timestamp(trained_end):
            warnings.append("Posting date is outside the training period. Accuracy for this date or market is unverified.")
        for field in ["music_duration", "poi_category", "poi_type"]:
            if getattr(payload, field) is None:
                warnings.append(f"{field} is unspecified; the model uses its missing-value handling.")
        return {
            "historical_probability": probability, "threshold": bundle.metadata["decision_threshold"],
            "above_decision_threshold": probability >= bundle.metadata["decision_threshold"],
            "target": bundle.metadata["target"], "run_id": bundle.metadata["run_id"], "warnings": warnings,
        }

    @application.post("/api/benchmark", dependencies=[Depends(authorize)])
    def benchmark(payload: BenchmarkInput, bundle=Depends(require_model)):
        age_band = pd.cut([payload.age_days], AGE_EDGES, labels=AGE_LABELS, include_lowest=True)[0]
        supported = bundle.cutoffs.loc[bundle.cutoffs["supported"]]
        if age_band not in supported.index:
            raise HTTPException(status_code=422, detail=f"Insufficient training reference for age band {age_band}")
        reference = supported.loc[age_band]
        cutoff = float(reference["view_cutoff"])
        rates = {
            f"{name}_per_view": (getattr(payload, name) / payload.views if payload.views > 0 and getattr(payload, name) is not None else None)
            for name in ["likes", "comments", "shares", "saves"]
        }
        return {
            "age_band": str(age_band), "views": payload.views, "view_cutoff": cutoff,
            "reference_rows": int(reference["sample_size"]), "age_adjusted_viral": payload.views >= cutoff,
            "views_to_cutoff_ratio": payload.views / cutoff if cutoff > 0 and math.isfinite(cutoff) else None,
            "engagement_rates": rates, "run_id": bundle.metadata["run_id"],
            "interpretation": "Observed snapshot comparison with a historical training cohort; not a prediction or measured growth rate.",
        }

    return application


app = create_app()
