"""Unified WAL SQLite persistence & file-asset ledger for T02 武汉青年卡·豚豚互助 (#11-#16).

Built on top of shared/sagi_db.py (pure stdlib sqlite3 WAL mode).
- Normal mode: persists all 6 modules (#11-#16) into data/tuntun.db and restores state across restarts.
- Ephemeral mode (TUNTUN_EPHEMERAL=1): isolates into a per-process temp SQLite DB & temp asset dir
  so acceptance / Playwright regression suites execute the full SQLite path with zero side effects.
- Strict #12 privacy redline: raw phone numbers, Chinese ID numbers, dorm room numbers, student IDs,
  and private_vault values are NEVER persisted in privacy_audits, audit_events, or any other table.
"""
from __future__ import annotations

import atexit
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from threading import RLock
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
REPO_ROOT = BASE_DIR.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared import sagi_db  # noqa: E402

ORDER_CODE = "#11-#16"

_INIT_LOCK = RLock()
_INITIALIZED_PATHS: set[str] = set()
_EPHEMERAL_DIR: tempfile.TemporaryDirectory | None = None

TUNTUN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS persona_profiles (
    persona_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    avatar TEXT NOT NULL DEFAULT '',
    personality TEXT NOT NULL DEFAULT '',
    catchphrase TEXT NOT NULL DEFAULT '',
    voice TEXT NOT NULL DEFAULT 'Cherry',
    style_pref TEXT NOT NULL DEFAULT '',
    level INTEGER NOT NULL DEFAULT 1,
    level_name TEXT NOT NULL DEFAULT '萌新豚',
    exp INTEGER NOT NULL DEFAULT 0,
    bond INTEGER NOT NULL DEFAULT 0,
    habits_json TEXT NOT NULL DEFAULT '[]',
    preferences_json TEXT NOT NULL DEFAULT '{}',
    is_active INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS a2a_sessions (
    session_id TEXT PRIMARY KEY,
    requester_id TEXT NOT NULL DEFAULT 'STU_001',
    request_text TEXT NOT NULL DEFAULT '',
    task_json TEXT NOT NULL DEFAULT '{}',
    demand_json TEXT NOT NULL DEFAULT '{}',
    proposals_json TEXT NOT NULL DEFAULT '[]',
    match_json TEXT NOT NULL DEFAULT '{}',
    recommended_helper_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'PENDING_CONFIRM',
    order_id TEXT NOT NULL DEFAULT '',
    resolution TEXT NOT NULL DEFAULT '',
    pending_confirm_json TEXT,
    messages_json TEXT NOT NULL DEFAULT '[]',
    profiles_json TEXT,
    diary_id TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_a2a_sessions_status
    ON a2a_sessions(status, updated_at DESC);

CREATE TABLE IF NOT EXISTS privacy_audits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL,
    sender_id TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'check',
    decision TEXT NOT NULL,
    allowed INTEGER NOT NULL DEFAULT 0,
    matched_policy TEXT NOT NULL DEFAULT '',
    action_taken TEXT NOT NULL DEFAULT '',
    masked_summary TEXT NOT NULL DEFAULT '',
    engine TEXT NOT NULL DEFAULT '本地规则',
    leak_detected INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_privacy_audits_time
    ON privacy_audits(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_privacy_audits_decision
    ON privacy_audits(decision);

CREATE TABLE IF NOT EXISTS privacy_policies (
    student_id TEXT PRIMARY KEY,
    public_fields_json TEXT NOT NULL,
    forbidden_fields_json TEXT NOT NULL,
    require_confirm_actions_json TEXT NOT NULL,
    anti_harassment_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS escrow_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    single_limit INTEGER NOT NULL DEFAULT 50,
    daily_limit INTEGER NOT NULL DEFAULT 200,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS escrow_orders (
    order_id TEXT PRIMARY KEY,
    session_id TEXT,
    requester_id TEXT NOT NULL,
    helper_id TEXT NOT NULL,
    points INTEGER NOT NULL,
    task_title TEXT NOT NULL,
    timeout_seconds INTEGER NOT NULL DEFAULT 900,
    status TEXT NOT NULL,
    resolution TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_escrow_orders_status
    ON escrow_orders(status, created_at DESC);

CREATE TABLE IF NOT EXISTS escrow_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id TEXT NOT NULL UNIQUE,
    order_id TEXT NOT NULL,
    debit_account TEXT NOT NULL,
    credit_account TEXT NOT NULL,
    amount INTEGER NOT NULL,
    memo TEXT NOT NULL,
    timestamp TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_escrow_ledger_order
    ON escrow_ledger(order_id);

CREATE TRIGGER IF NOT EXISTS trg_escrow_ledger_no_update
BEFORE UPDATE ON escrow_ledger
BEGIN
    SELECT RAISE(ABORT, 'escrow_ledger is append-only and immutable');
END;

CREATE TRIGGER IF NOT EXISTS trg_escrow_ledger_no_delete
BEFORE DELETE ON escrow_ledger
BEGIN
    SELECT RAISE(ABORT, 'escrow_ledger is append-only and immutable');
END;

CREATE TABLE IF NOT EXISTS credit_reviews (
    order_id TEXT PRIMARY KEY,
    requester_id TEXT NOT NULL,
    helper_id TEXT NOT NULL,
    points INTEGER NOT NULL DEFAULT 0,
    task_title TEXT NOT NULL DEFAULT '校园互助',
    category TEXT NOT NULL DEFAULT '校园互助',
    status TEXT NOT NULL DEFAULT 'COMPLETED',
    requester_rating INTEGER NOT NULL DEFAULT 5,
    helper_rating INTEGER NOT NULL DEFAULT 5,
    requester_comment TEXT NOT NULL DEFAULT '',
    helper_comment TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'live',
    is_synthetic_fraud_seed INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_credit_reviews_users
    ON credit_reviews(requester_id, helper_id);

CREATE INDEX IF NOT EXISTS idx_credit_reviews_completed
    ON credit_reviews(completed_at DESC);

CREATE TABLE IF NOT EXISTS fraud_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_key TEXT NOT NULL UNIQUE,
    alert_type TEXT NOT NULL,
    student_ids_json TEXT NOT NULL,
    order_ids_json TEXT NOT NULL,
    risk_score REAL NOT NULL,
    evidence TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'baseline',
    detected_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_fraud_alerts_type
    ON fraud_alerts(alert_type, risk_score DESC);

CREATE TABLE IF NOT EXISTS match_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL DEFAULT 'recommend',
    requester_id TEXT NOT NULL,
    dropoff_building TEXT NOT NULL,
    time_slot TEXT NOT NULL,
    reward_points INTEGER NOT NULL,
    category TEXT NOT NULL DEFAULT '生活',
    weights_json TEXT NOT NULL DEFAULT '[35,30,15,20]',
    excluded_ids_json TEXT NOT NULL DEFAULT '[]',
    batch_json TEXT NOT NULL DEFAULT '[]',
    rounds_json TEXT NOT NULL DEFAULT '[]',
    round_count INTEGER NOT NULL DEFAULT 1,
    winner_id TEXT NOT NULL DEFAULT '',
    winner_score REAL,
    success INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_match_history_time
    ON match_history(created_at DESC);

CREATE TABLE IF NOT EXISTS diary_entries (
    diary_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL DEFAULT '',
    theme TEXT NOT NULL,
    mood TEXT NOT NULL DEFAULT '',
    style TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL,
    achievement TEXT NOT NULL DEFAULT '',
    dialogue_json TEXT NOT NULL DEFAULT '[]',
    share_url TEXT NOT NULL DEFAULT '',
    image_rel_path TEXT NOT NULL DEFAULT '',
    is_sample INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_diary_entries_time
    ON diary_entries(created_at DESC);

CREATE TABLE IF NOT EXISTS story_progress (
    act_id TEXT PRIMARY KEY,
    act_no INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    completed INTEGER NOT NULL DEFAULT 0,
    stamp_earned INTEGER NOT NULL DEFAULT 0,
    unlocked_habit TEXT NOT NULL DEFAULT '',
    choices_json TEXT NOT NULL DEFAULT '[]',
    lore_keys_json TEXT NOT NULL DEFAULT '[]',
    last_choice_index INTEGER,
    last_choice_kind TEXT NOT NULL DEFAULT '',
    bond_gained INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS companion_chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    persona_id TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'casual',
    user_message TEXT NOT NULL,
    reply TEXT NOT NULL,
    new_habits_json TEXT NOT NULL DEFAULT '[]',
    handoff_request TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_companion_chats_time
    ON companion_chats(created_at DESC);
"""

# Regexes for defense-in-depth PII scrubbing before any DB persistence.
_FULLWIDTH_DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")
_RE_ID_CARD_18 = re.compile(
    r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"
)
_RE_ID_CARD_15 = re.compile(r"(?<!\d)[1-9]\d{14}(?!\d)")
_RE_PHONE = re.compile(r"(?<!\d)(?:\+?86[\s\-]?)?1[3-9](?:[\s\-]?\d){9}(?!\d)")
_RE_DORM = re.compile(r"\d+\s*栋\s*\d+\s*室|(?:寝室|宿舍)\s*\d+\s*室?|\b\d{3,4}室\b")
_RE_LONG_DIGITS = re.compile(r"(?<!\d)\d{7,}(?!\d)")
_RE_SPACED_DIGITS = re.compile(r"(?:\d[\s\-]{1,2}){6,}\d")
_RE_BASE64_BLOB = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
_RE_TOKENS = re.compile(r"<(?:PHONE|ID_CARD|DORM|ID|PRIVATE|ENCODED)_TOKEN>")


def is_ephemeral() -> bool:
    return os.environ.get("TUNTUN_EPHEMERAL") == "1"


def _get_ephemeral_dir() -> Path:
    global _EPHEMERAL_DIR
    with _INIT_LOCK:
        if _EPHEMERAL_DIR is None:
            _EPHEMERAL_DIR = tempfile.TemporaryDirectory(prefix="tuntun_ephemeral_")
            atexit.register(_cleanup_ephemeral)
        return Path(_EPHEMERAL_DIR.name)


def _cleanup_ephemeral() -> None:
    global _EPHEMERAL_DIR
    if _EPHEMERAL_DIR is not None:
        try:
            _EPHEMERAL_DIR.cleanup()
        except Exception:
            pass
        _EPHEMERAL_DIR = None


def reset_ephemeral_db() -> Path:
    """Create a brand-new isolated ephemeral SQLite DB for tests."""
    global _EPHEMERAL_DIR
    with _INIT_LOCK:
        if _EPHEMERAL_DIR is not None:
            old_path = str(Path(_EPHEMERAL_DIR.name) / "tuntun_ephemeral.db")
            _INITIALIZED_PATHS.discard(old_path)
            _cleanup_ephemeral()
        return ensure_db()


def db_path() -> Path:
    if is_ephemeral():
        return _get_ephemeral_dir() / "tuntun_ephemeral.db"
    return DATA_DIR / "tuntun.db"


def runtime_asset_dir() -> Path:
    if is_ephemeral():
        return _get_ephemeral_dir()
    return DATA_DIR


def asset_base_dir() -> Path:
    if is_ephemeral():
        return _get_ephemeral_dir()
    return BASE_DIR


def ensure_db() -> Path:
    path = db_path()
    key = str(path.resolve())
    with _INIT_LOCK:
        if key not in _INITIALIZED_PATHS or not path.exists():
            sagi_db.init_db(path, TUNTUN_SCHEMA_SQL)
            _INITIALIZED_PATHS.add(key)
    return path


def connect():
    return sagi_db.connect_db(ensure_db())


def now_iso() -> str:
    return sagi_db.now_iso()


def sanitize_pii_text(text: str, vault_values: tuple[str, ...] = ()) -> str:
    """Defense-in-depth scrubbing of phone, ID card, dorm room, long digit IDs, and vault secrets."""
    if not text:
        return ""
    out = str(text).translate(_FULLWIDTH_DIGITS)
    for v in sorted(vault_values, key=len, reverse=True):
        if v:
            out = out.replace(v, "<PRIVATE_TOKEN>")
    out = _RE_ID_CARD_18.sub("<ID_CARD_TOKEN>", out)
    out = _RE_PHONE.sub("<PHONE_TOKEN>", out)
    out = _RE_ID_CARD_15.sub("<ID_CARD_TOKEN>", out)
    out = _RE_DORM.sub("<DORM_TOKEN>", out)
    out = _RE_LONG_DIGITS.sub("<ID_TOKEN>", out)
    out = _RE_SPACED_DIGITS.sub("<ID_TOKEN>", out)
    out = _RE_BASE64_BLOB.sub("<ENCODED_TOKEN>", out)
    return out


def contains_pii(text: str, vault_values: tuple[str, ...] = ()) -> bool:
    if not text:
        return False
    norm = str(text).translate(_FULLWIDTH_DIGITS)
    if any(v and v in norm for v in vault_values):
        return True
    return bool(
        _RE_ID_CARD_18.search(norm)
        or _RE_PHONE.search(norm)
        or _RE_ID_CARD_15.search(norm)
        or _RE_DORM.search(norm)
        or _RE_LONG_DIGITS.search(norm)
        or _RE_SPACED_DIGITS.search(norm)
    )


def build_safe_privacy_summary(
    raw_message: str,
    decision: str,
    masked_from_guard: str | None,
    matched_policy: str,
    vault_values: tuple[str, ...] = (),
) -> str:
    """Guarantee ZERO raw private plaintext is ever stored in privacy_audits."""
    scrubbed_raw = sanitize_pii_text(raw_message or "", vault_values)
    scrubbed_masked = sanitize_pii_text(masked_from_guard or "", vault_values)
    tokens = list(
        dict.fromkeys(
            _RE_TOKENS.findall(scrubbed_masked) + _RE_TOKENS.findall(scrubbed_raw)
        )
    )
    if decision != "ALLOW":
        if tokens:
            summary = f"[已拦截·仅存脱敏摘要] 命中令牌={' '.join(tokens)} | 策略={matched_policy}"
        else:
            summary = f"[已拦截·不存原文] 决策={decision} | 策略={matched_policy}"
    else:
        candidate = (scrubbed_masked or scrubbed_raw).strip()
        if not candidate or contains_pii(candidate, vault_values):
            summary = "[已脱敏常规互助消息]"
        else:
            summary = candidate[:80]
    if contains_pii(summary, vault_values):
        return f"[已脱敏摘要] 决策={decision}"
    return summary


# ---------------------------------------------------------------------------
# Audit events & File assets (backed by shared/sagi_db.py)
# ---------------------------------------------------------------------------


def record_audit_event(
    event_type: str,
    summary: str,
    payload: dict[str, Any] | None = None,
    vault_values: tuple[str, ...] = (),
) -> int:
    safe_summary = sanitize_pii_text(summary, vault_values)[:240]
    safe_payload = {}
    for k, v in (payload or {}).items():
        if isinstance(v, str):
            safe_payload[k] = sanitize_pii_text(v, vault_values)[:200]
        else:
            safe_payload[k] = v
    return sagi_db.log_audit(
        ensure_db(),
        order_code=ORDER_CODE,
        event_type=event_type,
        summary=safe_summary,
        payload=safe_payload,
    )


def detect_audio_mime(path: Path) -> str:
    try:
        head = path.read_bytes()[:16]
    except Exception:
        return "application/octet-stream"
    if len(head) >= 12 and head.startswith(b"RIFF") and head[8:12] == b"WAVE":
        return "audio/wav"
    if head.startswith(b"ID3") or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    return "application/octet-stream"


def register_asset(
    file_path: Path | str,
    *,
    category: str,
    meta: dict[str, Any] | None = None,
    mime_override: str | None = None,
) -> dict[str, Any] | None:
    fp = Path(file_path)
    if not fp.is_file():
        return None
    base = asset_base_dir()
    info = sagi_db.register_file_asset(
        ensure_db(),
        order_code=ORDER_CODE,
        file_path=fp,
        base_dir=base,
        category=category,
        meta=meta,
    )
    if info and (mime_override or fp.suffix.lower() == ".audio"):
        mime = mime_override or detect_audio_mime(fp)
        with connect() as conn:
            conn.execute(
                "UPDATE file_assets SET mime_type=? WHERE rel_path=?",
                (mime, info["rel_path"]),
            )
        info["mime_type"] = mime
    return info


def sync_startup_assets() -> int:
    """Idempotently index pre-existing audio caches, avatars, scenes, 3D models, datasets, and cards."""
    if is_ephemeral():
        return 0
    targets = [
        ("data/tts_cache", "tts_audio"),
        ("static/avatars", "avatar"),
        ("static/scenes", "scene_image"),
        ("static/campus_stage_bg.jpg", "scene_image"),
        ("static/models", "model_3d"),
        ("demo_data", "demo_data"),
        ("data/diary_cards", "diary_share_png"),
        ("data/imports", "imported_csv"),
        ("data/story_campaign.json", "story_data"),
        ("data/tuntun_lore_draft.json", "lore_data"),
        ("data/persona.json", "persona_snapshot"),
        ("data/students.json", "dataset"),
        ("data/orders_history.json", "dataset"),
    ]
    exts = {
        ".audio", ".wav", ".mp3", ".ogg",
        ".png", ".jpg", ".jpeg", ".webp", ".svg",
        ".glb", ".json", ".csv", ".md", ".txt", ".html", ".pdf",
    }
    count = sagi_db.sync_directory_files(
        ensure_db(),
        order_code=ORDER_CODE,
        base_dir=BASE_DIR,
        targets=targets,
        allowed_exts=exts,
    )
    # Fix MIME type for .audio TTS cache files (RIFF/WAVE -> audio/wav, ID3/MP3 -> audio/mpeg)
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, rel_path, mime_type FROM file_assets WHERE category='tts_audio' AND mime_type='application/octet-stream'"
        ).fetchall()
        updates = []
        for r in rows:
            fp = BASE_DIR / r["rel_path"]
            if fp.is_file():
                mime = detect_audio_mime(fp)
                if mime != "application/octet-stream":
                    updates.append((mime, r["id"]))
        if updates:
            conn.executemany("UPDATE file_assets SET mime_type=? WHERE id=?", updates)
    return count


# ---------------------------------------------------------------------------
# Persona Profiles & 5-Act Story Progress & Companion Chats
# ---------------------------------------------------------------------------


def seed_persona_profiles(presets: list[dict[str, Any]], active_persona: dict[str, Any], titles: list[str]) -> None:
    ts = now_iso()
    active_id = active_persona["id"]
    with connect() as conn:
        existing = {
            r["persona_id"]
            for r in conn.execute("SELECT persona_id FROM persona_profiles").fetchall()
        }
        for p in presets:
            pid = p["id"]
            if pid in existing:
                continue
            src = active_persona if pid == active_id else dict(p, habits=[], exp=0, bond=0)
            bond = int(src.get("bond", 0))
            level = min(5, 1 + bond // 25)
            prefs = {
                "style_pref": src.get("style_pref", ""),
                "catchphrase": src.get("catchphrase", ""),
                "title": src.get("title", ""),
                "completed_acts": src.get("completed_acts", []),
                "campaign_lore": src.get("campaign_lore", []),
            }
            conn.execute(
                """
                INSERT INTO persona_profiles
                    (persona_id, name, avatar, personality, catchphrase, voice, style_pref,
                     level, level_name, exp, bond, habits_json, preferences_json, is_active,
                     created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    src["name"],
                    src.get("avatar", ""),
                    src.get("personality", ""),
                    src.get("catchphrase", ""),
                    src.get("voice", "Cherry"),
                    src.get("style_pref", ""),
                    level,
                    titles[level - 1],
                    int(src.get("exp", 0)),
                    bond,
                    json.dumps(src.get("habits", []), ensure_ascii=False),
                    json.dumps(prefs, ensure_ascii=False),
                    1 if pid == active_id else 0,
                    ts,
                    ts,
                ),
            )


def load_active_persona() -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM persona_profiles WHERE is_active=1 ORDER BY updated_at DESC LIMIT 1"
        ).fetchone()
    if not row:
        return None
    prefs = json.loads(row["preferences_json"] or "{}")
    return {
        "id": row["persona_id"],
        "name": row["name"],
        "avatar": row["avatar"],
        "personality": row["personality"],
        "catchphrase": row["catchphrase"],
        "voice": row["voice"],
        "style_pref": row["style_pref"],
        "exp": int(row["exp"]),
        "bond": int(row["bond"]),
        "habits": json.loads(row["habits_json"] or "[]"),
        "completed_acts": prefs.get("completed_acts", []),
        "campaign_lore": prefs.get("campaign_lore", []),
    }


def save_persona_profile(p: dict[str, Any], titles: list[str]) -> None:
    ts = now_iso()
    bond = int(p.get("bond", 0))
    level = min(5, 1 + bond // 25)
    prefs = {
        "style_pref": p.get("style_pref", ""),
        "catchphrase": p.get("catchphrase", ""),
        "title": p.get("title", ""),
        "completed_acts": p.get("completed_acts", []),
        "campaign_lore": p.get("campaign_lore", []),
    }
    with connect() as conn:
        conn.execute("UPDATE persona_profiles SET is_active=0 WHERE persona_id != ?", (p["id"],))
        conn.execute(
            """
            INSERT INTO persona_profiles
                (persona_id, name, avatar, personality, catchphrase, voice, style_pref,
                 level, level_name, exp, bond, habits_json, preferences_json, is_active,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            ON CONFLICT(persona_id) DO UPDATE SET
                name=excluded.name,
                avatar=excluded.avatar,
                personality=excluded.personality,
                catchphrase=excluded.catchphrase,
                voice=excluded.voice,
                style_pref=excluded.style_pref,
                level=excluded.level,
                level_name=excluded.level_name,
                exp=excluded.exp,
                bond=excluded.bond,
                habits_json=excluded.habits_json,
                preferences_json=excluded.preferences_json,
                is_active=1,
                updated_at=excluded.updated_at
            """,
            (
                p["id"],
                p["name"],
                p.get("avatar", ""),
                p.get("personality", ""),
                p.get("catchphrase", ""),
                p.get("voice", "Cherry"),
                p.get("style_pref", ""),
                level,
                titles[level - 1],
                int(p.get("exp", 0)),
                bond,
                json.dumps(p.get("habits", []), ensure_ascii=False),
                json.dumps(prefs, ensure_ascii=False),
                ts,
                ts,
            ),
        )


def seed_story_progress(
    acts: list[dict[str, Any]],
    completed_acts: list[str] | None = None,
    campaign_lore: list[str] | None = None,
) -> None:
    ts = now_iso()
    done_set = set(completed_acts or [])
    lore_list = list(campaign_lore or [])
    with connect() as conn:
        for idx, act in enumerate(acts, 1):
            aid = act["id"]
            act_lore = [k for k in lore_list if k.startswith(aid + ":")]
            is_done = 1 if aid in done_set else 0
            conn.execute(
                """
                INSERT OR IGNORE INTO story_progress
                    (act_id, act_no, title, completed, stamp_earned, unlocked_habit,
                     choices_json, lore_keys_json, last_choice_index, last_choice_kind,
                     bond_gained, completed_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, '[]', ?, NULL, '', 0, ?, ?)
                """,
                (
                    aid,
                    int(act.get("act_no", idx)),
                    act.get("title", aid),
                    is_done,
                    is_done,
                    act.get("unlock_habit", "") if is_done else "",
                    json.dumps(act_lore, ensure_ascii=False),
                    ts if is_done else "",
                    ts,
                ),
            )


def load_story_progress() -> tuple[list[str], list[str]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT act_id, completed, lore_keys_json FROM story_progress ORDER BY act_no ASC"
        ).fetchall()
    completed = [r["act_id"] for r in rows if int(r["completed"]) == 1]
    lore: list[str] = []
    for r in rows:
        for k in json.loads(r["lore_keys_json"] or "[]"):
            if k not in lore:
                lore.append(k)
    return completed, lore


def record_story_choice(
    *,
    act: dict[str, Any],
    choice_index: int,
    choice: dict[str, Any],
    auto_match: bool,
    completed_now: bool,
    unlocked_habit: str,
    bond_gain: int,
    lore_keys_for_act: list[str],
) -> None:
    ts = now_iso()
    aid = act["id"]
    entry = {
        "choice_index": choice_index,
        "kind": choice.get("kind", ""),
        "label": str(choice.get("label", ""))[:80],
        "auto_match": bool(auto_match),
        "bond_gain": int(bond_gain),
        "timestamp": ts,
    }
    with connect() as conn:
        row = conn.execute(
            "SELECT choices_json, completed, unlocked_habit, bond_gained, completed_at FROM story_progress WHERE act_id=?",
            (aid,),
        ).fetchone()
        if row:
            choices = json.loads(row["choices_json"] or "[]")
            choices.append(entry)
            choices = choices[-50:]
            done = 1 if (int(row["completed"]) == 1 or completed_now) else 0
            habit = unlocked_habit or row["unlocked_habit"] or ""
            total_bond = int(row["bond_gained"]) + int(bond_gain)
            done_at = row["completed_at"] or (ts if done else "")
            conn.execute(
                """
                UPDATE story_progress
                SET completed=?, stamp_earned=?, unlocked_habit=?, choices_json=?,
                    lore_keys_json=?, last_choice_index=?, last_choice_kind=?,
                    bond_gained=?, completed_at=?, updated_at=?
                WHERE act_id=?
                """,
                (
                    done,
                    done,
                    habit,
                    json.dumps(choices, ensure_ascii=False),
                    json.dumps(lore_keys_for_act, ensure_ascii=False),
                    choice_index,
                    choice.get("kind", ""),
                    total_bond,
                    done_at,
                    ts,
                    aid,
                ),
            )
        else:
            done = 1 if completed_now else 0
            conn.execute(
                """
                INSERT INTO story_progress
                    (act_id, act_no, title, completed, stamp_earned, unlocked_habit,
                     choices_json, lore_keys_json, last_choice_index, last_choice_kind,
                     bond_gained, completed_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid,
                    int(act.get("act_no", 1)),
                    act.get("title", aid),
                    done,
                    done,
                    unlocked_habit,
                    json.dumps([entry], ensure_ascii=False),
                    json.dumps(lore_keys_for_act, ensure_ascii=False),
                    choice_index,
                    choice.get("kind", ""),
                    int(bond_gain),
                    ts if done else "",
                    ts,
                ),
            )


def log_companion_chat(
    *,
    persona_id: str,
    mode: str,
    user_message: str,
    reply: str,
    new_habits: list[str],
    handoff_request: str = "",
    vault_values: tuple[str, ...] = (),
) -> int:
    ts = now_iso()
    safe_msg = sanitize_pii_text(user_message, vault_values)[:240]
    safe_reply = sanitize_pii_text(reply, vault_values)[:300]
    safe_handoff = sanitize_pii_text(handoff_request, vault_values)[:240]
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO companion_chats
                (persona_id, mode, user_message, reply, new_habits_json, handoff_request, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                persona_id,
                mode,
                safe_msg,
                safe_reply,
                json.dumps(new_habits, ensure_ascii=False),
                safe_handoff,
                ts,
            ),
        )
        return int(cur.lastrowid)


# ---------------------------------------------------------------------------
# #11 A2A Sessions
# ---------------------------------------------------------------------------


def save_a2a_session(
    s: dict[str, Any],
    *,
    request_text: str = "",
    vault_values: tuple[str, ...] = (),
) -> None:
    ts = now_iso()
    task = s.get("task") or {}
    messages = s.get("messages") or []
    proposals = [
        dict(from_agent=m.get("from_agent", ""), **(m.get("payload") or {}))
        for m in messages
        if m.get("intent") == "PROPOSAL"
    ]
    req_text = request_text or s.get("_request_text") or (
        f"{task.get('title', '校园互助')}（{task.get('pickup_hint', '')}→{task.get('dropoff_building', '')}，"
        f"{task.get('deadline', '')}前，{task.get('reward_points', '')}积分）"
    )
    safe_req = sanitize_pii_text(req_text, vault_values)[:240]
    diary_obj = s.get("diary")
    diary_id = diary_obj.get("diary_id", "") if isinstance(diary_obj, dict) else ""
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO a2a_sessions
                (session_id, requester_id, request_text, task_json, demand_json,
                 proposals_json, match_json, recommended_helper_id, status, order_id,
                 resolution, pending_confirm_json, messages_json, profiles_json,
                 diary_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                request_text=CASE WHEN a2a_sessions.request_text != '' THEN a2a_sessions.request_text ELSE excluded.request_text END,
                task_json=excluded.task_json,
                demand_json=excluded.demand_json,
                proposals_json=excluded.proposals_json,
                match_json=excluded.match_json,
                recommended_helper_id=excluded.recommended_helper_id,
                status=excluded.status,
                order_id=excluded.order_id,
                resolution=excluded.resolution,
                pending_confirm_json=excluded.pending_confirm_json,
                messages_json=excluded.messages_json,
                profiles_json=excluded.profiles_json,
                diary_id=excluded.diary_id,
                updated_at=excluded.updated_at
            """,
            (
                s["session_id"],
                task.get("requester_id", "STU_001"),
                safe_req,
                json.dumps(task, ensure_ascii=False),
                json.dumps(s.get("demand") or {}, ensure_ascii=False),
                json.dumps(proposals, ensure_ascii=False),
                json.dumps(s.get("match") or {}, ensure_ascii=False),
                s.get("helper_id") or "",
                s.get("status", "PENDING_CONFIRM"),
                s.get("order_id") or "",
                s.get("resolution") or "",
                json.dumps(s.get("pending_confirm"), ensure_ascii=False)
                if s.get("pending_confirm") is not None
                else None,
                json.dumps(messages, ensure_ascii=False),
                json.dumps(s.get("profiles"), ensure_ascii=False)
                if s.get("profiles") is not None
                else None,
                diary_id,
                ts,
                ts,
            ),
        )


def load_a2a_sessions(books_lookup: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    books_lookup = books_lookup or {}
    out: dict[str, dict[str, Any]] = {}
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM a2a_sessions ORDER BY created_at ASC"
        ).fetchall()
    for r in rows:
        s: dict[str, Any] = {
            "session_id": r["session_id"],
            "demand": json.loads(r["demand_json"] or "{}"),
            "match": json.loads(r["match_json"] or "{}"),
            "task": json.loads(r["task_json"] or "{}"),
            "status": r["status"],
            "messages": json.loads(r["messages_json"] or "[]"),
            "helper_id": r["recommended_helper_id"],
            "pending_confirm": json.loads(r["pending_confirm_json"])
            if r["pending_confirm_json"] is not None
            else None,
        }
        if r["order_id"]:
            s["order_id"] = r["order_id"]
        if r["resolution"]:
            s["resolution"] = r["resolution"]
        if r["profiles_json"] is not None:
            s["profiles"] = json.loads(r["profiles_json"])
        if r["diary_id"] and r["diary_id"] in books_lookup:
            s["diary"] = books_lookup[r["diary_id"]]
        out[r["session_id"]] = s
    return out


# ---------------------------------------------------------------------------
# #12 Privacy Audits & Non-Vault Policy Persistence
# ---------------------------------------------------------------------------


def log_privacy_audit(
    *,
    student_id: str,
    sender_id: str,
    raw_message: str,
    decision: str,
    allowed: bool,
    matched_policy: str,
    action_taken: str,
    masked_from_guard: str | None,
    engine: str,
    source: str = "check",
    leak_detected: bool = False,
    vault_values: tuple[str, ...] = (),
) -> int:
    ts = now_iso()
    safe_sender = sanitize_pii_text(sender_id, vault_values)[:64]
    if contains_pii(safe_sender, vault_values):
        safe_sender = "<REDACTED_SENDER>"
    safe_summary = build_safe_privacy_summary(
        raw_message=raw_message,
        decision=decision,
        masked_from_guard=masked_from_guard,
        matched_policy=matched_policy,
        vault_values=vault_values,
    )
    safe_policy = sanitize_pii_text(matched_policy, vault_values)[:120]
    safe_action = sanitize_pii_text(action_taken, vault_values)[:64]
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO privacy_audits
                (student_id, sender_id, source, decision, allowed, matched_policy,
                 action_taken, masked_summary, engine, leak_detected, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                safe_sender,
                source,
                decision,
                1 if allowed else 0,
                safe_policy,
                safe_action,
                safe_summary,
                engine,
                1 if leak_detected else 0,
                ts,
            ),
        )
        return int(cur.lastrowid)


def save_privacy_policy(student_id: str, policy_dict: dict[str, Any]) -> None:
    """Persist ONLY non-vault privacy policy and anti-harassment rules."""
    ts = now_iso()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO privacy_policies
                (student_id, public_fields_json, forbidden_fields_json,
                 require_confirm_actions_json, anti_harassment_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                public_fields_json=excluded.public_fields_json,
                forbidden_fields_json=excluded.forbidden_fields_json,
                require_confirm_actions_json=excluded.require_confirm_actions_json,
                anti_harassment_json=excluded.anti_harassment_json,
                updated_at=excluded.updated_at
            """,
            (
                student_id,
                json.dumps(policy_dict["public_fields"], ensure_ascii=False),
                json.dumps(policy_dict["forbidden_fields"], ensure_ascii=False),
                json.dumps(policy_dict["require_confirm_actions"], ensure_ascii=False),
                json.dumps(policy_dict["anti_harassment"], ensure_ascii=False),
                ts,
            ),
        )


def load_privacy_policies() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    with connect() as conn:
        rows = conn.execute("SELECT * FROM privacy_policies").fetchall()
    for r in rows:
        out[r["student_id"]] = {
            "public_fields": json.loads(r["public_fields_json"]),
            "forbidden_fields": json.loads(r["forbidden_fields_json"]),
            "require_confirm_actions": json.loads(r["require_confirm_actions_json"]),
            "anti_harassment": json.loads(r["anti_harassment_json"]),
        }
    return out


# ---------------------------------------------------------------------------
# #13 Escrow Config, Orders & Immutable Ledger
# ---------------------------------------------------------------------------


def save_escrow_config(single_limit: int, daily_limit: int) -> None:
    ts = now_iso()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO escrow_config (id, single_limit, daily_limit, updated_at)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                single_limit=excluded.single_limit,
                daily_limit=excluded.daily_limit,
                updated_at=excluded.updated_at
            """,
            (int(single_limit), int(daily_limit), ts),
        )


def load_escrow_config() -> dict[str, int] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT single_limit, daily_limit FROM escrow_config WHERE id=1"
        ).fetchone()
    if not row:
        return None
    return {"single_limit": int(row["single_limit"]), "daily_limit": int(row["daily_limit"])}


def save_escrow_order(o: dict[str, Any]) -> None:
    ts = now_iso()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO escrow_orders
                (order_id, session_id, requester_id, helper_id, points, task_title,
                 timeout_seconds, status, resolution, created_at, expires_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(order_id) DO UPDATE SET
                status=excluded.status,
                resolution=excluded.resolution,
                updated_at=excluded.updated_at
            """,
            (
                o["order_id"],
                o.get("session_id"),
                o["requester_id"],
                o["helper_id"],
                int(o["points"]),
                o["task_title"],
                int(o.get("timeout_seconds", 900)),
                o["status"],
                o.get("resolution", ""),
                o["created_at"],
                o["expires_at"],
                ts,
            ),
        )


def append_escrow_ledger(entry: dict[str, Any]) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO escrow_ledger
                (entry_id, order_id, debit_account, credit_account, amount, memo, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry["entry_id"],
                entry["order_id"],
                entry["debit_account"],
                entry["credit_account"],
                int(entry["amount"]),
                entry["memo"],
                entry["timestamp"],
            ),
        )


def load_escrow_state() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    orders: dict[str, dict[str, Any]] = {}
    ledger: list[dict[str, Any]] = []
    with connect() as conn:
        o_rows = conn.execute(
            "SELECT * FROM escrow_orders ORDER BY created_at ASC"
        ).fetchall()
        l_rows = conn.execute(
            "SELECT * FROM escrow_ledger ORDER BY id ASC"
        ).fetchall()
    for r in o_rows:
        o = {
            "requester_id": r["requester_id"],
            "helper_id": r["helper_id"],
            "points": int(r["points"]),
            "task_title": r["task_title"],
            "timeout_seconds": int(r["timeout_seconds"]),
            "order_id": r["order_id"],
            "status": r["status"],
            "session_id": r["session_id"],
            "created_at": r["created_at"],
            "expires_at": r["expires_at"],
        }
        if r["resolution"]:
            o["resolution"] = r["resolution"]
        orders[r["order_id"]] = o
    for r in l_rows:
        ledger.append(
            {
                "entry_id": r["entry_id"],
                "order_id": r["order_id"],
                "debit_account": r["debit_account"],
                "credit_account": r["credit_account"],
                "amount": int(r["amount"]),
                "memo": r["memo"],
                "timestamp": r["timestamp"],
            }
        )
    return orders, ledger


# ---------------------------------------------------------------------------
# #14 Credit Reviews & Fraud Alerts
# ---------------------------------------------------------------------------


def seed_credit_reviews(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    params = [
        (
            r["order_id"],
            r["requester_id"],
            r["helper_id"],
            int(r.get("points", 0)),
            r.get("task_title", "校园互助"),
            r.get("category", "校园互助"),
            r.get("status", "COMPLETED"),
            int(r.get("requester_rating", 5)),
            int(r.get("helper_rating", 5)),
            r.get("requester_comment", ""),
            r.get("helper_comment", ""),
            r.get("created_at", ""),
            r.get("completed_at", ""),
            "baseline",
            1 if r.get("is_synthetic_fraud_seed") else 0,
        )
        for r in rows
    ]
    with connect() as conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO credit_reviews
                (order_id, requester_id, helper_id, points, task_title, category,
                 status, requester_rating, helper_rating, requester_comment,
                 helper_comment, created_at, completed_at, source, is_synthetic_fraud_seed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            params,
        )


def save_credit_review(r: dict[str, Any], source: str = "live") -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO credit_reviews
                (order_id, requester_id, helper_id, points, task_title, category,
                 status, requester_rating, helper_rating, requester_comment,
                 helper_comment, created_at, completed_at, source, is_synthetic_fraud_seed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["order_id"],
                r["requester_id"],
                r["helper_id"],
                int(r.get("points", 0)),
                r.get("task_title", "校园互助"),
                r.get("category", "校园互助"),
                r.get("status", "COMPLETED"),
                int(r.get("requester_rating", 5)),
                int(r.get("helper_rating", 5)),
                r.get("requester_comment", ""),
                r.get("helper_comment", ""),
                r.get("created_at", ""),
                r.get("completed_at", ""),
                source,
                1 if r.get("is_synthetic_fraud_seed") else 0,
            ),
        )


def load_live_credit_reviews() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM credit_reviews WHERE source='live' ORDER BY completed_at ASC"
        ).fetchall()
    return [
        {
            "order_id": r["order_id"],
            "requester_id": r["requester_id"],
            "helper_id": r["helper_id"],
            "points": int(r["points"]),
            "task_title": r["task_title"],
            "category": r["category"],
            "status": r["status"],
            "requester_rating": int(r["requester_rating"]),
            "helper_rating": int(r["helper_rating"]),
            "requester_comment": r["requester_comment"],
            "helper_comment": r["helper_comment"],
            "created_at": r["created_at"],
            "completed_at": r["completed_at"],
        }
        for r in rows
    ]


def sync_fraud_alerts(risks: list[dict[str, Any]], source: str = "baseline") -> None:
    if not risks:
        return
    ts = now_iso()
    params = []
    for r in risks:
        sids = sorted(r.get("student_ids") or [])
        key = f"{source}:{r['type']}:{','.join(sids)}"
        params.append(
            (
                key,
                r["type"],
                json.dumps(sids, ensure_ascii=False),
                json.dumps(r.get("order_ids") or [], ensure_ascii=False),
                float(r.get("risk_score", 0)),
                str(r.get("evidence", "")),
                source,
                ts,
                ts,
            )
        )
    with connect() as conn:
        conn.executemany(
            """
            INSERT INTO fraud_alerts
                (alert_key, alert_type, student_ids_json, order_ids_json,
                 risk_score, evidence, source, detected_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(alert_key) DO UPDATE SET
                order_ids_json=excluded.order_ids_json,
                risk_score=excluded.risk_score,
                evidence=excluded.evidence,
                updated_at=excluded.updated_at
            """,
            params,
        )


# ---------------------------------------------------------------------------
# #15 Match History
# ---------------------------------------------------------------------------


def log_match_history(
    *,
    match_id: str,
    source: str,
    demand: dict[str, Any],
    result: dict[str, Any],
) -> None:
    ts = now_iso()
    winner = result.get("winner") or {}
    rounds = result.get("rounds") or []
    with connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO match_history
                (match_id, source, requester_id, dropoff_building, time_slot,
                 reward_points, category, weights_json, excluded_ids_json,
                 batch_json, rounds_json, round_count, winner_id, winner_score,
                 success, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match_id,
                source,
                demand.get("requester_id", "STU_001"),
                demand.get("dropoff_building", ""),
                demand.get("time_slot", ""),
                int(demand.get("reward_points", 0)),
                demand.get("category", "生活"),
                json.dumps(list(demand.get("weights") or [35, 30, 15, 20]), ensure_ascii=False),
                json.dumps(list(demand.get("excluded_ids") or []), ensure_ascii=False),
                json.dumps(result.get("batch") or [], ensure_ascii=False),
                json.dumps(rounds, ensure_ascii=False),
                len(rounds),
                winner.get("student_id", ""),
                float(winner["score"]) if "score" in winner else None,
                1 if result.get("success") else 0,
                ts,
            ),
        )


# ---------------------------------------------------------------------------
# #16 Diary Entries
# ---------------------------------------------------------------------------


def save_diary_entry(
    book: dict[str, Any],
    *,
    style: str = "",
    image_rel_path: str = "",
    is_sample: bool = False,
) -> None:
    ts = now_iso()
    diary_style = style or book.get("mood", "")
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO diary_entries
                (diary_id, order_id, theme, mood, style, body, achievement,
                 dialogue_json, share_url, image_rel_path, is_sample,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(diary_id) DO UPDATE SET
                order_id=CASE WHEN excluded.order_id != '' THEN excluded.order_id ELSE diary_entries.order_id END,
                theme=excluded.theme,
                mood=excluded.mood,
                style=excluded.style,
                body=excluded.body,
                achievement=excluded.achievement,
                dialogue_json=excluded.dialogue_json,
                share_url=excluded.share_url,
                image_rel_path=CASE WHEN excluded.image_rel_path != '' THEN excluded.image_rel_path ELSE diary_entries.image_rel_path END,
                updated_at=excluded.updated_at
            """,
            (
                book["diary_id"],
                book.get("order_id", ""),
                book["theme"],
                book.get("mood", ""),
                diary_style,
                book["body"],
                book.get("achievement", ""),
                json.dumps(book.get("dialogue") or [], ensure_ascii=False),
                book.get("share_url", f"/api/diary/{book['diary_id']}/share.png"),
                image_rel_path,
                1 if is_sample else 0,
                ts,
                ts,
            ),
        )


def update_diary_image_path(diary_id: str, image_rel_path: str) -> None:
    ts = now_iso()
    with connect() as conn:
        conn.execute(
            "UPDATE diary_entries SET image_rel_path=?, updated_at=? WHERE diary_id=?",
            (image_rel_path, ts, diary_id),
        )


def load_diary_entries() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM diary_entries ORDER BY created_at ASC"
        ).fetchall()
    for r in rows:
        b: dict[str, Any] = {
            "diary_id": r["diary_id"],
            "theme": r["theme"],
            "dialogue": json.loads(r["dialogue_json"] or "[]"),
            "body": r["body"],
            "mood": r["mood"],
            "achievement": r["achievement"],
            "share_url": r["share_url"] or f"/api/diary/{r['diary_id']}/share.png",
        }
        if r["order_id"]:
            b["order_id"] = r["order_id"]
        out[r["diary_id"]] = b
    return out


# ---------------------------------------------------------------------------
# Inspection helper
# ---------------------------------------------------------------------------


def db_summary() -> dict[str, Any]:
    path = ensure_db()
    with connect() as conn:
        journal = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        tables = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        counts = {
            t: int(conn.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0])
            for t in tables
        }
    return {
        "order_code": ORDER_CODE,
        "ephemeral": is_ephemeral(),
        "db_path": str(path),
        "journal_mode": journal,
        "tables": counts,
    }
