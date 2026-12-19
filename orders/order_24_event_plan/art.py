from pathlib import Path
from io import BytesIO
from html import escape
import os
import random
import textwrap
import qrcode
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Table,
    TableStyle,
    PageBreak,
    Spacer,
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from content import ORG, SECTIONS, BLOCK

PAPER, RED, INK, GOLD = "#F8F3EA", "#9E3B33", "#1E2022", "#C59B5F"
FONTS = Path("C:/Windows/Fonts")
FONT = next(
    f
    for f in [FONTS / x for x in ("msyhbd.ttc", "msyh.ttc", "simhei.ttf", "simsun.ttc")]
    + [Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]
    if f.exists()
)


def street():
    im = Image.new("RGB", (1080, 570), PAPER)
    d = ImageDraw.Draw(im)
    rng = random.Random(24)
    d.ellipse((565, 20, 925, 380), "#DF8857")
    for i in range(40):
        x, y = rng.randrange(1080), rng.randrange(80, 345)
        d.line((x, y, x + rng.randrange(20, 180), y), PAPER, 2)
    for i in range(18):
        y = rng.randrange(235, 400)
        d.rectangle((i * 65, y, i * 65 + 64, 570), "#DFC9A9")

    def house(x, y, w, h, c, shade, cols):
        unit = w // cols
        d.rectangle((x, y, x + w, 570), c)
        d.polygon(
            [(x + w, y), (x + w + 95, y + 50), (x + w + 95, 570), (x + w, 570)], shade
        )
        for k in range(0, 570 - y, 11):
            d.line((x, y + k, x + w, y + k), shade)
            for j in range(x + (k % 2) * 13, x + w, 27):
                d.line((j, y + k, j, y + k + 10), shade)
        for top in range(y, 570, h):
            for off, color, width in [
                (0, shade, 12),
                (12, "#E7BB89", 6),
                (18, shade, 5),
            ]:
                d.rectangle((x - 8, top + off, x + w + 8, top + off + width), color)
            for i in range(cols):
                a = x + i * unit + unit // 4
                b = top + 41
                r = unit // 2
                d.rounded_rectangle(
                    (a - 6, b - 6, a + r + 6, top + h - 15), r // 2 + 6, "#E3B586"
                )
                d.rounded_rectangle((a, b, a + r, top + h - 18), r // 2, shade)
                d.rectangle((a, b + 32, a + r, top + h - 15), shade)
                d.line((a + r // 2, b, a + r // 2, top + h - 15), "#EDC398", 3)
                d.line((a, b + 32, a + r, b + 32), "#EDC398", 3)
                d.rectangle((a - 10, top + h - 18, a + r + 10, top + h - 10), "#EDC398")
        mid = x + w // 2
        d.polygon([(x - 10, y), (mid, y - 70), (x + w + 10, y)], shade)
        d.polygon([(x + 12, y), (mid, y - 57), (x + w - 12, y)], c)
        d.ellipse((mid - 15, y - 40, mid + 15, y - 10), shade, "#EDC398", 4)

    house(740, 310, 265, 135, "#BD694B", "#793632", 3)
    house(325, 224, 300, 160, "#AC4839", "#532A29", 3)
    house(-45, 113, 380, 180, RED, "#392B2A", 3)
    for x, y, size in [
        (1070, 175, 115),
        (1025, 235, 102),
        (935, 240, 65),
        (715, 420, 53),
        (29, 365, 53),
    ]:
        d.line((x, y, x - 24, 575), "#283633", 12)
        for i in range(220):
            a, b = rng.gauss(x, size * 0.48), rng.gauss(y, size * 0.39)
            r = rng.randrange(4, 26)
            d.ellipse(
                (a - r, b - r, a + r, b + r),
                rng.choice(["#283633", "#38453D", "#515844"]),
            )
    for x, y in [(481, 74), (540, 45), (514, 115)]:
        d.line((x - 16, y - 6, x, y + 5, x + 17, y - 9), INK, 3)
    for i in range(23000):
        x, y = rng.randrange(1080), rng.randrange(570)
        if im.getpixel((x, y)) != (248, 243, 234):
            d.point((x, y), rng.choice([PAPER, INK]))
    return im


def poster(e, path):
    im = Image.new("RGB", (1080, 1920), PAPER)
    im.paste(street(), (0, 480))
    d = ImageDraw.Draw(im)
    for gap in [28, 38]:
        d.rectangle((gap, gap, 1080 - gap, 1920 - gap), outline=GOLD, width=3)

    def label(y, s, size, color=INK, x=540, anchor="mm", limit=890):
        while True:
            f = ImageFont.truetype(str(FONT), size)
            if d.textlength(s, f) <= limit or size <= 14:
                break
            size -= 1
        d.text((x, y), s, font=f, fill=color, anchor=anchor)

    label(105, "江 岸 文 化   /   城 市 漫 游", 32, RED)
    title = BLOCK.sub("特色", e["theme"])
    lines = textwrap.wrap(title, max(10, (len(title) + 2) // 3))
    for i, line in enumerate(lines):
        label(294 + (i - (len(lines) - 1) / 2) * 106, line, 86, RED if i == 0 else INK)
    label(
        467,
        "   /   ".join(BLOCK.sub("特色", x) for x in e["plan"]["highlights"]),
        30,
        RED,
    )
    d.rounded_rectangle((82, 1100, 998, 1395), 16, "#EFE4D3")
    for i, (key, v) in enumerate(
        [("时间", e["event_time"]), ("地点", e["location"]), ("主办", ORG)]
    ):
        label(1158 + i * 88, key, 29, RED, 120, "lm")
        parts = textwrap.wrap(v, 24)
        for j, p in enumerate(parts):
            label(
                1158 + i * 88 + (j - (len(parts) - 1) / 2) * 34,
                p,
                31,
                INK,
                240,
                "lm",
                720,
            )
    qr = qrcode.QRCode(box_size=8, border=4)
    qr.add_data(e["register_url"])
    code = qr.make_image().convert("RGB")
    if code.width > 360:
        code = code.resize((350, 350), Image.Resampling.NEAREST)
    im.paste(code, (540 - code.width // 2, 1594 - code.height // 2))
    label(1798, "扫码报名   ·   限 " + str(e["capacity"]) + " 席", 31)
    label(1852, "AI 辅助生成 · 江岸区墨以文化", 27, RED)
    buf = BytesIO()
    im.save(buf, "PNG")
    path.write_bytes(buf.getvalue())


def export(e, kind):
    p = e["plan"]
    title = e["theme"]
    meta = f"{e['event_time']} · {e['location']} · {ORG}"
    if kind.startswith("recap"):
        r = e["recap"]
        stats, sections = r["stats"], r["sections"]
        if kind.endswith("html"):
            cards = "".join(
                f"<div>{k}<strong>{v}</strong></div>" for k, v in stats.items()
            )
            body = "".join(
                f"<h3>{k}</h3><p>{escape(v)}</p>" for k, v in sections.items()
            )
            return f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>活动复盘</title>
<style>body{{margin:6% auto;padding:0 5%;max-width:820px;color:#282723;font:16px/1.6 Microsoft YaHei,sans-serif;overflow-wrap:anywhere}}main{{display:flex;flex-wrap:wrap;background:#f8f3ea;margin:25px 0}}div{{flex:1;padding:14px;min-width:85px}}strong{{display:block;font-size:24px}}h3,strong,header{{color:#9e3b33}}h3{{border-top:1px solid #d4ba94;margin:10px 0;padding-top:10px}}p{{margin:6px 0}}@media print{{body{{font-size:11pt;margin:0}}button{{display:none}}}}</style>
<header>墨以文化　/　活动复盘</header><h1>{escape(title)}</h1>{escape(meta)}<main>{cards}</main>{body}<button onclick="print()">打印报告</button></html>"""
        return "\n\n".join(
            [
                f"# {title} · 一页复盘",
                meta,
                *[f"- {k}：{v}" for k, v in stats.items()],
                *[f"## {k}\n\n{v}" for k, v in sections.items()],
            ]
        )
    intro = [title, meta, p["positioning"], " · ".join(p["highlights"])]
    end = f"计划合计 {p['total']:.2f} 元 / 预算上限 {e['budget']:.2f} 元"
    if kind == "plan.md":
        out = ["# " + title, *intro[1:]]
        for key, name in SECTIONS.items():
            rows = p[key]
            out.extend(
                [
                    "",
                    "## " + name,
                    "",
                    " | ".join(rows[0]),
                    " | ".join(["---"] * len(rows[0])),
                ]
            )
            out.extend(
                " | ".join(
                    str(v).replace("|", "｜").replace("\n", " ") for v in row.values()
                )
                for row in rows
            )
        return "\n".join(out + ["", end])
    buf = BytesIO()
    pdfmetrics.registerFont(
        TTFont(
            "CN", str(FONTS / "simhei.ttf" if (FONTS / "simhei.ttf").exists() else FONT)
        )
    )
    doc = SimpleDocTemplate(
        buf, leftMargin=42, rightMargin=42, topMargin=48, bottomMargin=45, title=title
    )

    def para(s, size=10, c=INK):
        return Paragraph(
            escape(str(s)),
            ParagraphStyle(
                "cn",
                fontName="CN",
                fontSize=size,
                leading=size * 1.55,
                wordWrap="CJK",
                textColor=colors.HexColor(c),
            ),
        )

    story = [para(title, 20, RED), *[para(s, 11) for s in intro[1:]]]
    widths = [
        [80, 80, 285, 65],
        [85, 60, 365],
        [130, 150, 165, 65],
        [105, 48, 160, 197],
        [150, 210, 150],
    ]
    for (key, name), w in zip(SECTIONS.items(), widths):
        if key == "materials":
            story.append(PageBreak())
        rows = p[key]
        data = [[para(k, 10, "#FFFFFF") for k in rows[0]]] + [
            [para(x) for x in row.values()] for row in rows
        ]
        table = Table(data, colWidths=w, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(RED)),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.HexColor(PAPER), colors.white],
                    ),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.extend([Spacer(1, 16), para(name, 15, RED), Spacer(1, 5), table])
    doc.build(story + [Spacer(1, 10), para(end, 13, RED)])
    return buf.getvalue()
