"""SQLite persistence & file-asset ledger for Order #23 (江岸老街故事)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SHARED_PARENT = ROOT.parents[1]
if str(SHARED_PARENT) not in sys.path:
    sys.path.insert(0, str(SHARED_PARENT))

from shared.sagi_db import (  # noqa: E402
    connect_db,
    init_db,
    log_audit,
    now_iso,
    register_file_asset,
    sync_directory_files,
)

ORDER_CODE = "#23"
DB_PATH = ROOT / "data" / "old_street_story.db"

EXTRA_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS street_stops (
    stop_id TEXT PRIMARY KEY,
    sort_order INTEGER NOT NULL DEFAULT 0,
    zh_name TEXT NOT NULL,
    en_name TEXT NOT NULL,
    year_int INTEGER,
    year_label TEXT NOT NULL DEFAULT '',
    lng REAL,
    lat REAL,
    aliases_json TEXT NOT NULL DEFAULT '[]',
    facts_json TEXT NOT NULL DEFAULT '{}',
    photos_json TEXT NOT NULL DEFAULT '[]',
    sources_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS story_scripts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    script_key TEXT UNIQUE,
    stop_id TEXT NOT NULL,
    topic_key TEXT NOT NULL DEFAULT 'guide',
    lang TEXT NOT NULL DEFAULT 'zh',
    style_mode TEXT NOT NULL DEFAULT 'humanizer_spoken',
    title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    refs_json TEXT NOT NULL DEFAULT '[]',
    meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_story_scripts_stop
    ON story_scripts(stop_id, topic_key, lang);

CREATE TABLE IF NOT EXISTS guide_chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint TEXT NOT NULL DEFAULT '/api/chat',
    stop_id TEXT,
    lang TEXT NOT NULL DEFAULT 'zh',
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'local',
    verified INTEGER NOT NULL DEFAULT 0,
    refused INTEGER NOT NULL DEFAULT 0,
    sources_json TEXT NOT NULL DEFAULT '[]',
    followups_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_guide_chats_time
    ON guide_chats(created_at DESC);
"""


def ensure_db() -> Path:
    return init_db(DB_PATH, EXTRA_SCHEMA_SQL)


def _upsert_script(
    conn,
    *,
    script_key: str,
    stop_id: str,
    topic_key: str,
    lang: str,
    style_mode: str,
    title: str,
    content: str,
    refs: list[str] | None = None,
    meta: dict[str, Any] | None = None,
) -> None:
    text = (content or "").strip()
    if not text:
        return
    ts = now_iso()
    conn.execute(
        """
        INSERT INTO story_scripts
            (script_key, stop_id, topic_key, lang, style_mode, title, content, refs_json, meta_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(script_key) DO UPDATE SET
            stop_id=excluded.stop_id,
            topic_key=excluded.topic_key,
            lang=excluded.lang,
            style_mode=excluded.style_mode,
            title=excluded.title,
            content=excluded.content,
            refs_json=excluded.refs_json,
            meta_json=excluded.meta_json,
            updated_at=excluded.updated_at
        """,
        (
            script_key,
            stop_id,
            topic_key,
            lang,
            style_mode,
            title,
            text,
            json.dumps(refs or [], ensure_ascii=False),
            json.dumps(meta or {}, ensure_ascii=False),
            ts,
            ts,
        ),
    )


def init_and_sync(
    sites: dict[str, dict[str, Any]],
    sources: dict[str, dict[str, Any]],
    tour: dict[str, dict[str, Any]],
    spoken: dict[str, dict[str, str]],
    route_order: list[str],
) -> dict[str, int]:
    """Initialize WAL SQLite DB and idempotently sync stops, scripts, JSONs, photos & TTS cache."""
    ensure_db()
    ts = now_iso()
    order_map = {sid: idx + 1 for idx, sid in enumerate(route_order)}
    stops_count = 0
    scripts_count = 0

    with connect_db(DB_PATH) as conn:
        for sid, b in sites.items():
            ref_ids = list(dict.fromkeys(
                r for fact in (b.get("facts") or {}).values() for r in (fact.get("refs") or [])
            ))
            stop_sources = [sources[r] for r in ref_ids if r in sources]
            conn.execute(
                """
                INSERT INTO street_stops (
                    stop_id, sort_order, zh_name, en_name, year_int, year_label,
                    lng, lat, aliases_json, facts_json, photos_json, sources_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(stop_id) DO UPDATE SET
                    sort_order=excluded.sort_order,
                    zh_name=excluded.zh_name,
                    en_name=excluded.en_name,
                    year_int=excluded.year_int,
                    year_label=excluded.year_label,
                    lng=excluded.lng,
                    lat=excluded.lat,
                    aliases_json=excluded.aliases_json,
                    facts_json=excluded.facts_json,
                    photos_json=excluded.photos_json,
                    sources_json=excluded.sources_json,
                    updated_at=excluded.updated_at
                """,
                (
                    sid,
                    order_map.get(sid, 99),
                    str(b.get("zh") or ""),
                    str(b.get("en") or ""),
                    int(b["year"]) if b.get("year") is not None else None,
                    str(b.get("year_label") or ""),
                    float(b["lng"]) if b.get("lng") is not None else None,
                    float(b["lat"]) if b.get("lat") is not None else None,
                    json.dumps(b.get("aliases") or [], ensure_ascii=False),
                    json.dumps(b.get("facts") or {}, ensure_ascii=False),
                    json.dumps(b.get("photos") or [], ensure_ascii=False),
                    json.dumps(stop_sources, ensure_ascii=False),
                    ts,
                ),
            )
            stops_count += 1

            # Sync bilingual KB narrative facts (guide & story) into story_scripts
            for topic_key in ("guide", "story"):
                fact = (b.get("facts") or {}).get(topic_key)
                if not fact:
                    continue
                for lang in ("zh", "en"):
                    if fact.get(lang):
                        _upsert_script(
                            conn,
                            script_key=f"kb:{sid}:{topic_key}:{lang}",
                            stop_id=sid,
                            topic_key=topic_key,
                            lang=lang,
                            style_mode="kb_fact",
                            title=f"{b.get(lang) or b.get('zh')} · {topic_key}",
                            content=str(fact[lang]),
                            refs=list(fact.get("refs") or []),
                            meta={"source": "buildings_kb.json"},
                        )
                        scripts_count += 1

            # Sync Humanizer-reviewed spoken scripts into story_scripts
            for topic_key, text in (spoken.get(sid) or {}).items():
                refs = list(((b.get("facts") or {}).get(topic_key) or {}).get("refs") or [])
                _upsert_script(
                    conn,
                    script_key=f"spoken:{sid}:{topic_key}:zh",
                    stop_id=sid,
                    topic_key=topic_key,
                    lang="zh",
                    style_mode="humanizer_spoken",
                    title=f"{b.get('zh')} · 口语导览({topic_key})",
                    content=text,
                    refs=refs,
                    meta={"humanizer": "3.1.0"},
                )
                scripts_count += 1

            # Sync interactive tour prompts into story_scripts
            for topic_key, pair in (tour.get(sid) or {}).items():
                refs = list(((b.get("facts") or {}).get(topic_key) or {}).get("refs") or [])
                for lang in ("zh", "en"):
                    items = pair.get(lang)
                    if isinstance(items, list) and len(items) >= 2:
                        _upsert_script(
                            conn,
                            script_key=f"tour:{sid}:{topic_key}:{lang}",
                            stop_id=sid,
                            topic_key=topic_key,
                            lang=lang,
                            style_mode="tour_prompt",
                            title=f"{b.get(lang) or b.get('zh')} · {items[0]}",
                            content=f"选项：{items[0]} | 追问：{items[1]}",
                            refs=refs,
                            meta={"chip": items[0], "followup": items[1]},
                        )
                        scripts_count += 1

    # Sync existing JSONs, real historical photos, Bailian TTS audio cache, and SOURCES_LIST.md
    indexed = 0
    indexed += sync_directory_files(
        DB_PATH,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[("data", "kb_json")],
        allowed_exts={".json"},
    )
    indexed += sync_directory_files(
        DB_PATH,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[("data/tts_cache", "tts_audio")],
        allowed_exts={".wav", ".mp3", ".ogg"},
    )
    indexed += sync_directory_files(
        DB_PATH,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[("static/real_photos", "real_photo")],
        allowed_exts={".jpg", ".jpeg", ".png", ".webp"},
    )
    indexed += sync_directory_files(
        DB_PATH,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[("SOURCES_LIST.md", "story_export")],
        allowed_exts={".md"},
    )
    for vis_name in ("bagong.png", "streets.png", "seal.svg"):
        vp = ROOT / "static" / vis_name
        if vp.is_file():
            register_file_asset(
                DB_PATH,
                order_code=ORDER_CODE,
                file_path=vp,
                base_dir=ROOT,
                category="static_visual",
                meta={"purpose": "heritage_ui_visual"},
            )
            indexed += 1

    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="startup_sync",
        summary=f"启动同步完成：站点 {stops_count} 处，故事稿/脚本 {scripts_count} 条，文件资产 {indexed} 个",
        payload={"stops": stops_count, "scripts": scripts_count, "files": indexed},
    )
    return {"stops": stops_count, "scripts": scripts_count, "files": indexed}


def record_chat_turn(
    endpoint: str,
    question: str,
    response_data: dict[str, Any],
) -> None:
    ensure_db()
    ts = now_iso()
    stop_id = response_data.get("building_id")
    lang = str(response_data.get("lang") or "zh")
    answer = str(response_data.get("answer") or "")
    mode = str(response_data.get("mode") or "local")
    verified = 1 if response_data.get("verified") else 0
    refused = 1 if response_data.get("refused") else 0
    sources_list = response_data.get("sources") or []
    followups = response_data.get("followups") or []

    with connect_db(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO guide_chats (
                endpoint, stop_id, lang, question, answer, mode,
                verified, refused, sources_json, followups_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                endpoint,
                stop_id,
                lang,
                question,
                answer,
                mode,
                verified,
                refused,
                json.dumps(sources_list, ensure_ascii=False),
                json.dumps(followups, ensure_ascii=False),
                ts,
            ),
        )
        # Persist live model-enhanced / web-verified narratives into story_scripts too
        if verified and not refused and mode in ("tavily+deepseek", "deepseek+kb") and stop_id:
            digest = hashlib.sha256(f"{mode}|{stop_id}|{lang}|{question}|{answer}".encode("utf-8")).hexdigest()[:16]
            ref_ids = [str(s.get("id") or "") for s in sources_list if isinstance(s, dict)]
            _upsert_script(
                conn,
                script_key=f"live:{mode}:{stop_id}:{lang}:{digest}",
                stop_id=str(stop_id),
                topic_key="live_story",
                lang=lang,
                style_mode=mode,
                title=question[:80],
                content=answer,
                refs=ref_ids,
                meta={"endpoint": endpoint, "followups": followups},
            )


def record_tts_audio(
    target_path: Path,
    *,
    key: str,
    text: str,
    lang: str,
    model: str,
    voice: str,
    cache_hit: bool = False,
) -> None:
    ensure_db()
    if target_path.is_file():
        register_file_asset(
            DB_PATH,
            order_code=ORDER_CODE,
            file_path=target_path,
            base_dir=ROOT,
            category="tts_audio",
            meta={
                "key": key,
                "lang": lang,
                "model": model,
                "voice": voice,
                "text_preview": text[:120],
                "cache_hit": cache_hit,
            },
        )
    if not cache_hit:
        log_audit(
            DB_PATH,
            order_code=ORDER_CODE,
            event_type="tts_synthesized",
            summary=f"合成百炼语音 {target_path.name}（{lang}，{len(text)}字）",
            payload={"key": key, "lang": lang, "model": model, "voice": voice, "chars": len(text)},
        )


def record_story_export(file_path: Path, route_path: str) -> None:
    ensure_db()
    if file_path.is_file():
        register_file_asset(
            DB_PATH,
            order_code=ORDER_CODE,
            file_path=file_path,
            base_dir=ROOT,
            category="story_export",
            meta={"route": route_path},
        )
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="story_exported",
        summary=f"导出史实出处故事清单 {file_path.name}",
        payload={"route": route_path, "filename": file_path.name},
    )


def save_story_script(
    *,
    stop_id: str,
    topic_key: str = "custom",
    lang: str = "zh",
    style_mode: str = "humanizer_rewrite",
    title: str = "",
    content: str,
    refs: list[str] | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ensure_db()
    ts = now_iso()
    with connect_db(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO story_scripts
                (script_key, stop_id, topic_key, lang, style_mode, title, content, refs_json, meta_json, created_at, updated_at)
            VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                stop_id,
                topic_key,
                lang,
                style_mode,
                title or f"{stop_id} · {topic_key}",
                content.strip(),
                json.dumps(refs or [], ensure_ascii=False),
                json.dumps(meta or {}, ensure_ascii=False),
                ts,
                ts,
            ),
        )
        row_id = int(cur.lastrowid)
        row = dict(conn.execute("SELECT * FROM story_scripts WHERE id=?", (row_id,)).fetchone())
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="story_script_saved",
        summary=f"保存故事稿（stop={stop_id}, style={style_mode}）",
        payload={"script_id": row_id, "stop_id": stop_id, "style_mode": style_mode},
    )
    return row


def get_summary() -> dict[str, Any]:
    ensure_db()
    with connect_db(DB_PATH) as conn:
        tables = {}
        for t in ("street_stops", "story_scripts", "guide_chats", "file_assets", "audit_events"):
            tables[t] = int(conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0])
        return {"db_path": str(DB_PATH), "order_code": ORDER_CODE, "tables": tables}
