"""T01 | Offline crowd advisory. Start with python app.py."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from time import perf_counter
import json
import re
import sqlite3
from contextlib import closing
from typing import Literal

import cv2
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from analytics_local import DEFAULT_LIMITS, LEVELS, Observation, Positive, Selection, evaluate
from vision import MAX_BYTES, decode, detect, encode_image, heatmap

BASE = Path(__file__).resolve().parent
VERIFY = BASE / "verify_pack"
SAMPLES = BASE / "sample_images"
DEMOS = BASE / "real_demos"
REAL_SCENES = {
    "crowd_surge": dict(id="crowd_surge", site="巴公房子红砖广场", title="晚高峰",
                        file="01_crowd_surge.png", history=[[49, 53, 60, 62, 70]]),
    "square_gathering": dict(id="square_gathering", site="街头博物馆北广场", title="局部围聚",
                             file="02_square_gathering.png", history=[[10, 12, 13, 17, 19]]),
    # Near pedestrian corridor excludes shopfronts and the distant, heavily occluded crowd.
    "festival_peak": dict(id="festival_peak", site="黎黄陂路步行街", title="节假日极高密度客流",
                          file="03_festival_peak.png", history=[[52, 59, 67, 74, 81]],
                          regions=[[[320, 300], [1530, 300], [1671, 520],
                                    [1671, 940], [0, 940], [0, 540]]])
}
DATABASE = BASE / ".local" / "reviews.sqlite3"
app = FastAPI(title="平安街区 · 客流风险提示", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE/"static"), name="static")


@app.middleware("http")
async def offline_only(request: Request, call_next):
    # Bind on the requested interface, but never expose images or logs to LAN peers unless cloud-deployed.
    import os as _os_m1
    if _os_m1.environ.get("SAIG_BIND_ALL") != "1" and request.client and request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        return JSONResponse({"detail": "仅允许本机访问"}, status_code=403)
    if request.headers.get("sec-fetch-site") == "cross-site" and request.method != "GET":
        return JSONResponse({"detail": "拒绝跨站请求"}, status_code=403)
    max_body = 46 * 1024 * 1024 if request.url.path.startswith("/api/video/") else 2*MAX_BYTES + 65536
    if int(request.headers.get("content-length", 0)) > max_body:
        return JSONResponse({"detail": "请求过大"}, status_code=413)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def scenes():
    if not (SAMPLES/"scenes.json").exists():
        raise HTTPException(503, "请先运行 python generate_crowd_samples.py")
    return {s["id"]: s for s in json.loads((SAMPLES/"scenes.json").read_text(encoding="utf-8"))}


def get_scene(key):
    if key not in (available := scenes()):
        raise HTTPException(404, "没有该场景")
    return available[key]


@app.get("/")
def index():
    return FileResponse(BASE/"static"/"index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "offline": True, "manual_review": True, "port": 8001}


@app.get("/api/verify-pack")
def verify_pack():
    rows = json.loads((VERIFY / "manifest.json").read_text(encoding="utf-8"))
    fields = ("index", "file", "expected", "expected_label", "origin")
    return [dict({key: row[key] for key in fields}, url="/api/verify-pack/" + row["file"])
            for row in rows if re.fullmatch(r"(?:0[1-9]|10)_(?:pos|neg)\.jpg", row["file"])]


@app.get("/api/verify-pack/{name}")
def verify_image(name: str):
    if name not in {row["file"] for row in verify_pack()}:
        raise HTTPException(404, "没有该验真图片")
    path = VERIFY / name
    if path.is_symlink() or not path.is_file():
        raise HTTPException(404, "没有该验真图片")
    return FileResponse(path, media_type="image/jpeg",
                        headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/samples")
def samples():
    return {"samples": [{k: s[k] for k in ("id", "site", "title")} for s in scenes().values()],
            "thresholds": DEFAULT_LIMITS}


@app.get("/api/samples/{key}/image")
def sample_image(key: str):
    return FileResponse(SAMPLES/get_scene(key)["file"], media_type="image/jpeg")


@app.get("/api/real-demos")
def real_demos():
    return {"demos": [dict(key=s["id"], id=s["id"], site=s["site"], title=s["title"])
                      for s in REAL_SCENES.values()]}


@app.get("/api/real-demos/{key}/image")
def real_image(key: str):
    if key not in REAL_SCENES:
        raise HTTPException(404, "没有该实景")
    return FileResponse(DEMOS / REAL_SCENES[key]["file"], media_type="image/png")


def process(raw, preview):
    frame = decode(raw)
    h, w = frame.shape[:2]
    detection = detect(frame)
    points = detection["points"]
    result = dict(width=w, height=h, count=len(points), **detection,
                  heatmap_png=heatmap(points, w, h))
    if preview:
        result["preview_jpeg"] = encode_image(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR),
                                             ".jpg", [cv2.IMWRITE_JPEG_QUALITY, 93])
    return result


@app.post("/api/analyze")
def analyze(file: UploadFile | None = File(None), previous: UploadFile | None = File(None),
            scene: str | None = Form(None), options: str = Form("{}")):
    """One still, an optional preceding still, or a built-in demonstration."""
    start = perf_counter()
    if bool(file) == bool(scene) or (scene and previous):
        raise HTTPException(422, "请选择一组本地图片或一个示例场景")
    spec = REAL_SCENES.get(scene) or (get_scene(scene) if scene else {})
    folder = DEMOS if scene in REAL_SCENES else SAMPLES
    try:
        raw = file.file.read(MAX_BYTES+1) if file else (folder/spec["file"]).read_bytes()
        result = process(raw, bool(file))
        w, h = result["width"], result["height"]
        frames = []
        if previous or spec.get("previous"):
            before = decode(previous.file.read(MAX_BYTES+1) if previous else
                            (SAMPLES/spec["previous"]).read_bytes())
            if before.shape[:2] != (h, w):
                raise ValueError("序列图片尺寸必须一致")
            frames.append(detect(before)["points"])
        frames.append(result["points"])
        selection = {k: spec[k] for k in Selection.model_fields if k in spec}
        selection.setdefault("regions", [[[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]]])
        override = json.loads(options)
        if not isinstance(override, dict):
            raise ValueError("选项必须为 JSON 对象")
        if "regions" in override:
            selection.pop("history", None)
        selection.update(override)
        selection = Selection.model_validate(selection).model_dump()
        obs = Observation(**selection, width=w, height=h, frames=frames)
        result.update(evaluate(obs), selection=selection, previous_points=frames[:-1])
    except ValidationError as exc:
        raise HTTPException(422, str(exc.errors()[0]["msg"])) from exc
    except (ValueError, cv2.error) as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, ValueError) else "图片处理失败") from exc
    result["elapsed_ms"] = round((perf_counter()-start)*1000, 2)
    return result


@app.post("/api/evaluate")
def recalculate(obs: Observation):
    return evaluate(obs)


class Review(BaseModel):
    scene: str = Field(max_length=24)
    zone: Literal["A", "B", "C", "D"]
    count: int = Field(ge=0, le=3000)
    area: Positive
    unit: Literal["人/㎡", "人/万像素"]
    thresholds: tuple[Positive, Positive, Positive]
    decision: Literal["画面与提示相符", "疑似误报", "需继续观察"]
    action: Literal["已人工核对", "已记录待复查", "已另行线下反馈"]


def log_connection():
    DATABASE.parent.mkdir(exist_ok=True, parents=True)
    conn = sqlite3.connect(DATABASE)
    conn.execute("CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, entry TEXT NOT NULL)")
    return conn


@app.post("/api/reviews", status_code=201)
def add_review(review: Review):
    data = review.model_dump()
    if review.scene != "local":
        spec = REAL_SCENES.get(review.scene) or get_scene(review.scene)
        data["source"] = spec["site"]+" · "+spec["title"]
    else:
        data["source"] = "本地导入"
    if not review.thresholds[0] < review.thresholds[1] < review.thresholds[2]:
        raise HTTPException(422, "阈值顺序错误")
    density = review.count / review.area
    data["density"] = round(density, 4)
    data["label"] = LEVELS[sum(density >= t for t in review.thresholds)]
    data["time"] = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    with closing(log_connection()) as conn, conn:
        cursor = conn.execute("INSERT INTO reviews(entry) VALUES (?)", (json.dumps(data),))
        return {"id": cursor.lastrowid, **data}


@app.get("/api/reviews")
def reviews(offset: int = 0):
    if offset < 0:
        raise HTTPException(422, "页码错误")
    if not DATABASE.exists():
        return {"total": 0, "items": []}
    with closing(log_connection()) as conn:
        rows = conn.execute("SELECT id,entry FROM reviews ORDER BY id DESC LIMIT 30 OFFSET ?", (offset,))
        return {"items": [dict(id=i, **json.loads(s)) for i, s in rows],
                "total": conn.execute("SELECT count(*) FROM reviews").fetchone()[0]}




# --- Universal T01 Offline Video Dynamic Tracking Module ---
import sys as _vid_sys
from pathlib import Path as _VidPath
_vid_root = str(_VidPath(__file__).resolve().parent.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
from shared.t01_video_core import mount_video_routes as _mount_video_routes
_mount_video_routes(app, "crowd", _VidPath(__file__).resolve().parent / "data" / "video_jobs.db")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001, proxy_headers=False)
