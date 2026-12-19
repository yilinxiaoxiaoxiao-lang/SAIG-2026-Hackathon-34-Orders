"""SAIG #28 · local site check-in and progress reports."""
from __future__ import annotations

import base64
import csv
import io
import json
import os
import sqlite3
import sys
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError

from generate_samples import CHECKPOINTS, DEMO_MISMATCH_SAMPLES, SAMPLE_DIR, generate_all
from vision import compare

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("SITE_DB", ROOT / "data" / "checkins.sqlite3"))
TZ = timezone(timedelta(hours=8))
Project = Literal["site", "demo"]
PROJECTS = {"site": "正式验收", "demo": "演示项目"}
NOTICE = "项目内部验收专用 · 所有现场照片仅限本地项目归档，严禁外传"
LABELS = {"completed": "已完成", "mismatch": "明显不符", "missing": "未打卡"}
POINTS = {p["id"]: p for p in CHECKPOINTS}
BAD = {b["checkpoint_id"]: b for b in DEMO_MISMATCH_SAMPLES}
LIMIT = 15 * 1024 * 1024


def now():
    return datetime.now(TZ).replace(microsecond=0)


@contextmanager
def database():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def jpeg(photo, bounds):
    copy = photo.copy()
    copy.thumbnail(bounds, Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    copy.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def read_photo(raw):
    if len(raw) > LIMIT:
        raise HTTPException(413, "照片超过 15 MB，请压缩后重试")
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP", "BMP"]) as photo:
            if min(photo.size) < 100 or photo.width * photo.height > 26_000_000:
                raise HTTPException(422, "图片尺寸不合适，请上传短边至少 100 像素、总像素不超过 2600 万的照片")
            photo.load()
            return ImageOps.exif_transpose(photo).convert("RGB")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        raise HTTPException(422, "无法读取照片，请使用完整的 JPG、PNG、WebP 或 BMP 图片") from None


def manager_tip(assessment):
    """Optional text-only rewrite. Never transmit photographs or change the decision."""
    if os.getenv("SITE_LLM") != "1" or assessment["status"] != "mismatch":
        return ""
    try:
        shared_root = str(ROOT.parents[1])
        if shared_root not in sys.path:
            sys.path.insert(0, shared_root)
        from shared.llm_client import chat_completion
        text = chat_completion([
            {"role": "system", "content": "写一句60字内的中文施工复查提醒。仅转述给定整改动作，不补充事实，不改变判定。"},
            {"role": "user", "content": assessment["suggestion"]},
        ], temperature=0, max_tokens=160, timeout=3)["content"].strip()
        if 0 < len(text) <= 100 and not any(s in text for s in ("http", "<", "已通过", "合格")):
            return text
    except Exception:
        pass  # The local suggestion remains available even with no gateway or credentials.
    return ""


def prepare(cp, raw, source, when, use_llm=False):
    photo = read_photo(raw)
    result = compare(cp, photo)
    result["manager_tip"] = manager_tip(result) if use_llm else ""
    return (cp["id"], when.isoformat(), source, json.dumps(result, ensure_ascii=False),
            jpeg(photo, (2048, 2048)), jpeg(photo, (400, 270)))


INSERT = """INSERT INTO records (project, point_id, created, source, assessment, photo, thumb)
            VALUES (?, ?, ?, ?, ?, ?, ?)"""


def initialize():
    files = [p[k] for p in CHECKPOINTS for k in ("ref_file", "ok_file")]
    if any(not (SAMPLE_DIR / f).is_file() for f in files + [b["filename"] for b in BAD.values()]):
        generate_all()
    DB.parent.mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS records (
              id INTEGER PRIMARY KEY, project TEXT NOT NULL, point_id TEXT NOT NULL,
              created TEXT NOT NULL, source TEXT NOT NULL, assessment TEXT NOT NULL,
              photo BLOB NOT NULL, thumb BLOB NOT NULL
            );
            CREATE INDEX IF NOT EXISTS by_point ON records(project, point_id, id DESC);
        """)
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY)")
        if db.execute("SELECT 1 FROM migrations WHERE name='four_view2'").fetchone():
            return
        db.execute("INSERT INTO migrations VALUES ('four_view2')")
        seeds = db.execute("SELECT id, point_id, created, source FROM records WHERE project='demo' ORDER BY id LIMIT 8").fetchall()
        order = ("P10", "P07", "P06", "P08", "P03", "P05", "P02", "P01")
        if seeds and (tuple(r["point_id"] for r in seeds) != order or any(r["source"] != "模拟照" for r in seeds)):
            return
        # Independent showcase, assessed by the same code as an uploaded photo.
        for idx, pid in enumerate(order):
            cp = POINTS[pid]
            file = BAD[pid]["filename"] if pid in ("P02", "P08") else cp["ok_file"]
            data = prepare(cp, (SAMPLE_DIR / file).read_bytes(), "模拟照",
                           now() - timedelta(minutes=86 - 11*idx))
            if seeds:
                db.execute("UPDATE records SET assessment=?,photo=?,thumb=? WHERE id=? AND project='demo'",
                           (*data[3:], seeds[idx]["id"]))
            else:
                db.execute(INSERT, ("demo", *data))


@asynccontextmanager
async def lifespan(_app):
    initialize()
    yield


app = FastAPI(title="蜂鸟创意 · 施工验收", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
app.mount("/samples", StaticFiles(directory=SAMPLE_DIR), name="samples")


@app.middleware("http")
async def privacy(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; connect-src 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/health")
def health():
    with database() as db:
        db.execute("SELECT id FROM records LIMIT 1")
    return {"status": "ok", "order": 28, "points": len(POINTS)}


def point_info(cp):
    pid = cp["id"]
    return {**{key: cp[key] for key in ("id", "name", "zone", "primary_color_name", "dimensions", "must_check")},
            "reference": "/samples/" + cp["ref_file"], "ok_sample": "/samples/" + cp["ok_file"],
            "bad_sample": "/samples/" + BAD[pid]["filename"], "bad_label": BAD[pid]["label"]}


def record_info(row, project):
    if row is None:
        return dict(record_id=None, status="missing", created=None, source=None, metrics=None,
                    photo=None, thumbnail=None, difference="尚未提交现场照", suggestion="请到对应点位拍照打卡。", manager_tip="")
    url = f"/api/photos/{row['id']}?project={project}"
    return dict(record_id=row["id"], created=row["created"], source=row["source"],
                photo=url, thumbnail=url + "&size=thumb", **json.loads(row["assessment"]))


COLUMNS = "id, point_id, created, source, assessment"


@app.get("/api/progress")
def progress(project: Project = "site"):
    with database() as db:
        latest = {r["point_id"]: r for r in db.execute(
            f"""SELECT {COLUMNS} FROM records WHERE id IN
                (SELECT MAX(id) FROM records WHERE project=? GROUP BY point_id)""", (project,))}
    points = [{**point_info(cp), **record_info(latest.get(pid), project)} for pid, cp in POINTS.items()]
    counts = {key: sum(p["status"] == key for p in points) for key in LABELS}
    counts.update(total=len(points), completion_rate=round(100 * counts["completed"] / len(points)))
    return dict(project=project, project_name=PROJECTS[project], notice=NOTICE, summary=counts,
                points=points, as_of=now().isoformat(), version=max([r["id"] for r in latest.values()], default=0))


@app.get("/api/history")
def history(project: Project = "site", point_id: str | None = None, before: int | None = None,
            limit: int = Query(30, ge=1, le=100)):
    if point_id is not None and point_id not in POINTS:
        raise HTTPException(404, "未找到该点位")
    with database() as db:
        rows = db.execute(f"""SELECT {COLUMNS} FROM records WHERE project=?
            AND (? IS NULL OR point_id=?) AND (? IS NULL OR id<?) ORDER BY id DESC LIMIT ?""",
            (project, point_id, point_id, before, before, limit+1)).fetchall()
    return dict(items=[{**point_info(POINTS[r["point_id"]]), **record_info(r, project)}
                       for r in rows[:limit]], has_more=len(rows) > limit)


@app.get("/api/photos/{record_id}")
def get_photo(record_id: int, project: Project = "site", size: Literal["full", "thumb"] = "full"):
    key = "photo" if size == "full" else "thumb"
    with database() as db:
        row = db.execute(f"SELECT {key} FROM records WHERE project=? AND id=?", (project, record_id)).fetchone()
    if row is None:
        raise HTTPException(404, "未找到该照片")
    return Response(row[0], media_type="image/jpeg")


@app.post("/api/checkin")
def checkin(point_id: str = Form(...), photo: UploadFile | None = File(None),
            sample: Literal["ok", "bad"] | None = Form(None), project: Project = "site"):
    if point_id not in POINTS:
        raise HTTPException(404, "点位编号必须是 P01 至 P10")
    cp = POINTS[point_id]
    if (sample is None) == (photo is None):
        raise HTTPException(422, "请提交一张照片或选择一种模拟照")
    if sample:
        file = cp["ok_file"] if sample == "ok" else BAD[point_id]["filename"]
        raw = (SAMPLE_DIR / file).read_bytes()
    else:
        raw = photo.file.read(LIMIT + 1)
    values = prepare(cp, raw, "模拟照" if sample else "现场上传", now(), use_llm=True)
    with database() as db:
        rid = db.execute(INSERT, (project, *values)).lastrowid
        row = db.execute(f"SELECT {COLUMNS} FROM records WHERE id=?", (rid,)).fetchone()
    return {**point_info(cp), **record_info(row, project)}


def headline(data):
    s = data["summary"]
    return (f"完成率 {s['completion_rate']}%  ·  已完成 {s['completed']}/{s['total']}  ·  "
            f"明显不符 {s['mismatch']}  ·  未打卡 {s['missing']}")


@app.get("/api/report")
def report(project: Project = "site"):
    d = progress(project)
    lines = [f"【SAIG 会场搭建 · {d['project_name']}】{d['as_of'][:16].replace('T',' ')}", headline(d)]
    for p in d["points"]:
        if p["status"] == "mismatch":
            lines.append(f"需整改 {p['id']} {p['name']}｜{p['difference']}。{p['suggestion']}")
    pending = [p["id"] + " " + p["name"] for p in d["points"] if p["status"] == "missing"]
    if pending:
        lines.append("待打卡  " + "、".join(pending))
    simulated = [p["id"] for p in d["points"] if p["source"] == "模拟照"]
    if simulated:
        lines.append("含模拟照  " + "、".join(simulated))
    return {"text": "\n".join([*lines, NOTICE])}


def thumbnail_url(record_id, project):
    with database() as db:
        thumb = db.execute("SELECT thumb FROM records WHERE id=? AND project=?", (record_id, project)).fetchone()[0]
    return "data:image/jpeg;base64," + base64.b64encode(thumb).decode("ascii")


@app.get("/api/export/{fmt}")
def export(fmt: Literal["html", "csv"], project: Project = "site"):
    d = progress(project)
    filename = f"SAIG-28-{project}-{now():%Y%m%d-%H%M%S}.{fmt}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    title = f"SAIG 会场搭建验收进度单 · {d['project_name']} · {d['as_of'][:19].replace('T',' ')}"
    columns = ["编号", "施工点位", "区域", "状态", "打卡时间", "来源", "对照结果", "整改建议"]
    rows = [[p["id"], p["name"], p["zone"], LABELS[p["status"]],
             (p["created"] or "").replace("T", " ")[:19], p["source"] or "",
             p["difference"], p["suggestion"]] for p in d["points"]]
    if fmt == "csv":
        out = io.StringIO(newline="")
        writer = csv.writer(out)
        writer.writerow(columns + ["项目", "统计", "合规提醒"])
        for row in rows:
            writer.writerow(row + [title, headline(d), NOTICE])
        return Response(out.getvalue().encode("utf-8-sig"), headers=headers, media_type="text/csv")
    body = []
    for point, row in zip(d["points"], rows):
        picture = "—"
        if point["record_id"]:
            src = thumbnail_url(point["record_id"], project)
            picture = f'<img width="120" src="{src}" alt="{point["id"]} 现场缩略图">'
        cells = "".join(f"<td>{escape(t)}</td>" for t in row)
        body.append(f'<tr class="{point["status"]}">{cells}<td>{picture}</td></tr>')
    heads = "".join(f"<th>{t}</th>" for t in columns + ["现场照"])
    return HTMLResponse(f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>{title}</title>
    <style>body{{font:14px/1.6 system-ui;margin:2%}}aside{{color:#b91c1c;background:#fff1f0;padding:10px}}
    table{{width:100%;border-collapse:collapse}}td,th{{padding:8px;text-align:left;border:1px solid #ddd}}
    th{{background:#eee}}.mismatch td:nth-child(4){{color:#b91c1c}}.completed td:nth-child(4){{color:#047857}}
    tr{{break-inside:avoid}}@page{{size:A4 landscape;margin:8mm}}@media print{{body{{font-size:10px}}img{{width:76px}}}}
    </style><aside>{NOTICE}</aside><h2>{title}</h2><p>{headline(d)}</p><table><thead><tr>{heads}</tr></thead>
    <tbody>{''.join(body)}</tbody></table><p>按每个点位最近一次打卡统计。图像比对仅供复查，结构、用电及通道安全须现场确认。</p></html>""",
                        headers=headers)




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8028)
