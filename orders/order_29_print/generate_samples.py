"""Generate 10 high-resolution (300+ DPI) sample design artworks, material specs
(CSV/XLSX), and 10 pre-generated print-ready PDFs in sample_outputs/.

Uses shared/llm_client.py (DeepSeek 1214 API) only to enrich sample campaign
taglines & material descriptions (text-only, with deterministic offline fallback).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent.parent
SAMPLE_INPUTS_DIR = BASE_DIR / "sample_inputs"
SAMPLE_OUTPUTS_DIR = BASE_DIR / "sample_outputs"

sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(ROOT_DIR))

from print_engine import DEFAULT_BLEED_MM, MaterialSpec, generate_print_pdf
from table_io import export_csv_bytes, export_xlsx_bytes

try:
    from shared.llm_client import chat_completion, extract_json
except Exception:
    chat_completion = None
    extract_json = None


BASE_SAMPLES: list[dict[str, Any]] = [
    {
        "material_id": "FN-001",
        "name": "主视觉KV展板",
        "width_mm": 600,
        "height_mm": 400,
        "bleed_mm": 3,
        "material": "5mm高密度雪弗板UV直喷",
        "process_note": "画面四边留3mm出血、哑膜保护、配L型桌面支架",
        "palette": ((15, 23, 42), (30, 64, 175), (56, 189, 248)),
        "tagline": "以轻盈创意，振翅抵达每一次品牌高光",
    },
    {
        "material_id": "FN-002",
        "name": "品牌发布会主海报",
        "width_mm": 420,
        "height_mm": 594,
        "bleed_mm": 3,
        "material": "200g哑粉纸四色高清胶印",
        "process_note": "单面覆哑膜、四边精准裁切",
        "palette": ((24, 24, 27), (190, 24, 93), (251, 146, 60)),
        "tagline": "2026 蜂鸟创意年度品牌视觉峰会 · 灵感重构现场",
    },
    {
        "material_id": "FN-003",
        "name": "活动导视立牌",
        "width_mm": 297,
        "height_mm": 420,
        "bleed_mm": 3,
        "material": "5mm安迪板覆背胶哑膜",
        "process_note": "直边精裁、配金属加重底座",
        "palette": ((6, 78, 59), (16, 185, 129), (167, 243, 208)),
        "tagline": "主会场入口 · 前行 20 米即达签到区与展陈长廊",
    },
    {
        "material_id": "FN-004",
        "name": "蜂鸟手提袋封面",
        "width_mm": 320,
        "height_mm": 420,
        "bleed_mm": 3,
        "material": "250g白卡纸覆触感膜",
        "process_note": "Logo局部UV、顶部穿棉绳打孔",
        "palette": ((49, 46, 129), (99, 102, 241), (224, 231, 255)),
        "tagline": "HUMMINGBIRD CREATIVE · 把好设计装进口袋带走",
    },
    {
        "material_id": "FN-005",
        "name": "互动打卡手举牌",
        "width_mm": 400,
        "height_mm": 300,
        "bleed_mm": 3,
        "material": "5mm雪弗板双面覆膜",
        "process_note": "外轮廓模切、底部配手持杆",
        "palette": ((124, 45, 18), (249, 115, 22), (254, 215, 170)),
        "tagline": "今天也在认真发光 · 蜂鸟创意品牌日打卡",
    },
    {
        "material_id": "FN-006",
        "name": "产品手册A4单页",
        "width_mm": 210,
        "height_mm": 297,
        "bleed_mm": 3,
        "material": "157g铜版纸双面四色",
        "process_note": "过水性光油、批量精准裁切",
        "palette": ((17, 24, 39), (14, 165, 233), (186, 230, 253)),
        "tagline": "全案视觉 · 空间美陈 · 数字印刷一体化交付清单",
    },
    {
        "material_id": "FN-007",
        "name": "品牌服务三折页",
        "width_mm": 210,
        "height_mm": 285,
        "bleed_mm": 3,
        "material": "200g哑粉纸双面彩印",
        "process_note": "两条压痕线、内折成品210x95mm",
        "palette": ((88, 28, 135), (168, 85, 247), (243, 232, 255)),
        "tagline": "从策略洞察到落地印刷 · 48 小时极速响应",
    },
    {
        "material_id": "FN-008",
        "name": "VIP嘉宾邀请函",
        "width_mm": 140,
        "height_mm": 210,
        "bleed_mm": 3,
        "material": "300g特种艺术白卡纸",
        "process_note": "正面烫哑金Logo、击凸工艺",
        "palette": ((28, 25, 23), (180, 134, 44), (253, 230, 138)),
        "tagline": "诚邀莅临 · 蜂鸟创意美学品鉴私享夜",
    },
    {
        "material_id": "FN-009",
        "name": "会议嘉宾桌卡台牌",
        "width_mm": 150,
        "height_mm": 210,
        "bleed_mm": 3,
        "material": "350g白卡纸双面哑膜",
        "process_note": "中间对折立式、四角R3圆角",
        "palette": ((15, 118, 110), (20, 184, 166), (204, 251, 241)),
        "tagline": "VIP 席位 · 蜂鸟创意视觉工坊特邀嘉宾",
    },
    {
        "material_id": "FN-010",
        "name": "创始人商务名片",
        "width_mm": 90,
        "height_mm": 54,
        "bleed_mm": 3,
        "material": "350g荷兰白卡纸",
        "process_note": "双面四色印、正面Logo烫金直切",
        "palette": ((15, 23, 42), (245, 158, 11), (248, 250, 252)),
        "tagline": "T05 蜂鸟创意 · 品牌设计 / 活动视觉 / 印前交付",
    },
]


def _enrich_taglines_with_deepseek(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    """Optionally call DeepSeek 1214 text API to polish Chinese taglines for sample materials."""
    if chat_completion is None or extract_json is None:
        return items, False
    brief_list = [
        {"material_id": x["material_id"], "name": x["name"], "material": x["material"]}
        for x in items
    ]
    prompt = (
        "你是广告印刷公司「T05 蜂鸟创意」的资深文案。请为以下10个印刷物料各写一句简短高级的中文宣传标语"
        "（每句不超过22个汉字），严格返回 JSON 数组，每项含 material_id 和 tagline 两个字段：\n"
        + json.dumps(brief_list, ensure_ascii=False)
    )
    try:
        resp = chat_completion(
            [{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=1200,
            timeout=20.0,
        )
        parsed = extract_json(resp["content"])
        if isinstance(parsed, list):
            by_id = {
                str(r.get("material_id", "")).strip(): str(r.get("tagline", "")).strip()
                for r in parsed
                if isinstance(r, dict)
            }
            updated = 0
            for item in items:
                tl = by_id.get(item["material_id"])
                if tl and 4 <= len(tl) <= 45:
                    item["tagline"] = tl
                    updated += 1
            return items, updated > 0
    except Exception:
        pass
    return items, False


def _load_pil_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\msyh.ttc",
    ):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _draw_hummingbird_emblem(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, color: tuple[int, int, int]) -> None:
    """Draw a crisp geometric origami hummingbird emblem."""
    pts_wing = [
        (cx - 0.9 * scale, cy - 0.1 * scale),
        (cx - 0.2 * scale, cy - 1.15 * scale),
        (cx + 0.55 * scale, cy - 0.35 * scale),
    ]
    pts_body = [
        (cx - 0.65 * scale, cy + 0.45 * scale),
        (cx + 0.15 * scale, cy - 0.45 * scale),
        (cx + 0.85 * scale, cy + 0.05 * scale),
        (cx - 0.15 * scale, cy + 0.75 * scale),
    ]
    pts_beak = [
        (cx + 0.75 * scale, cy - 0.05 * scale),
        (cx + 1.45 * scale, cy - 0.28 * scale),
        (cx + 0.82 * scale, cy + 0.14 * scale),
    ]
    draw.polygon(pts_wing, fill=color)
    draw.polygon(pts_body, fill=color)
    draw.polygon(pts_beak, fill=color)


def _cover_crop_resize(src: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Center-crop and resize image to cover (target_w, target_h) cleanly without distortion."""
    sw, sh = src.size
    scale = max(target_w / sw, target_h / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    left = max(0, (nw - target_w) // 2)
    top = max(0, (nh - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def render_sample_artwork(item: dict[str, Any], out_path: Path) -> tuple[int, int]:
    """Generate a high-resolution (300+ DPI including bleed) commercial print PNG composited over AI art."""
    w_mm = float(item["width_mm"])
    h_mm = float(item["height_mm"])
    bleed_mm = float(item.get("bleed_mm", DEFAULT_BLEED_MM))
    bleed_w_mm = w_mm + 2.0 * bleed_mm
    bleed_h_mm = h_mm + 2.0 * bleed_mm

    # Exact 300 DPI pixel size rounded UP so effective DPI >= 300.0
    px_w = math.ceil((bleed_w_mm / 25.4) * 300.0)
    px_h = math.ceil((bleed_h_mm / 25.4) * 300.0)
    min_dim = min(px_w, px_h)
    c_bg, c_primary, c_accent = item["palette"]

    ai_art_path = SAMPLE_INPUTS_DIR / "ai_art" / f"{item['material_id']}.jpg"
    if ai_art_path.exists():
        base_art = Image.open(ai_art_path).convert("RGB")
        img = _cover_crop_resize(base_art, px_w, px_h).convert("RGBA")
        # Fast 1ms gradient scrim via 1px-wide strip resized to full width
        strip = Image.new("RGBA", (1, px_h), (0, 0, 0, 0))
        sp = strip.load()
        top_band_h = int(px_h * 0.34)
        for y in range(top_band_h):
            sp[0, y] = (8, 12, 22, int(165 * (1.0 - y / max(1, top_band_h))))
        bot_band_h = int(px_h * 0.30)
        for y in range(bot_band_h):
            sp[0, px_h - bot_band_h + y] = (8, 12, 22, int(205 * (y / max(1, bot_band_h))))
        overlay = strip.resize((px_w, px_h), Image.Resampling.NEAREST)
        img = Image.alpha_composite(img, overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
    else:
        img = Image.new("RGB", (px_w, px_h), c_bg)
        draw = ImageDraw.Draw(img)
        draw.polygon([(0, 0), (int(px_w * 0.65), 0), (int(px_w * 0.32), px_h), (0, px_h)], fill=c_primary)

    bleed_px = int(round((bleed_mm / 25.4) * 300.0))
    safe_margin = bleed_px + max(28, int(min_dim * 0.055))
    x0, y0, x1, y1 = safe_margin, safe_margin, px_w - safe_margin, px_h - safe_margin

    # Refined hairline frame & corner ticks inside safe trim zone
    draw.rectangle([x0, y0, x1, y1], outline=(255, 255, 255), width=max(2, int(min_dim * 0.0025)))
    accent_len = max(24, int(min_dim * 0.08))
    bar_t = max(6, int(min_dim * 0.012))
    draw.rectangle([x0, y0, x0 + accent_len, y0 + bar_t], fill=c_accent)
    draw.rectangle([x1 - accent_len, y1 - bar_t, x1, y1], fill=c_accent)

    f_badge = _load_pil_font(max(18, int(min_dim * 0.036)))
    f_title = _load_pil_font(max(30, int(min_dim * 0.072)))
    f_sub = _load_pil_font(max(18, int(min_dim * 0.034)))
    f_meta = _load_pil_font(max(15, int(min_dim * 0.025)))

    text_x = x0 + max(24, int((x1 - x0) * 0.05))
    draw.text((text_x, y0 + int((y1 - y0) * 0.055)), f"T05 蜂鸟创意  ·  {item['material_id']}", font=f_badge, fill=c_accent)
    draw.text((text_x, y0 + int((y1 - y0) * 0.13)), item["name"], font=f_title, fill=(255, 255, 255))

    tagline = item["tagline"]
    max_chars = 16 if px_w < px_h else 24
    lines = [tagline[i : i + max_chars] for i in range(0, len(tagline), max_chars)]
    ty = y1 - max(90, int((y1 - y0) * 0.24))
    for ln in lines[:2]:
        draw.text((text_x, ty), ln, font=f_sub, fill=(248, 250, 252))
        ty += max(24, int(min_dim * 0.048))

    draw.text(
        (text_x, y1 - max(42, int((y1 - y0) * 0.105))),
        f"{w_mm}×{h_mm}mm  |  出血 +{bleed_mm}mm  |  300 DPI  |  {item['material']}",
        font=f_meta,
        fill=(226, 232, 240),
    )
    draw.text(
        (text_x, y1 - max(22, int((y1 - y0) * 0.052))),
        "AI 辅助生成商业主视觉 · 蜂鸟创意印前交付示范",
        font=f_meta,
        fill=(203, 213, 225),
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() in (".jpg", ".jpeg"):
        img.save(out_path, format="JPEG", quality=92, dpi=(300, 300))
    else:
        img.save(out_path, format="PNG", dpi=(300, 300), compress_level=1)
    return px_w, px_h


def generate_all_samples(use_llm: bool = True) -> dict[str, Any]:
    """Generate 10 sample artworks, spec tables (CSV/XLSX), and 10 print PDFs."""
    SAMPLE_INPUTS_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    # Clear old sample_outputs PDFs to keep exact 10 files
    for old_pdf in SAMPLE_OUTPUTS_DIR.glob("*.pdf"):
        old_pdf.unlink()

    samples = [dict(x) for x in BASE_SAMPLES]
    llm_used = False
    if use_llm:
        samples, llm_used = _enrich_taglines_with_deepseek(samples)

    table_rows: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []

    for item in samples:
        img_name = f"{item['material_id']}_{item['name']}.png"
        img_path = SAMPLE_INPUTS_DIR / img_name
        px_w, px_h = render_sample_artwork(item, img_path)

        row = {
            "material_id": item["material_id"],
            "name": item["name"],
            "width_mm": item["width_mm"],
            "height_mm": item["height_mm"],
            "bleed_mm": item["bleed_mm"],
            "material": item["material"],
            "process_note": item["process_note"],
            "image_filename": img_name,
            "tagline": item["tagline"],
            "image_width_px": px_w,
            "image_height_px": px_h,
        }
        table_rows.append(row)

        spec = MaterialSpec.from_dict(row)
        pdf_res = generate_print_pdf(img_path, spec, SAMPLE_OUTPUTS_DIR, target_dpi=300.0)
        results.append(pdf_res.to_dict())

    # Save CSV and XLSX spec sheets
    (SAMPLE_INPUTS_DIR / "materials_spec.csv").write_bytes(export_csv_bytes(table_rows))
    (SAMPLE_INPUTS_DIR / "materials_spec.xlsx").write_bytes(export_xlsx_bytes(table_rows))

    # Save manifest JSON for fast UI loading
    manifest = {
        "brand": "T05 蜂鸟创意",
        "llm_enriched": llm_used,
        "count": len(results),
        "samples": table_rows,
        "outputs": results,
    }
    (SAMPLE_INPUTS_DIR / "samples_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    info = generate_all_samples(use_llm=True)
    print(f"Generated {info['count']} sample inputs & print PDFs (llm_enriched={info['llm_enriched']}).")
    for r in info["outputs"]:
        print(
            f"  [OK] {r['output_filename']} | trim={r['width_mm']}x{r['height_mm']}mm "
            f"| bleed={r['bleed_width_mm']}x{r['bleed_height_mm']}mm "
            f"| {r['image_width_px']}x{r['image_height_px']}px ({r['effective_dpi']} DPI) [{r['dpi_status']}]"
        )
