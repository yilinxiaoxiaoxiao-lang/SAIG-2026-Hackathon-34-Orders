"""Local CSV / Excel (.xlsx) material specification table parser and exporter."""

from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from print_engine import DEFAULT_BLEED_MM, MaterialSpec

STANDARD_HEADERS = [
    "物料编号",
    "物料名称",
    "宽(mm)",
    "高(mm)",
    "出血(mm)",
    "材质标注",
    "工艺备注",
    "设计稿文件名",
]

HEADER_ALIASES: dict[str, str] = {
    "物料编号": "material_id",
    "dpi": "target_dpi", "目标dpi": "target_dpi", "target_dpi": "target_dpi",
    "编号": "material_id",
    "id": "material_id",
    "material_id": "material_id",
    "物料名称": "name",
    "名称": "name",
    "name": "name",
    "宽": "width_mm",
    "宽mm": "width_mm",
    "宽(mm)": "width_mm",
    "宽（mm）": "width_mm",
    "宽度": "width_mm",
    "宽度(mm)": "width_mm",
    "width": "width_mm",
    "width_mm": "width_mm",
    "高": "height_mm",
    "高mm": "height_mm",
    "高(mm)": "height_mm",
    "高（mm）": "height_mm",
    "高度": "height_mm",
    "高度(mm)": "height_mm",
    "height": "height_mm",
    "height_mm": "height_mm",
    "出血": "bleed_mm",
    "出血mm": "bleed_mm",
    "出血(mm)": "bleed_mm",
    "出血（mm）": "bleed_mm",
    "bleed": "bleed_mm",
    "bleed_mm": "bleed_mm",
    "材质": "material",
    "材质标注": "material",
    "material": "material",
    "工艺": "process_note",
    "备注": "process_note",
    "工艺备注": "process_note",
    "process_note": "process_note",
    "note": "process_note",
    "设计稿": "image_filename",
    "设计稿文件名": "image_filename",
    "图片": "image_filename",
    "图片文件名": "image_filename",
    "image": "image_filename",
    "image_file": "image_filename",
    "image_filename": "image_filename",
}


def _normalize_header(raw: Any) -> str:
    if raw is None:
        return ""
    s = str(raw).strip().lower()
    s_no_space = s.replace(" ", "")
    return HEADER_ALIASES.get(s, HEADER_ALIASES.get(s_no_space, ""))


def _rows_to_specs(raw_rows: list[list[Any]]) -> list[dict[str, Any]]:
    if not raw_rows:
        raise ValueError("表格为空，未检测到表头")

    # Find header row (first non-empty row with at least material_id & width_mm or name)
    header_idx = -1
    col_map: dict[int, str] = {}
    for idx, row in enumerate(raw_rows[:10]):
        mapped: dict[int, str] = {}
        for col_i, cell in enumerate(row):
            field = _normalize_header(cell)
            if field and field not in mapped.values():
                mapped[col_i] = field
        if {"material_id", "width_mm", "height_mm"}.issubset(set(mapped.values())):
            header_idx = idx
            col_map = mapped
            break

    if header_idx == -1:
        raise ValueError(
            "未识别到标准表头，请确保包含：物料编号、物料名称、宽(mm)、高(mm)"
        )

    items: list[dict[str, Any]] = []
    for row_num, row in enumerate(raw_rows[header_idx + 1 :], start=header_idx + 2):
        if not any(cell is not None and str(cell).strip() != "" for cell in row):
            continue
        rec: dict[str, Any] = {"bleed_mm": DEFAULT_BLEED_MM}
        for col_i, field in col_map.items():
            val = row[col_i] if col_i < len(row) else ""
            if val is None:
                val = ""
            rec[field] = str(val).strip() if not isinstance(val, (int, float)) else val

        if not str(rec.get("material_id", "")).strip():
            continue

        try:
            spec = MaterialSpec.from_dict(rec)
            dpi = float(rec.get("target_dpi") or 300)
            if not 1 <= dpi <= 2400:
                raise ValueError("DPI 须为 1–2400")
        except Exception as exc:
            raise ValueError(f"第 {row_num} 行数据格式有误：{exc}") from exc

        items.append(
            {
                "target_dpi": dpi,
                "material_id": spec.material_id,
                "name": spec.name,
                "width_mm": spec.width_mm,
                "height_mm": spec.height_mm,
                "bleed_mm": spec.bleed_mm,
                "material": spec.material,
                "process_note": spec.process_note,
                "image_filename": spec.image_filename,
            }
        )

    if not items:
        raise ValueError("表格中没有有效物料数据行")
    return items


def parse_csv_bytes(data: bytes) -> list[dict[str, Any]]:
    """Decode UTF-8 / UTF-8-SIG / GBK CSV bytes and parse material rows."""
    text: str | None = None
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("CSV 编码无法识别，请使用 UTF-8 或 GBK 保存")

    reader = csv.reader(io.StringIO(text))
    rows = [list(r) for r in reader]
    return _rows_to_specs(rows)


def parse_xlsx_bytes(data: bytes) -> list[dict[str, Any]]:
    """Parse an uploaded Excel .xlsx workbook's active sheet."""
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        ws = wb.active
        rows = [[cell for cell in row] for row in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    return _rows_to_specs(rows)


def parse_table_file(filename: str, data: bytes) -> list[dict[str, Any]]:
    """Parse CSV or XLSX material table by file extension."""
    ext = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if ext == "csv":
        return parse_csv_bytes(data)
    if ext in ("xlsx", "xlsm"):
        return parse_xlsx_bytes(data)
    raise ValueError("仅支持 .csv 或 .xlsx 格式的物料尺寸表")


def export_csv_bytes(rows: list[dict[str, Any]]) -> bytes:
    """Export material rows to UTF-8-SIG CSV bytes (Excel-friendly on Windows)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(STANDARD_HEADERS)
    for r in rows:
        writer.writerow(
            [
                r.get("material_id", ""),
                r.get("name", ""),
                r.get("width_mm", ""),
                r.get("height_mm", ""),
                r.get("bleed_mm", DEFAULT_BLEED_MM),
                r.get("material", ""),
                r.get("process_note", ""),
                r.get("image_filename", ""),
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def export_xlsx_bytes(rows: list[dict[str, Any]]) -> bytes:
    """Export material rows to styled .xlsx bytes."""
    wb = Workbook()
    ws = wb.active
    ws.title = "物料尺寸表"
    ws.append(STANDARD_HEADERS)

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r in rows:
        ws.append(
            [
                r.get("material_id", ""),
                r.get("name", ""),
                r.get("width_mm", ""),
                r.get("height_mm", ""),
                r.get("bleed_mm", DEFAULT_BLEED_MM),
                r.get("material", ""),
                r.get("process_note", ""),
                r.get("image_filename", ""),
            ]
        )

    widths = [14, 22, 12, 12, 12, 24, 30, 32]
    for idx, w in enumerate(widths, start=1):
        col_letter = ws.cell(row=1, column=idx).column_letter
        ws.column_dimensions[col_letter].width = w

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
