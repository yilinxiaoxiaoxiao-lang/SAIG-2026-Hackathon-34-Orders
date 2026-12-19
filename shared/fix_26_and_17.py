import base64
import io
import json
import shutil
from pathlib import Path
from PIL import Image
import httpx

# 1. Sync #26 UE5 renders & 4-view sheets to exact preset folders
sd = Path(r"g:\Workspace\SAGI大赛\orders\order_26_event_3d\sample_deliverables")
dirs = [p.name for p in sd.iterdir() if p.is_dir()]
print("#26 sample dirs:", dirs)
for target in sd.iterdir():
    if not target.is_dir() or target.name in ("bagong_opening", "lihuangpi_market"):
        continue
    src = sd / ("lihuangpi_market" if ("lihuangpi" in target.name.lower() or "market" in target.name.lower()) else "bagong_opening")
    for fn in ("blender_render.png", "four_view.png"):
        if (src / fn).is_file():
            shutil.copy2(src / fn, target / fn)
            print("copied", src.name + "/" + fn, "->", target.name + "/" + fn)

# Verify #26 live endpoints
c = httpx.Client(trust_env=False, timeout=10)
presets = c.get("http://127.0.0.1:8026/api/presets").json()
for pr in presets:
    pid = pr["plan_id"]
    r1 = c.get(f"http://127.0.0.1:8026/api/plans/{pid}/download/blender_render.png").status_code
    r2 = c.get(f"http://127.0.0.1:8026/api/plans/{pid}/download/four_view.png").status_code
    print(f"#26 preset {pid}: blender_render={r1}, four_view={r2}")

# 2. Embed all 9 real dish photos as base64 into #17 mobile_order.html
img_dir = Path(r"g:\Workspace\SAGI大赛\orders\order_17_noodle_order\static\images")
b64_map = {}
for i in range(1, 10):
    p = img_dir / f"{i}.webp"
    if p.is_file():
        with Image.open(p) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((240, 240))
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=84)
            b64_map[str(i)] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

html_path = Path(r"g:\Workspace\SAGI大赛\orders\order_17_noodle_order\mobile_order.html")
txt = html_path.read_text(encoding="utf-8")
if "const EMBEDDED_PHOTOS =" not in txt:
    txt = txt.replace("const FALLBACK_MENU =", "const EMBEDDED_PHOTOS = " + json.dumps(b64_map) + ";\n    const FALLBACK_MENU =", 1)

old_block = """        const cents = d.price_cents != null ? d.price_cents : Math.round(parseFloat(d.price || 0) * 100);
        const imgHtml = liveBackend && d.image
          ? `<img class="dish-thumb" src="${esc(d.image)}" alt="${esc(d.name)}" onerror="this.outerHTML='<div class=dish-thumb>${esc(d.name)}</div>'">`
          : `<div class="dish-thumb">${esc(d.name.slice(0,4))}</div>`;"""
new_block = """        const cents = d.cents != null ? d.cents : (d.price_cents != null ? d.price_cents : Math.round(parseFloat(d.price || 0) * 100));
        const pid = String(d.photo || d.id);
        const imgSrc = (liveBackend ? `/static/images/${pid}.webp` : '') || EMBEDDED_PHOTOS[pid] || EMBEDDED_PHOTOS[String(d.id)] || '';
        const imgHtml = imgSrc
          ? `<img class="dish-thumb" src="${imgSrc}" alt="${esc(d.name)}" style="padding:0;" onerror="this.src=EMBEDDED_PHOTOS['${pid}']||''">`
          : `<div class="dish-thumb">${esc(d.name.slice(0,4))}</div>`;"""
assert old_block in txt, "old_block not found"
txt = txt.replace(old_block, new_block, 1)
txt = txt.replace(
    "const unit = d.price_cents != null ? d.price_cents : Math.round(parseFloat(d.price || 0) * 100);",
    "const unit = d.cents != null ? d.cents : (d.price_cents != null ? d.price_cents : Math.round(parseFloat(d.price || 0) * 100));",
)
html_path.write_text(txt, encoding="utf-8")
print("Embedded", len(b64_map), "real dish photos into mobile_order.html, total bytes:", html_path.stat().st_size)
