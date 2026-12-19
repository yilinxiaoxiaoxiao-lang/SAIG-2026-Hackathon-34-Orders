"""Single-frame pose cues. No images are stored by the review endpoint."""
import base64
import hashlib
import math
import sqlite3
import sys
from itertools import combinations
from pathlib import Path
from io import BytesIO
from typing import Literal

import cv2 as cv
from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parents[1] / "shared"))
import t01_vision_core as vision

router = APIRouter()
DB = BASE / "photo_reviews.sqlite3"
SAMPLES = {"real_conflict.png": "近距离拉扯", "real_normal.png": "围观站立"}
BONES = [(0,1),(0,2),(1,3),(2,4),(3,5),(4,6),(5,6),(5,7),(7,9),
         (6,8),(8,10),(5,11),(6,12),(11,12),(11,13),(13,15),(12,14),(14,16)]


def arms(pose):
    points = pose["keypoints"]
    result = []
    for i in (5, 6):
        s, e, w = points[i], points[i+2], points[i+4]
        if min(s[2], w[2]) < .35:
            continue
        dx, dy = w[0]-s[0], w[1]-s[1]
        reach = math.hypot(dx, dy)
        if reach < 1:
            continue
        angle = math.degrees(math.atan2(abs(dx), dy))
        extension = None
        if e[2] >= .35:
            extension = reach / (math.dist(s[:2], e[:2]) + math.dist(e[:2], w[:2]))
        result.append(dict(side="left" if i == 5 else "right", angle=round(angle, 1),
                           extension=round(extension, 3) if extension is not None else None,
                           intensity=round(min(angle/90, 1) * (extension if extension is not None else .7), 3)))
    return result


def interaction(a, b):
    x,y,r,t = a["bbox"]
    u,v,s,q = b["bbox"]
    overlap = max(0, min(r,s)-max(x,u)) * max(0, min(t,q)-max(y,v))
    iou = overlap / max(1, (r-x)*(t-y)+(s-u)*(q-v)-overlap)
    h = max(1, (t-y+q-v)/2)
    distance = math.hypot(x+r-u-s, y+t-v-q)/(2*h)
    # Rule out depth-separated boxes and relaxed arms in crowded scenes.
    near = abs(y+t-v-q) < .55*h and (iou >= .06 or distance <= .46)
    strength = max(a["lift"], b["lift"])
    return dict(ids=[a["id"], b["id"]], iou=round(iou, 3), distance=round(distance, 3),
                intensity=strength, contact=near and strength >= .5)


def annotate(im, poses, contacts):
    focus = {i for pair in contacts for i in pair["ids"]}
    scale = max(1, round(max(im.shape[:2])/800))
    for p in sorted(poses, key=lambda p: p["id"] in focus):
        hot = p["id"] in focus
        color = (40, 75, 255) if hot else (245, 220, 30)
        x,y,r,t = map(round, p["bbox"])
        cv.rectangle(im, (x,y), (r,t), color, scale*(2 if hot else 1), cv.LINE_AA)
        label = f'P{p["id"]:02}'
        top = max(0, y-13*scale)
        cv.rectangle(im,(x,top),(x+26*scale,top+12*scale),color,-1)
        cv.putText(im,label,(x+2*scale,top+10*scale),cv.FONT_HERSHEY_SIMPLEX,
                   .36*scale,(255,255,255) if hot else (35,22,5),scale,cv.LINE_AA)
        k = p["keypoints"]
        xy = [(round(a),round(b)) for a,b,_ in k]
        for i,j in BONES:
            if min(k[i][2],k[j][2]) >= .25:
                line = (0,175,255) if hot else ((100,255,94) if j>=11 else (255,232,0))
                cv.line(im, xy[i], xy[j], line, 2*scale, cv.LINE_AA)
        for point, (_,_,score) in zip(xy,k):
            if score >= .25:
                cv.circle(im,point,2*scale,(54,26,15),-1,cv.LINE_AA)
                cv.circle(im,point,scale+1,(30,233,255),-1,cv.LINE_AA)
    return base64.b64encode(cv.imencode(".jpg", im, [cv.IMWRITE_JPEG_QUALITY,91])[1]).decode()


@router.get("/api/real-samples")
def samples():
    return {"samples": [dict(name=n, label=l, url="/api/real-samples/"+n) for n,l in SAMPLES.items()]}


@router.get("/api/real-samples/{name}")
def sample(name: str):
    if name not in SAMPLES:
        raise HTTPException(404)
    return FileResponse(BASE / "real_samples" / name)


@router.post("/api/analyze-photo")
def analyze_photo(file: UploadFile):
    raw = file.file.read(20_000_001)
    try:
        if len(raw) > 20_000_000:
            raise ValueError
        with Image.open(BytesIO(raw), formats=["JPEG","PNG","WEBP","BMP"]) as src:
            if src.width * src.height > 16_000_000:
                raise ValueError
        bgr = vision.decode_bgr(raw)
    except (ValueError, OSError, cv.error, Image.DecompressionBombError):
        raise HTTPException(422, "请提供有效图片，限 20 MB、1600 万像素以内")
    result = vision.detect_poses(bgr, conf=0.22)
    poses = result["poses"]
    for i,p in enumerate(poses,1):
        p["id"] = i
        p["arms"] = arms(p)
        p["lift"] = max((a["intensity"] for a in p["arms"]), default=0)
    pairs = [interaction(a,b) for a,b in combinations(poses,2)]
    contacts = [pair for pair in pairs if pair["contact"]]
    cue = "疑似近距离肢体拉扯 / 挥臂" if contacts else "未见明显拉扯 / 挥臂"
    if len(poses) < 2 or not any(p["arms"] for p in poses):
        cue = "多人交互线索不足"
    return dict(**result, photo_id=hashlib.sha256(raw).hexdigest(), poses_count=len(poses),
                alert=bool(contacts), cue=cue, contact_pairs=len(contacts), pairs=pairs,
                max_arm_intensity=max((p["lift"] for p in poses), default=0),
                annotated_image=annotate(bgr,poses,contacts), notice="AI 风险提示 · 仅供人工复核")


class Review(BaseModel):
    photo_id: str = Field(pattern="^[a-f0-9]{64}$")
    decision: Literal["需进一步核查", "正常互动排除"]


@router.post("/api/photo-review")
def review(item: Review):
    with sqlite3.connect(DB) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY, photo_id TEXT NOT NULL, decision TEXT NOT NULL,
            reviewed_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        row = db.execute("INSERT INTO reviews(photo_id, decision) VALUES (?, ?)",
                         (item.photo_id, item.decision))
        return dict(saved=True, id=row.lastrowid, decision=item.decision)
