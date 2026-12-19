"""SQLite persistence & file-asset ledger for Order #27 (T05 蜂鸟创意 · 物料清单与报价自动核算)."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from decimal import Decimal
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
    sha256_bytes,
    sync_directory_files,
)

ORDER_CODE = "#27"
DATA_DIR = ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
EXPORTS_DIR = DATA_DIR / "exports"
DESIGN_REFS_DIR = DATA_DIR / "design_refs"
DB_PATH = DATA_DIR / "quote.db"

ASSET_EXTS = {
    ".json", ".csv", ".xlsx", ".xls", ".pdf", ".png", ".jpg", ".jpeg",
    ".webp", ".svg", ".zip", ".md", ".txt",
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS quote_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_key TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL DEFAULT '',
    event_name TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'audited',
    item_count INTEGER NOT NULL DEFAULT 0,
    subtotal_excl_tax REAL NOT NULL DEFAULT 0,
    tax_rate REAL NOT NULL DEFAULT 0.06,
    tax_amount REAL NOT NULL DEFAULT 0,
    total_incl_tax REAL NOT NULL DEFAULT 0,
    rmb_upper TEXT NOT NULL DEFAULT '',
    error_count INTEGER NOT NULL DEFAULT 0,
    warning_count INTEGER NOT NULL DEFAULT 0,
    risk_score INTEGER NOT NULL DEFAULT 0,
    source_file_path TEXT NOT NULL DEFAULT '',
    export_file_path TEXT NOT NULL DEFAULT '',
    design_asset_ref TEXT NOT NULL DEFAULT '',
    quote_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_quote_orders_event_ver
    ON quote_orders(event_name, version DESC);

CREATE TABLE IF NOT EXISTS quote_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES quote_orders(id) ON DELETE CASCADE,
    row_index INTEGER NOT NULL DEFAULT 1,
    point_code TEXT NOT NULL DEFAULT '',
    point_name TEXT NOT NULL DEFAULT '',
    item_name TEXT NOT NULL DEFAULT '',
    spec TEXT NOT NULL DEFAULT '',
    pricing_mode TEXT NOT NULL DEFAULT 'unit',
    length_m REAL,
    width_m REAL,
    computed_area REAL,
    quantity REAL NOT NULL DEFAULT 0,
    unit TEXT NOT NULL DEFAULT '',
    unit_price REAL NOT NULL DEFAULT 0,
    billable_qty REAL NOT NULL DEFAULT 0,
    subtotal REAL NOT NULL DEFAULT 0,
    remark TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_quote_items_order
    ON quote_items(order_id, row_index);

CREATE TABLE IF NOT EXISTS price_catalog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL UNIQUE,
    standard_price REAL NOT NULL DEFAULT 0,
    unit TEXT NOT NULL DEFAULT '',
    keywords TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'fengniao_default',
    updated_at TEXT NOT NULL
);
"""


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)


def _to_float(val: Any, default: float | None = 0.0) -> float | None:
    if val in (None, ""):
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _safe_name(name: str, fallback: str = "file.xlsx") -> str:
    cleaned = Path(name or fallback).name
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", cleaned).strip("._")
    return cleaned or fallback


def _rel_path(fp: Path) -> str:
    try:
        return fp.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return fp.name


def ensure_db() -> Path:
    for d in (DATA_DIR, UPLOADS_DIR, EXPORTS_DIR, DESIGN_REFS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    return init_db(DB_PATH, SCHEMA_SQL)


def upsert_price_catalog(items: list[dict[str, Any]], *, source: str = "fengniao_default") -> int:
    if not items:
        return 0
    db_path = ensure_db()
    ts = now_iso()
    rows = []
    for item in items:
        name = str(item.get("item_name") or "").strip()
        if not name:
            continue
        price = _to_float(item.get("standard_price", item.get("unit_price")), 0.0) or 0.0
        if price <= 0:
            continue
        rows.append((
            name,
            price,
            str(item.get("unit") or "").strip(),
            str(item.get("keywords") or "").strip(),
            source,
            ts,
        ))
    if not rows:
        return 0
    with connect_db(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO price_catalog (item_name, standard_price, unit, keywords, source, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(item_name) DO UPDATE SET
                standard_price=excluded.standard_price,
                unit=CASE WHEN excluded.unit != '' THEN excluded.unit ELSE price_catalog.unit END,
                keywords=CASE WHEN excluded.keywords != '' THEN excluded.keywords ELSE price_catalog.keywords END,
                source=excluded.source,
                updated_at=excluded.updated_at
            """,
            rows,
        )
    return len(rows)


def save_quote_order(
    quote: dict[str, Any],
    audit_result: dict[str, Any],
    *,
    status: str = "audited",
    order_key: str | None = None,
    source_file_path: str = "",
    export_file_path: str = "",
    design_asset_ref: str = "",
) -> int:
    db_path = ensure_db()
    ts = now_iso()
    event_name = str(quote.get("project") or quote.get("event_name") or "未命名活动报价").strip()
    customer_name = str(quote.get("customer_name") or quote.get("customer") or "T05 蜂鸟创意").strip()
    design_ref = str(
        design_asset_ref
        or quote.get("design_asset_ref")
        or quote.get("design_ref")
        or quote.get("source_plan_id")
        or quote.get("plan_id")
        or ""
    ).strip()

    rows = audit_result.get("rows") or []
    quote_serialized = json.dumps(quote, ensure_ascii=False, default=_json_default)
    if not order_key:
        sig_payload = json.dumps(
            {
                "status": status,
                "event_name": event_name,
                "tax_rate": _to_float(audit_result.get("tax_rate"), 0.06),
                "total": _to_float(audit_result.get("total_incl_tax"), 0.0),
                "rows": [
                    (
                        r.get("point_code"),
                        r.get("item_name"),
                        _to_float(r.get("length"), None),
                        _to_float(r.get("width"), None),
                        _to_float(r.get("quantity"), 0.0),
                        _to_float(r.get("unit_price"), 0.0),
                        _to_float(r.get("computed_subtotal"), 0.0),
                    )
                    for r in rows
                ],
                "errors": int(audit_result.get("error_count") or 0),
                "warnings": int(audit_result.get("warning_count") or 0),
                "source_file": source_file_path,
                "export_file": export_file_path,
                "design_ref": design_ref,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        digest = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:12]
        order_key = f"{status}_{digest}"

    # Sync any embedded price_book entries into price_catalog
    if isinstance(quote.get("price_book"), list) and quote["price_book"]:
        upsert_price_catalog(quote["price_book"], source="quote_payload")

    with connect_db(db_path) as conn:
        existing = conn.execute(
            "SELECT id, version FROM quote_orders WHERE order_key=?",
            (order_key,),
        ).fetchone()
        if existing:
            version = int(existing["version"])
        else:
            row_v = conn.execute(
                "SELECT COALESCE(MAX(version), 0) FROM quote_orders WHERE event_name=?",
                (event_name,),
            ).fetchone()
            version = int(row_v[0] or 0) + 1

        conn.execute(
            """
            INSERT INTO quote_orders (
                order_key, customer_name, event_name, version, status,
                item_count, subtotal_excl_tax, tax_rate, tax_amount, total_incl_tax,
                rmb_upper, error_count, warning_count, risk_score,
                source_file_path, export_file_path, design_asset_ref, quote_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(order_key) DO UPDATE SET
                customer_name=excluded.customer_name,
                event_name=excluded.event_name,
                status=excluded.status,
                item_count=excluded.item_count,
                subtotal_excl_tax=excluded.subtotal_excl_tax,
                tax_rate=excluded.tax_rate,
                tax_amount=excluded.tax_amount,
                total_incl_tax=excluded.total_incl_tax,
                rmb_upper=excluded.rmb_upper,
                error_count=excluded.error_count,
                warning_count=excluded.warning_count,
                risk_score=excluded.risk_score,
                source_file_path=CASE WHEN excluded.source_file_path != '' THEN excluded.source_file_path ELSE quote_orders.source_file_path END,
                export_file_path=CASE WHEN excluded.export_file_path != '' THEN excluded.export_file_path ELSE quote_orders.export_file_path END,
                design_asset_ref=CASE WHEN excluded.design_asset_ref != '' THEN excluded.design_asset_ref ELSE quote_orders.design_asset_ref END,
                quote_json=excluded.quote_json,
                updated_at=excluded.updated_at
            """,
            (
                order_key,
                customer_name,
                event_name,
                version,
                status,
                len(rows),
                _to_float(audit_result.get("subtotal_excl_tax"), 0.0) or 0.0,
                _to_float(audit_result.get("tax_rate"), 0.06) or 0.0,
                _to_float(audit_result.get("tax_amount"), 0.0) or 0.0,
                _to_float(audit_result.get("total_incl_tax"), 0.0) or 0.0,
                str(audit_result.get("computed_rmb_upper") or ""),
                int(audit_result.get("error_count") or 0),
                int(audit_result.get("warning_count") or 0),
                int(audit_result.get("risk_score") or 0),
                source_file_path,
                export_file_path,
                design_ref,
                quote_serialized,
                ts,
                ts,
            ),
        )
        order_id = int(
            conn.execute("SELECT id FROM quote_orders WHERE order_key=?", (order_key,)).fetchone()[0]
        )
        conn.execute("DELETE FROM quote_items WHERE order_id=?", (order_id,))
        item_rows = []
        for idx, r in enumerate(rows, 1):
            item_rows.append((
                order_id,
                idx,
                str(r.get("point_code") or ""),
                str(r.get("point_name") or ""),
                str(r.get("item_name") or ""),
                str(r.get("spec") or ""),
                str(r.get("pricing_mode") or "unit"),
                _to_float(r.get("length"), None),
                _to_float(r.get("width"), None),
                _to_float(r.get("computed_area"), None),
                _to_float(r.get("quantity"), 0.0) or 0.0,
                str(r.get("unit") or ""),
                _to_float(r.get("unit_price"), 0.0) or 0.0,
                _to_float(r.get("billable_qty"), 0.0) or 0.0,
                _to_float(r.get("computed_subtotal"), 0.0) or 0.0,
                str(r.get("remark") or ""),
            ))
        if item_rows:
            conn.executemany(
                """
                INSERT INTO quote_items (
                    order_id, row_index, point_code, point_name, item_name, spec,
                    pricing_mode, length_m, width_m, computed_area, quantity,
                    unit, unit_price, billable_qty, subtotal, remark
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                item_rows,
            )
    return order_id


def persist_uploaded_table(
    raw: bytes,
    filename: str,
    kind: str,
    *,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ensure_db()
    digest = sha256_bytes(raw)
    safe = _safe_name(filename, f"{kind}.xlsx")
    dest = UPLOADS_DIR / f"{kind}_{digest[:12]}_{safe}"
    if not dest.exists():
        dest.write_bytes(raw)
    asset = register_file_asset(
        DB_PATH,
        order_code=ORDER_CODE,
        file_path=dest,
        base_dir=ROOT,
        category=f"upload_{kind}",
        meta={"kind": kind, "original_filename": filename, **(meta or {})},
    )
    return asset or {"rel_path": _rel_path(dest), "sha256": digest, "filename": dest.name}


def persist_exported_quote(
    xlsx_bytes: bytes,
    quote: dict[str, Any],
    audit_result: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    ensure_db()
    digest = sha256_bytes(xlsx_bytes)
    proj = _safe_name(str(quote.get("project") or "quote"), "quote")
    if proj.lower().endswith(".xlsx"):
        proj = proj[:-5]
    dest = EXPORTS_DIR / f"{digest[:12]}_{proj}.xlsx"
    if not dest.exists():
        dest.write_bytes(xlsx_bytes)
    design_ref = str(
        quote.get("design_asset_ref")
        or quote.get("design_ref")
        or quote.get("source_plan_id")
        or quote.get("plan_id")
        or ""
    ).strip()
    asset = register_file_asset(
        DB_PATH,
        order_code=ORDER_CODE,
        file_path=dest,
        base_dir=ROOT,
        category="exported_quote",
        meta={
            "project": quote.get("project") or "quote",
            "total_incl_tax": _to_float(audit_result.get("total_incl_tax"), 0.0),
            "item_count": len(audit_result.get("rows") or []),
            "design_asset_ref": design_ref,
        },
    )
    rel = (asset or {}).get("rel_path") or _rel_path(dest)
    order_id = save_quote_order(
        quote,
        audit_result,
        status="exported",
        export_file_path=rel,
        design_asset_ref=design_ref,
    )
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="export_excel",
        summary=f"导出正式报价单 {dest.name} (含税 ¥{_to_float(audit_result.get('total_incl_tax'), 0.0):,.2f})",
        payload={
            "order_id": order_id,
            "rel_path": rel,
            "sha256": (asset or {}).get("sha256", digest),
            "design_asset_ref": design_ref,
        },
    )
    return (asset or {}), order_id


def persist_design_link(
    *,
    raw: bytes | None = None,
    filename: str = "",
    design_ref: str = "",
    order_key: str = "",
    event_name: str = "",
    note: str = "",
) -> dict[str, Any]:
    """Persist a single design draft file or external design link associated with a quote order."""
    ensure_db()
    asset: dict[str, Any] | None = None
    ref_value = design_ref.strip()
    if raw:
        digest = sha256_bytes(raw)
        safe = _safe_name(filename or "design_draft.png", "design_draft.png")
        dest = DESIGN_REFS_DIR / f"{digest[:12]}_{safe}"
        if not dest.exists():
            dest.write_bytes(raw)
        asset = register_file_asset(
            DB_PATH,
            order_code=ORDER_CODE,
            file_path=dest,
            base_dir=ROOT,
            category="design_draft",
            meta={"order_key": order_key, "event_name": event_name, "note": note, "original_filename": filename},
        )
        ref_value = (asset or {}).get("rel_path") or _rel_path(dest)

    if ref_value and (order_key or event_name):
        with connect_db(DB_PATH) as conn:
            if order_key:
                conn.execute(
                    "UPDATE quote_orders SET design_asset_ref=?, updated_at=? WHERE order_key=?",
                    (ref_value, now_iso(), order_key),
                )
            elif event_name:
                conn.execute(
                    """
                    UPDATE quote_orders SET design_asset_ref=?, updated_at=?
                    WHERE id = (SELECT id FROM quote_orders WHERE event_name=? ORDER BY id DESC LIMIT 1)
                    """,
                    (ref_value, now_iso(), event_name),
                )
    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="link_design_draft",
        summary=f"关联设计稿至报价单：{ref_value or filename}",
        payload={"order_key": order_key, "event_name": event_name, "design_asset_ref": ref_value, "note": note},
    )
    return {"design_asset_ref": ref_value, "asset": asset}


def record_audit(event_type: str, summary: str, payload: dict[str, Any] | None = None) -> None:
    ensure_db()
    safe_payload = json.loads(json.dumps(payload or {}, ensure_ascii=False, default=_json_default))
    log_audit(DB_PATH, order_code=ORDER_CODE, event_type=event_type, summary=summary, payload=safe_payload)


def read_csv_table(raw: bytes, kind: str) -> Any:
    """Parse CSV uploaded quote/points/price-book using the same header aliases as excel_io."""
    from excel_io import TAIL, key as norm_key

    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.reader(text.splitlines())
    result: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    header: list[str] = []
    for row_number, line in enumerate(reader, 1):
        if not header:
            keys = [norm_key(c) for c in line]
            if ("point_code" if kind == "points" else "item_name") in keys:
                header = keys
            continue
        cells = [v.strip() for v in line if str(v).strip() != ""]
        if not cells:
            continue
        if norm_key(cells[0]) in TAIL:
            if len(cells) > 1:
                result["reported_" + norm_key(cells[0])] = cells[1]
            continue
        r = {k: v.strip() for k, v in zip(header, line) if k and str(v).strip() != ""}
        if not r.get("point_code") and not r.get("item_name"):
            continue
        r["source_row"] = row_number
        if kind == "price-book" and "standard_price" not in r:
            r["standard_price"] = r.pop("unit_price", None)
        if "pricing_mode" in r:
            r["pricing_mode"] = (
                "area"
                if str(r["pricing_mode"]).lower() in ("area", "按面积", "面积", "按平方")
                else "unit"
            )
        rows.append(r)
    if not rows:
        raise ValueError("未识别表头或数据")
    if kind == "quote":
        return dict(result, rows=rows, source_sheet="CSV")
    return rows


def init_and_sync() -> dict[str, Any]:
    """Idempotently initialize quote.db, index existing sample/demo/upload/export files, and seed baselines."""
    from quote_engine import audit

    ensure_db()
    synced = sync_directory_files(
        DB_PATH,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[
            ("sample_data", "sample_data"),
            ("demo_inputs", "demo_input"),
            ("data/uploads", "uploaded_table"),
            ("data/exports", "exported_quote"),
            ("data/design_refs", "design_draft"),
        ],
        allowed_exts=ASSET_EXTS,
    )

    # Seed standard price_catalog from sample_data/fengniao_price_book.json
    pb_path = ROOT / "sample_data" / "fengniao_price_book.json"
    pb_count = 0
    if pb_path.is_file():
        pb_items = json.loads(pb_path.read_text(encoding="utf-8"))
        pb_count = upsert_price_catalog(pb_items, source="sample_fengniao_price_book")

    # Seed standard sample quote orders (clean & with_5_errors)
    seeded_orders = 0
    for key_name, fname, st in [
        ("sample_clean", "fengniao_quote_clean.json", "sample_clean"),
        ("sample_with_5_errors", "fengniao_quote_with_5_errors.json", "sample_with_errors"),
    ]:
        p = ROOT / "sample_data" / fname
        if p.is_file():
            q = json.loads(p.read_text(encoding="utf-8"))
            a = audit(q)
            save_quote_order(
                q,
                a,
                status=st,
                order_key=key_name,
                source_file_path=_rel_path(p),
            )
            seeded_orders += 1

    log_audit(
        DB_PATH,
        order_code=ORDER_CODE,
        event_type="startup_sync",
        summary=f"启动幂等索引完成：文件 {synced} 项，基准价目 {pb_count} 项，示例报价单 {seeded_orders} 套",
        payload={"synced_files": synced, "price_catalog_seeded": pb_count, "seeded_orders": seeded_orders},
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
