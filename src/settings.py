"""Server-only configuration for media and external providers."""
from dataclasses import dataclass, field
import os


@dataclass(frozen=True)
class MediaSettings:
    max_upload_bytes: int = 50 * 1024 * 1024
    max_video_seconds: int = 180
    gemini_key: str = field(default="", repr=False)
    gemini_model: str = "gemini-3.8-flash"
    tiktok_token: str = field(default="", repr=False)

    @classmethod
    def from_environment(cls):
        return cls(
            gemini_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip(),
            tiktok_token=os.getenv("TIKTOK_ACCESS_TOKEN", "").strip(),
        )

    def public_info(self):
        return {
            "max_upload_bytes": self.max_upload_bytes, "max_video_seconds": self.max_video_seconds,
            "video_formats": ["video/mp4", "video/quicktime", "video/webm"],
            "gemini_configured": bool(self.gemini_key), "gemini_model": self.gemini_model,
            "tiktok_account_connected": bool(self.tiktok_token),
        }
