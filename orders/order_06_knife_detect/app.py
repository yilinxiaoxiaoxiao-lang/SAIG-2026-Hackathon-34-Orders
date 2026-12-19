"""Offline object hints. The detector only receives pixels."""
import base64
import io
import json
import sqlite3
import time
import sys
import uuid
from contextlib import closing
from pathlib import Path
from typing import Literal

import cv2 as cv
import numpy as np
from PIL import Image, ImageOps
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "shared"))
import t01_vision_core as vision

REAL = ROOT / "real_samples"
SAMPLES = ("real_prop.png", "real_kitchen_knife.png")
DB = ROOT / "reviews.sqlite3"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
cv.setNumThreads(2)


@app.middleware("http")
async def local_only(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "offline": True, "review": "manual"}


PACK = ROOT / "verify_pack"


@app.get("/api/verify-pack")
def verify_pack():
    entries = json.loads((PACK / "manifest.json").read_text(encoding="utf-8-sig"))
    return [dict(entry, url="/api/verify-pack/" + entry["file"]) for entry in entries]


@app.get("/api/verify-pack/{name}")
def verify_image(name: str):
    if name not in {entry["file"] for entry in verify_pack()}:
        raise HTTPException(404)
    path = (PACK / name).resolve()
    if path.parent != PACK.resolve() or path.suffix.lower() != ".jpg" or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)


@app.get("/samples/{number}")
def sample(number: int):
    if not 1 <= number <= 20:
        raise HTTPException(404)
    return FileResponse(ROOT / "sample_images" / f"scene_{number:02}.jpg")


@app.get("/api/real-samples")
def real_samples():
    return list(SAMPLES)


@app.get("/api/real-samples/{name}")
def real_sample(name: str):
    if name not in SAMPLES:
        raise HTTPException(404)
    return FileResponse(REAL / name)


def wrist_highlight(image):
    """Look for elongated, near-neutral glints with one end close to a wrist."""
    best = None
    for pose in vision.detect_poses(image, max_det=20)["poses"]:
        height = pose["bbox"][3] - pose["bbox"][1]
        if height < 80:
            continue
        for wx, wy, visibility in pose["keypoints"][9:11]:
            if visibility < .4:
                continue
            radius = round(height * .75)
            x0, y0 = max(0, round(wx)-radius), max(0, round(wy)-radius)
            roi = image[y0:round(wy)+radius, x0:round(wx)+radius]
            hsv = cv.cvtColor(roi, cv.COLOR_BGR2HSV)
            bright = cv.inRange(hsv, (0,0,165), (179,90,255))
            k = max(3, round(height*.025) | 1)
            mask = cv.morphologyEx(bright, cv.MORPH_CLOSE, np.ones((k,k), np.uint8))
            for contour in cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
                if cv.contourArea(contour) < height**2 * .001:
                    continue
                rect = cv.minAreaRect(contour)
                width, length = sorted(rect[1])
                aspect = length / max(width, 1)
                if not (4 <= aspect <= 35 and .21*height <= length <= .72*height):
                    continue
                corners = cv.boxPoints(rect)
                ends = (corners + np.roll(corners, 1, axis=0)) / 2
                distance = np.linalg.norm(ends - [wx-x0, wy-y0], axis=1).min()
                if distance > .14*height:
                    continue
                x,y,w,h = cv.boundingRect(contour)
                inside = np.zeros((h,w), np.uint8)
                cv.drawContours(inside, [contour], 0, 255, -1, offset=(-x,-y))
                coverage = float((bright[y:y+h,x:x+w][inside>0]>0).mean())
                contrast = float(np.ptp(np.percentile(hsv[y:y+h,x:x+w,2], [10,95])))
                if coverage < .32 or contrast < 45:
                    continue
                score = round(.22 + .18*coverage + .14*(1-distance/(.14*height)), 4)
                if not best or score > best["confidence"]:
                    best = dict(bbox=(x+x0,y+y0,w,h), confidence=float(score),
                                features=dict(label="反光狭长物", source="手腕邻域高光",
                                              aspect=round(aspect,2), reflection=round(contrast,1),
                                              glint=round(coverage,2),
                                              note="请放大核对握持处与末端，排除摄影支架、雨伞等日常用品。"))
    return best


def detect_photo(image, classes={0,34,43,76}, conf=0.25, allow_wrist=True):
    result = vision.detect_objects(image, model="yolov8s.onnx", classes=classes, conf=conf)
    for obj in result["detections"]:
        if obj["class_id"] == 0:
            continue
        x,y,right,bottom = map(round, obj["bbox"])
        w,h = right-x, bottom-y
        if min(w,h) < 1:
            continue
        return dict(bbox=(x,y,w,h), confidence=obj["confidence"],
                    features=dict(label=obj["label_zh"], source=Path(result["model"]).stem,
                                  aspect=round(max(w,h)/min(w,h),2), category=obj["class_name"]))
    return wrist_highlight(image) if (allow_wrist and result["count"]) else None


def detect(image):
    photo = vision.is_realistic_photo(image)
    if not photo:
        # Low-colour photos can miss the shared colour-bucket threshold.
        gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
        residual = cv.absdiff(gray, cv.GaussianBlur(gray, (5,5), 0))
        photo = np.mean(residual > 3) > .26
    best = detect_photo(image) if photo else (detect_flat(image) or detect_photo(image, classes={43}, conf=0.45, allow_wrist=False))
    if best:
        x,y,w,h = best["bbox"]
        pad = max(14, round(h*.20))
        crop = image[max(0,y-pad):y+h+pad,max(0,x-pad):x+w+pad]
        enlarged = cv.resize(crop, None, fx=3, fy=3, interpolation=cv.INTER_CUBIC)
        data = cv.imencode(".jpg", enlarged, [cv.IMWRITE_JPEG_QUALITY, 94])[1].tobytes()
        best.update(crop="data:image/jpeg;base64,"+base64.b64encode(data).decode(), zoom=3)
    return best


def detect_flat(image):
    scale = min(1., 1200 / max(image.shape[:2]))
    small = cv.resize(image, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
    gray = cv.cvtColor(small, cv.COLOR_BGR2GRAY)
    mask = cv.inRange(cv.cvtColor(small, cv.COLOR_BGR2HSV), (0,0,140), (179,58,255))
    mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((5,5), np.uint8))
    best = None
    for contour in cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
        if cv.contourArea(contour) < max(360, gray.size*.001):
            continue
        center, (length, width), angle = cv.minAreaRect(contour)
        if width > length:
            length, width, angle = width, length, angle+90
        ratio = length/max(width,1)
        if not (3.2 <= ratio <= 19 and length >= max(gray.shape)*.105):
            continue
        # Rotate into the object's own axes to measure end widths and cross-blade glints.
        matrix = cv.getRotationMatrix2D(center, angle, 1)
        matrix[:,2] += np.array([length,width])/2 - center
        size = round(length), round(width)
        silhouette = np.zeros_like(gray)
        cv.drawContours(silhouette, [contour], 0, 255, -1)
        inside = cv.warpAffine(silhouette, matrix, size) > 127
        spans = inside.sum(axis=0)
        n = max(2, int(length*.07))
        body = np.median(spans[3*n:-3*n])
        taper = 1-min(spans[:n].mean(), spans[-n:].mean())/max(body,1)
        if taper < .44 or body < width*.56:
            continue
        patch = cv.warpAffine(gray, matrix, size).astype(float)
        core = cv.erode(inside.astype('uint8'), np.ones((5,5),np.uint8)).astype(bool)
        pixels = patch[core]
        if pixels.size < 100:
            continue
        low, high = np.percentile(pixels, [12,95])
        reflection = high-low
        gradient = np.abs(np.diff(patch, axis=0))
        valid = core[1:] & core[:-1]
        glint = ((gradient > 5) & valid).any(axis=0).mean()
        if reflection < 24 or high < 176 or glint < .34:
            continue
        score = .22*min(1,ratio/6)+.28*taper+.25*min(1,reflection/75)+.25*glint
        if score < .65 or (best and best["confidence"] >= score):
            continue
        box = cv.boundingRect(np.rint(contour/scale).astype(np.int32))
        best = dict(bbox=box, confidence=round(float(score),4),
                    features=dict(aspect=round(ratio,2), taper=round(float(taper),2),
                                  reflection=round(float(reflection),1), glint=round(float(glint),2)))
    return best


def connect():
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, status TEXT, updated INTEGER)")
    return db


@app.post("/api/detect")
def analyze(file: UploadFile):
    start = time.perf_counter()
    data = file.file.read(10*1024*1024+1)
    if len(data) > 10*1024*1024:
        raise HTTPException(413, "图片超过 10 MB")
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG","PNG","WEBP","BMP"]) as im:
            if im.width*im.height > 16000000 or max(im.size)>6000 or min(im.size)<16:
                raise HTTPException(413, "图片尺寸超出范围")
            image = cv.cvtColor(np.asarray(ImageOps.exif_transpose(im).convert("RGB")), cv.COLOR_RGB2BGR)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(400, "请使用有效的 JPG、PNG、WebP 或 BMP 图片")
    hint = detect(image)
    if hint:
        hint["id"] = uuid.uuid4().hex
        with closing(connect()) as db, db:
            db.execute("INSERT INTO reviews VALUES (?, 'pending', ?)", (hint["id"], int(time.time())))
    return dict(hint=hint, elapsed_ms=round((time.perf_counter()-start)*1000,1),
                width=image.shape[1], height=image.shape[0])


class Decision(BaseModel):
    action: Literal["confirmed", "false_positive"]


@app.post("/api/review/{key}")
def review(key: str, decision: Decision):
    with closing(connect()) as db, db:
        changed = db.execute("UPDATE reviews SET status=?, updated=? WHERE id=? AND status='pending'",
                             (decision.action, int(time.time()), key))
        if not changed.rowcount:
            raise HTTPException(409, "提示不存在或已复核")
    return {"status": decision.action}




# --- Universal T01 Offline Video Dynamic Tracking Module ---
import sys as _vid_sys
from pathlib import Path as _VidPath
_vid_root = str(_VidPath(__file__).resolve().parent.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
from shared.t01_video_core import mount_video_routes as _mount_video_routes
_mount_video_routes(app, "knife", _VidPath(__file__).resolve().parent / "data" / "video_jobs.db")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006, access_log=False)
