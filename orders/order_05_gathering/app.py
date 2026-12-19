from generate_gathering_samples import ROOT, W, H, SCENES, frame, cv, np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, model_validator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from math import dist
import base64, hashlib, json, mimetypes, re, sqlite3, uvicorn

class Rules(BaseModel):
    enabled: bool=True
    zone: bool=True
    period: bool=False
    start: str=Field('09:00',pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    end: str=Field('11:00',pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    rect: tuple[float,float,float,float]=(.64,.26,.91,.67)

    @model_validator(mode='after')
    def check(self):
        x,y,u,v=self.rect
        if not (0<=x<u<=1 and 0<=y<v<=1):
            raise ValueError('invalid rectangle')
        return self

    def suppress(self,p,clock):
        if not self.enabled:
            return False
        a,b=self.start,self.end
        timed=a<=clock<b if a<b else clock>=a or clock<b
        x,y,u,v=self.rect
        return (self.period and timed) or (self.zone and x*W<=p[0]<=u*W and y*H<=p[1]<=v*H)

def markers(img):
    contours,_=cv.findContours(cv.inRange(img,(0,0,0),(48,44,38)),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
    return [(x+w//2,y+h//2) for x,y,w,h in map(cv.boundingRect,contours) if 10<=w<=19 and 10<=h<=19]

hog=cv.HOGDescriptor() if hasattr(cv,"HOGDescriptor") else None
if hog is not None:
    hog.setSVMDetector(cv.HOGDescriptor_getDefaultPeopleDetector())
def pedestrians(img):
    if hog is None:
        return []
    boxes,weights=hog.detectMultiScale(img,winStride=(8,8),padding=(8,8),scale=1.06)
    if not len(boxes):
        return []
    return [(int(x+w//2),int(y+h)) for x,y,w,h in boxes[cv.dnn.NMSBoxes(boxes,weights,0.2,0.4).flatten()]]

class Monitor:
    def __init__(self):
        self.hist=[]
        self.tracks=[]
        self.active=set()
        self.last={}
        self.confirm=0
        self.prev=None

    def step(self,t,points,rules,clock):
        timed=rules.enabled and rules.period and rules.model_copy(update={'zone':False}).suppress((0,0),clock)
        if self.prev!=timed or (self.hist and (t<=self.hist[-1][0] or t-self.hist[-1][0]>3)):
            self.__init__()
        self.prev=timed
        pts=[p for p in points if not rules.suppress(p,clock)]
        self.hist=[h for h in self.hist if t-h[0]<=10]
        self.hist.append((t,len(pts)))
        delta=len(pts)-min(n for _,n in self.hist)
        self.confirm=self.confirm+1 if delta>=6 and len(pts)>=8 else 0
        # Anonymous spatial anchors expire on departure. Each observation is used once.
        free=set(range(len(pts)))
        tracks=[]
        for anchor,since in self.tracks:
            j=min(free,key=lambda k:dist(anchor,pts[k]),default=None)
            if j is not None and dist(anchor,pts[j])<=24:
                tracks.append((anchor,since))
                free.remove(j)
        self.tracks=tracks+[(pts[j],t) for j in free]
        age=max((sorted((t-s for a,s in self.tracks if dist(a,p)<=140),reverse=True)[5]
                 for p in pts if sum(dist(a,p)<=140 for a,s in self.tracks)>=6),default=0)
        events=[]
        for kind,hit,clear in [('突增',self.confirm>=2,len(pts)<6),('滞留',age>=30,age<10)]:
            if clear:
                self.active.discard(kind)
            if hit and kind not in self.active:
                self.active.add(kind)
                if t-self.last.get(kind,-100)>=60:
                    events.append(kind)
                    self.last[kind]=t
        return dict(count=len(pts),total=len(points),delta=delta,age=int(age),events=events,timed=timed)

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
import os as _os_m5
_m5_hosts = ['*'] if _os_m5.environ.get('SAIG_BIND_ALL') == '1' else ['127.0.0.1','localhost','testserver']
app.add_middleware(TrustedHostMiddleware,allowed_hosts=_m5_hosts)
path=ROOT/'rules.json'
DB_PATH=ROOT/'data'/'gathering.db'
ORDER_CODE='order_05'
TZ_CN=timezone(timedelta(hours=8))
rules=Rules.model_validate_json(path.read_text()) if path.exists() else Rules()
lock=RLock()
db_lock=RLock()
sessions={}

DB_SCHEMA_SQL="""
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

CREATE TABLE IF NOT EXISTS rules_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enabled INTEGER NOT NULL,
    zone INTEGER NOT NULL,
    period INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    rect_json TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'api',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rules_history_time ON rules_history(created_at DESC);

CREATE TABLE IF NOT EXISTS gathering_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    scene TEXT NOT NULL,
    session_id TEXT NOT NULL DEFAULT '',
    event_kind TEXT NOT NULL,
    active_count INTEGER NOT NULL DEFAULT 0,
    total_count INTEGER NOT NULL DEFAULT 0,
    delta INTEGER NOT NULL DEFAULT 0,
    age_seconds INTEGER NOT NULL DEFAULT 0,
    max_cluster INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT '',
    clock_time TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_gathering_events_time ON gathering_events(created_at DESC);

CREATE TABLE IF NOT EXISTS photo_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_filename TEXT NOT NULL DEFAULT '',
    total_persons INTEGER NOT NULL DEFAULT 0,
    exempt_count INTEGER NOT NULL DEFAULT 0,
    active_count INTEGER NOT NULL DEFAULT 0,
    max_cluster INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    timed INTEGER NOT NULL DEFAULT 0,
    elapsed_ms REAL NOT NULL DEFAULT 0.0,
    clock_time TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_photo_analyses_time ON photo_analyses(created_at DESC);
"""


def _now_iso():
    return datetime.now(TZ_CN).isoformat(timespec='seconds')


def _sha256_file(fp: Path) -> str:
    h = hashlib.sha256()
    with fp.open('rb') as fh:
        for chunk in iter(lambda: fh.read(131072), b''):
            h.update(chunk)
    return h.hexdigest()


def _db_connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10.0, check_same_thread=False)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA synchronous=NORMAL;')
    conn.execute('PRAGMA busy_timeout=5000;')
    conn.execute('PRAGMA foreign_keys=ON;')
    return conn


def _init_db():
    asset_exts = {'.jpg', '.jpeg', '.png', '.webp', '.avi', '.json'}
    ts = _now_iso()
    targets = [
        (ROOT / 'real_samples', 'real_sample'),
        (ROOT / 'verify_pack', 'verify_pack'),
        (ROOT / 'samples', 'sample_video'),
        (ROOT / 'rules.json', 'config'),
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
                    size_bytes = int(fp.stat().st_size)
                    prev = existing.get(rel)
                    if prev and prev[0] == size_bytes and prev[1]:
                        digest = prev[1]
                    else:
                        digest = _sha256_file(fp) if size_bytes <= 64 * 1024 * 1024 else ''
                    mime = mimetypes.guess_type(fp.name)[0] or 'application/octet-stream'
                    rows.append((ORDER_CODE, category, fp.name, rel, digest, size_bytes, mime, '{}', ts, ts))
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
            if conn.execute('SELECT COUNT(*) FROM rules_history').fetchone()[0] == 0:
                conn.execute(
                    """
                    INSERT INTO rules_history
                        (enabled, zone, period, start_time, end_time, rect_json, source, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(rules.enabled), int(rules.zone), int(rules.period),
                        rules.start, rules.end, json.dumps(list(rules.rect)),
                        'startup_init', ts,
                    ),
                )
            if conn.execute('SELECT COUNT(*) FROM audit_events').fetchone()[0] == 0:
                conn.execute(
                    """
                    INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        ORDER_CODE,
                        'startup_init',
                        f'初始化异常聚集监测数据库并索引 {len(rows)} 个本地样本文件',
                        json.dumps({'indexed_assets': len(rows)}, ensure_ascii=False),
                        ts,
                    ),
                )
            conn.commit()
        finally:
            conn.close()


def _record_rules_change(data: Rules, source: str = 'api_config'):
    ts = _now_iso()
    with db_lock:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO rules_history
                    (enabled, zone, period, start_time, end_time, rect_json, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(data.enabled), int(data.zone), int(data.period),
                    data.start, data.end, json.dumps(list(data.rect)),
                    source, ts,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ORDER_CODE,
                    'rules_update',
                    f'更新豁免规则：enabled={data.enabled}, zone={data.zone}, period={data.period} ({data.start}-{data.end})',
                    data.model_dump_json(),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _record_frame_events(scene: str, session_id: str, result: dict, clock: str):
    events = result.get('events') or []
    if not events:
        return
    ts = _now_iso()
    with db_lock:
        conn = _db_connect()
        try:
            for kind in events:
                conn.execute(
                    """
                    INSERT INTO gathering_events
                        (source, scene, session_id, event_kind, active_count, total_count,
                         delta, age_seconds, max_cluster, status, clock_time, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        'frame', scene, session_id[:80], str(kind),
                        int(result.get('count', 0)), int(result.get('total', 0)),
                        int(result.get('delta', 0)), int(result.get('age', 0)),
                        0, str(kind), clock, ts,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        ORDER_CODE,
                        'gathering_alert',
                        f'视频流聚集提示 [{kind}]：场景={scene}，活跃人数={result.get("count", 0)}',
                        json.dumps(
                            {
                                'scene': scene,
                                'event_kind': kind,
                                'count': result.get('count', 0),
                                'total': result.get('total', 0),
                                'delta': result.get('delta', 0),
                                'age': result.get('age', 0),
                            },
                            ensure_ascii=False,
                        ),
                        ts,
                    ),
                )
            conn.commit()
        finally:
            conn.close()


def _record_photo_analysis(res: dict, source_filename: str = 'upload'):
    ts = _now_iso()
    safe_name = Path(source_filename or 'upload').name[:120]
    total_persons = int(res.get('total_persons', 0))
    exempt_count = int(res.get('exempt_count', 0))
    active_count = int(res.get('active_count', 0))
    max_cluster = int(res.get('max_cluster', 0))
    status = str(res.get('status', ''))
    timed = int(bool(res.get('timed', False)))
    elapsed_ms = float(res.get('ms', 0.0))
    clock_time = str(res.get('clock', ''))
    with db_lock:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO photo_analyses
                    (source_filename, total_persons, exempt_count, active_count,
                     max_cluster, status, timed, elapsed_ms, clock_time, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    safe_name, total_persons, exempt_count, active_count,
                    max_cluster, status, timed, elapsed_ms, clock_time, ts,
                ),
            )
            if not timed and max_cluster >= 6:
                conn.execute(
                    """
                    INSERT INTO gathering_events
                        (source, scene, session_id, event_kind, active_count, total_count,
                         delta, age_seconds, max_cluster, status, clock_time, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        'photo', safe_name, '', '聚集滞留提示',
                        active_count, total_persons, 0, 0,
                        max_cluster, status, clock_time, ts,
                    ),
                )
            conn.execute(
                """
                INSERT INTO audit_events (order_code, event_type, summary, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ORDER_CODE,
                    'photo_analyze',
                    f'静态图聚集研判：{status}（总人数 {total_persons}，豁免 {exempt_count}，最大簇 {max_cluster}）',
                    json.dumps(
                        {
                            'source_filename': safe_name,
                            'total_persons': total_persons,
                            'exempt_count': exempt_count,
                            'max_cluster': max_cluster,
                            'status': status,
                            'elapsed_ms': elapsed_ms,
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

@app.middleware('http')
async def protect(request:Request,call_next):
    if request.method=='POST' and not request.url.path.startswith('/api/video/') and request.headers.get('x-local')!='1':
        from fastapi.responses import Response
        return Response(status_code=403)
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    return response

@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')

@app.get('/api/health')
def health():
    return {'status':'ok','offline':True,'port':8005}

VERIFY_DIR = ROOT / 'verify_pack'

@app.get('/api/verify-pack')
def verify_pack():
    items = json.loads((VERIFY_DIR / 'manifest.json').read_text(encoding='utf-8-sig'))
    return [dict(item, url='/api/verify-pack/' + item['file']) for item in items
            if re.fullmatch(r'[0-9]{2}_(pos|neg)\.jpg', item['file'])]

@app.get('/api/verify-pack/{name}')
def verify_image(name: str):
    if name not in {item['file'] for item in verify_pack()}:
        raise HTTPException(404)
    image = VERIFY_DIR / name
    if not image.is_file() or image.resolve().parent != VERIFY_DIR.resolve():
        raise HTTPException(404)
    return FileResponse(image, media_type='image/jpeg')

@app.get('/api/config')
def config():
    return rules

@app.post('/api/config')
def save(data:Rules):
    global rules
    with lock:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(data.model_dump_json())
        tmp.replace(path)
        rules=data
        sessions.clear()
        _record_rules_change(data)
        return rules

@app.post('/api/frame')
async def analyze(request:Request,scene:str,t:int,session:str):
    raw=await request.body()
    if t<0 or len(raw)>3000000 or len(session)>80:
        raise HTTPException(400)
    with lock:
        if scene in SCENES:
            img=frame(scene,t%60)
            pts=markers(img)
        elif scene=='video' and raw:
            img=cv.imdecode(np.frombuffer(raw,np.uint8),cv.IMREAD_COLOR)
            if img is None or img.shape[:2]!=(H,W):
                raise HTTPException(400)
            pts=pedestrians(img)
        else:
            raise HTTPException(400)
        key=(session,scene)
        if key not in sessions and len(sessions)>=32:
            sessions.pop(next(iter(sessions)))
        now=datetime.now().strftime('%H:%M:%S')
        result=sessions.setdefault(key,Monitor()).step(t,pts,rules,now[:5])
        _record_frame_events(scene,session,result,now)
        for p in pts:
            color=(169,183,182) if rules.suppress(p,now[:5]) else (224,239,53)
            cv.circle(img,p,21,color,2,cv.LINE_AA)
        jpg=cv.imencode('.jpg',img,[cv.IMWRITE_JPEG_QUALITY,85])[1]
        return dict(**result,clock=now,image='data:image/jpeg;base64,'+base64.b64encode(jpg).decode(),rules=rules)

import sys
from time import perf_counter
from starlette.concurrency import run_in_threadpool

sys.path.insert(0, str(ROOT.parents[1] / 'shared'))
import t01_vision_core as vision

SAMPLES = {'real_gather.png': '广场围聚', 'real_crowd.png': '密集客流'}


@app.get('/api/real-samples')
def real_samples():
    return [{'name': name, 'title': title, 'url': '/api/real-samples/' + name}
            for name, title in SAMPLES.items()]


@app.get('/api/real-samples/{name}')
def sample(name: str):
    if name not in SAMPLES:
        raise HTTPException(404)
    return FileResponse(ROOT / 'real_samples' / name)


def components(people):
    """Connected components in the same reference plane as Monitor."""
    remaining = set(range(len(people)))
    groups = []
    while remaining:
        members = [remaining.pop()]
        for i in members:
            near = [j for j in remaining if dist(people[i]['point'], people[j]['point']) <= 140]
            remaining.difference_update(near)
            members.extend(near)
        boxes = [people[i]['bbox'] for i in members]
        bounds = [op(b[k] for b in boxes) for k, op in enumerate((min, min, max, max))]
        groups.append(dict(size=len(members), bbox=bounds))
    return sorted(groups, key=lambda g: -g['size'])


def dashed(img, box, color, thickness):
    x, y, u, v = map(round, box)
    step = thickness * 6
    for a in range(x, u, step):
        for b in (y, v):
            cv.line(img, (a,b), (min(a+step*2//3,u),b), color, thickness)
    for b in range(y, v, step):
        for a in (x, u):
            cv.line(img, (a,b), (a,min(b+step*2//3,v)), color, thickness)


def remove_tile_fragments(detections, w, h):
    """The shared NMS handles full boxes. Compare seam fragments within their crop."""
    if w < 640 or h < 360:
        return detections
    kept = []
    for person in sorted(detections, key=lambda p: p['width'] * p['height'], reverse=True):
        x, y, u, v = person['bbox']
        area = (u-x)*(v-y)
        if area <= 0:
            continue
        # Match the shared 2x2 crops, allowing small localization errors at the cut.
        left = abs(x - int(.42*w)) <= .006*w
        top = abs(y - int(.42*h)) <= .006*h
        right = abs(u - int(.58*w)) <= .006*w
        bottom = abs(v - int(.58*h)) <= .006*h
        if not (left or top or right or bottom):
            kept.append(person)
            continue
        for other in kept:
            a, b, c, d = other['bbox']
            if not ((left and a < x) or (top and b < y) or
                    (right and c > u) or (bottom and d > v)):
                continue
            a = max(a, x) if left else a
            b = max(b, y) if top else b
            c = min(c, u) if right else c
            d = min(d, v) if bottom else d
            overlap = max(0, min(u,c)-max(x,a)) * max(0, min(v,d)-max(y,b))
            union = area + (c-a)*(d-b) - overlap
            # A cropped limb can be much narrower than the full body.
            if overlap > 0 and (overlap >= .70 * union or overlap >= .98 * area):
                break
        else:
            kept.append(person)
    return sorted(kept, key=lambda p: p['confidence'], reverse=True)


def analyze_image(raw, policy):
    start = perf_counter()
    try:
        img = vision.decode_bgr(raw)
    except (ValueError, cv.error):
        raise HTTPException(400, '图片无法解码')
    h, w = img.shape[:2]
    if w*h > 24000000 or min(w,h) < 16 or max(w,h) > min(w,h)*100:
        raise HTTPException(400, '图片尺寸超出范围')
    result = vision.detect_crowd_tiled(img, model="yolo11n.onnx", conf=0.20, iou=0.45)
    result['detections'] = remove_tile_fragments(result['detections'], w, h)
    result['count'] = len(result['detections'])
    clock = datetime.now().strftime('%H:%M:%S')
    timed = policy.model_copy(update={'zone': False}).suppress((0,0), clock[:5])
    green = (135,235,66)
    line = max(1, round(w/850))
    if policy.enabled and policy.zone:
        x,y,u,v = policy.rect
        region = (round(x*w), round(y*h), round(u*w), round(v*h))
        roi = img[region[1]:region[3], region[0]:region[2]]
        if roi.size:
            yellow = (55, 198, 255)
            cv.addWeighted(roi, .84, np.full_like(roi, yellow), .16, 0, roi)
            dashed(img, region, yellow, line+1)
    active = []
    for person in result['detections']:
        x,y = person['center']
        point = (x*W/w, y*H/h)
        person['exempt'] = policy.suppress(point, clock[:5])
        box = person['bbox']
        if person['exempt']:
            dashed(img, box, green, line)
        else:
            active.append(dict(point=point, bbox=box))
            a,b,c,d = map(round, box)
            cv.rectangle(img,(a,b),(c,d),(238,211,34),line)
    groups = components(active)
    largest = groups[0]['size'] if groups else 0
    for group in groups:
        if group['size'] < 6:
            break
        x,y,u,v = map(round,group['bbox'])
        red = (68,68,239)
        cv.rectangle(img,(x,y),(u,v),red,line+2)
        label = 'CLUSTER  /  %02d' % group['size']
        (tw,th),base = cv.getTextSize(label,0,line*.37,2)
        top = max(0,y-th-base-12)
        cv.rectangle(img,(x,top),(x+tw+18,top+th+base+12),red,-1)
        cv.putText(img,label,(x+9,top+th+6),0,line*.37,(255,255,255),2,cv.LINE_AA)
    jpg = cv.imencode('.jpg',img,[cv.IMWRITE_JPEG_QUALITY,93])[1]
    preview = 'data:image/jpeg;base64,' + base64.b64encode(jpg).decode()
    status = '活动时段全画面豁免' if timed else ('疑似异常聚集滞留提示' if largest>=6 else '常规通行状态')
    return dict(**result, total_persons=result['count'], exempt_count=result['count']-len(active),
                active_count=len(active), clusters=groups, max_cluster=largest, status=status,
                timed=timed, rules=policy, clock=clock, image=preview,
                ms=round((perf_counter()-start)*1000,1))


@app.post('/api/analyze-photo')
async def photo(request: Request):
    source_filename = 'upload'
    if request.headers.get('content-type','').startswith('multipart/form-data'):
        async with request.form() as form:
            file = form.get('file') or form.get('image')
            if not hasattr(file, 'read'):
                raise HTTPException(400, '缺少图片')
            source_filename = getattr(file, 'filename', None) or 'upload'
            raw = await file.read(16000001)
    else:
        raw = await request.body()
    if len(raw)>16000000:
        raise HTTPException(413)
    res = await run_in_threadpool(analyze_image, raw, rules)
    _record_photo_analysis(res, source_filename=source_filename)
    return res


# --- Universal T01 Offline Video Dynamic Tracking Module ---
import sys as _vid_sys
from pathlib import Path as _VidPath
_vid_root = str(_VidPath(__file__).resolve().parent.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
from shared.t01_video_core import mount_video_routes as _mount_video_routes
_mount_video_routes(app, "gathering", _VidPath(__file__).resolve().parent / "data" / "video_jobs.db")

if __name__=='__main__':
    uvicorn.run(app,host='127.0.0.1',port=8005,access_log=False)
