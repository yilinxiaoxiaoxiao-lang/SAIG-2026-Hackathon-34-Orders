"""Pure-local prepress PDF generation engine using Pillow + ReportLab.

Security invariant (Red Line):
    All image reading, DPI calculation, bleed cropping, crop-mark drawing, and
    PDF synthesis run 100% locally in memory and local disk. No design image or
    customer specification is ever transmitted to external APIs or LLMs.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

# Allow large high-DPI print images without triggering Pillow DecompressionBombWarning
Image.MAX_IMAGE_PIXELS = 500_000_000

MM_TO_PT = 72.0 / 25.4
DEFAULT_BLEED_MM = 3.0
STANDARD_DPI = 300.0

# Outer margins outside BleedBox for crop marks, registration targets, and annotation bar
MARGIN_LEFT_MM = 12.0
MARGIN_RIGHT_MM = 12.0
MARGIN_TOP_MM = 12.0
MARGIN_BOTTOM_MM = 24.0

_FONT_REGISTERED = False
FONT_NAME = "SimHei"


def ensure_fonts_registered() -> str:
    """Register a Chinese-capable TrueType font for ReportLab."""
    global _FONT_REGISTERED, FONT_NAME
    if _FONT_REGISTERED:
        return FONT_NAME

    candidates = [
        ("SimHei", Path(r"C:\Windows\Fonts\simhei.ttf")),
        ("SimSun", Path(r"C:\Windows\Fonts\simfang.ttf")),
        ("KaiTi", Path(r"C:\Windows\Fonts\simkai.ttf")),
    ]
    for name, path in candidates:
        if path.exists():
            try:
                pdfmetrics.registerFont(TTFont(name, str(path)))
                FONT_NAME = name
                _FONT_REGISTERED = True
                return FONT_NAME
            except Exception:
                continue

    FONT_NAME = "Helvetica"
    _FONT_REGISTERED = True
    return FONT_NAME


def format_mm(val: float) -> str:
    """Format millimeter numbers cleanly without trailing .0."""
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.2f}".rstrip("0").rstrip(".")


def sanitize_filename_part(text: str) -> str:
    """Sanitize a string for Windows/POSIX filenames while preserving Chinese."""
    cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(text).strip())
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned.strip("_") or "未命名"


def build_output_filename(
    material_id: str,
    name: str,
    width_mm: float,
    height_mm: float,
) -> str:
    """Strictly name output PDF by Material ID: {ID}_{Name}_{W}x{H}mm.pdf."""
    mid = sanitize_filename_part(material_id)
    mname = sanitize_filename_part(name)
    w_str = format_mm(width_mm)
    h_str = format_mm(height_mm)
    return f"{mid}_{mname}_{w_str}x{h_str}mm.pdf"


@dataclass
class MaterialSpec:
    material_id: str
    name: str
    width_mm: float
    height_mm: float
    bleed_mm: float = DEFAULT_BLEED_MM
    material: str = "标准印刷介质"
    process_note: str = "四边精准裁切"
    image_filename: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MaterialSpec":
        mid = str(data.get("material_id", "")).strip()
        name = str(data.get("name", "")).strip()
        if not mid:
            raise ValueError("物料编号 (material_id) 不能为空")
        if not name:
            raise ValueError(f"物料 {mid} 的名称 (name) 不能为空")

        width_mm = float(data["width_mm"])
        height_mm = float(data["height_mm"])
        if width_mm <= 0 or height_mm <= 0:
            raise ValueError(f"物料 {mid} 的宽高必须大于 0 mm")

        bleed_raw = data.get("bleed_mm", DEFAULT_BLEED_MM)
        bleed_mm = DEFAULT_BLEED_MM if bleed_raw in (None, "") else float(bleed_raw)
        if bleed_mm < 0:
            raise ValueError(f"物料 {mid} 的出血不能为负数")

        material = str(data.get("material") or "标准印刷介质").strip()
        process_note = str(data.get("process_note") or "四边精准裁切").strip()
        image_filename = str(data.get("image_filename") or "").strip()

        return cls(
            material_id=mid,
            name=name,
            width_mm=width_mm,
            height_mm=height_mm,
            bleed_mm=bleed_mm,
            material=material,
            process_note=process_note,
            image_filename=image_filename,
        )


@dataclass
class PrintGenerationResult:
    material_id: str
    name: str
    output_filename: str
    output_path: str
    width_mm: float
    height_mm: float
    bleed_mm: float
    bleed_width_mm: float
    bleed_height_mm: float
    media_width_mm: float
    media_height_mm: float
    image_width_px: int
    image_height_px: int
    required_width_px: int
    required_height_px: int
    effective_dpi_x: float
    effective_dpi_y: float
    effective_dpi: float
    target_dpi: float
    dpi_ok: bool
    dpi_status: str
    warnings: list[str] = field(default_factory=list)
    material: str = ""
    process_note: str = ""
    file_size_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "material_id": self.material_id,
            "name": self.name,
            "output_filename": self.output_filename,
            "output_path": self.output_path,
            "width_mm": self.width_mm,
            "height_mm": self.height_mm,
            "bleed_mm": self.bleed_mm,
            "bleed_width_mm": self.bleed_width_mm,
            "bleed_height_mm": self.bleed_height_mm,
            "media_width_mm": round(self.media_width_mm, 3),
            "media_height_mm": round(self.media_height_mm, 3),
            "image_width_px": self.image_width_px,
            "image_height_px": self.image_height_px,
            "required_width_px": self.required_width_px,
            "required_height_px": self.required_height_px,
            "effective_dpi_x": round(self.effective_dpi_x, 1),
            "effective_dpi_y": round(self.effective_dpi_y, 1),
            "effective_dpi": round(self.effective_dpi, 1),
            "target_dpi": self.target_dpi,
            "dpi_ok": self.dpi_ok,
            "dpi_status": self.dpi_status,
            "warnings": self.warnings,
            "material": self.material,
            "process_note": self.process_note,
            "file_size_bytes": self.file_size_bytes,
            "local_only": True,
        }


def _prepare_rgb_image_for_bleed(
    img: Image.Image,
    bleed_w_mm: float,
    bleed_h_mm: float,
) -> tuple[Image.Image, bool]:
    """Normalize image orientation & color mode, and cover-fit aspect ratio to bleed box."""
    img = ImageOps.exif_transpose(img)

    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        rgb = bg
    elif img.mode != "RGB":
        rgb = img.convert("RGB")
    else:
        rgb = img

    src_w, src_h = rgb.size
    src_ratio = src_w / src_h
    dst_ratio = bleed_w_mm / bleed_h_mm
    cropped = False

    # Center-crop gently if aspect ratio differs > 1% so bleed box is filled edge-to-edge
    if abs(src_ratio - dst_ratio) / dst_ratio > 0.01:
        cropped = True
        if src_ratio > dst_ratio:
            new_w = max(1, int(round(src_h * dst_ratio)))
            left = (src_w - new_w) // 2
            rgb = rgb.crop((left, 0, left + new_w, src_h))
        else:
            new_h = max(1, int(round(src_w / dst_ratio)))
            top = (src_h - new_h) // 2
            rgb = rgb.crop((0, top, src_w, top + new_h))

    return rgb, cropped


def _draw_crop_and_registration_marks(
    c: canvas.Canvas,
    trim_x0: float,
    trim_y0: float,
    trim_x1: float,
    trim_y1: float,
    bleed_x0: float,
    bleed_y0: float,
    bleed_x1: float,
    bleed_y1: float,
) -> None:
    """Draw 4-corner precision crop marks outside BleedBox plus midpoint registration targets."""
    gap = 1.5 * MM_TO_PT
    mark_len = 6.5 * MM_TO_PT

    c.saveState()
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.5)

    # Bottom-Left corner
    c.line(bleed_x0 - gap - mark_len, trim_y0, bleed_x0 - gap, trim_y0)
    c.line(trim_x0, bleed_y0 - gap - mark_len, trim_x0, bleed_y0 - gap)

    # Bottom-Right corner
    c.line(bleed_x1 + gap, trim_y0, bleed_x1 + gap + mark_len, trim_y0)
    c.line(trim_x1, bleed_y0 - gap - mark_len, trim_x1, bleed_y0 - gap)

    # Top-Left corner
    c.line(bleed_x0 - gap - mark_len, trim_y1, bleed_x0 - gap, trim_y1)
    c.line(trim_x0, bleed_y1 + gap, trim_x0, bleed_y1 + gap + mark_len)

    # Top-Right corner
    c.line(bleed_x1 + gap, trim_y1, bleed_x1 + gap + mark_len, trim_y1)
    c.line(trim_x1, bleed_y1 + gap, trim_x1, bleed_y1 + gap + mark_len)

    # Subtle bleed-corner ticks (dashed cyan/gray hairline) outside image area to denote bleed edge
    c.setStrokeColor(colors.HexColor("#0284C7"))
    c.setLineWidth(0.35)
    tick = 2.5 * MM_TO_PT
    # Left/Right bleed boundary ticks at bottom & top
    for bx in (bleed_x0, bleed_x1):
        c.line(bx, bleed_y0 - gap - tick, bx, bleed_y0 - gap * 0.4)
        c.line(bx, bleed_y1 + gap * 0.4, bx, bleed_y1 + gap + tick)
    for by in (bleed_y0, bleed_y1):
        c.line(bleed_x0 - gap - tick, by, bleed_x0 - gap * 0.4, by)
        c.line(bleed_x1 + gap * 0.4, by, bleed_x1 + gap + tick, by)

    # Registration crosshairs at top and side midpoints
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.4)
    r = 1.6 * MM_TO_PT
    mid_x = (trim_x0 + trim_x1) / 2.0
    mid_y = (trim_y0 + trim_y1) / 2.0
    targets = [
        (mid_x, bleed_y1 + gap + 3.0 * MM_TO_PT),
        (bleed_x0 - gap - 3.0 * MM_TO_PT, mid_y),
        (bleed_x1 + gap + 3.0 * MM_TO_PT, mid_y),
    ]
    for cx_pt, cy_pt in targets:
        c.circle(cx_pt, cy_pt, r, stroke=1, fill=0)
        c.line(cx_pt - r * 1.4, cy_pt, cx_pt + r * 1.4, cy_pt)
        c.line(cx_pt, cy_pt - r * 1.4, cx_pt, cy_pt + r * 1.4)

    c.restoreState()


def _fit_text(c: canvas.Canvas, text: str, font: str, font_size: float, max_w: float) -> str:
    """Truncate text cleanly if it exceeds max_w points."""
    if c.stringWidth(text, font, font_size) <= max_w:
        return text
    suffix = "..."
    s = text
    while len(s) > 1 and c.stringWidth(s + suffix, font, font_size) > max_w:
        s = s[:-1]
    return s + suffix


def _draw_annotation_bars(
    c: canvas.Canvas,
    font_name: str,
    spec: MaterialSpec,
    bleed_x0: float,
    bleed_y0: float,
    bleed_x1: float,
    bleed_y1: float,
    bleed_w_mm: float,
    bleed_h_mm: float,
    img_w_px: int,
    img_h_px: int,
    effective_dpi: float,
    target_dpi: float,
    dpi_ok: bool,
) -> None:
    """Draw outer top header & bottom prepress spec/material/ID/QC annotation bar."""
    c.saveState()

    bar_x0 = bleed_x0
    bar_w = bleed_x1 - bleed_x0

    # Top compact strip (above crop marks)
    top_y = bleed_y1 + 2.2 * MM_TO_PT
    top_fs = 7.0 if bar_w >= 140 * MM_TO_PT else 5.2
    c.setFont(font_name, top_fs)
    c.setFillColor(colors.HexColor("#1E293B"))
    top_text = (
        f"蜂鸟创意印前校对 | 编号:{spec.material_id} | 净尺寸:{format_mm(spec.width_mm)}×{format_mm(spec.height_mm)}mm "
        f"| 出血:{format_mm(spec.bleed_mm)}mm | 含出血:{format_mm(bleed_w_mm)}×{format_mm(bleed_h_mm)}mm"
    )
    c.drawString(bar_x0, top_y, _fit_text(c, top_text, font_name, top_fs, bar_w - 28 * MM_TO_PT))

    # Mini CMYK + Black color control patches in top-right if width allows
    if bar_w >= 110 * MM_TO_PT:
        swatches = [
            colors.cyan,
            colors.magenta,
            colors.yellow,
            colors.black,
            colors.HexColor("#64748B"),
        ]
        sq = 2.6 * MM_TO_PT
        sx = bleed_x1 - len(swatches) * (sq + 1.0)
        sy = bleed_y1 + 1.8 * MM_TO_PT
        for col in swatches:
            c.setFillColor(col)
            c.setStrokeColor(colors.HexColor("#CBD5E1"))
            c.setLineWidth(0.3)
            c.rect(sx, sy, sq, sq, stroke=1, fill=1)
            sx += sq + 1.0

    # Bottom structured prepress specification box (below bottom crop marks)
    # Crop marks extend 1.5mm + 6.5mm = 8.0mm below bleed_y0; bottom margin is 24mm
    box_top = bleed_y0 - 9.2 * MM_TO_PT
    box_bottom = 2.5 * MM_TO_PT
    box_h = box_top - box_bottom

    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.setStrokeColor(colors.HexColor("#334155"))
    c.setLineWidth(0.6)
    c.rect(bar_x0, box_bottom, bar_w, box_h, stroke=1, fill=1)

    pad_x = 2.2 * MM_TO_PT
    inner_w = max(20.0, bar_w - 2 * pad_x)
    fs = 7.2 if bar_w >= 180 * MM_TO_PT else (6.0 if bar_w >= 110 * MM_TO_PT else 4.8)

    line1 = (
        f"编号: {spec.material_id}  |  名称: {spec.name}  |  "
        f"成品: {format_mm(spec.width_mm)}×{format_mm(spec.height_mm)}mm  |  "
        f"出血: {format_mm(spec.bleed_mm)}mm (含出血 {format_mm(bleed_w_mm)}×{format_mm(bleed_h_mm)}mm)"
    )
    line2 = f"材质: {spec.material}  |  工艺: {spec.process_note}"
    dpi_tag = f"✓ {effective_dpi:.0f} DPI 达标" if dpi_ok else f"⚠ {effective_dpi:.0f} DPI 不足(标准{target_dpi:.0f})"
    line3 = f"图像: {img_w_px}×{img_h_px}px ({dpi_tag})  |  纯本地离线印前生成 · 设计稿不外传"

    y1 = box_bottom + box_h * 0.68
    y2 = box_bottom + box_h * 0.39
    y3 = box_bottom + box_h * 0.11

    c.setFont(font_name, fs)
    c.setFillColor(colors.HexColor("#0F172A"))
    c.drawString(bar_x0 + pad_x, y1, _fit_text(c, line1, font_name, fs, inner_w))

    c.setFillColor(colors.HexColor("#334155"))
    c.drawString(bar_x0 + pad_x, y2, _fit_text(c, line2, font_name, fs, inner_w))

    c.setFillColor(colors.HexColor("#047857") if dpi_ok else colors.HexColor("#B91C1C"))
    c.drawString(bar_x0 + pad_x, y3, _fit_text(c, line3, font_name, fs, inner_w))

    c.restoreState()


def generate_print_pdf(
    image_source: Path | bytes,
    spec: MaterialSpec,
    output_dir: Path,
    target_dpi: float = STANDARD_DPI,
) -> PrintGenerationResult:
    """Generate a single prepress PDF locally with bleed, crop marks, and spec bar."""
    font_name = ensure_fonts_registered()
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load original image locally
    if isinstance(image_source, (bytes, bytearray)):
        raw_img = Image.open(io.BytesIO(image_source))
    else:
        raw_img = Image.open(Path(image_source))

    with raw_img:
        orig_w_px, orig_h_px = raw_img.size
        bleed_w_mm = spec.width_mm + 2.0 * spec.bleed_mm
        bleed_h_mm = spec.height_mm + 2.0 * spec.bleed_mm

        required_w_px = int(round((bleed_w_mm / 25.4) * target_dpi))
        required_h_px = int(round((bleed_h_mm / 25.4) * target_dpi))

        eff_dpi_x = orig_w_px / (bleed_w_mm / 25.4)
        eff_dpi_y = orig_h_px / (bleed_h_mm / 25.4)
        effective_dpi = min(eff_dpi_x, eff_dpi_y)

        # Allow 0.5 DPI tolerance for integer pixel rounding
        dpi_ok = effective_dpi >= (target_dpi - 0.5)
        warnings: list[str] = []
        if not dpi_ok:
            dpi_status = "LOW_DPI_WARNING"
            warnings.append(
                f"分辨率不足告警：{spec.material_id} 有效分辨率为 {effective_dpi:.1f} DPI"
                f"（低于 {target_dpi:.0f} DPI 标准；当前 {orig_w_px}×{orig_h_px}px，"
                f"建议至少 {required_w_px}×{required_h_px}px）"
            )
        else:
            dpi_status = "PASS_300DPI"

        prepared_img, was_cropped = _prepare_rgb_image_for_bleed(raw_img, bleed_w_mm, bleed_h_mm)
        if was_cropped:
            warnings.append(
                f"比例提示：{spec.material_id} 原图比例与含出血尺寸 ({format_mm(bleed_w_mm)}×{format_mm(bleed_h_mm)}mm) "
                "略有差异，已自动居中满铺裁切以保证四边出血无白边。"
            )

        # Compute PDF box geometry in points
        media_w_mm = bleed_w_mm + MARGIN_LEFT_MM + MARGIN_RIGHT_MM
        media_h_mm = bleed_h_mm + MARGIN_TOP_MM + MARGIN_BOTTOM_MM

        media_w_pt = media_w_mm * MM_TO_PT
        media_h_pt = media_h_mm * MM_TO_PT

        bleed_x0 = MARGIN_LEFT_MM * MM_TO_PT
        bleed_y0 = MARGIN_BOTTOM_MM * MM_TO_PT
        bleed_w_pt = bleed_w_mm * MM_TO_PT
        bleed_h_pt = bleed_h_mm * MM_TO_PT
        bleed_x1 = bleed_x0 + bleed_w_pt
        bleed_y1 = bleed_y0 + bleed_h_pt

        trim_x0 = bleed_x0 + spec.bleed_mm * MM_TO_PT
        trim_y0 = bleed_y0 + spec.bleed_mm * MM_TO_PT
        trim_x1 = trim_x0 + spec.width_mm * MM_TO_PT
        trim_y1 = trim_y0 + spec.height_mm * MM_TO_PT

        out_filename = build_output_filename(
            spec.material_id, spec.name, spec.width_mm, spec.height_mm
        )
        out_path = output_dir / out_filename

        c = canvas.Canvas(str(out_path), pagesize=(media_w_pt, media_h_pt), pageCompression=1)
        c.setTitle(f"{spec.material_id} {spec.name} ({format_mm(spec.width_mm)}x{format_mm(spec.height_mm)}mm)")
        c.setAuthor("T05 蜂鸟创意 - 本地离线印前引擎")
        c.setSubject(f"材质:{spec.material} | 工艺:{spec.process_note} | 出血:{format_mm(spec.bleed_mm)}mm")

        # Standard Prepress PDF Boxes
        c.setCropBox((0.0, 0.0, media_w_pt, media_h_pt))
        c.setBleedBox((bleed_x0, bleed_y0, bleed_x1, bleed_y1))
        c.setTrimBox((trim_x0, trim_y0, trim_x1, trim_y1))

        # White sheet background
        c.setFillColor(colors.white)
        c.rect(0, 0, media_w_pt, media_h_pt, stroke=0, fill=1)

        # Embed high-resolution artwork filling the BleedBox
        img_reader = ImageReader(prepared_img)
        c.drawImage(
            img_reader,
            bleed_x0,
            bleed_y0,
            width=bleed_w_pt,
            height=bleed_h_pt,
            preserveAspectRatio=False,
            mask=None,
        )

        # Crop marks & registration marks
        _draw_crop_and_registration_marks(
            c,
            trim_x0,
            trim_y0,
            trim_x1,
            trim_y1,
            bleed_x0,
            bleed_y0,
            bleed_x1,
            bleed_y1,
        )

        # Prepress annotation bars
        _draw_annotation_bars(
            c,
            font_name,
            spec,
            bleed_x0,
            bleed_y0,
            bleed_x1,
            bleed_y1,
            bleed_w_mm,
            bleed_h_mm,
            orig_w_px,
            orig_h_px,
            effective_dpi,
            target_dpi,
            dpi_ok,
        )

        c.showPage()
        c.save()

    return PrintGenerationResult(
        material_id=spec.material_id,
        name=spec.name,
        output_filename=out_filename,
        output_path=str(out_path),
        width_mm=spec.width_mm,
        height_mm=spec.height_mm,
        bleed_mm=spec.bleed_mm,
        bleed_width_mm=bleed_w_mm,
        bleed_height_mm=bleed_h_mm,
        media_width_mm=media_w_mm,
        media_height_mm=media_h_mm,
        image_width_px=orig_w_px,
        image_height_px=orig_h_px,
        required_width_px=required_w_px,
        required_height_px=required_h_px,
        effective_dpi_x=eff_dpi_x,
        effective_dpi_y=eff_dpi_y,
        effective_dpi=effective_dpi,
        target_dpi=target_dpi,
        dpi_ok=dpi_ok,
        dpi_status=dpi_status,
        warnings=warnings,
        material=spec.material,
        process_note=spec.process_note,
        file_size_bytes=out_path.stat().st_size,
    )
