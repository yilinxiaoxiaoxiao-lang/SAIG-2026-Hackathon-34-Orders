"""Compose a scan-ready poster without sending registration details to the image service."""

from pathlib import Path
from contextlib import contextmanager
from uuid import uuid4
import shutil
import qrcode
from PIL import Image, ImageDraw, ImageFont, ImageOps
from art import FONT, FONTS, poster
from shared.openai_media_client import generate_image_bailian

STYLES = {
    "红砖木刻版画风": "朱砂与靛青套色，粗粝木刻刀痕，建筑透视，棉纸纹理",
    "民国烫金沙龙风": "墨绿与香槟金，装饰艺术几何线条，烫金压纹，复古灯影",
    "宣纸水彩手作风": "淡彩水墨，纤维宣纸晕染，手作细节，松石绿与浅赭",
    "暖金胶片实拍风": "纪实摄影，黄昏逆光，琥珀色高光，35mm 胶片颗粒",
}
MODEL = "wan2.7-image"
DEMO = "demo-lihuangpi-printmaking"


def compose(e, bg, path):
    ink, red, paper = "#152f36", "#a33625", "#faf3e2"
    im = Image.new("RGB", (1080, 1920), paper)
    d = ImageDraw.Draw(im)
    serif = FONTS / "simsun.ttc"

    def label(x, y, s, size, color=ink, width=960, title=False):
        while True:
            font = ImageFont.truetype(
                str(serif if title and serif.exists() else FONT), size
            )
            if d.textlength(s, font=font) <= width or size <= 12:
                break
            size -= 1
        d.text(
            (x, y),
            s,
            font=font,
            fill=color,
            anchor="lt",
            stroke_width=1 if title else 0,
        )

    label(60, 52, "墨 以 文 化    /    JIANG'AN    CULTURE", 28, red)
    d.line((60, 108, 1020, 108), ink, 3)
    t = e["theme"]
    lines = [t] if len(t) <= 11 else [t[: (len(t) + 1) // 2], t[(len(t) + 1) // 2 :]]
    if t == "黎黄陂路老街红砖建筑漫游与版画手作沙龙":
        lines = ["黎黄陂路老街红砖建筑", "漫游与版画手作沙龙"]
    for i, line in enumerate(lines):
        label(58, 152 + 110 * i if len(lines) > 1 else 195, line, 94, ink, 964, True)
    with Image.open(bg) as src:
        im.paste(ImageOps.fit(src.convert("RGB"), (960, 1050)), (60, 400))
    d.line((60, 1490, 1020, 1490), ink, 3)
    label(60, 1540, e["event_time"], 49, red, 650)
    for i in range(0, len(e["location"]), 24):
        label(60, 1630 + i // 24 * 49, e["location"][i : i + 24], 32, ink, 646)
    label(60, 1770, f"扫码报名    /    {e['capacity']} 席", 31)
    label(60, 1850, "AI 生成示意 · 墨以文化", 24, red)
    qr = qrcode.QRCode(box_size=1, border=4)
    qr.add_data(e["register_url"])
    code = qr.make_image().convert("RGB")
    side = code.width * (300 // code.width)
    im.paste(code.resize((side, side), Image.Resampling.NEAREST), (1020 - side, 1530))
    im.save(path, "PNG", dpi=(300, 300))


def render(e, path):
    bg = path.with_suffix(".bg.png")
    if bg.exists():
        compose(e, bg, path)
    elif e["id"] == DEMO:
        compose(e, Path(__file__).parent / "static/hankou.jpg", path)
    else:
        poster(e, path)


@contextmanager
def staging(dir):
    folder = Path(dir) / uuid4().hex
    folder.mkdir()
    try:
        yield folder
    finally:
        shutil.rmtree(folder)


def redraw(e, path, style, custom):
    prompt = (
        f"博物馆文化活动竖版艺术海报插画，{style}，{STYLES[style]}。"
        f"主题《{e['theme']}》，场景参考{e['location']}。{custom}。"
        "核心主体集中在正中方形安全区，突出当地细节与活动动作，画面完整，无文字、标识、边框或二维码。"
    )
    with staging(dir=path.parent) as tmp:
        bg = Path(tmp) / "art.png"
        result = generate_image_bailian(
            prompt, model=MODEL, size="1080x1920", out_path=bg, timeout=120
        )
        if not result.get("ok"):
            error = str(result.get("error", ""))
            if "overdue-payment" in error or "good standing" in error:
                raise ValueError(
                    "百炼拒绝访问，请检查账户余额与欠费状态。原海报已保留。"
                )
            raise ValueError(
                "百炼生图失败，请检查总控门户配置与服务状态。原海报已保留。"
            )
        final = Path(tmp) / "poster.png"
        compose(e, bg, final)
        bg.replace(path.with_suffix(".bg.png"))
        final.replace(path)
