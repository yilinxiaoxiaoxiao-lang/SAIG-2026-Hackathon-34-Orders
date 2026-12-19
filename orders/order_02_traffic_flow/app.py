import os
os.environ.setdefault('OPENCV_IO_MAX_IMAGE_PIXELS','16000000')
import sys
import hashlib
import json
import mimetypes
import re
import math
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

from io import BytesIO
from PIL import Image
import cv2 as cv
import numpy as np
from fastapi import Response, FastAPI, HTTPException, UploadFile, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]/'shared'))
import t01_vision_core as vision

REAL = ROOT/'real_samples'
VERIFY = ROOT/'verify_pack'
SAMPLES = ROOT/'sample_images'
KINDS = {0:'行人', 1:'非机动车', 3:'非机动车', 2:'机动车', 5:'机动车', 7:'机动车'}
SIZE = (1000,600)
DATA = ROOT/'data'
DB_PATH = ROOT/'data'/'traffic_flow.db'
ORDER_CODE = 'order_02'
TZ_CN = timezone(timedelta(hours=8))
DEFAULT = [[.24,245/600],[.76,245/600],[.76,465/600],[.24,465/600]]
lock = Lock()
db_lock = Lock()
app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/samples', StaticFiles(directory=SAMPLES),name='samples')

DB_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS file_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    filename TEXT NOT NULL,
    rel_path TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL DEFAULT '',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
    meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_file_assets_order_cat ON file_assets(order_code, category);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code TEXT NOT NULL,
    event_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_events_order_time ON audit_events(order_code, created_at DESC);

CREATE TABLE IF NOT EXISTS analysis_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analyzed_at TEXT NOT NULL,
    mode TEXT NOT NULL,
    engine TEXT NOT NULL,
    source_filename TEXT NOT NULL DEFAULT '',
    has_previous INTEGER NOT NULL DEFAULT 0,
    vehicle_count INTEGER NOT NULL DEFAULT 0,
    motor_count INTEGER NOT NULL DEFAULT 0,
    bike_count INTEGER NOT NULL DEFAULT 0,
    pedestrian_count INTEGER NOT NULL DEFAULT 0,
    pending_review_count INTEGER NOT NULL DEFAULT 0,
    risk_reasons_json TEXT NOT NULL DEFAULT '[]',
    elapsed_ms REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analysis_records_time ON analysis_records(created_at DESC);

CREATE TABLE IF NOT EXISTS manual_reviews (
    id TEXT PRIMARY KEY,
    decision TEXT NOT NULL,
    reasons_json TEXT NOT NULL,
    box_json TEXT NOT NULL,
    reviewed_at INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _now_iso():
    return datetime.now(TZ_CN).isoformat(timespec='seconds')


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fh:
        for chunk in iter(lambda: fh.read(131072), b''):
            h.update(chunk)
    return h.hexdigest()


def _db_connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10.0, check_same_thread=False)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA synchronous=NORMAL;')
    conn.execute('PRAGMA busy_timeout=5000;')
    conn.execute('PRAGMA foreign_keys=ON;')
    return conn


def _init_db():
    asset_exts = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.json'}
    ts = _now_iso()
    targets = [
        (SAMPLES, 'sample_image'),
        (VERIFY, 'verify_pack'),
        (REAL, 'real_sample'),
        (ROOT / 'data' / 'zone.json', 'config'),
    ]
    with db_lock:
        conn = _db_connect()
        try:
            conn.executescript(DB_SCHEMA_SQL)
            existing = {
                row[0]: (row[1], row[2])
                for row in conn.execute('SELECT rel_path, size_bytes, sha256 FROM file_assets').fetchall()
            }
            rows = []
            for target, category in targets:
                if target.is_file():
                    files = [target]
                elif target.is_dir():
                    files = sorted(
                        f for f in target.rglob('*')
                        if f.is_file() and f.suffix.lower() in asset_exts
                    )
                else:
                    continue
                for fp in files:
                    rel = fp.resolve().relative_to(ROOT.resolve()).as_posix()
                    cat = 'sample_previous' if (category == 'sample_image' and 'previous' in fp.parts) else category
                    size_bytes = int(fp.stat().st_size)
                    prev = existing.get(rel)
                    if prev and prev[0] == size_bytes and prev[1]:
                        digest = prev[1]
                    else:
                        digest = _sha256_file(fp) if size_bytes <= 64 * 1024 * 1024 else ''
                    mime = mimetypes.guess_type(fp.name)[0] or 'application/octet-stream'
                    rows.append((ORDER_CODE, cat, fp.name, rel, digest, size_bytes, mime, '{}', ts, ts))
            if rows:
                conn.executemany(
                    """
                    INSERT INTO file_assets
                        (order_code, category, filename, rel_path, sha256, size_bytes, mime_type, meta_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(rel_path) DO UPDATE SET
                        category=excluded.category,
                        filename=excluded.filename,
                        sha256=CASE WHEN excluded.sha256 != '' THEN excluded.sha256 ELSE file_assets.sha256 END,
                        size_bytes=excluded.size_bytes,
                        mime_type=excluded.mime_type,
                        updated_at=excluded.updated_at
                    """,
                    rows,
                )
            reviews_file = ROOT / 'data' / 'reviews.json'
            if reviews_file.is_file():
                try:
                    hist_reviews = json.loads(reviews_file.read_text('utf8'))
                    for rec in hist_reviews:
                        if isinstance(rec, dict) and rec.get('id'):
                            conn.execute(
                                """
                                INSERT OR IGNORE INTO manual_reviews
                                    (id, decision, reasons_json, box_json, reviewed_at, created_at)
                                VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    str(rec['id']),
                                    str(rec.get('decision', '')),
                                    json.dumps(rec.get('reasons', []), ensure_ascii=False),
                                    json.dumps(rec.get('box', []), ensure_ascii=False),
                                    int(rec.get('at', 0)),
                                    ts,
                                ),
                            )
                except Exception:
                    pass
            if conn.execute('SELECT COUNT(*) FROM audit_events').fetchone()[0] == 0:
                conn.execute(
                    """
                    INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        ORDER_CODE,
                        'startup_init',
                        f'初始化交通流数据库并索引 {len(rows)} 个本地资产文件',
                        json.dumps({'indexed_assets': len(rows)}, ensure_ascii=False),
                        ts,
                    ),
                )
            conn.commit()
        finally:
            conn.close()


def _record_analysis(res, *, photo: bool, engine: str, source_filename: str, has_previous: bool):
    ts = _now_iso()
    counts = res.get('counts', {})
    if photo:
        motor_cnt = int(counts.get('机动车', 0))
        bike_cnt = int(counts.get('非机动车', 0))
        ped_cnt = int(counts.get('行人', 0))
        mode = 'photo'
    else:
        motor_cnt = int(counts.get('motor', 0))
        bike_cnt = int(counts.get('bike', 0))
        ped_cnt = int(counts.get('person', 0))
        mode = 'diagram'
    vehicle_cnt = motor_cnt + bike_cnt
    objects = res.get('objects', [])
    pending_cnt = sum(1 for o in objects if o.get('reasons'))
    reasons = sorted({r for o in objects for r in o.get('reasons', [])})
    safe_name = Path(source_filename or 'upload').name[:120]
    elapsed_ms = float(res.get('ms', 0.0))
    with db_lock:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO analysis_records
                    (analyzed_at, mode, engine, source_filename, has_previous,
                     vehicle_count, motor_count, bike_count, pedestrian_count,
                     pending_review_count, risk_reasons_json, elapsed_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts, mode, engine, safe_name, int(bool(has_previous)),
                    vehicle_cnt, motor_cnt, bike_cnt, ped_cnt,
                    pending_cnt, json.dumps(reasons, ensure_ascii=False), elapsed_ms, ts,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ORDER_CODE,
                    'analyze',
                    f'{mode}/{engine} 研判完成：车辆 {vehicle_cnt}，行人 {ped_cnt}，待复核 {pending_cnt}',
                    json.dumps(
                        {
                            'mode': mode,
                            'engine': engine,
                            'source_filename': safe_name,
                            'vehicle_count': vehicle_cnt,
                            'pedestrian_count': ped_cnt,
                            'pending_review_count': pending_cnt,
                            'reasons': reasons,
                        },
                        ensure_ascii=False,
                    ),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _record_review(record: dict):
    ts = _now_iso()
    with db_lock:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO manual_reviews
                    (id, decision, reasons_json, box_json, reviewed_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(record['id']),
                    str(record['decision']),
                    json.dumps(record['reasons'], ensure_ascii=False),
                    json.dumps(record['box'], ensure_ascii=False),
                    int(record['at']),
                    ts,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ORDER_CODE,
                    'manual_review',
                    f'人工复核记录：{record["decision"]}',
                    json.dumps({'id': record['id'], 'decision': record['decision'], 'reasons': record['reasons']}, ensure_ascii=False),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _record_zone_update(points):
    ts = _now_iso()
    with db_lock:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ORDER_CODE,
                    'zone_update',
                    f'更新禁行区多边形（{len(points)} 个顶点）',
                    json.dumps({'vertices': len(points)}, ensure_ascii=False),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


_init_db()


@app.get('/api/verify-pack')
def verify_pack():
    items = json.loads((VERIFY/'manifest.json').read_text('utf-8-sig'))
    return [dict(item, url='/api/verify-pack/'+item['file']) for item in items]


@app.get('/api/verify-pack/{name}')
def verify_image(name: str):
    if not re.fullmatch(r'(?:0[1-9]|10)_(?:pos|neg)\.jpg', name) or not any(
        item['file'] == name for item in verify_pack()
    ):
        raise HTTPException(404, '未知验真样本')
    path = VERIFY/name
    if path.is_symlink() or not path.is_file():
        raise HTTPException(404, '样本不存在')
    return FileResponse(path, media_type='image/jpeg')


def read(name,default):
    path = DATA/name
    return json.loads(path.read_text('utf8')) if path.exists() else default


def save(name,obj):
    DATA.mkdir(exist_ok=True)
    tmp = DATA/(name+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8')
    tmp.replace(DATA/name)


@app.get('/')
def home():
    return FileResponse(ROOT/'static/index.html')


@app.get('/api/health')
def health():
    return {'status':'ok','offline':True}


@app.get('/api/real-samples/{name}')
def real_sample(name:str):
    if name not in ('real_01.png','real_02.png'):
        raise HTTPException(404,'没有该样本')
    return FileResponse(REAL/name,media_type='image/png')


@app.get('/api/review-counts')
def review_counts():
    with lock:
        items=read('reviews.json',[])
    return {d:sum(item['decision']==d for item in items) for d in ('确认风险','排除误报')}


@app.get('/api/zone')
def zone():
    return {'points':read('zone.json',DEFAULT),'default':DEFAULT}


class Region(BaseModel):
    points: list[tuple[float,float]] = Field(min_length=3,max_length=64)


@app.post('/api/zone')
def update(region:Region):
    p = np.array(region.points,np.float32)
    if not ((p>=0)&(p<=1)).all() or cv.contourArea(p)<.0001 or len(set(region.points))!=len(p):
        raise HTTPException(422,'区域无效，请重新绘制')
    def side(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    edges=list(zip(region.points,region.points[1:]+region.points[:1]))
    for i,(a,b) in enumerate(edges):
        for c,d in edges[i+2:]:
            if a==d or any(max(a[k],b[k])<min(c[k],d[k]) or max(c[k],d[k])<min(a[k],b[k]) for k in (0,1)):
                continue
            if side(a,b,c)*side(a,b,d)<=0 and side(c,d,a)*side(c,d,b)<=0:
                raise HTTPException(422,'边界相交，请重新绘制')
    with lock:
        save('zone.json',region.points)
    _record_zone_update(region.points)
    return zone()


def is_photo(im):
    # The overhead illustrations have two broad, uniform road and paving bands.
    # JPEG noise and bright paint can defeat the shared texture test alone.
    realistic=vision.is_realistic_photo(im)
    gray=cv.resize(cv.cvtColor(im,cv.COLOR_BGR2GRAY),(160,90),interpolation=cv.INTER_AREA)
    road=gray[:32]
    paving=gray[38:68]
    a,b=np.median(road),np.median(paving)
    tolerance=5 if realistic else 9
    diagram=(55<a<85 and 1.85*a<b<2.25*a and
             np.mean(abs(road-a)<tolerance)>.45 and np.mean(abs(paving-b)<tolerance)>.45)
    return not diagram


def detect(im, *, photo=None):
    if photo is None:
        photo=is_photo(im)
    if photo:
        result=vision.detect_objects(im,model='yolov8s.onnx',conf=.22,classes=set(KINDS))
        h,w=im.shape[:2]
        sx,sy=SIZE[0]/w,SIZE[1]/h
        objects=[]
        for d in result['detections']:
            box=[round(v*k) for v,k in zip(d['bbox'],(sx,sy,sx,sy))]
            x,y=d['center']
            objects.append(dict(kind=KINDS[d['class_id']],box=box,center=[x*sx,y*sy]))
        return objects

    im=cv.resize(im,SIZE)
    hsv=cv.cvtColor(im,cv.COLOR_BGR2HSV)
    mask=cv.inRange(hsv,(0,112,93),(180,255,255))
    mask=cv.morphologyEx(mask,cv.MORPH_OPEN,np.ones((3,3),np.uint8))
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,17),np.uint8))
    for k in (5,9):
        mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(k,k)))
    objects=[]
    for contour in cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv.boundingRect(contour)
        area=cv.contourArea(contour)
        fill=area/(w*h)
        if area<155 or fill<.22 or max(w,h)>185 or min(w,h)<10:
            continue
        ratio=max(w,h)/min(w,h)
        if max(w,h)>=70 and fill>.56 and ratio>1.35:
            kind='motor'
        elif ratio>1.65 and max(w,h)>=36:
            kind='bike'
        elif max(w,h)<=44 and fill>.43:
            kind='person'
        else:
            continue
        objects.append(dict(kind=kind,box=[x,y,x+w,y+h],center=[x+w/2,y+h/2]))
    return objects


def analyze(image,previous=None,dt=.5,mpp=.05,response=None):
    start=time.perf_counter()
    height,width=image.shape[:2]
    size=SIZE
    photo=is_photo(image)
    kinds=('机动车','非机动车','行人') if photo else ('motor','bike','person')
    if response is not None:
        response.headers['X-Engine']=('YOLOv8s' if (vision.MODEL_DIR/'yolov8s.onnx').is_file() else 'YOLO11n') if photo else 'OpenCV'
    targets=detect(image,photo=photo)
    old={k:[] for k in kinds[:2]}
    if previous is not None and is_photo(previous)==photo:
        for obj in detect(previous,photo=photo):
            if obj['kind'] in old:
                old[obj['kind']].append(obj['center'])
    points=zone()['points']
    polygon=(np.array(points,np.float32)*size).astype(np.float32)
    people=[o['center'] for o in targets if o['kind']==kinds[2]]
    for o in targets:
        c=o['center']
        reasons=[]
        o.update(reasons=reasons,speed=None,nearby=0)
        if o['kind']!=kinds[2] and cv.pointPolygonTest(polygon,c,False)>=0:
            reasons.append('车辆进入禁行区')
        if o['kind']==kinds[1] or (photo and o['kind']==kinds[0]):
            candidates=old[o['kind']]
            near=sum(math.dist(c,p)<=145 for p in people)
            o['nearby']=near
            choices=sorted((math.dist(c,p),p) for p in candidates)
            if choices and choices[0][0]<=110 and (len(choices)==1 or choices[1][0]-choices[0][0]>15):
                p=choices[0][1]
                candidates.remove(p)
                o['speed']=round(math.hypot((c[0]-p[0])*width/1000,(c[1]-p[1])*height/600)*mpp/dt*3.6,1)
            if near>=3:
                reasons.append('密集人车交汇')
            if near and (o['speed'] or 0)>=15:
                reasons.append('高速穿行风险')
    return dict(objects=targets,points=points,counts={k:sum(o['kind']==k for o in targets) for k in kinds},
                ms=round((time.perf_counter()-start)*1000,2))


def decode(raw):
    if not raw or len(raw)>10000000:
        raise HTTPException(400,'请使用 10 MB 以内的 JPEG、PNG、WebP 或 BMP')
    try:
        if raw.startswith((b"BM", b"RIFF")):
            with Image.open(BytesIO(raw), formats=["WEBP", "BMP"]) as src:
                if src.width * src.height > 16_000_000:
                    raise ValueError
                im = cv.cvtColor(np.asarray(src.convert("RGB")), cv.COLOR_RGB2BGR)
        elif raw.startswith((b"\xff\xd8", b"\x89PNG")):
            im = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
        else:
            im = None
    except (cv.error, OSError, ValueError, Image.DecompressionBombError):
        im=None
    if im is None:
        raise HTTPException(400,'图片无效或超过 1600 万像素')
    return im


@app.post('/api/analyze')
def process(response:Response,image:UploadFile,previous:UploadFile|None=None,dt:float=Form(.5,gt=0,le=60),mpp:float=Form(.05,gt=0,le=10)):
    im=decode(image.file.read(10000001))
    prev=decode(previous.file.read(10000001)) if previous else None
    if prev is not None and im.shape!=prev.shape:
        raise HTTPException(400,'两帧尺寸须一致')
    res=analyze(im,prev,dt,mpp,response)
    engine=response.headers.get('X-Engine','OpenCV')
    _record_analysis(res,photo=(engine!='OpenCV'),engine=engine,source_filename=image.filename or 'upload',has_previous=(prev is not None))
    return res


class Review(BaseModel):
    decision: str = Field(pattern='^(确认风险|排除误报)$')
    reasons: list[str] = Field(min_length=1,max_length=3)
    box: list[int] = Field(min_length=4,max_length=4)


@app.post('/api/review')
def review(item:Review):
    if not set(item.reasons)<=set(['车辆进入禁行区','密集人车交汇','高速穿行风险']) or not all(0<=x<=1000 for x in item.box):
        raise HTTPException(422,'无效提示')
    record=dict(item.model_dump(),at=int(time.time()),id=uuid.uuid4().hex)
    with lock:
        save('reviews.json',(read('reviews.json',[])+[record])[-500:])
    _record_review(record)
    return record


if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8002,access_log=False)

# --- Universal T01 Offline Video Dynamic Tracking Module ---
import sys as _vid_sys
from pathlib import Path as _VidPath
_vid_root = str(_VidPath(__file__).resolve().parent.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
from shared.t01_video_core import mount_video_routes as _mount_video_routes
_mount_video_routes(app, "traffic", _VidPath(__file__).resolve().parent / "data" / "video_jobs.db")
