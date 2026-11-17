"""Atomic, parameterized SQLite limits and durable provider-attempt reservations."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import time


PROMPT_VERSION = "video-editor-v2"
MAX_REVIEW_ENTRIES = 5000


def review_key(video_sha256, caption, model, principal, *, context=None):
    parts = [PROMPT_VERSION, video_sha256, caption, model, principal]
    if context is not None:
        parts.append(context)
    material = json.dumps(parts, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(material.encode()).hexdigest()


class SecurityStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS rates (bucket TEXT PRIMARY KEY, window INTEGER NOT NULL, hits INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS reviews (key TEXT PRIMARY KEY, state TEXT NOT NULL, result TEXT, created INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS budget (day TEXT PRIMARY KEY, calls INTEGER NOT NULL);
            """)
        if os.name != "nt":
            self.path.chmod(0o600)

    @contextmanager
    def transaction(self):
        connection = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def consume_rate(self, client, route, settings, now=None):
        current = int(time.time() if now is None else now)
        client_hash = hashlib.sha256(client.encode()).hexdigest()
        api = route.startswith("/api/")
        windows = [("global", 60, settings.global_rate_limit), (f"{'api' if api else 'site'}:{client_hash}", 60, settings.api_rate_limit if api else settings.api_rate_limit * 4)]
        if route == "/api/video":
            windows.append((f"video:{client_hash}", 3600, settings.video_rate_limit))
        elif route == "/api/inspect-link":
            windows.append((f"link:{client_hash}", 60, settings.link_rate_limit))
        with self.transaction() as connection:
            connection.execute("DELETE FROM rates WHERE window < ?", (current - 7200,))
            changes = []
            new_buckets = 0
            for bucket, seconds, maximum in windows:
                window = current // seconds * seconds
                stored = connection.execute("SELECT window, hits FROM rates WHERE bucket = ?", (bucket,)).fetchone()
                new_buckets += stored is None
                hits = stored[1] if stored and stored[0] == window else 0
                if hits >= maximum:
                    return max(1, window + seconds - current)
                changes.append((bucket, window, hits + 1))
            if connection.execute("SELECT COUNT(*) FROM rates").fetchone()[0] + new_buckets > 10000:
                return 60
            connection.executemany("INSERT INTO rates(bucket, window, hits) VALUES(?,?,?) ON CONFLICT(bucket) DO UPDATE SET window=excluded.window, hits=excluded.hits", changes)
        return 0

    def claim_review(self, key, daily_limit, now=None):
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            raise ValueError("Invalid review identifier")
        current = int(time.time() if now is None else now)
        day = datetime.fromtimestamp(current, timezone.utc).date().isoformat()
        with self.transaction() as connection:
            existing = connection.execute("SELECT state, result FROM reviews WHERE key = ?", (key,)).fetchone()
            if existing:
                if existing[0] == "pending":
                    return {"state": "pending"}
                return {"state": "cached", "result": json.loads(existing[1])}
            if connection.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] >= MAX_REVIEW_ENTRIES:
                return {"state": "storage_full"}
            calls = connection.execute("SELECT calls FROM budget WHERE day = ?", (day,)).fetchone()
            if calls and calls[0] >= daily_limit:
                return {"state": "budget_exhausted"}
            connection.execute("INSERT INTO budget(day, calls) VALUES(?,1) ON CONFLICT(day) DO UPDATE SET calls=calls+1", (day,))
            connection.execute("INSERT INTO reviews(key, state, created) VALUES(?, 'pending', ?)", (key, current))
        return {"state": "claimed"}

    def finish_review(self, key, result):
        serialized = json.dumps(result, ensure_ascii=True, allow_nan=False)
        if len(serialized.encode()) > 65536:
            raise ValueError("Review output exceeds durable cache size limit")
        with self.transaction() as connection:
            connection.execute("UPDATE reviews SET state = ?, result = ? WHERE key = ? AND state = 'pending'", ("complete" if result.get("status") == "complete" else "failed", serialized, key))

    def status(self):
        with self.transaction() as connection:
            return {"reviews": dict(connection.execute("SELECT state, COUNT(*) FROM reviews GROUP BY state")), "daily_attempts": dict(connection.execute("SELECT day, calls FROM budget ORDER BY day DESC LIMIT 7"))}

    def forget_review(self, key):
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            raise ValueError("Invalid review identifier")
        with self.transaction() as connection:
            connection.execute("DELETE FROM reviews WHERE key = ?", (key,))


if __name__ == "__main__":
    from dotenv import load_dotenv
    from src.config import ROOT
    from src.security import SecuritySettings
    load_dotenv(ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forget-review", help="Explicitly remove one review reservation; the next submission may incur another provider charge")
    arguments = parser.parse_args()
    store = SecurityStore(SecuritySettings.from_environment().state_path)
    if arguments.forget_review:
        store.forget_review(arguments.forget_review)
    print(json.dumps(store.status(), indent=2))
