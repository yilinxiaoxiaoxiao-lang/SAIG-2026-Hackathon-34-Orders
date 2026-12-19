"""SQLite persistence & file-asset ledger for Order #26 (T05 蜂鸟创意 · 活动布置 3D 方案)."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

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
    sha256_file,
    sync_directory_files,
)

ORDER_CODE = "#26"

ASSET_EXTS = {
    ".json", ".csv", ".xlsx", ".xls", ".pdf", ".png", ".jpg", ".jpeg",
    ".webp", ".svg", ".zip", ".md", ".txt", ".glb",
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS event_plans (
    plan_id TEXT PRIMARY KEY,
    event_name TEXT NOT NULL DEFAULT '',
    event_type TEXT NOT NULL DEFAULT '',
    theme TEXT NOT NULL DEFAULT '',
    entrance TEXT NOT NULL DEFAULT '南',
    length_m REAL NOT NULL DEFAULT 0,
    width_m REAL NOT NULL DEFAULT 0,
    height_m REAL NOT NULL DEFAULT 0,
    attendees INTEGER NOT NULL DEFAULT 0,
    budget REAL NOT NULL DEFAULT 0,
    pre_tax_total REAL NOT NULL DEFAULT 0,
    tax_amount REAL NOT NULL DEFAULT 0,
    grand_total REAL NOT NULL DEFAULT 0,
    version INTEGER NOT NULL DEFAULT 1,
    source_kind TEXT NOT NULL DEFAULT 'generated',
    visual_source TEXT NOT NULL DEFAULT '',
    analysis_source TEXT NOT NULL DEFAULT '',
    rendered INTEGER NOT NULL DEFAULT 0,
    plan_dir TEXT NOT NULL DEFAULT '',
    plan_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_event_plans_updated
    ON event_plans(updated_at DESC);

CREATE TABLE IF NOT EXISTS scene_layouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL UNIQUE,
    version INTEGER NOT NULL DEFAULT 1,
    points_count INTEGER NOT NULL DEFAULT 0,
    aisle_width_m REAL NOT NULL DEFAULT 0,
    points_json TEXT NOT NULL DEFAULT '[]',
    aisle_json TEXT NOT NULL DEFAULT '{}',
    scene_json TEXT NOT NULL DEFAULT '[]',
    blender_status TEXT NOT NULL DEFAULT 'idle',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS material_imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL DEFAULT '',
    source_type TEXT NOT NULL DEFAULT 'bom_export',
    filename TEXT NOT NULL DEFAULT '',
    rel_path TEXT NOT NULL UNIQUE,
    item_count INTEGER NOT NULL DEFAULT 0,
    total_amount REAL NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL DEFAULT '',
    items_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_material_imports_plan
    ON material_imports(plan_id, source_type);
"""


def _data_dir() -> Path:
    import engine as e

    return Path(e.DATA)


def get_db_path() -> Path:
    data_dir = _data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "event_3d.db"


def _rel_path(fp: Path) -> str:
    try:
        return fp.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return fp.name


def _file_category(fp: Path, default_cat: str = "exported_plan") -> str:
    name = fp.name.lower()
    if name in ("concept_render.png", "four_view.png", "blender_render.png"):
        return "render_visual"
    if name in ("floorplan.png", "floorplan.svg"):
        return "floorplan"
    if name in ("venue.jpg", "venue.png") or "site_photos" in fp.parts:
        return "site_photo"
    if name == "scene.glb":
        return "scene_3d_glb"
    if name in ("plan.json", "bom.json", "brief.json"):
        return "plan_json"
    if name == "price_catalog.json":
        return "price_catalog"
    if name in ("bom.csv", "quotation.csv", "quotation.xlsx", "print_spec.xlsx"):
        return "material_bom"
    if name in ("proposal.pdf", "package.zip"):
        return "deliverable_export"
    return default_cat


def ensure_db() -> Path:
    return init_db(get_db_path(), SCHEMA_SQL)


def upsert_plan(
    plan: dict[str, Any],
    plan_dir: Path,
    *,
    source_kind: str = "generated",
    blender_status: str | None = None,
) -> None:
    db_path = ensure_db()
    ts = now_iso()
    plan_id = str(plan.get("plan_id") or plan_dir.name)
    brief = plan.get("brief") or {}
    quotation = plan.get("quotation") or {}
    points = plan.get("points") or []
    aisle = plan.get("aisle") or {}
    scene = plan.get("scene") or []
    rendered = 1 if plan.get("rendered") or (plan_dir / "blender_render.png").is_file() else 0
    b_status = blender_status or ("rendered" if rendered else "idle")
    rel_dir = _rel_path(plan_dir)

    with connect_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO event_plans (
                plan_id, event_name, event_type, theme, entrance,
                length_m, width_m, height_m, attendees, budget,
                pre_tax_total, tax_amount, grand_total, version, source_kind,
                visual_source, analysis_source, rendered, plan_dir, plan_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(plan_id) DO UPDATE SET
                event_name=excluded.event_name,
                event_type=excluded.event_type,
                theme=excluded.theme,
                entrance=excluded.entrance,
                length_m=excluded.length_m,
                width_m=excluded.width_m,
                height_m=excluded.height_m,
                attendees=excluded.attendees,
                budget=excluded.budget,
                pre_tax_total=excluded.pre_tax_total,
                tax_amount=excluded.tax_amount,
                grand_total=excluded.grand_total,
                version=excluded.version,
                source_kind=excluded.source_kind,
                visual_source=excluded.visual_source,
                analysis_source=excluded.analysis_source,
                rendered=excluded.rendered,
                plan_dir=excluded.plan_dir,
                plan_json=excluded.plan_json,
                updated_at=excluded.updated_at
            """,
            (
                plan_id,
                str(brief.get("event_name") or ""),
                str(brief.get("event_type") or ""),
                str(brief.get("theme") or ""),
                str(brief.get("entrance") or "南"),
                float(brief.get("length_m") or 0),
                float(brief.get("width_m") or 0),
                float(brief.get("height_m") or 0),
                int(brief.get("attendees") or 0),
                float(brief.get("budget") or 0),
                float(quotation.get("pre_tax_total") or 0),
                float(quotation.get("tax_amount") or 0),
                float(quotation.get("grand_total") or 0),
                int(plan.get("version") or 1),
                source_kind,
                str(plan.get("visual_source") or ""),
                str(plan.get("analysis_source") or ""),
                rendered,
                rel_dir,
                json.dumps(plan, ensure_ascii=False),
                ts,
                ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO scene_layouts (
                plan_id, version, points_count, aisle_width_m,
                points_json, aisle_json, scene_json, blender_status, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(plan_id) DO UPDATE SET
                version=excluded.version,
                points_count=excluded.points_count,
                aisle_width_m=excluded.aisle_width_m,
                points_json=excluded.points_json,
                aisle_json=excluded.aisle_json,
                scene_json=excluded.scene_json,
                blender_status=excluded.blender_status,
                updated_at=excluded.updated_at
            """,
            (
                plan_id,
                int(plan.get("version") or 1),
                len(points),
                float(aisle.get("width_m") or 0),
                json.dumps(points, ensure_ascii=False),
                json.dumps(aisle, ensure_ascii=False),
                json.dumps(scene, ensure_ascii=False),
                b_status,
                ts,
            ),
        )


def upsert_material_import(
    file_path: Path,
    *,
    plan_id: str = "",
    source_type: str = "bom_export",
    items: list[Any] | None = None,
    item_count: int | None = None,
    total_amount: float = 0.0,
) -> None:
    if not file_path.is_file():
        return
    db_path = ensure_db()
    ts = now_iso()
    rel = _rel_path(file_path)
    digest = sha256_file(file_path) if file_path.stat().st_size <= 32 * 1024 * 1024 else ""
    payload = items if items is not None else []
    count = item_count if item_count is not None else len(payload)
    with connect_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO material_imports (
                plan_id, source_type, filename, rel_path,
                item_count, total_amount, sha256, items_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(rel_path) DO UPDATE SET
                plan_id=excluded.plan_id,
                source_type=excluded.source_type,
                filename=excluded.filename,
                item_count=excluded.item_count,
                total_amount=excluded.total_amount,
                sha256=excluded.sha256,
                items_json=excluded.items_json,
                updated_at=excluded.updated_at
            """,
            (
                plan_id,
                source_type,
                file_path.name,
                rel,
                int(count),
                float(total_amount or 0.0),
                digest,
                json.dumps(payload, ensure_ascii=False),
                ts,
                ts,
            ),
        )


def register_plan_files(plan: dict[str, Any], plan_dir: Path, *, source_kind: str = "generated") -> int:
    db_path = ensure_db()
    plan_id = str(plan.get("plan_id") or plan_dir.name)
    bom = plan.get("bom") or []
    grand_total = float((plan.get("quotation") or {}).get("grand_total") or 0.0)
    count = 0
    if not plan_dir.is_dir():
        return 0
    for fp in sorted(plan_dir.rglob("*")):
        if not fp.is_file() or "__pycache__" in fp.parts:
            continue
        if fp.suffix.lower() not in ASSET_EXTS:
            continue
        cat = _file_category(fp, default_cat=source_kind)
        register_file_asset(
            db_path,
            order_code=ORDER_CODE,
            file_path=fp,
            base_dir=ROOT,
            category=cat,
            meta={"plan_id": plan_id, "source_kind": source_kind},
        )
        count += 1
        if fp.name in ("bom.json", "bom.csv", "quotation.xlsx", "print_spec.xlsx", "quotation.csv"):
            upsert_material_import(
                fp,
                plan_id=plan_id,
                source_type=f"plan_{fp.stem}",
                items=bom if fp.name == "bom.json" else [],
                item_count=len(bom),
                total_amount=grand_total,
            )
    return count


def record_plan_bundle(
    plan: dict[str, Any],
    plan_dir: Path,
    *,
    source_kind: str = "generated",
    event_type: str = "plan_generated",
) -> None:
    db_path = ensure_db()
    upsert_plan(plan, plan_dir, source_kind=source_kind)
    indexed = register_plan_files(plan, plan_dir, source_kind=source_kind)
    brief = plan.get("brief") or {}
    q = plan.get("quotation") or {}
    log_audit(
        db_path,
        order_code=ORDER_CODE,
        event_type=event_type,
        summary=f"方案入库 {plan.get('plan_id')} · {brief.get('event_name', '')} (含税 ¥{q.get('grand_total', 0)})",
        payload={
            "plan_id": plan.get("plan_id"),
            "version": plan.get("version", 1),
            "source_kind": source_kind,
            "files_indexed": indexed,
            "grand_total": q.get("grand_total", 0),
        },
    )


def record_uploaded_photo(file_path: Path, *, width: int, height: int) -> None:
    db_path = ensure_db()
    asset = register_file_asset(
        db_path,
        order_code=ORDER_CODE,
        file_path=file_path,
        base_dir=ROOT,
        category="uploaded_photo",
        meta={"width": width, "height": height},
    )
    log_audit(
        db_path,
        order_code=ORDER_CODE,
        event_type="upload_photo",
        summary=f"上传勘场照片 {file_path.name} ({width}x{height})",
        payload=asset or {"filename": file_path.name},
    )


def record_price_catalog(cat_path: Path, catalog_dict: dict[str, Any], *, event_type: str = "price_catalog_update") -> None:
    db_path = ensure_db()
    items = catalog_dict.get("items") or []
    register_file_asset(
        db_path,
        order_code=ORDER_CODE,
        file_path=cat_path,
        base_dir=ROOT,
        category="price_catalog",
        meta={"items_count": len(items), "tax_rate": catalog_dict.get("tax_rate", 0.06)},
    )
    upsert_material_import(
        cat_path,
        plan_id="GLOBAL_CATALOG",
        source_type="price_catalog",
        items=items,
        item_count=len(items),
        total_amount=sum(float(i.get("unit_price") or 0) for i in items),
    )
    log_audit(
        db_path,
        order_code=ORDER_CODE,
        event_type=event_type,
        summary=f"价格基准表落盘 ({len(items)} 项, 税率 {catalog_dict.get('tax_rate', 0.06)})",
        payload={"items_count": len(items), "tax_rate": catalog_dict.get("tax_rate", 0.06)},
    )


def record_material_upload(file_path: Path, rows: list[dict[str, Any]], *, plan_id: str = "") -> dict[str, Any]:
    db_path = ensure_db()
    ext = file_path.suffix.lower().lstrip(".")
    asset = register_file_asset(
        db_path,
        order_code=ORDER_CODE,
        file_path=file_path,
        base_dir=ROOT,
        category="material_import",
        meta={"format": ext, "row_count": len(rows), "plan_id": plan_id},
    )
    total = 0.0
    for r in rows:
        for k in ("subtotal", "小计", "金额", "unit_price", "单价"):
            if r.get(k) not in (None, ""):
                try:
                    total += float(r[k])
                    break
                except (TypeError, ValueError):
                    pass
    upsert_material_import(
        file_path,
        plan_id=plan_id,
        source_type=f"{ext}_import",
        items=rows,
        item_count=len(rows),
        total_amount=round(total, 2),
    )
    log_audit(
        db_path,
        order_code=ORDER_CODE,
        event_type="material_import",
        summary=f"导入物料表 {file_path.name} ({len(rows)} 行)",
        payload={"filename": file_path.name, "row_count": len(rows), "sha256": (asset or {}).get("sha256", "")},
    )
    return asset or {}


def update_blender_status(plan_id: str, status_val: str) -> None:
    db_path = ensure_db()
    with connect_db(db_path) as conn:
        conn.execute(
            "UPDATE scene_layouts SET blender_status=?, updated_at=? WHERE plan_id=?",
            (status_val, now_iso(), plan_id),
        )
    log_audit(
        db_path,
        order_code=ORDER_CODE,
        event_type="blender_render",
        summary=f"触发 Blender 渲染 {plan_id} -> {status_val}",
        payload={"plan_id": plan_id, "status": status_val},
    )


def record_audit(event_type: str, summary: str, payload: dict[str, Any] | None = None) -> None:
    db_path = ensure_db()
    log_audit(db_path, order_code=ORDER_CODE, event_type=event_type, summary=summary, payload=payload)


def init_and_sync() -> dict[str, Any]:
    """Idempotently initialize event_3d.db and index all existing plans, JSONs, visuals & uploads."""
    db_path = ensure_db()
    data_dir = _data_dir()
    try:
        data_rel = data_dir.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        data_rel = "data"

    # Check already indexed files to avoid redundant re-hashing on fast restarts
    existing_sizes: dict[str, tuple[int, str]] = {}
    with connect_db(db_path) as conn:
        for row in conn.execute("SELECT rel_path, size_bytes, sha256 FROM file_assets").fetchall():
            existing_sizes[row["rel_path"]] = (int(row["size_bytes"]), str(row["sha256"]))

    targets: list[tuple[str, str]] = [
        ("sample_deliverables", "sample_deliverable"),
        ("demo_venues", "demo_venue"),
        (f"{data_rel}/plans", "exported_plan"),
        (f"{data_rel}/uploads", "uploaded_photo"),
        (f"{data_rel}/legacy_20261218", "legacy_plan"),
        (f"{data_rel}/price_catalog.json", "price_catalog"),
    ]

    if not existing_sizes:
        synced_files = sync_directory_files(
            db_path,
            order_code=ORDER_CODE,
            base_dir=ROOT,
            targets=targets,
            allowed_exts=ASSET_EXTS,
        )
    else:
        synced_files = 0
        for rel_sub, cat in targets:
            target = ROOT / rel_sub
            files = [target] if target.is_file() else (
                [
                    f for f in target.rglob("*")
                    if f.is_file()
                    and f.suffix.lower() in ASSET_EXTS
                    and "__pycache__" not in f.parts
                    and f.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}
                ]
                if target.is_dir()
                else []
            )
            for fp in files:
                rel = _rel_path(fp)
                sz = int(fp.stat().st_size)
                prev = existing_sizes.get(rel)
                if prev and prev[0] == sz and (prev[1] or sz > 32 * 1024 * 1024):
                    continue
                register_file_asset(
                    db_path,
                    order_code=ORDER_CODE,
                    file_path=fp,
                    base_dir=ROOT,
                    category=_file_category(fp, default_cat=cat),
                )
                synced_files += 1

    # Also register any top-level data/*.png or data/*.json files not in subdirectories
    if data_dir.is_dir():
        for fp in data_dir.iterdir():
            if fp.is_file() and fp.suffix.lower() in ASSET_EXTS and fp.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}:
                rel = _rel_path(fp)
                sz = int(fp.stat().st_size)
                prev = existing_sizes.get(rel)
                if not (prev and prev[0] == sz and prev[1]):
                    register_file_asset(
                        db_path,
                        order_code=ORDER_CODE,
                        file_path=fp,
                        base_dir=ROOT,
                        category=_file_category(fp, default_cat="data_file"),
                    )
                    synced_files += 1

    # Sync structured plans into event_plans, scene_layouts & material_imports
    plan_sources: list[tuple[Path, str]] = [
        (ROOT / "sample_deliverables", "preset"),
        (data_dir / "plans", "generated"),
        (data_dir / "legacy_20261218", "legacy"),
    ]
    plans_synced = 0
    for base, kind in plan_sources:
        if not base.is_dir():
            continue
        for plan_file in sorted(base.glob("*/plan.json")):
            try:
                plan = json.loads(plan_file.read_text(encoding="utf-8"))
            except Exception:
                continue
            plan_dir = plan_file.parent
            upsert_plan(plan, plan_dir, source_kind=kind)
            plans_synced += 1
            bom = plan.get("bom") or []
            grand_total = float((plan.get("quotation") or {}).get("grand_total") or 0.0)
            plan_id = str(plan.get("plan_id") or plan_dir.name)
            for fname in ("bom.json", "bom.csv", "quotation.xlsx", "print_spec.xlsx", "quotation.csv"):
                f_bom = plan_dir / fname
                if f_bom.is_file():
                    upsert_material_import(
                        f_bom,
                        plan_id=plan_id,
                        source_type=f"{kind}_{f_bom.stem}",
                        items=bom if fname == "bom.json" else [],
                        item_count=len(bom),
                        total_amount=grand_total,
                    )

    # Sync price_catalog.json files into material_imports
    for cat_file in [data_dir / "price_catalog.json", *(ROOT / "demo_venues").glob("*/price_catalog.json")]:
        if cat_file.is_file():
            try:
                cat_obj = json.loads(cat_file.read_text(encoding="utf-8"))
                items = cat_obj.get("items") or []
                upsert_material_import(
                    cat_file,
                    plan_id="GLOBAL_CATALOG" if cat_file.parent == data_dir else cat_file.parent.name,
                    source_type="price_catalog",
                    items=items,
                    item_count=len(items),
                    total_amount=sum(float(i.get("unit_price") or 0) for i in items),
                )
            except Exception:
                pass

    # Refine category labels for renders / site_photos / 3D / JSONs on initial full sync
    if not existing_sizes:
        with connect_db(db_path) as conn:
            rows = conn.execute("SELECT id, rel_path, category FROM file_assets").fetchall()
            updates = []
            for r in rows:
                fp = ROOT / r["rel_path"]
                new_cat = _file_category(fp, default_cat=r["category"])
                if new_cat != r["category"]:
                    updates.append((new_cat, r["id"]))
            if updates:
                conn.executemany("UPDATE file_assets SET category=? WHERE id=?", updates)

    log_audit(
        db_path,
        order_code=ORDER_CODE,
        event_type="startup_sync",
        summary=f"启动幂等索引完成：新增/更新文件 {synced_files} 项，同步方案 {plans_synced} 套",
        payload={"synced_files": synced_files, "plans_synced": plans_synced, "db_path": str(db_path)},
    )
    return db_summary()


def db_summary() -> dict[str, Any]:
    db_path = ensure_db()
    with connect_db(db_path) as conn:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        counts = {t: int(conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]) for t in tables}
        json_count = int(
            conn.execute("SELECT COUNT(*) FROM file_assets WHERE lower(filename) LIKE '%.json'").fetchone()[0]
        )
    return {"db_path": str(db_path), "tables": counts, "json_assets_count": json_count}


def parse_material_table_bytes(filename: str, raw: bytes) -> list[dict[str, Any]]:
    """Parse uploaded CSV or Excel (.xlsx) material sheet into dict rows."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        text = raw.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(text.splitlines())
        return [dict(r) for r in reader if any(str(v or "").strip() for v in r.values())]
    if lower.endswith(".xlsx"):
        from io import BytesIO
        from openpyxl import load_workbook

        wb = load_workbook(BytesIO(raw), data_only=True, read_only=True)
        ws = wb.worksheets[0]
        rows_iter = list(ws.values)
        if not rows_iter:
            return []
        headers = [str(c or f"col_{i}").strip() for i, c in enumerate(rows_iter[0], 1)]
        out = []
        for line in rows_iter[1:]:
            if not any(v is not None and str(v).strip() for v in line):
                continue
            out.append({h: v for h, v in zip(headers, line) if h})
        return out
    raise ValueError("仅支持 .csv 或 .xlsx 物料清单文件")
