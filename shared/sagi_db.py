"""Shared zero-dependency SQLite persistence & file-asset ledger for SAGI大赛 projects.

Compliance & reliability guarantees:
- Pure Python standard library (sqlite3, hashlib, json, mimetypes, pathlib).
- WAL journal mode + busy_timeout=5000ms + foreign_keys=ON for safe concurrent FastAPI writes.
- Standardized `file_assets` and `audit_events` tables across projects so the Portal
  Global Data Management Center (:8000) can inspect, search, export, and hot-backup every DB.
- Privacy first: callers must NEVER pass raw face biometrics, ID numbers, or passport strings
  into record helpers; sensitive redlines of T01 (#01/#08), T02 (#12), and T06 (#32) remain intact.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

TZ_CN = timezone(timedelta(hours=8))

COMMON_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS file_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    filename TEXT NOT NULL,
    rel_path TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL DEFAULT '',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
    meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_file_assets_order_cat
    ON file_assets(order_code, category);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code TEXT NOT NULL,
    event_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_events_order_time
    ON audit_events(order_code, created_at DESC);
"""


def now_iso() -> str:
    return datetime.now(TZ_CN).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()


@contextmanager
def connect_db(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    p = Path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA foreign_keys=ON;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str, extra_schema_sql: str = "") -> Path:
    p = Path(db_path)
    with connect_db(p) as conn:
        conn.executescript(COMMON_SCHEMA_SQL)
        if extra_schema_sql.strip():
            conn.executescript(extra_schema_sql)
    return p


def register_file_asset(
    db_path: Path | str,
    *,
    order_code: str,
    file_path: Path | str,
    base_dir: Path | str,
    category: str = "general",
    meta: dict[str, Any] | None = None,
    compute_hash: bool = True,
) -> dict[str, Any] | None:
    fp = Path(file_path)
    base = Path(base_dir)
    if not fp.is_file():
        return None
    try:
        rel = fp.resolve().relative_to(base.resolve()).as_posix()
    except Exception:
        rel = fp.name
    stat = fp.stat()
    digest = sha256_file(fp) if (compute_hash and stat.st_size <= 64 * 1024 * 1024) else ""
    mime = mimetypes.guess_type(fp.name)[0] or "application/octet-stream"
    ts = now_iso()
    meta_str = json.dumps(meta or {}, ensure_ascii=False)
    with connect_db(db_path) as conn:
        conn.executescript(COMMON_SCHEMA_SQL)
        conn.execute(
            """
            INSERT INTO file_assets
                (order_code, category, filename, rel_path, sha256, size_bytes, mime_type, meta_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(rel_path) DO UPDATE SET
                order_code=excluded.order_code,
                category=excluded.category,
                filename=excluded.filename,
                sha256=CASE WHEN excluded.sha256 != '' THEN excluded.sha256 ELSE file_assets.sha256 END,
                size_bytes=excluded.size_bytes,
                mime_type=excluded.mime_type,
                meta_json=CASE WHEN excluded.meta_json != '{}' THEN excluded.meta_json ELSE file_assets.meta_json END,
                updated_at=excluded.updated_at
            """,
            (order_code, category, fp.name, rel, digest, int(stat.st_size), mime, meta_str, ts, ts),
        )
    return {
        "order_code": order_code,
        "category": category,
        "filename": fp.name,
        "rel_path": rel,
        "sha256": digest,
        "size_bytes": int(stat.st_size),
        "mime_type": mime,
        "updated_at": ts,
    }


def sync_directory_files(
    db_path: Path | str,
    *,
    order_code: str,
    base_dir: Path | str,
    targets: list[tuple[str, str]],
    allowed_exts: set[str] | None = None,
) -> int:
    """Idempotently index existing files from `(subdir_rel, category)` pairs into `file_assets`."""
    base = Path(base_dir)
    exts = allowed_exts or {
        ".json", ".csv", ".xlsx", ".xls", ".pdf", ".png", ".jpg", ".jpeg",
        ".webp", ".mp3", ".wav", ".ogg", ".md", ".txt", ".html", ".zip", ".svg",
    }
    count = 0
    ts = now_iso()
    rows: list[tuple[Any, ...]] = []
    for rel_sub, category in targets:
        target = base / rel_sub if rel_sub else base
        if target.is_file():
            files = [target]
        elif target.is_dir():
            files = [
                f for f in target.rglob("*")
                if f.is_file()
                and f.suffix.lower() in exts
                and ".runtime" not in f.parts
                and "__pycache__" not in f.parts
                and f.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}
            ]
        else:
            continue
        for fp in files:
            try:
                rel = fp.resolve().relative_to(base.resolve()).as_posix()
            except Exception:
                rel = fp.name
            stat = fp.stat()
            digest = sha256_file(fp) if stat.st_size <= 32 * 1024 * 1024 else ""
            mime = mimetypes.guess_type(fp.name)[0] or "application/octet-stream"
            rows.append((
                order_code, category, fp.name, rel, digest, int(stat.st_size),
                mime, "{}", ts, ts,
            ))
            count += 1
    if not rows:
        return 0
    with connect_db(db_path) as conn:
        conn.executescript(COMMON_SCHEMA_SQL)
        conn.executemany(
            """
            INSERT INTO file_assets
                (order_code, category, filename, rel_path, sha256, size_bytes, mime_type, meta_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(rel_path) DO UPDATE SET
                size_bytes=excluded.size_bytes,
                sha256=CASE WHEN excluded.sha256 != '' THEN excluded.sha256 ELSE file_assets.sha256 END,
                updated_at=excluded.updated_at
            """,
            rows,
        )
    return count


def log_audit(
    db_path: Path | str,
    *,
    order_code: str,
    event_type: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> int:
    ts = now_iso()
    with connect_db(db_path) as conn:
        conn.executescript(COMMON_SCHEMA_SQL)
        cur = conn.execute(
            """
            INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (order_code, event_type, summary, json.dumps(payload or {}, ensure_ascii=False), ts),
        )
        return int(cur.lastrowid)


def hot_backup_sqlite(src_path: Path | str, dst_path: Path | str) -> Path:
    """Create a transactionally consistent hot backup of a live WAL SQLite database."""
    src = Path(src_path)
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    s_conn = sqlite3.connect(str(src), timeout=10.0)
    d_conn = sqlite3.connect(str(dst))
    try:
        s_conn.backup(d_conn)
    finally:
        d_conn.close()
        s_conn.close()
    return dst
