"""Build the offline collection from the supplied photography; publish only after validation."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
from contextlib import contextmanager
from threading import Lock
import uuid
from zipfile import ZipFile, ZIP_STORED

from PIL import Image, ImageCms, PngImagePlugin
from pypdf import PdfReader
from reportlab import rl_config
from reportlab.lib.pagesizes import A2 as PDF_SIZE
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from artwork import ROOT, SOURCES, A2, SOCIAL, Sheet, print_page, social_page
from content import AI, BRAND, DEFAULT, PRICES, validate, stories, scan

OUT = ROOT / "outputs"
ARCHIVE = "taoxianju_print_social.zip"
PRINT = {"poster_01_noodle": "noodle", "poster_02_meal": "meal", "menu": "menu"}
PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
rl_config.useA85 = 0
BUILD_LOCK = Lock()
READ_LOCK = Lock()

@contextmanager
def staging_directory(parent):
    # Inherit the workspace ACL on Windows, also when running as a restricted user.
    directory = parent / (".txj-build-" + uuid.uuid4().hex)
    directory.mkdir()
    try:
        yield directory
    finally:
        if directory.resolve().parent == parent.resolve() and not directory.is_symlink():
            shutil.rmtree(directory)


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def provenance(key):
    return json.dumps({"AIGC": {
        "Label": "1", "ContentProducer": "Taoxianju Studio", "ProduceID": key,
        "ReservedCode1": "", "ContentPropagator": "", "PropagateID": "", "ReservedCode2": ""
    }}, ensure_ascii=False, separators=(",", ":"))


def save_png(path, image, key, dpi):
    meta = PngImagePlugin.PngInfo()
    meta.add_itxt("AIGC", provenance(key))
    meta.add_itxt("Description", AI + " | AI generated illustration")
    meta.add_itxt("Software", "Taoxianju Studio")
    meta.add_text("AI_Generated", "true")
    image.save(path, format="PNG", pnginfo=meta, dpi=(dpi, dpi), icc_profile=PROFILE, compress_level=3)


def save_jpeg(target, image, key, quality=91, dpi=96):
    exif = Image.Exif()
    exif[270] = "AI generated illustration | Taoxianju | " + key
    exif[37510] = b"ASCII\x00\x00\x00" + provenance(key).encode("ascii")
    image.save(target, "JPEG", quality=quality, subsampling=0, dpi=(dpi,dpi), icc_profile=PROFILE,
               exif=exif, comment=(AI+" | "+provenance(key)).encode("utf-8"))


def save_print(path, image, key, title):
    data = BytesIO()
    save_jpeg(data, image, key, 97, 300)
    data.seek(0)
    pdf = Canvas(str(path), pagesize=PDF_SIZE, pageCompression=1)
    pdf.setAuthor(BRAND)
    pdf.setTitle(BRAND + " · " + title)
    pdf.setSubject(AI + " | A2 420 x 594 mm | 300 dpi | sRGB")
    pdf.setKeywords("AIGC, AI generated illustration, " + key)
    pdf.drawImage(ImageReader(data), 0, 0, *PDF_SIZE)
    pdf.showPage()
    pdf.save()


def read_catalog(root=OUT):
    return json.loads((root/"catalog.json").read_text(encoding="utf-8"))


def paths_for(name):
    if name in PRINT:
        return [f"posters/{name}.png", f"posters/{name}.pdf", f"previews/{name}.jpg"]
    return [item for kind in ("cover","body") for item in
            (f"xiaohongshu/{name}/{kind}.png", f"previews/{name}_{kind}.jpg")]


def safe_copy(content):
    bad = scan(content)
    if bad:
        raise ValueError("内容检查未通过，请修改" + "、".join(bad))


def generate(root, settings, old=None):
    for directory in ("posters", "xiaohongshu", "previews"):
        (root/directory).mkdir(parents=True, exist_ok=True)
    rows = stories(settings)
    safe_copy(json.dumps(rows, ensure_ascii=False))
    version = uuid.uuid4().hex[:12]
    source = {f:sha(ROOT / "assets" / f) for f in SOURCES.values()}
    design = sha(ROOT/"artwork.py") + sha(ROOT/"generate_assets.py") + sha(ROOT/"content.py")
    if old and (old.get("source") != source or old.get("design") != design):
        old = None
    catalog = dict(version=version, created=datetime.now(timezone.utc).isoformat(),
                   settings=settings, source=source, design=design, items=[], artwork={}, files={})

    def carry(names):
        if not old or not all((OUT/p).is_file() and sha(OUT/p)==old["files"].get(p) for p in names):
            return False
        for name in names:
            shutil.copyfile(OUT/name, root/name)
            if name in old["artwork"]:
                catalog["artwork"][name] = old["artwork"][name]
        return True

    def export(c, path, preview, key, pdf=None, title=""):
        safe_copy("".join(c.words))
        save_png(root/path, c.img, key, 300 if pdf else 144)
        if pdf:
            save_print(root/pdf, c.img, key, title)
        small = c.img.resize((900, round(c.h*.9)), Image.Resampling.LANCZOS)
        save_jpeg(root/preview, small, key)
        catalog["artwork"][path] = c.words

    for name,kind in PRINT.items():
        png,pdf,preview = paths_for(name)
        title = "堂食菜单" if kind=="menu" else settings[kind+"_title"]
        keys = list(PRICES) if kind=="menu" else [kind,kind+"_title",kind+"_line"]
        if not (old and all(old["settings"][k]==settings[k] for k in keys) and carry([png,pdf,preview])):
            c = print_page(kind, settings)
            export(c, png, preview, name+"-"+version, pdf, title)
            del c
        catalog["items"].append(dict(id=name, title=title, kind="menu" if kind=="menu" else "poster",
                                     image=png, pdf=pdf, preview=preview))
    for i, row in enumerate(rows, 1):
        name = row["id"]
        folder = root/"xiaohongshu"/name
        folder.mkdir()
        cover, preview, body, inside = paths_for(name)
        previous = next((x for x in old["items"] if x["id"] == name), None) if old else None
        if not (previous and previous["story"] == row and carry(paths_for(name))):
            for is_body,path,thumb in [(False,cover,preview),(True,body,inside)]:
                c = social_page(i,row,is_body)
                export(c,path,thumb,name+("-body-" if is_body else "-cover-")+version)
        write_json(folder/"copy.json", row)
        (folder/"copy.md").write_text(row["copy"]+"\n", encoding="utf-8")
        catalog["items"].append(dict(id=name, title=row["title"], kind="social", story=row,
                                     image=cover, preview=preview, body=body, inside=inside))
    write_json(root/"xiaohongshu"/"posts.json", rows)
    (root/"xiaohongshu"/"posts.md").write_text("\n\n---\n\n".join(x["copy"] for x in rows)+"\n",encoding="utf-8")
    if not carry(["previews/shop.jpg"]):
        banner = Sheet((1600,720))
        banner.picture("shop", (0,0,1000,450), (.5,.425))
        banner.box(825,405,984,437,"#382319",4)
        banner.text(904.5,421,AI,15,"#fffbeb","sans",500,fit=145)
        save_jpeg(root/"previews/shop.jpg", banner.img, "txj-shop-"+version, 95)
    (root/"使用说明.txt").write_text(
        "陶仙居 · 鱼籽炸酱面\n\n印刷请选 posters 中的 PDF，A2 竖版 420 × 594 mm，按实际大小输出。"
        "PNG 为 4961 × 7016 像素，300 DPI。照片来自提供的 AI 图，原图短边 864 像素，放大不会增加真实细节。"
        "文件为 sRGB 成品尺寸，未加出血或裁切线，批量印刷前请核对价格、供应内容、色彩并打样。\n"
        "初始价格为排版样例。当前版价格（元）　"+"　".join(f"{label} {settings[k]}" for k,label in PRICES.items())+
        "\n小红书按 note 文件夹取用，先传 cover.png 再传 body.png，复制 copy.md。发布时请保留 AI 标识并使用平台的相关声明功能。\n"
        "图片均为 AI 辅助生成示意图，以实物为准。文案检查仅覆盖内置规则，发布前仍需人工复核。\n",
        encoding="utf-8")
    for file in sorted(root.rglob("*")):
        if file.is_file():
            catalog["files"][file.relative_to(root).as_posix()] = sha(file)
    write_json(root/"catalog.json", catalog)
    with ZipFile(root/ARCHIVE, "w", compression=ZIP_STORED) as bundle:
        for name in catalog["files"]:
            if not name.startswith("previews/"):
                bundle.write(root/name, name)
    return catalog


@lru_cache(maxsize=2)
def label_reference(size):
    sample = Sheet(size)
    x1,y1,x2,y2 = sample.label()
    # Only compare the solid interior of the badge, avoiding its rounded corners.
    box = (x1+sample.u(7),y1,x2-sample.u(7),y2)
    return box, sample.img.crop(box).tobytes()


def verify(root=OUT, check_zip=True):
    """Audit actual files, including visible mark pixels, metadata and published text."""
    cat = read_catalog(root)
    settings = validate(cat["settings"])
    rows = stories(settings)
    if (len(cat["items"]) != 9 or [x["id"] for x in cat["items"]] != list(PRINT)+[r["id"] for r in rows]
            or [x["story"] for x in cat["items"][3:]] != rows):
        raise ValueError("物料清单不完整")
    expected = {p for name in [*PRINT,*(row["id"] for row in rows)] for p in paths_for(name)}
    expected.update(f"xiaohongshu/{row['id']}/copy.{ext}" for row in rows for ext in ("md","json"))
    expected.update(["使用说明.txt","previews/shop.jpg","xiaohongshu/posts.json","xiaohongshu/posts.md"])
    if expected != set(cat["files"]) or {p for p in expected if p.endswith(".png")} != set(cat["artwork"]):
        raise ValueError("存在缺失的图片或文案")
    for name in expected:
        path = root/name
        if not path.is_file() or sha(path) != cat["files"][name]:
            raise ValueError(f"文件缺失或已改动，请重新生成（{name}）")
        if path.suffix in (".json",".txt",".md"):
            safe_copy(path.read_text(encoding="utf-8"))
        if path.suffix==".png":
            with Image.open(path) as im:
                mark = json.loads(im.info.get("AIGC","{}")).get("AIGC",{})
                if mark.get("Label")!="1" or not mark.get("ProduceID") or AI not in im.info.get("Description",""):
                    raise ValueError(f"元数据缺失（{name}）")
                size, dpi = (A2,300) if name.startswith("posters/") else (SOCIAL,144)
                if im.size!=size or any(abs(v-dpi)>.1 for v in im.info.get("dpi", (0,0))):
                    raise ValueError(f"图片规格不符（{name}）")
                box, pixels = label_reference(size)
                if AI not in cat["artwork"][name] or im.crop(box).tobytes()!=pixels:
                    raise ValueError(f"可见角标缺失或损坏（{name}）")
                safe_copy("".join(cat["artwork"][name]))
        if path.suffix==".jpg":
            with Image.open(path) as im:
                exif = im.getexif()
                if (b'"Label":"1"' not in exif.get(37510,b"") or AI.encode() not in im.info.get("comment",b"")
                        or "AI generated" not in exif.get(270,"")):
                    raise ValueError(f"预览图缺少标识（{name}）")
        if path.suffix==".pdf":
            pdf = PdfReader(path)
            if len(pdf.pages)!=1 or AI not in pdf.metadata.subject:
                raise ValueError("印刷文件页数或标识异常")
            page = pdf.pages[0]
            if any(abs(a-b)>.05 for a,b in zip((float(page.mediabox.width),float(page.mediabox.height)),PDF_SIZE)):
                raise ValueError("印刷纸张尺寸异常")
            objects = list(page["/Resources"]["/XObject"].values())
            obj = objects[0].get_object()
            if len(objects)!=1 or (obj["/Width"],obj["/Height"])!=A2:
                raise ValueError("印刷图像有效分辨率异常")
    for item in cat["items"]:
        safe_copy(item["title"])
    if check_zip:
        with ZipFile(root/ARCHIVE) as z:
            if set(z.namelist())!={p for p in expected if not p.startswith("previews/")}:
                raise ValueError("打包文件缺项")
            for name in z.namelist():
                with z.open(name) as stream:
                    if hashlib.file_digest(stream,"sha256").hexdigest()!=cat["files"][name]:
                        raise ValueError("打包文件与画廊版本不一致")
    return dict(ok=True, version=cat["version"], print_count=3, stories=6, images=15, previews=16,
                checks=["3 份 A2 印刷文件规格正确","6 篇图文的封面、正文图和文案齐全",
                        "15 张成品图的可见角标通过像素比对","15 张 PNG 和 16 张预览图含 AI 元数据",
                        "印刷及社媒文案通过内置词库检查","ZIP 与当前画廊内容一致"])


def build(settings=None, *, fresh=True, output=OUT, expected_version=None):
    output = Path(output)
    with BUILD_LOCK:
        previous = read_catalog(output) if (output/"catalog.json").is_file() else None
        if expected_version and (not previous or previous["version"]!=expected_version):
            raise ValueError("物料已有更新，请刷新页面后再编辑")
        settings = validate(settings if settings is not None else previous["settings"] if previous else DEFAULT)
        with staging_directory(output.parent) as work:
            stage = Path(work)/"ready"
            stage.mkdir()
            cat = generate(stage,settings,previous if not fresh and output==OUT else None)
            verify(stage)
            with READ_LOCK:
                backup = Path(work)/"previous"
                if output.exists():
                    # Do not replace a directory containing files from another project.
                    known = {"catalog.json", ARCHIVE, "使用说明.txt"}
                    if previous:
                        known.update(previous["files"])
                    extra = [p for p in output.rglob("*") if p.is_file() and p.relative_to(output).as_posix() not in known]
                    if extra:
                        raise ValueError("输出目录内有其他文件，已保留原件，请先移出 " + extra[0].name)
                    output.rename(backup)
                try:
                    stage.rename(output)
                except BaseException:
                    if backup.exists():
                        backup.rename(output)
                    raise
        return cat


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="生成陶仙居门店与社媒物料")
    parser.add_argument("--defaults", action="store_true", help="将文案和价格恢复为排版示例")
    args = parser.parse_args()
    data = build(DEFAULT if args.defaults else None)
    print(f"PASS | 3 A2 PDF + PNG | 6 posts x 2 PNG + JSON/MD | AI metadata | ZIP | {data['version']}")
