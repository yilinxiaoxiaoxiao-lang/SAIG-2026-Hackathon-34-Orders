"""SQLite persistence & file-asset ledger for Order #22 (江岸文创周边)."""
from __future__ import annotations

import json
import mimetypes
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SHARED_PARENT = ROOT.parents[1]
if str(SHARED_PARENT) not in sys.path:
    sys.path.insert(0, str(SHARED_PARENT))

from shared.sagi_db import (  # noqa: E402
    COMMON_SCHEMA_SQL,
    connect_db,
    init_db,
    log_audit,
    now_iso,
    register_file_asset,
    sha256_file,
    sync_directory_files,
)

ORDER_CODE = "#22"
DB_PATH = ROOT / "data" / "cultural_merch.db"
TZ_CN = timezone(timedelta(hours=8))

ALLOWED_EXTS = {
    ".json", ".csv", ".xlsx", ".xls", ".pdf", ".png", ".jpg", ".jpeg",
    ".webp", ".mp3", ".wav", ".ogg", ".md", ".txt", ".html", ".zip", ".svg",
}

EXTRA_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS merch_projects (
    job_id TEXT PRIMARY KEY,
    theme_id TEXT NOT NULL DEFAULT '',
    theme TEXT NOT NULL,
    subtitle TEXT NOT NULL DEFAULT '',
    source_kind TEXT NOT NULL DEFAULT 'job',
    engine TEXT NOT NULL DEFAULT '',
    custom_style TEXT NOT NULL DEFAULT '',
    custom_landmarks TEXT NOT NULL DEFAULT '',
    styles_json TEXT NOT NULL DEFAULT '[]',
    sku_specs_json TEXT NOT NULL DEFAULT '{}',
    fidelity_notes_json TEXT NOT NULL DEFAULT '{}',
    manifest_rel_path TEXT NOT NULL DEFAULT '',
    pack_url TEXT NOT NULL DEFAULT '',
    thumb_url TEXT NOT NULL DEFAULT '',
    file_count INTEGER NOT NULL DEFAULT 0,
    asset_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_merch_projects_updated
    ON merch_projects(updated_at DESC);

CREATE TABLE IF NOT EXISTS generated_copies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    copy_key TEXT UNIQUE,
    job_id TEXT NOT NULL,
    theme TEXT NOT NULL DEFAULT '',
    style_id TEXT NOT NULL DEFAULT '',
    style_name TEXT NOT NULL DEFAULT '',
    copy_type TEXT NOT NULL DEFAULT 'architecture_note',
    content TEXT NOT NULL,
    meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_generated_copies_job
    ON generated_copies(job_id, updated_at DESC);
"""


def _mtime_iso(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, TZ_CN).isoformat(timespec="seconds")
    except Exception:
        return now_iso()


def _rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return path.name


def classify_file(rel_path: str) -> str:
    low = rel_path.lower()
    name = Path(low).name
    if low.startswith("demo_inputs/"):
        return "demo_input"
    if name == "manifest.json":
        return "manifest"
    if name.startswith("asset_provenance."):
        return "provenance_export"
    if name.endswith(".zip"):
        return "export_pack"
    if name == "blender_3d_render.png":
        return "blender_render"
    if name.startswith("lifestyle_"):
        return "lifestyle_photo"
    if name.endswith("_mockup.png"):
        return "mockup"
    if name.endswith(".pdf"):
        return "print_proof_pdf"
    if any(name.endswith(sfx) for sfx in ("_postcard.png", "_tote_bag.png", "_fridge_magnet.png")):
        return "print_proof_png"
    if name.endswith(".svg"):
        return "artwork_svg"
    if name.endswith(".png"):
        return "artwork_master"
    return "general"


def ensure_db() -> Path:
    return init_db(DB_PATH, EXTRA_SCHEMA_SQL)


def _upsert_copy(
    conn,
    *,
    copy_key: str | None,
    job_id: str,
    theme: str,
    style_id: str,
    style_name: str,
    copy_type: str,
    content: str,
    meta: dict[str, Any] | None = None,
    ts: str | None = None,
) -> None:
    text = (content or "").strip()
    if not text:
        return
    stamp = ts or now_iso()
    meta_str = json.dumps(meta or {}, ensure_ascii=False)
    if copy_key:
        conn.execute(
            """
            INSERT INTO generated_copies
                (copy_key, job_id, theme, style_id, style_name, copy_type, content, meta_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(copy_key) DO UPDATE SET
                theme=excluded.theme,
                style_id=excluded.style_id,
                style_name=excluded.style_name,
                copy_type=excluded.copy_type,
                content=excluded.content,
                meta_json=excluded.meta_json,
                updated_at=excluded.updated_at
            """,
            (copy_key, job_id, theme, style_id, style_name, copy_type, text, meta_str, stamp, stamp),
        )
    else:
        conn.execute(
            """
            INSERT INTO generated_copies
                (copy_key, job_id, theme, style_id, style_name, copy_type, content, meta_json, created_at, updated_at)
            VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (job_id, theme, style_id, style_name, copy_type, text, meta_str, stamp, stamp),
        )


def upsert_manifest_record(
    conn,
    folder: Path,
    manifest: dict[str, Any],
    *,
    source_kind: str = "job",
    custom_style: str = "",
    custom_landmarks: str = "",
) -> None:
    mp = folder / "manifest.json"
    ts = _mtime_iso(mp) if mp.is_file() else now_iso()
    job_id = str(manifest.get("job_id") or folder.name)
    theme_id = str(manifest.get("theme_id") or "")
    theme = str(manifest.get("theme") or "未命名方案")
    notes = manifest.get("architecture_fidelity_notes") or {}
    supplement = str(notes.get("supplement") or custom_landmarks or "")
    styles = manifest.get("styles") or []
    products = manifest.get("products") or {}
    summary = manifest.get("summary") or {}
    thumb = styles[0].get("png", "") if styles and isinstance(styles[0], dict) else ""
    rel_mp = _rel_posix(mp) if mp.is_file() else ""
    subtitle = str(notes.get("template") or "")
    if not custom_style and "·" in theme:
        custom_style = theme.split("·", 1)[1].strip()

    conn.execute(
        """
        INSERT INTO merch_projects (
            job_id, theme_id, theme, subtitle, source_kind, engine,
            custom_style, custom_landmarks, styles_json, sku_specs_json,
            fidelity_notes_json, manifest_rel_path, pack_url, thumb_url,
            file_count, asset_count, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(job_id) DO UPDATE SET
            theme_id=excluded.theme_id,
            theme=excluded.theme,
            subtitle=excluded.subtitle,
            source_kind=excluded.source_kind,
            engine=excluded.engine,
            custom_style=CASE WHEN excluded.custom_style != '' THEN excluded.custom_style ELSE merch_projects.custom_style END,
            custom_landmarks=CASE WHEN excluded.custom_landmarks != '' THEN excluded.custom_landmarks ELSE merch_projects.custom_landmarks END,
            styles_json=excluded.styles_json,
            sku_specs_json=excluded.sku_specs_json,
            fidelity_notes_json=excluded.fidelity_notes_json,
            manifest_rel_path=excluded.manifest_rel_path,
            pack_url=excluded.pack_url,
            thumb_url=excluded.thumb_url,
            file_count=excluded.file_count,
            asset_count=excluded.asset_count,
            updated_at=excluded.updated_at
        """,
        (
            job_id,
            theme_id,
            theme,
            subtitle,
            source_kind,
            str(manifest.get("engine") or ""),
            custom_style,
            supplement,
            json.dumps(
                [
                    {
                        "id": s.get("id", ""),
                        "name": s.get("name", ""),
                        "palette": s.get("palette", []),
                        "png": s.get("png", ""),
                        "svg": s.get("svg", ""),
                    }
                    for s in styles
                    if isinstance(s, dict)
                ],
                ensure_ascii=False,
            ),
            json.dumps(products, ensure_ascii=False),
            json.dumps(notes, ensure_ascii=False),
            rel_mp,
            str(manifest.get("pack_url") or ""),
            thumb,
            len(summary.get("files") or {}),
            int(summary.get("assets") or len(manifest.get("assets") or [])),
            ts,
            now_iso(),
        ),
    )

    # Sync historical architecture & style copywriting into generated_copies
    feats = notes.get("features") or []
    conclusion = str(notes.get("conclusion") or "").strip()
    arch_text = "、".join(str(x) for x in feats)
    if conclusion:
        arch_text = f"{arch_text}。{conclusion}" if arch_text else conclusion
    if arch_text:
        _upsert_copy(
            conn,
            copy_key=f"{job_id}:architecture_note",
            job_id=job_id,
            theme=theme,
            style_id="all",
            style_name="全系列",
            copy_type="architecture_note",
            content=arch_text,
            meta={"template": subtitle, "supplement": supplement, "source_kind": source_kind},
            ts=ts,
        )

    if custom_style or supplement:
        rewrite_parts = []
        if custom_style:
            rewrite_parts.append(f"自定义画风：{custom_style}")
        if supplement:
            rewrite_parts.append(f"补充要素：{supplement}")
        _upsert_copy(
            conn,
            copy_key=f"{job_id}:style_rewrite",
            job_id=job_id,
            theme=theme,
            style_id="custom",
            style_name=custom_style or "定制要素",
            copy_type="style_rewrite",
            content="；".join(rewrite_parts),
            meta={"engine": manifest.get("engine", "")},
            ts=ts,
        )

    for s in styles:
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or "")
        sname = str(s.get("name") or sid)
        smeta = s.get("metadata") or {}
        disclosure = str(smeta.get("AI_Disclosure") or "").strip()
        src_mode = str(smeta.get("Source_Mode") or manifest.get("engine") or "").strip()
        copy_body = f"{theme} · {sname}（{src_mode}）— {disclosure}" if disclosure else f"{theme} · {sname}"
        _upsert_copy(
            conn,
            copy_key=f"{job_id}:style:{sid}",
            job_id=job_id,
            theme=theme,
            style_id=sid,
            style_name=sname,
            copy_type="style_card",
            content=copy_body,
            meta={"palette": s.get("palette", []), "png": s.get("png", "")},
            ts=ts,
        )


def _sync_files_incremental(folders: list[Path]) -> int:
    """Idempotently sync files into `file_assets`, skipping SHA-256 re-hash for unchanged files."""
    with connect_db(DB_PATH) as conn:
        conn.executescript(COMMON_SCHEMA_SQL)
        existing = {
            r["rel_path"]: (int(r["size_bytes"]), str(r["sha256"]), str(r["category"]))
            for r in conn.execute("SELECT rel_path, size_bytes, sha256, category FROM file_assets").fetchall()
        }

    ts = now_iso()
    rows: list[tuple[Any, ...]] = []
    for folder in folders:
        if not folder.is_dir():
            continue
        for fp in folder.rglob("*"):
            if (
                not fp.is_file()
                or fp.suffix.lower() not in ALLOWED_EXTS
                or ".runtime" in fp.parts
                or "__pycache__" in fp.parts
                or fp.suffix.lower() in {".db", ".sqlite", ".sqlite3"}
            ):
                continue
            rel = _rel_posix(fp)
            cat = classify_file(rel)
            stat = fp.stat()
            size = int(stat.st_size)
            prev = existing.get(rel)
            if prev and prev[0] == size and prev[1] and prev[2] == cat:
                continue
            digest = sha256_file(fp) if size <= 32 * 1024 * 1024 else ""
            mime = mimetypes.guess_type(fp.name)[0] or "application/octet-stream"
            rows.append((ORDER_CODE, cat, fp.name, rel, digest, size, mime, "{}", ts, ts))

    if not rows:
        return 0

    with connect_db(DB_PATH) as conn:
        conn.executescript(COMMON_SCHEMA_SQL)
        conn.executemany(
            """
            INSERT INTO file_assets
                (order_code, category, filename, rel_path, sha256, size_bytes, mime_type, meta_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(rel_path) DO UPDATE SET
                category=excluded.category,
                size_bytes=excluded.size_bytes,
                sha256=CASE WHEN excluded.sha256 != '' THEN excluded.sha256 ELSE file_assets.sha256 END,
                mime_type=excluded.mime_type,
                updated_at=excluded.updated_at
            """,
            rows,
        )
    return len(rows)


def init_and_sync() -> dict[str, int]:
    """Initialize WAL SQLite DB and idempotently import all existing JSONs & file assets."""
    ensure_db()
    synced_projects = 0
    with connect_db(DB_PATH) as conn:
        # 1. Import demo_inputs/*.json
        demo_dir = ROOT / "demo_inputs"
        if demo_dir.is_dir():
            for jp in sorted(demo_dir.glob("*.json")):
                try:
                    obj = json.loads(jp.read_text(encoding="utf-8"))
                    theme = str(obj.get("theme") or jp.stem)
                    subtitle = str(obj.get("subtitle") or "")
                    job_id = f"demo:{jp.stem}"
                    ts = _mtime_iso(jp)
                    conn.execute(
                        """
                        INSERT INTO merch_projects (
                            job_id, theme_id, theme, subtitle, source_kind, engine,
                            manifest_rel_path, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, 'demo_input', 'MOYI 22 · 预置演示主题包', ?, ?, ?)
                        ON CONFLICT(job_id) DO UPDATE SET
                            theme=excluded.theme,
                            subtitle=excluded.subtitle,
                            manifest_rel_path=excluded.manifest_rel_path,
                            updated_at=excluded.updated_at
                        """,
                        (job_id, jp.stem, theme, subtitle, _rel_posix(jp), ts, now_iso()),
                    )
                    if subtitle:
                        _upsert_copy(
                            conn,
                            copy_key=f"{job_id}:subtitle",
                            job_id=job_id,
                            theme=theme,
                            style_id="demo",
                            style_name="主题副标题",
                            copy_type="demo_subtitle",
                            content=subtitle,
                            meta={"file": jp.name},
                            ts=ts,
                        )
                    synced_projects += 1
                except Exception:
                    continue

        # 2. Import sample_outputs/manifest.json
        sample_dir = ROOT / "sample_outputs"
        sample_mp = sample_dir / "manifest.json"
        if sample_mp.is_file():
            try:
                upsert_manifest_record(
                    conn,
                    sample_dir,
                    json.loads(sample_mp.read_text(encoding="utf-8")),
                    source_kind="sample",
                )
                synced_projects += 1
            except Exception:
                pass

        # 3. Import jobs/*/manifest.json
        jobs_dir = ROOT / "jobs"
        if jobs_dir.is_dir():
            for mp in sorted(jobs_dir.glob("*/manifest.json")):
                try:
                    upsert_manifest_record(
                        conn,
                        mp.parent,
                        json.loads(mp.read_text(encoding="utf-8")),
                        source_kind="job",
                    )
                    synced_projects += 1
                except Exception:
                    continue

    # 4. Sync demo_inputs directly via shared helper + incremental sync for sample_outputs & jobs
    demo_files = sync_directory_files(
        DB_PATH,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[("demo_inputs", "demo_input")],
    )
    asset_files_updated = _sync_files_incremental([ROOT / "sample_outputs", ROOT / "jobs"])

    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="startup_sync",
        summary=f"启动同步完成：项目 {synced_projects} 条，演示文件 {demo_files} 个，新增/变更资产 {asset_files_updated} 个",
        payload={
            "synced_projects": synced_projects,
            "demo_files": demo_files,
            "asset_files_updated": asset_files_updated,
        },
    )
    return {
        "synced_projects": synced_projects,
        "demo_files": demo_files,
        "asset_files_updated": asset_files_updated,
    }


def record_job_generated(
    folder: Path,
    result: dict[str, Any],
    *,
    custom_style: str = "",
    custom_landmarks: str = "",
) -> None:
    ensure_db()
    with connect_db(DB_PATH) as conn:
        upsert_manifest_record(
            conn,
            folder,
            result,
            source_kind="job",
            custom_style=custom_style,
            custom_landmarks=custom_landmarks,
        )
    # Index manifest + all generated artwork, proofs, mockups, CSV/XLSX in this job folder
    registered = 0
    for fp in sorted(folder.iterdir()):
        if fp.is_file() and fp.suffix.lower() in ALLOWED_EXTS:
            rel = _rel_posix(fp)
            register_file_asset(
                DB_PATH,
                order_code=ORDER_CODE,
                file_path=fp,
                base_dir=ROOT,
                category=classify_file(rel),
                meta={"job_id": result.get("job_id", folder.name), "theme": result.get("theme", "")},
            )
            registered += 1
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="job_generated",
        summary=f"生成文创方案《{result.get('theme', '')}》（job={result.get('job_id', '')}，入库文件 {registered} 个）",
        payload={
            "job_id": result.get("job_id", ""),
            "theme_id": result.get("theme_id", ""),
            "theme": result.get("theme", ""),
            "custom_style": custom_style,
            "registered_files": registered,
        },
    )


def record_lifestyle_photos(
    job_id: str,
    style_id: str,
    folder: Path,
    items: list[dict[str, Any]],
    prompts_map: dict[str, tuple[str, str]],
) -> None:
    ensure_db()
    ok_items: list[tuple[dict[str, Any], str, str, str, Path]] = []
    for item in items:
        if not item.get("ok"):
            continue
        url = str(item.get("url") or "")
        fname = Path(url).name
        fp = folder / fname
        pid = str(item.get("product_id") or "")
        label, prompt = prompts_map.get(pid, (str(item.get("label") or pid), ""))
        if fp.is_file():
            register_file_asset(
                DB_PATH,
                order_code=ORDER_CODE,
                file_path=fp,
                base_dir=ROOT,
                category="lifestyle_photo",
                meta={
                    "job_id": job_id,
                    "style_id": style_id,
                    "product_id": pid,
                    "label": label,
                    "model": item.get("model", ""),
                },
            )
        ok_items.append((item, pid, label, prompt, fp))

    if ok_items:
        with connect_db(DB_PATH) as conn:
            for item, pid, label, prompt, fp in ok_items:
                if prompt:
                    _upsert_copy(
                        conn,
                        copy_key=f"{job_id}:lifestyle:{style_id}:{pid}:{fp.name}",
                        job_id=job_id,
                        theme=label,
                        style_id=style_id,
                        style_name=label,
                        copy_type="lifestyle_prompt",
                        content=prompt,
                        meta={"product_id": pid, "filename": fp.name, "model": item.get("model", "")},
                    )
        log_audit(
            DB_PATH,
            order_code=ORDER_CODE,
            event_type="lifestyle_generated",
            summary=f"生成 {len(ok_items)} 张实拍场景图（job={job_id}, style={style_id}）",
            payload={"job_id": job_id, "style_id": style_id, "count": len(ok_items)},
        )


def record_pack_export(job_id: str, zip_path: Path) -> None:
    ensure_db()
    if zip_path.is_file():
        register_file_asset(
            DB_PATH,
            order_code=ORDER_CODE,
            file_path=zip_path,
            base_dir=ROOT,
            category="export_pack",
            meta={"job_id": job_id},
        )
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="pack_exported",
        summary=f"打包导出文创全套 ZIP（job={job_id}）",
        payload={"job_id": job_id, "filename": zip_path.name},
    )


def record_provenance_export(job_id: str, fmt: str, file_path: Path) -> None:
    ensure_db()
    if file_path.is_file():
        register_file_asset(
            DB_PATH,
            order_code=ORDER_CODE,
            file_path=file_path,
            base_dir=ROOT,
            category="provenance_export",
            meta={"job_id": job_id, "format": fmt},
        )
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="provenance_exported",
        summary=f"导出素材来源台账 {fmt.upper()}（job={job_id}）",
        payload={"job_id": job_id, "format": fmt},
    )


def save_generated_copy(
    *,
    job_id: str,
    theme: str,
    style_id: str = "",
    style_name: str = "",
    copy_type: str = "custom_copy",
    content: str,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ensure_db()
    ts = now_iso()
    meta_str = json.dumps(meta or {}, ensure_ascii=False)
    with connect_db(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO generated_copies
                (copy_key, job_id, theme, style_id, style_name, copy_type, content, meta_json, created_at, updated_at)
            VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (job_id, theme, style_id, style_name, copy_type, content.strip(), meta_str, ts, ts),
        )
        row_id = int(cur.lastrowid)
        row = dict(conn.execute("SELECT * FROM generated_copies WHERE id=?", (row_id,)).fetchone())
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="copy_saved",
        summary=f"保存文创文案（job={job_id}, type={copy_type}）",
        payload={"copy_id": row_id, "job_id": job_id, "style_id": style_id, "copy_type": copy_type},
    )
    return row


def list_generated_copies(job_id: str = "", limit: int = 50) -> list[dict[str, Any]]:
    ensure_db()
    with connect_db(DB_PATH) as conn:
        if job_id:
            rows = conn.execute(
                "SELECT * FROM generated_copies WHERE job_id=? ORDER BY id DESC LIMIT ?",
                (job_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM generated_copies ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def get_summary() -> dict[str, Any]:
    ensure_db()
    with connect_db(DB_PATH) as conn:
        tables = {}
        for t in ("merch_projects", "generated_copies", "file_assets", "audit_events"):
            tables[t] = int(conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0])
        return {"db_path": str(DB_PATH), "order_code": ORDER_CODE, "tables": tables}
