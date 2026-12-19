"""Offline appearance retrieval on centered, single-subject crops."""
import io
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError

BASE = Path(__file__).resolve().parent
DATA = BASE / "sample_captures"
DB_PATH = BASE / "data" / "cross_cam.db"
ORDER_CODE = "order_07"
_sqlite3 = __import__("sqlite3")
_hashlib = __import__("hashlib")
_mimetypes = __import__("mimetypes")
_datetime = __import__("datetime")
_threading = __import__("threading")
_TZ_CN = _datetime.timezone(_datetime.timedelta(hours=8))
_DB_LOCK = _threading.Lock()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
REGIONS = [(135,105,265,195), (140,200,260,270), (169,112,231,182), (55,100,345,275)]
WEIGHTS = [.27,.19,.33,.21]
LIMIT = 5 * 1024 * 1024


REAL = BASE / "real_demo"
# Simulated arrival and departure times, in seconds after 17:00.
SCENES = [
    ("plaza.png", "巴公房子广场", 730, 748),
    ("07_cross_camera_track.png", "黎黄陂路中段", 942, 968),
    ("09_text_image_search.png", "鄱阳街口", 1155, 1167),
    ("river.png", "汉口江滩入口", 1502, 1534),
]


def foreground(image):
    """Find a central salient component at bounded resolution."""
    h,w = image.shape[:2]
    scale = min(1, 800/max(h,w))
    a = cv2.resize(image,(max(2,round(w*scale)),max(2,round(h*scale))))
    h,w = a.shape[:2]
    lab = cv2.cvtColor(a,cv2.COLOR_BGR2LAB).astype(np.float32)
    sat = cv2.cvtColor(a,cv2.COLOR_BGR2HSV)[:,:,1]
    contrast = np.linalg.norm(lab - np.median(lab[::6,::6],axis=(0,1)),axis=2)
    mask = ((sat>150) & (contrast>65)).astype(np.uint8)
    if mask.mean()<.002:
        mask = (contrast>max(26,np.percentile(contrast,77))).astype(np.uint8)
    closed = cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
    _,_,stats,centers = cv2.connectedComponentsWithStats(closed)
    candidates = []
    for (x,y,b,t,n),(cx,cy) in zip(stats[1:],centers[1:]):
        if n<max(12,h*w*.0006) or b>w*.94 or t>h*.96:
            continue
        priority = n*np.exp(-24*((cx/w-.5)**2+(cy/h-.54)**2))
        candidates.append((priority,int(x),int(y),int(b),int(t)))
    if not candidates:
        return a,np.ones((h,w),bool),w/h
    _,x,y,b,t = max(candidates)
    # Extend a salient upper patch to include subdued clothing or wheels.
    end = min(h,y+round(t*1.95))
    left,right = max(0,x-b//12),min(w,x+b+b//12)
    fg = (closed>0) | (lab[:,:,0]<70)
    return a[y:end,left:right],fg[y:end,left:right],b/max(1,end-y)


def features(image, street=False):
    crop,mask,ratio = foreground(image)
    if street:
        image = cv2.resize(crop,(160,240))
        mask = cv2.resize(mask.astype(np.uint8),(160,240),interpolation=cv2.INTER_NEAREST)>0
        # Allow a bright accessory to shift laterally in an oblique view.
        _,sat,val = cv2.split(cv2.cvtColor(image,cv2.COLOR_BGR2HSV))
        yy,xx = np.where((sat[28:115]>145)&(val[28:115]>205))
        cx,cy = (int(np.clip(np.median(xx),36,124)),int(np.median(yy))+28) if xx.size>200 else (80,76)
        boxes = [(8,30,152,99),(33,133,127,218),(cx-31,max(24,cy-29),cx+31,cy+29),(5,32,155,230)]
    else:
        image = cv2.resize(image,(400,320),interpolation=cv2.INTER_AREA)
        boxes = REGIONS
        mask = np.ones(image.shape[:2],bool)
    parts = []
    for j,(x,y,u,v) in enumerate(boxes):
        patch = image[y:v,x:u]
        keep = mask[y:v,x:u].copy()
        if j==0:
            if street:
                keep[:,max(0,cx-45-x):cx+45-x] = False
            else:
                keep[:,30:-30] = False
        if keep.sum()<12:
            keep[:] = True
        pixels = patch[keep].reshape(-1,1,3)
        h,s,b = cv2.split(cv2.cvtColor(pixels,cv2.COLOR_BGR2HSV))
        bins = np.where((s<50)|(b<64),24+b//64,((h.astype(int)+7)%180)//15+12*(s>135))
        hist = np.bincount(bins.ravel(),minlength=28)/bins.size
        palette = [dict(color="#%02x%02x%02x"%tuple(pixels[bins==i].mean(0).astype(int)[::-1]),
                        percent=round(hist[i]*100,1)) for i in np.argsort(hist)[::-1][:4] if hist[i]>.01]
        lab = cv2.cvtColor(pixels,cv2.COLOR_BGR2LAB)
        colors = np.concatenate([np.bincount(c.ravel()//32,minlength=8) for c in cv2.split(lab)])/(3*bins.size)
        gray = cv2.cvtColor(patch,cv2.COLOR_BGR2GRAY)
        mag,angle = cv2.cartToPolar(cv2.Sobel(gray,cv2.CV_32F,1,0),cv2.Sobel(gray,cv2.CV_32F,0,1),angleInDegrees=True)
        grad = np.bincount((angle[keep]%180//20).astype(int),weights=mag[keep],minlength=9)
        grad /= max(1,grad.sum())
        tiles = cv2.resize(patch,(8,8),interpolation=cv2.INTER_AREA)/255.
        parts.append((hist,tiles,palette,colors,grad,ratio))
    return parts


def compare(a,b):
    def overlap(k):
        return np.array([np.sqrt(x[k]*y[k]).sum() for x,y in zip(a,b)])
    hist = .7*overlap(0)+.3*overlap(3)
    spatial = np.array([1-np.abs(x[1]-y[1]).mean() for x,y in zip(a,b)])
    ratio = min(a[0][5],b[0][5])/max(a[0][5],b[0][5])
    scores = .60*hist+.22*spatial+.13*overlap(4)+.05*ratio
    return dict(score=round(float(scores@WEIGHTS)*100,2),
                regions=np.round(scores*100,1).tolist(),
                histogram=round(float(hist@WEIGHTS)*100,1),
                spatial=round(float(spatial@WEIGHTS)*100,1),
                palette=[x[2] for x in b])


def load(file):
    return cv2.imdecode(np.fromfile(DATA/file,dtype=np.uint8),cv2.IMREAD_COLOR)


INDEX = [(row,features(load(row["file"]))) for row in
         json.loads((DATA/"captures.json").read_text(encoding="utf8"))]
QUERIES = [f"query{i}.jpg" for i in range(3)]
PUBLIC = set(QUERIES+[r["file"] for r,_ in INDEX])


def street_index():
    result = []
    for i,(name,place,begin,end) in enumerate(SCENES,1):
        image = cv2.imdecode(np.fromfile(REAL/name,np.uint8),cv2.IMREAD_COLOR)
        row = dict(file=name,cam=f"CAM-0{i}",place=place,time=f"17:{begin//60:02}:{begin%60:02}",dwell=end-begin)
        result.append((row,features(image,True)))
    return result


STREET = street_index()

PACK = BASE / "verify_pack"

_DB_SCHEMA_SQL = """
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

CREATE TABLE IF NOT EXISTS trace_queries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query_mode TEXT NOT NULL,
    source_label TEXT NOT NULL DEFAULT '',
    appearance_json TEXT NOT NULL DEFAULT '[]',
    hit_cameras INTEGER NOT NULL DEFAULT 0,
    hit_frames INTEGER NOT NULL DEFAULT 0,
    max_similarity REAL NOT NULL DEFAULT 0.0,
    review_status TEXT NOT NULL DEFAULT 'pending_manual_review',
    elapsed_ms REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trace_queries_time ON trace_queries(created_at DESC);
"""


def _now_iso():
    return _datetime.datetime.now(_TZ_CN).isoformat(timespec="seconds")


def _sha256_file(fp):
    h = _hashlib.sha256()
    with fp.open("rb") as fh:
        for chunk in iter(lambda: fh.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()


def _db_connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = _sqlite3.connect(str(DB_PATH), timeout=10.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def _init_db():
    ts = _now_iso()
    items = []
    for row, _ in INDEX:
        fp = DATA / row["file"]
        if fp.is_file():
            items.append((fp, "cross_cam_frame", dict(cam=row["cam"], place=row["place"], time=row["time"], dwell=row["dwell"])))
    for qname in QUERIES:
        fp = DATA / qname
        if fp.is_file():
            items.append((fp, "sample_query", {}))
    if (DATA / "captures.json").is_file():
        items.append((DATA / "captures.json", "metadata", {}))
    for row, _ in STREET:
        fp = REAL / row["file"]
        if fp.is_file():
            items.append((fp, "real_demo", dict(cam=row["cam"], place=row["place"], time=row["time"], dwell=row["dwell"])))
    if PACK.is_dir():
        for fp in sorted(PACK.iterdir()):
            if fp.is_file() and fp.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".json"}:
                items.append((fp, "verify_pack", {}))
    with _DB_LOCK:
        conn = _db_connect()
        try:
            conn.executescript(_DB_SCHEMA_SQL)
            existing = {
                r[0]: (r[1], r[2])
                for r in conn.execute("SELECT rel_path, size_bytes, sha256 FROM file_assets").fetchall()
            }
            rows = []
            for fp, cat, meta in items:
                rel = fp.resolve().relative_to(BASE.resolve()).as_posix()
                size_bytes = int(fp.stat().st_size)
                prev = existing.get(rel)
                if prev and prev[0] == size_bytes and prev[1]:
                    digest = prev[1]
                else:
                    digest = _sha256_file(fp) if size_bytes <= 64 * 1024 * 1024 else ""
                mime = _mimetypes.guess_type(fp.name)[0] or "application/octet-stream"
                rows.append((
                    ORDER_CODE, cat, fp.name, rel, digest, size_bytes, mime,
                    json.dumps(meta, ensure_ascii=False), ts, ts,
                ))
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
                        meta_json=CASE WHEN excluded.meta_json != '{}' THEN excluded.meta_json ELSE file_assets.meta_json END,
                        updated_at=excluded.updated_at
                    """,
                    rows,
                )
            if conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0] == 0:
                conn.execute(
                    """
                    INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        ORDER_CODE,
                        "startup_init",
                        f"初始化跨镜外观检索数据库并索引 {len(rows)} 个公开帧与验真素材",
                        json.dumps({"indexed_assets": len(rows), "biometric_storage": False}, ensure_ascii=False),
                        ts,
                    ),
                )
            conn.commit()
        finally:
            conn.close()


def _record_trace_query(mode, source_label, res):
    ts = _now_iso()
    matches = res.get("matches") or []
    hit_cams = len({m.get("cam") for m in matches if m.get("cam")})
    hit_frames = len(matches)
    max_sim = round(max((float(m.get("score", 0.0)) for m in matches), default=0.0), 2)
    review_status = "pending_manual_review" if hit_frames > 0 else "no_match"
    palette = res.get("palette") or []
    region_names = ("upper", "lower", "accessory", "overall")
    appearance = [
        {"region": region_names[idx] if idx < len(region_names) else f"part_{idx}", "colors": part[:2]}
        for idx, part in enumerate(palette)
    ]
    elapsed_ms = float(res.get("ms", 0.0))
    with _DB_LOCK:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO trace_queries
                    (query_mode, source_label, appearance_json, hit_cameras, hit_frames,
                     max_similarity, review_status, elapsed_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(mode), str(source_label)[:120],
                    json.dumps(appearance, ensure_ascii=False),
                    hit_cams, hit_frames, max_sim, review_status, elapsed_ms, ts,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ORDER_CODE,
                    "trace_query",
                    f"外观跨镜检索({mode})：命中 {hit_cams} 个点位 / {hit_frames} 帧，最高相似度 {max_sim}%",
                    json.dumps(
                        {
                            "query_mode": mode,
                            "source_label": str(source_label)[:120],
                            "hit_cameras": hit_cams,
                            "hit_frames": hit_frames,
                            "max_similarity": max_sim,
                            "review_status": review_status,
                        },
                        ensure_ascii=False,
                    ),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


_init_db()


def result(query,rows,start,count,candidates=None):
    ranked = sorted(candidates if candidates is not None else rows,key=lambda r:-r["score"])
    return dict(matches=sorted(rows,key=lambda r:r["time"]),ranking=ranked,
                palette=[x[2] for x in query],count=count,
                ms=round((perf_counter()-start)*1000,2))


@app.get("/api/real-demo")
def real_demo():
    start = perf_counter()
    query = STREET[0][1]
    res = result(query,[{**row,**compare(query,d)} for row,d in STREET],start,len(STREET))
    _record_trace_query("real_demo", SCENES[0][0], res)
    return res


@app.get("/api/real-images/{name}")
def real_image(name:str):
    if name not in {s[0] for s in SCENES}:
        raise HTTPException(404)
    return FileResponse(REAL/name)


def search(image,start,uploaded=False):
    query = features(image)
    best = {}
    for row,descriptor in INDEX:
        match = compare(query,descriptor)
        if match["score"] >= 75 and match["score"] > best.get(row["cam"],{}).get("score",0):
            best[row["cam"]] = {**row,**match}
    if uploaded:
        street_query = features(image,True)
        candidates = [{**r,**compare(street_query,d)} for r,d in STREET]
        if not best or max(r["score"] for r in candidates)>max(r["score"] for r in best.values()):
            return result(street_query,[r for r in candidates if r["score"]>=75],start,len(STREET),candidates)
    return result(query,list(best.values()),start,len(INDEX))


@app.middleware("http")
async def local_only(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return FileResponse(BASE/"static"/"index.html")


@app.get("/favicon.ico")
def favicon():
    return FileResponse(BASE/"static"/"icon.png")


@app.get("/api/health")
def health():
    return {"status":"ok","captures":len(INDEX),"cameras":len({r["cam"] for r,_ in INDEX})}


@app.get("/images/{file}")
def photo(file:str):
    if file not in PUBLIC:
        raise HTTPException(404)
    return FileResponse(DATA/file)


@app.get("/api/verify-pack")
def verify_pack():
    items = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    return [{**item, "url": "/api/verify-pack/" + item["file"]} for item in items]


@app.get("/api/verify-pack/{name}")
def verify_image(name: str):
    if name not in {item["file"] for item in verify_pack()} or not (PACK / name).is_file():
        raise HTTPException(404)
    return FileResponse(PACK / name)


@app.get("/api/demo/{case}")
def demo(case:int):
    if case not in range(len(QUERIES)):
        raise HTTPException(404)
    start = perf_counter()
    res = search(load(QUERIES[case]),start)
    _record_trace_query("demo", QUERIES[case], res)
    return res


@app.post("/api/search")
async def upload(request:Request):
    start = perf_counter()
    data = bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>LIMIT:
            raise HTTPException(413,"文件超过 5 MB")
        data.extend(chunk)
    try:
        with Image.open(io.BytesIO(data),formats=["JPEG","PNG","WEBP","BMP"]) as im:
            if im.width*im.height>12000000:
                raise HTTPException(413,"图片超过 1200 万像素")
            image = cv2.cvtColor(np.asarray(im.convert("RGB")),cv2.COLOR_RGB2BGR)
    except (OSError,ValueError,UnidentifiedImageError,Image.DecompressionBombError):
        raise HTTPException(400,"请使用有效的 JPG、PNG、WebP 或 BMP 图片")
    res = search(image,start,True)
    _record_trace_query("upload", "uploaded_crop", res)
    return res


if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8007)

# --- Universal T01 Offline Video Dynamic Tracking Module ---
_vid_sys = __import__("sys")
_vid_root = str(BASE.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
_vid_core = __import__("shared.t01_video_core", fromlist=["mount_video_routes"])
_vid_core.mount_video_routes(app, "trace", BASE / "data" / "video_jobs.db")
