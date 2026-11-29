"""Input contracts used by metadata, link, and uploaded-video analysis."""
from datetime import datetime
from typing import Annotated, Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


CreatorGoal = Literal["reach", "engagement", "saves", "shares", "product_promotion", "affiliate", "seller"]
Market = Literal["PH", "global", "TW"]


class CommerceContext(BaseModel):
    """Creator-supplied briefing, never a trained model feature."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    market: Market = "PH"
    language: Literal["English", "Filipino", "Taglish", "Traditional Chinese"] = "Taglish"
    product_name: str = Field(default="", max_length=160)
    category: str = Field(default="", max_length=100)
    benefit: str = Field(default="", max_length=300)
    buyer_objection: str = Field(default="", max_length=300)
    offer: str = Field(default="", max_length=300)
    destination: Literal["product_anchor", "shop", "website", "profile"] = "product_anchor"


class CommerceSnapshot(BaseModel):
    """Same-window counts from the operator's authorized commerce analytics."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    product_impressions: int | None = Field(default=None, ge=0, le=10**12)
    product_clicks: int | None = Field(default=None, ge=0, le=10**12)
    orders: int | None = Field(default=None, ge=0, le=10**12)
    gross_revenue: float | None = Field(default=None, ge=0, le=10**12)
    commission_earned: float | None = Field(default=None, ge=0, le=10**12)
    ad_spend: float | None = Field(default=None, ge=0, le=10**12)
    currency: Literal["PHP", "USD", "TWD"] = "PHP"
    attribution: Literal["organic", "paid", "mixed", "unknown"] = "unknown"
    reporting_window: str = Field(default="", max_length=100)


class PublicationContext(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    caption: str = Field(default="", max_length=10000)
    goal: CreatorGoal = "reach"
    audience: str = Field(default="", max_length=200)
    commerce: CommerceContext | None = None
    market: Market = "PH"
    trend_id: str | None = Field(default=None, pattern=r"^(google|tiktok)-[0-9a-f]{16}$")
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
        if not 2000 <= value.year <= 2100:
            raise ValueError("scheduled_at must be between years 2000 and 2100")
        return value


class PredictionInput(PublicationContext):
    duration: float = Field(gt=0, le=3600)

    def as_frame(self):
        return pd.DataFrame([{
            "create_time": self.scheduled_at.timestamp(), "duration": self.duration,
            "desc": self.caption, "challenges": self.challenges, "music_duration": self.music_duration,
            "music_original": {"original": "t", "licensed": "f", "unknown": "UNKNOWN"}[self.music_original],
            "poi_category": self.poi_category, "poi_tt_type_name_super": self.poi_type,
        }])


class ViewSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    views: int = Field(ge=0, le=10**12)
    age_days: float = Field(ge=0, le=10000)


class BenchmarkInput(ViewSnapshot):
    likes: int | None = Field(default=None, ge=0, le=10**12)
    comments: int | None = Field(default=None, ge=0, le=10**12)
    shares: int | None = Field(default=None, ge=0, le=10**12)
    saves: int | None = Field(default=None, ge=0, le=10**12)


class WatchSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    average_watch_seconds: float | None = Field(default=None, ge=0, le=86400)
    completion_rate: float | None = Field(default=None, ge=0, le=1)


def validate_snapshot_history(points, latest=None):
    ages = [point.age_days for point in points]
    if len(ages) != len(set(ages)):
        raise ValueError("Each earlier snapshot needs a different post age")
    if latest is not None and any(age >= latest.age_days for age in ages):
        raise ValueError("Earlier snapshots must precede the latest recorded post age")


class PerformanceInput(BenchmarkInput):
    goal: CreatorGoal = "reach"
    audience: str = Field(default="", max_length=200)
    commerce: CommerceContext | None = None
    commerce_snapshot: CommerceSnapshot | None = None
    market: Market = "PH"
    caption: str = Field(default="", max_length=10000)
    prior_snapshots: list[ViewSnapshot] = Field(default_factory=list, max_length=24)
    watch: WatchSnapshot | None = None
    include_gemini: bool = False
    consent: bool = False

    @model_validator(mode="after")
    def ordered_snapshots(self):
        validate_snapshot_history(self.prior_snapshots, self)
        return self


class CommerceAnalysisInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    goal: Literal["product_promotion", "affiliate", "seller"]
    audience: str = Field(default="", max_length=200)
    commerce: CommerceContext = Field(default_factory=CommerceContext)
    commerce_snapshot: CommerceSnapshot | None = None
    video_views: int | None = Field(default=None, ge=0, le=10**12)
    watch: WatchSnapshot | None = None
    caption: str = Field(default="", max_length=10000)
    include_gemini: bool = False
    consent: bool = False


class LinkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=10, max_length=2048)
    caption: str = Field(default="", max_length=10000)
    snapshot: BenchmarkInput | None = None
    goal: CreatorGoal = "reach"
    audience: str = Field(default="", max_length=200)
    commerce: CommerceContext | None = None
    commerce_snapshot: CommerceSnapshot | None = None
    market: Market = "PH"
    prior_snapshots: list[ViewSnapshot] = Field(default_factory=list, max_length=24)
    watch: WatchSnapshot | None = None
    include_gemini: bool = False
    consent: bool = False

    @model_validator(mode="after")
    def ordered_snapshots(self):
        validate_snapshot_history(self.prior_snapshots, self.snapshot)
        return self
