"""Run with python test_acceptance.py. Audits the current edition without rewriting it."""
from __future__ import annotations

import ast
import json
from io import BytesIO
from pathlib import Path
import re
from zipfile import ZipFile

import pymupdf
from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageStat

from app import app
from artwork import A2, SOCIAL, ROOT, SOURCES
from content import AI, DEFAULT, PRICES, scan, stories, validate
from generate_assets import OUT, ARCHIVE, PRINT, read_catalog, sha, verify, label_reference


def check(condition, name):
    if not condition:
        raise AssertionError(name)


def clean(value, name):
    hits = scan(value)
    check(not hits, f"{name} contains {hits}")


def jpeg_exif(image, label):
    exif = image.getexif()
    check("AI generated" in exif[270], label)
    check(AI.encode() in image.info["comment"], label)
    check(json.loads(exif[37510][8:])["AIGC"]["Label"]=="1", label)


def check_print(settings, catalog):
    directory = OUT/"posters"
    for ext in ("pdf","png"):
        check({p.stem for p in directory.glob("*."+ext)} == set(PRINT), "print inventory")
    for name,kind in PRINT.items():
        png, pdf = (directory/(name+"."+suffix) for suffix in ("png","pdf"))
        path = png.relative_to(OUT).as_posix()
        words = catalog["artwork"][path]
        if kind=="menu":
            for key, label in PRICES.items():
                check(label in words and "¥"+settings[key] in words, "menu price "+label)
        else:
            check(all(text in words for text in (settings[kind+"_title"],settings[kind+"_line"],
                                                  "¥"+settings[kind])), "poster price and copy")
        with pymupdf.open(pdf) as doc, Image.open(png) as raster:
            check(len(doc)==1 and not doc.needs_pass, name)
            page=doc[0]
            width, height=page.rect.width, page.rect.height
            check(abs(width*25.4/72-420)<.01 and abs(height*25.4/72-594)<.01, "A2 millimetres")
            xref,_,w,h,*_ = page.get_images()[0]
            check((w,h)==raster.size==A2 and min(72*w/width,72*h/height)>299.9, "effective DPI")
            with Image.open(BytesIO(doc.extract_image(xref)["image"])) as embedded:
                jpeg_exif(embedded,name)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(.48,.48),alpha=False)
            render = Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
            expected = raster.resize(render.size,Image.Resampling.LANCZOS)
            diff = ImageStat.Stat(ImageChops.difference(render,expected))
            check(max(diff.mean)<10, name+" rendered page does not match PNG")
            # Inspect contrast at the actual rendered disclosure position independently of PDF metadata.
            box,_ = label_reference(A2)
            mark=render.crop(tuple(round(x*render.width/A2[0]) for x in box)).convert("L")
            check(ImageStat.Stat(mark).stddev[0]>36, "visible AI badge in PDF")
            check(raster.mode=="RGB" and raster.info.get("icc_profile"),"RGB profile")
    print("PASS  2 posters + 1 menu | A2 420 x 594 mm | 4961 x 7016 | 300 DPI | PDF render and PNG match")


def check_social(settings):
    folder=OUT/"xiaohongshu"
    rows=stories(settings)
    check(json.loads((folder/"posts.json").read_text("utf-8"))==rows, "posts.json")
    check((folder/"posts.md").read_text("utf-8").strip()=="\n\n---\n\n".join(x["copy"] for x in rows), "posts.md")
    check({p.name for p in folder.iterdir() if p.is_dir()}=={r["id"] for r in rows},"six story folders")
    images=set()
    for row in rows:
        d=folder/row["id"]
        check(set(p.name for p in d.iterdir())=={"cover.png","body.png","copy.json","copy.md"}, row["id"])
        check(json.loads((d/"copy.json").read_text("utf-8"))==row, "individual JSON")
        copy=(d/"copy.md").read_text("utf-8").strip()
        check(copy==row["copy"] and AI in copy and row["title"] in copy and len(row["body"])>=65, "copy text")
        check(len(row["tags"])>=4 and all(t.startswith("#") and t in copy for t in row["tags"]), "hashtags")
        for kind in ("cover","body"):
            path=d/(kind+".png")
            with Image.open(path) as image:
                check(image.size==SOCIAL and image.width*4==image.height*3, "3:4")
                check(image.info.get("AI_Generated")=="true","AI flag")
                images.add(image.resize((64,64)).tobytes())
    check(len(images)==12,"distinct visual pages")
    print("PASS  6 original notes | 12 unique 3:4 images | copy, hashtags, disclosure | JSON and Markdown")


def check_copy(cat):
    # The client-supplied brief lists rejected examples. It is never part of the shipped copy.
    for name in ("ONE_PAGER.md","DEMO_SCRIPT_5MIN.md","static/index.html","static/studio.js","static/bowl.svg"):
        text=(ROOT/name).read_text(encoding="utf-8")
        check(text.strip(),name)
        clean(text,name)
    for name in ("app.py","artwork.py","content.py","generate_assets.py"):
        for node in ast.walk(ast.parse((ROOT/name).read_text("utf-8"))):
            if isinstance(node,ast.Constant) and isinstance(node.value,str) and re.search(r"[\u4e00-\u9fff]",node.value):
                clean(node.value,name)
    for path in OUT.rglob("*"):
        if path.suffix in {".md",".txt",".json"}:
            clean(path.read_text("utf-8"),path.name)
    for key, words in cat["artwork"].items():
        clean("".join(words),key)
    for path in (ROOT/"static").iterdir():
        text=path.read_text("utf-8")
        check(not re.search(r"""(?:src\s*=\s*|href\s*=\s*|@import\s+|url\(\s*|fetch\(\s*)["']?(?:https?:)?//""",text,re.I),"external asset "+path.name)
    print("PASS  workbench, printed text, social copy, package and documentation | no rule hits | offline assets")


def check_api(cat):
    probes=["\u6700\u6b63\u5b97","\u7b2c\u4e00","\u9876\u7ea7","\u7edd\u5473\u7b2c\u4e00",
            "\u5168\u7f51\u6700\u4f73","\u517b\u751f","\u4fdd\u5065","\u964d\u8840\u7cd6",
            "\u51cf\u80a5","\u589e\u5f3a\u514d\u75ab\u529b","\u7b2c · \uff11","\u6700\u200b\u4f73"]
    with TestClient(app) as client:
        res=client.get("/api/health")
        check(res.status_code==200 and res.json()["ready"] and res.json()["order"]==20,"health")
        check(client.get("/").status_code==200,"home")
        check(client.get("/api/catalog").json()["items"]==cat["items"],"gallery")
        check(client.get("/outputs/catalog.json").status_code==404,"allowlist")
        for text in probes:
            check(not client.post("/api/scan",json={"text":text}).json()["ok"],"rule not detected")
            rejected=client.post("/api/generate",json={"settings":{**DEFAULT,"noodle_line":text}})
            check(rejected.status_code==422 and "文案" in rejected.json()["detail"],"publication not blocked")
        for price in ("0","-1","3000","2.345","NaN",True):
            check(client.post("/api/generate",json={**DEFAULT,"meal":price}).status_code==422,"price validation")
        check(client.post("/api/generate",json={"settings":DEFAULT,"version":"out-of-date"}).status_code==422,
              "stale editor protection")
        check(read_catalog()["version"]==cat["version"],"failed request must preserve current gallery")
        check(client.get("/api/download?version=expired").status_code==409,"stale bundle")
        res=client.get("/api/download",headers={"Range":"bytes=0-63"})
        check(res.status_code==206 and res.content[:4]==b"PK\x03\x04" and "attachment" in res.headers["content-disposition"],"download")
        for item in cat["items"]:
            check(client.get("/outputs/"+item["preview"]).status_code==200,"gallery preview")
        audit=client.get("/api/check").json()
        check(audit["ok"] and len(audit["checks"])==6,"workbench audit")
    print("PASS  HTTP 200 health | scan and block | invalid price and stale version | preview, ZIP and live audit")


def main():
    cat=read_catalog()
    settings=validate(cat["settings"])
    check(cat["source"]=={f:sha(ROOT/"assets"/f) for f in SOURCES.values()}, "original photographs")
    check(verify()["ok"],"package audit")
    for path in (OUT/"previews").glob("*.jpg"):
        with Image.open(path) as image:
            jpeg_exif(image,path.name)
    with ZipFile(OUT/ARCHIVE) as bundle:
        check(bundle.testzip() is None and len(bundle.namelist())==33, "archive contents")
    print("PASS  15/15 AI pixel badges | 15 PNG + 16 JPEG metadata | 33 packaged files verified")
    check_print(settings,cat)
    check_social(settings)
    check_copy(cat)
    check_api(cat)
    print("ALL PASS  |  SAIG #20  |  edition",cat["version"])


if __name__=="__main__":
    main()
