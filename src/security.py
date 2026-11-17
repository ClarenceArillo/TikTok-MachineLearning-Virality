"""Validated security configuration; proxies must supply authenticated client identity."""
from dataclasses import dataclass
import os
from pathlib import Path

from src.config import resolve


@dataclass(frozen=True)
class SecuritySettings:
    state_path: Path = resolve("state/security.sqlite3")
    app_env: str = "local"
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "testserver")
    api_rate_limit: int = 60
    global_rate_limit: int = 600
    video_rate_limit: int = 6
    link_rate_limit: int = 10
    gemini_daily_limit: int = 10

    def __post_init__(self):
        if self.app_env not in {"local", "production"}:
            raise ValueError("APP_ENV must be local or production")
        for name in ["api_rate_limit", "global_rate_limit", "video_rate_limit", "link_rate_limit", "gemini_daily_limit"]:
            if not 1 <= getattr(self, name) <= 100000:
                raise ValueError(f"{name} must be between 1 and 100000")
        if not self.allowed_hosts or any("*" in host or "://" in host or "/" in host for host in self.allowed_hosts):
            raise ValueError("ALLOWED_HOSTS must contain explicit hostnames without wildcards, schemes or paths")
        if self.app_env == "production" and len(os.getenv("VIRALITY_API_KEY", "")) < 32:
            raise ValueError("Production requires VIRALITY_API_KEY with at least 32 characters")

    @classmethod
    def from_environment(cls):
        return cls(
            state_path=resolve(os.getenv("SECURITY_STATE_PATH", "state/security.sqlite3")),
            app_env=os.getenv("APP_ENV", "local"),
            allowed_hosts=tuple(host.strip().lower() for host in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if host.strip()),
            api_rate_limit=int(os.getenv("API_RATE_LIMIT_PER_MINUTE", "60")),
            global_rate_limit=int(os.getenv("API_GLOBAL_LIMIT_PER_MINUTE", "600")),
            video_rate_limit=int(os.getenv("VIDEO_RATE_LIMIT_PER_HOUR", "6")),
            link_rate_limit=int(os.getenv("LINK_RATE_LIMIT_PER_MINUTE", "10")),
            gemini_daily_limit=int(os.getenv("GEMINI_DAILY_CALL_LIMIT", "10")),
        )
