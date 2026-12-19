"""SQLite persistence & file-asset ledger for Order #29 (T05 蜂鸟创意 · 设计稿一键出印刷文件)."""
from __future__ import annotations

import hashlib
import io
import json
import re
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parent
SHARED_DIR = ROOT.parents[1] / "shared"
if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))

from sagi_db import (
    connect_db,
    init_db,
    log_audit,
    now_iso,
    register_file_asset,
    sha256_bytes,
    sha256_file,
    sync_directory_files,
)

ORDER_CODE = "#29"
DATA_DIR = ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "print_jobs.db"

ASSET_EXTS = {
    ".json", ".csv", ".xlsx", ".xls", ".pdf", ".png", ".jpg", ".jpeg",
    ".webp", ".bmp", ".zip", ".md", ".txt",
}

PDF_NAME_RE = re.compile(r"^([^_]+)_(.+)_(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)mm\.pdf$", re.IGNORECASE)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS print_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_key TEXT NOT NULL UNIQUE,
    job_id TEXT NOT NULL,
    batch_id TEXT NOT NULL DEFAULT '',
    material_id TEXT NOT NULL DEFAULT '',
    design_name TEXT NOT NULL DEFAULT '',
    source_image_path TEXT NOT NULL DEFAULT '',
    spec_size TEXT NOT NULL DEFAULT '',
    width_mm REAL NOT NULL DEFAULT 0,
    height_mm REAL NOT NULL DEFAULT 0,
    bleed_mm REAL NOT NULL DEFAULT 3.0,
    material TEXT NOT NULL DEFAULT '',
    process_note TEXT NOT NULL DEFAULT '',
    target_dpi REAL NOT NULL DEFAULT 300.0,
    effective_dpi REAL NOT NULL DEFAULT 0,
    color_mode TEXT NOT NULL DEFAULT 'RGB',
    cmyk_dpi_preflight TEXT NOT NULL DEFAULT '',
    dpi_status TEXT NOT NULL DEFAULT '',
    dpi_ok INTEGER NOT NULL DEFAULT 1,
    warnings_json TEXT NOT NULL DEFAULT '[]',
    output_filename TEXT NOT NULL DEFAULT '',
    output_path TEXT NOT NULL DEFAULT '',
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL DEFAULT '',
    link_status TEXT NOT NULL DEFAULT 'completed',
    local_only INTEGER NOT NULL DEFAULT 1,
    ai_model TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_print_jobs_job_mat
    ON print_jobs(job_id, material_id);

CREATE INDEX IF NOT EXISTS idx_print_jobs_batch
    ON print_jobs(batch_id);

CREATE TABLE IF NOT EXISTS material_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT NOT NULL UNIQUE,
    source_filename TEXT NOT NULL DEFAULT '',
    rel_path TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL DEFAULT '',
    row_count INTEGER NOT NULL DEFAULT 0,
    generated_count INTEGER NOT NULL DEFAULT 0,
    dpi_pass_count INTEGER NOT NULL DEFAULT 0,
    dpi_warn_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'parsed',
    zip_path TEXT NOT NULL DEFAULT '',
    rows_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_material_batches_status
    ON material_batches(status, updated_at DESC);
"""


def _safe_name(name: str, fallback: str = "file.bin") -> str:
    cleaned = Path(name or fallback).name
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", cleaned).strip("._")
    return cleaned or fallback


def _rel_path(fp: Path | str) -> str:
    p = Path(fp)
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return p.name


def _categorize_file(fp: Path, default_cat: str) -> str:
    ext = fp.suffix.lower()
    rel = _rel_path(fp)
    if rel.startswith("sample_outputs/") and ext == ".pdf":
        return "sample_output_pdf"
    if rel.startswith("sample_inputs/") and ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "sample_design"
    if rel.startswith(("sample_inputs/", "demo_inputs/", "demo_excels/")) and ext in (".csv", ".xlsx", ".xls"):
        return "sample_spec_table"
    if rel.startswith("data/uploads/") and ext in (".csv", ".xlsx", ".xls"):
        return "uploaded_spec_table"
    if rel.startswith("data/uploads/"):
        return "uploaded_design"
    if rel.startswith("jobs/") and ext == ".pdf":
        return "print_output_pdf"
    if rel.startswith("jobs/") and ext == ".zip":
        return "print_bundle_zip"
    if rel.startswith("jobs/") and ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "job_artwork_png"
    return default_cat


def ensure_db() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    return init_db(DB_PATH, SCHEMA_SQL)


def inspect_color_mode(source: Path | bytes | bytearray | Any) -> str:
    try:
        if isinstance(source, (bytes, bytearray)):
            with Image.open(io.BytesIO(source)) as im:
                return str(im.mode or "RGB")
        elif isinstance(source, Path) and source.is_file():
            with Image.open(source) as im:
                return str(im.mode or "RGB")
    except Exception:
        pass
    return "RGB"


def format_preflight(color_mode: str, dpi_ok: bool, effective_dpi: float, target_dpi: float) -> str:
    cm = color_mode.upper()
    color_note = "CMYK原生色彩" if cm == "CMYK" else f"{cm}已转印前标准色彩(含CMYK控制条)"
    dpi_note = f"{effective_dpi:.1f}DPI达标(>={target_dpi:.0f})" if dpi_ok else f"{effective_dpi:.1f}DPI不足告警(<{target_dpi:.0f})"
    return f"{color_note} | {dpi_note}"


def save_uploaded_design(
    raw: bytes,
    filename: str,
    *,
    job_id: str = "",
    material_id: str = "",
) -> dict[str, Any]:
    ensure_db()
    digest = sha256_bytes(raw)
    safe = _safe_name(filename, "design.png")
    dest = UPLOADS_DIR / f"art_{digest[:12]}_{safe}"
    if not dest.exists():
        dest.write_bytes(raw)
    asset = register_file_asset(
        DB_PATH,
        order_code=ORDER_CODE,
        file_path=dest,
        base_dir=ROOT,
        category="uploaded_design",
        meta={"original_filename": filename, "job_id": job_id, "material_id": material_id},
    )
    return asset or {"rel_path": _rel_path(dest), "sha256": digest, "filename": dest.name}


def save_uploaded_table(raw: bytes, filename: str, rows: list[dict[str, Any]]) -> tuple[dict[str, Any], str]:
    ensure_db()
    digest = sha256_bytes(raw)
    safe = _safe_name(filename, "materials.xlsx")
    dest = UPLOADS_DIR / f"spec_{digest[:12]}_{safe}"
    if not dest.exists():
        dest.write_bytes(raw)
    asset = register_file_asset(
        DB_PATH,
        order_code=ORDER_CODE,
        file_path=dest,
        base_dir=ROOT,
        category="uploaded_spec_table",
        meta={"original_filename": filename, "row_count": len(rows)},
    )
    rel = (asset or {}).get("rel_path") or _rel_path(dest)
    batch_id = f"table_{digest[:12]}"
    ts = now_iso()
    with connect_db(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO material_batches (
                batch_id, source_filename, rel_path, sha256,
                row_count, generated_count, dpi_pass_count, dpi_warn_count,
                status, zip_path, rows_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 0, 0, 0, 'parsed', '', ?, ?, ?)
            ON CONFLICT(batch_id) DO UPDATE SET
                source_filename=excluded.source_filename,
                rel_path=excluded.rel_path,
                sha256=excluded.sha256,
                row_count=excluded.row_count,
                rows_json=excluded.rows_json,
                updated_at=excluded.updated_at
            """,
            (batch_id, filename, rel, digest, len(rows), json.dumps(rows, ensure_ascii=False), ts, ts),
        )
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="parse_spec_table",
        summary=f"解析物料尺寸表 {filename} ({len(rows)} 行)",
        payload={"batch_id": batch_id, "rel_path": rel, "sha256": digest, "row_count": len(rows)},
    )
    return (asset or {}), batch_id


def register_job_artifact(file_path: Path, *, category: str, meta: dict[str, Any] | None = None) -> dict[str, Any] | None:
    ensure_db()
    if not file_path.is_file():
        return None
    return register_file_asset(
        DB_PATH,
        order_code=ORDER_CODE,
        file_path=file_path,
        base_dir=ROOT,
        category=category,
        meta=meta or {},
    )


def record_print_job(
    res_dict: dict[str, Any],
    *,
    job_id: str,
    batch_id: str = "",
    source_image_path: str = "",
    color_mode: str = "RGB",
    link_status: str = "single_completed",
    local_only: bool = True,
    ai_model: str = "",
    write_audit: bool = True,
) -> None:
    ensure_db()
    ts = now_iso()
    out_path_raw = str(res_dict.get("output_path") or "")
    out_fp = Path(out_path_raw) if out_path_raw else None
    asset = None
    if out_fp and out_fp.is_file():
        asset = register_file_asset(
            DB_PATH,
            order_code=ORDER_CODE,
            file_path=out_fp,
            base_dir=ROOT,
            category="sample_output_pdf" if job_id == "samples" else "print_output_pdf",
            meta={
                "job_id": job_id,
                "batch_id": batch_id,
                "material_id": res_dict.get("material_id", ""),
                "dpi_status": res_dict.get("dpi_status", ""),
                "effective_dpi": res_dict.get("effective_dpi", 0),
            },
        )
    rel_out = (asset or {}).get("rel_path") or (_rel_path(out_fp) if out_fp else "")
    digest = (asset or {}).get("sha256", "")
    mat_id = str(res_dict.get("material_id") or "")
    out_fname = str(res_dict.get("output_filename") or (out_fp.name if out_fp else ""))
    job_key = f"{job_id}:{mat_id}:{out_fname}"
    w_mm = float(res_dict.get("width_mm") or 0)
    h_mm = float(res_dict.get("height_mm") or 0)
    bleed_mm = float(res_dict.get("bleed_mm") or 3.0)
    target_dpi = float(res_dict.get("target_dpi") or 300.0)
    eff_dpi = float(res_dict.get("effective_dpi") or 0)
    dpi_ok = 1 if res_dict.get("dpi_ok", True) else 0
    preflight = format_preflight(color_mode, bool(dpi_ok), eff_dpi, target_dpi)
    spec_size = f"{w_mm:g}x{h_mm:g}mm (出血+{bleed_mm:g}mm)"

    with connect_db(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO print_jobs (
                job_key, job_id, batch_id, material_id, design_name,
                source_image_path, spec_size, width_mm, height_mm, bleed_mm,
                material, process_note, target_dpi, effective_dpi,
                color_mode, cmyk_dpi_preflight, dpi_status, dpi_ok, warnings_json,
                output_filename, output_path, file_size_bytes, sha256,
                link_status, local_only, ai_model, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_key) DO UPDATE SET
                batch_id=excluded.batch_id,
                source_image_path=CASE WHEN excluded.source_image_path != '' THEN excluded.source_image_path ELSE print_jobs.source_image_path END,
                spec_size=excluded.spec_size,
                width_mm=excluded.width_mm,
                height_mm=excluded.height_mm,
                bleed_mm=excluded.bleed_mm,
                material=excluded.material,
                process_note=excluded.process_note,
                target_dpi=excluded.target_dpi,
                effective_dpi=excluded.effective_dpi,
                color_mode=excluded.color_mode,
                cmyk_dpi_preflight=excluded.cmyk_dpi_preflight,
                dpi_status=excluded.dpi_status,
                dpi_ok=excluded.dpi_ok,
                warnings_json=excluded.warnings_json,
                output_path=excluded.output_path,
                file_size_bytes=excluded.file_size_bytes,
                sha256=CASE WHEN excluded.sha256 != '' THEN excluded.sha256 ELSE print_jobs.sha256 END,
                link_status=excluded.link_status,
                local_only=excluded.local_only,
                ai_model=excluded.ai_model,
                updated_at=excluded.updated_at
            """,
            (
                job_key,
                job_id,
                batch_id,
                mat_id,
                str(res_dict.get("name") or ""),
                source_image_path,
                spec_size,
                w_mm,
                h_mm,
                bleed_mm,
                str(res_dict.get("material") or ""),
                str(res_dict.get("process_note") or ""),
                target_dpi,
                eff_dpi,
                color_mode,
                preflight,
                str(res_dict.get("dpi_status") or ""),
                dpi_ok,
                json.dumps(res_dict.get("warnings") or [], ensure_ascii=False),
                out_fname,
                rel_out,
                int(res_dict.get("file_size_bytes") or (out_fp.stat().st_size if out_fp and out_fp.is_file() else 0)),
                digest,
                link_status,
                1 if local_only else 0,
                ai_model or "",
                ts,
                ts,
            ),
        )
    if write_audit:
        log_audit(
            DB_PATH,
            order_code=ORDER_CODE,
            event_type="print_job_generated",
            summary=f"印前任务 {job_id} · {out_fname} ({res_dict.get('dpi_status', '')})",
            payload={
                "job_id": job_id,
                "material_id": mat_id,
                "output_path": rel_out,
                "sha256": digest,
                "dpi_ok": bool(dpi_ok),
                "link_status": link_status,
            },
        )


def record_batch_execution(
    job_id: str,
    raw_rows: list[dict[str, Any]],
    results: list[dict[str, Any]],
    errors: list[dict[str, Any]],
    zip_path: Path | None,
    *,
    status: str = "completed",
    source_filename: str = "batch_specs.json",
    event_type: str = "generate_batch",
) -> None:
    ensure_db()
    ts = now_iso()
    zip_rel = ""
    zip_sha = ""
    if zip_path and zip_path.is_file():
        z_asset = register_file_asset(
            DB_PATH,
            order_code=ORDER_CODE,
            file_path=zip_path,
            base_dir=ROOT,
            category="print_bundle_zip",
            meta={"job_id": job_id, "generated_count": len(results)},
        )
        zip_rel = (z_asset or {}).get("rel_path") or _rel_path(zip_path)
        zip_sha = (z_asset or {}).get("sha256", "")

    dpi_pass = sum(1 for r in results if r.get("dpi_ok"))
    dpi_warn = len(results) - dpi_pass
    rows_str = json.dumps(raw_rows, ensure_ascii=False)
    row_digest = hashlib.sha256(rows_str.encode("utf-8")).hexdigest()

    with connect_db(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO material_batches (
                batch_id, source_filename, rel_path, sha256,
                row_count, generated_count, dpi_pass_count, dpi_warn_count,
                status, zip_path, rows_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(batch_id) DO UPDATE SET
                generated_count=excluded.generated_count,
                dpi_pass_count=excluded.dpi_pass_count,
                dpi_warn_count=excluded.dpi_warn_count,
                status=excluded.status,
                zip_path=excluded.zip_path,
                updated_at=excluded.updated_at
            """,
            (
                job_id,
                source_filename,
                zip_rel,
                zip_sha or row_digest,
                len(raw_rows),
                len(results),
                dpi_pass,
                dpi_warn,
                status,
                zip_rel,
                rows_str,
                ts,
                ts,
            ),
        )
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type=event_type,
        summary=f"批量印前出片 {job_id}: 成功 {len(results)}/{len(raw_rows)} (达标 {dpi_pass} / 告警 {dpi_warn})",
        payload={
            "batch_id": job_id,
            "generated_count": len(results),
            "error_count": len(errors),
            "dpi_pass_count": dpi_pass,
            "dpi_warn_count": dpi_warn,
            "zip_path": zip_rel,
        },
    )


def init_and_sync() -> dict[str, Any]:
    """Idempotently initialize print_jobs.db, index existing assets/samples/jobs, and backfill batches."""
    from table_io import parse_table_file

    ensure_db()
    existing_assets: dict[str, tuple[int, str]] = {}
    with connect_db(DB_PATH) as conn:
        for r in conn.execute("SELECT rel_path, size_bytes, sha256 FROM file_assets").fetchall():
            existing_assets[r["rel_path"]] = (int(r["size_bytes"]), str(r["sha256"]))

    targets: list[tuple[str, str]] = [
        ("sample_inputs", "sample_input"),
        ("sample_outputs", "sample_output_pdf"),
        ("demo_inputs", "demo_spec_table"),
        ("demo_excels", "demo_spec_table"),
        ("jobs", "job_artifact"),
        ("data/uploads", "uploaded_asset"),
    ]

    synced_files = 0
    if not existing_assets:
        synced_files = sync_directory_files(
            DB_PATH,
            order_code=ORDER_CODE,
            base_dir=ROOT,
            targets=targets,
            allowed_exts=ASSET_EXTS,
        )
        # Refine categories and refresh lookup map
        with connect_db(DB_PATH) as conn:
            rows = conn.execute("SELECT id, rel_path, category, size_bytes, sha256 FROM file_assets").fetchall()
            cat_updates = []
            for r in rows:
                fp = ROOT / r["rel_path"]
                new_cat = _categorize_file(fp, r["category"])
                if new_cat != r["category"]:
                    cat_updates.append((new_cat, r["id"]))
                existing_assets[r["rel_path"]] = (int(r["size_bytes"]), str(r["sha256"]))
            if cat_updates:
                conn.executemany("UPDATE file_assets SET category=? WHERE id=?", cat_updates)
    else:
        for rel_sub, cat in targets:
            target = ROOT / rel_sub
            if not target.is_dir():
                continue
            for fp in target.rglob("*"):
                if not fp.is_file() or "__pycache__" in fp.parts:
                    continue
                if fp.suffix.lower() not in ASSET_EXTS or fp.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
                    continue
                rel = _rel_path(fp)
                sz = int(fp.stat().st_size)
                prev = existing_assets.get(rel)
                if prev and prev[0] == sz and (prev[1] or sz > 32 * 1024 * 1024):
                    continue
                asset = register_file_asset(
                    DB_PATH,
                    order_code=ORDER_CODE,
                    file_path=fp,
                    base_dir=ROOT,
                    category=_categorize_file(fp, cat),
                )
                if asset:
                    existing_assets[rel] = (int(asset["size_bytes"]), str(asset["sha256"]))
                    synced_files += 1

    # 1. Backfill sample_outputs from samples_manifest.json into print_jobs
    existing_job_keys: set[str] = set()
    with connect_db(DB_PATH) as conn:
        for r in conn.execute("SELECT job_key FROM print_jobs").fetchall():
            existing_job_keys.add(str(r[0]))

    jobs_synced = 0
    manifest_path = ROOT / "sample_inputs" / "samples_manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            sample_imgs = {s.get("material_id"): s.get("image_filename", "") for s in manifest.get("samples", [])}
            for item in manifest.get("outputs", []):
                fname = item.get("output_filename", "")
                mat_id = item.get("material_id", "")
                jk = f"samples:{mat_id}:{fname}"
                if jk in existing_job_keys:
                    continue
                pdf_fp = ROOT / "sample_outputs" / fname
                if not pdf_fp.is_file():
                    continue
                item_copy = dict(item, output_path=str(pdf_fp))
                src_img = f"sample_inputs/{sample_imgs.get(mat_id, '')}" if sample_imgs.get(mat_id) else ""
                record_print_job(
                    item_copy,
                    job_id="samples",
                    batch_id="sample_10_pack",
                    source_image_path=src_img,
                    color_mode="RGB",
                    link_status="sample_ready",
                    local_only=True,
                    write_audit=False,
                )
                existing_job_keys.add(jk)
                jobs_synced += 1
        except Exception:
            pass

    # 2. Backfill historical jobs/*/*.pdf into print_jobs
    jobs_dir = ROOT / "jobs"
    if jobs_dir.is_dir():
        ts = now_iso()
        hist_rows = []
        for sub in sorted(jobs_dir.iterdir()):
            if not sub.is_dir() or sub.name.startswith("_"):
                continue
            has_zip = any(sub.glob("*.zip"))
            has_ai = any(sub.glob("ai_poster_*.png")) or any(sub.glob("art_*.png"))
            link_st = "historical_batch_ai" if (has_zip and has_ai) else (
                "historical_batch" if has_zip else ("historical_ai_single" if has_ai else "historical_single")
            )
            for pdf_fp in sorted(sub.glob("*.pdf")):
                m = PDF_NAME_RE.match(pdf_fp.name)
                mat_id = m.group(1) if m else pdf_fp.stem
                dname = m.group(2) if m else pdf_fp.stem
                w_mm = float(m.group(3)) if m else 0.0
                h_mm = float(m.group(4)) if m else 0.0
                jk = f"{sub.name}:{mat_id}:{pdf_fp.name}"
                if jk in existing_job_keys:
                    continue
                rel = _rel_path(pdf_fp)
                sz = int(pdf_fp.stat().st_size)
                sha = existing_assets.get(rel, (0, ""))[1]
                hist_rows.append((
                    jk,
                    sub.name,
                    sub.name if has_zip else "",
                    mat_id,
                    dname,
                    "",
                    f"{w_mm:g}x{h_mm:g}mm (出血+3mm)" if w_mm and h_mm else "",
                    w_mm,
                    h_mm,
                    3.0,
                    "历史印刷任务",
                    "",
                    300.0,
                    300.0,
                    "RGB",
                    "RGB已转印前标准色彩 | 历史成品归档",
                    "ARCHIVED_PDF",
                    1,
                    "[]",
                    pdf_fp.name,
                    rel,
                    sz,
                    sha,
                    link_st,
                    0 if has_ai else 1,
                    "wan2.7-image" if has_ai else "",
                    ts,
                    ts,
                ))
                existing_job_keys.add(jk)
                jobs_synced += 1
        if hist_rows:
            with connect_db(DB_PATH) as conn:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO print_jobs (
                        job_key, job_id, batch_id, material_id, design_name,
                        source_image_path, spec_size, width_mm, height_mm, bleed_mm,
                        material, process_note, target_dpi, effective_dpi,
                        color_mode, cmyk_dpi_preflight, dpi_status, dpi_ok, warnings_json,
                        output_filename, output_path, file_size_bytes, sha256,
                        link_status, local_only, ai_model, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    hist_rows,
                )

    # 3. Backfill sample & demo Excel/CSV tables into material_batches
    existing_batches: set[str] = set()
    with connect_db(DB_PATH) as conn:
        for r in conn.execute("SELECT batch_id FROM material_batches").fetchall():
            existing_batches.add(str(r[0]))

    batches_synced = 0
    table_files: list[Path] = []
    for folder in (ROOT / "sample_inputs", ROOT / "demo_excels", ROOT / "demo_inputs"):
        if folder.is_dir():
            for ext in ("*.xlsx", "*.csv"):
                table_files.extend(sorted(folder.glob(ext)))
    ts = now_iso()
    for tf in table_files:
        rel = _rel_path(tf)
        bid = "seed_" + hashlib.sha256(rel.encode("utf-8")).hexdigest()[:12]
        if bid in existing_batches:
            continue
        try:
            raw = tf.read_bytes()
            parsed = parse_table_file(tf.name, raw)
            sha = existing_assets.get(rel, (0, ""))[1] or sha256_bytes(raw)
            with connect_db(DB_PATH) as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO material_batches (
                        batch_id, source_filename, rel_path, sha256,
                        row_count, generated_count, dpi_pass_count, dpi_warn_count,
                        status, zip_path, rows_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'imported_sample', '', ?, ?, ?)
                    """,
                    (
                        bid,
                        tf.name,
                        rel,
                        sha,
                        len(parsed),
                        10 if rel.startswith("sample_inputs/") else 0,
                        10 if rel.startswith("sample_inputs/") else 0,
                        json.dumps(parsed, ensure_ascii=False),
                        ts,
                        ts,
                    ),
                )
            existing_batches.add(bid)
            batches_synced += 1
        except Exception:
            continue

    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="startup_sync",
        summary=f"启动幂等索引完成：新增文件 {synced_files} 项，同步任务 {jobs_synced} 条，批次表 {batches_synced} 份",
        payload={"synced_files": synced_files, "jobs_synced": jobs_synced, "batches_synced": batches_synced},
    )
    return db_summary()


def db_summary() -> dict[str, Any]:
    ensure_db()
    with connect_db(DB_PATH) as conn:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        counts = {t: int(conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]) for t in tables}
    return {"db_path": str(DB_PATH), "tables": counts}
