from pathlib import Path
from datetime import datetime, time, timedelta, timezone
from io import BytesIO
from zipfile import ZipFile
from time import perf_counter
import json
import re
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageColor
from gallery_config import ROOT, PALETTE, SITES

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / 'data' / 'text_search.db'
ORDER_CODE = 'order_09'
TZ_CN = timezone(timedelta(hours=8))
_sqlite3 = __import__('sqlite3')
_hashlib = __import__('hashlib')
_mimetypes = __import__('mimetypes')
_threading = __import__('threading')
_DB_LOCK = _threading.Lock()

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / 'static/index.html'
CLOCK = r'(上午|早上|下午|晚上|傍晚|中午|凌晨)?(\d{1,2})(?:点|时|:)(\d{1,2}|半)?分?'
PERIODS = {'凌晨':(0,359),'早上':(360,599),'上午':(360,719),'中午':(660,839),
           '下午':(720,1079),'傍晚':(1020,1199),'晚上':(1080,1439)}
NOUNS = {'双肩包':'双肩背包|双肩包|双肩书包|背包|书包|背囊|包包|包','行李箱':'行李箱|拉杆箱|旅行箱|拖箱|皮箱|箱子',
         '电动车':'电动自行车|电动车|电瓶车|小?电驴子?|电摩|电单车','自行车':'自行车|单车|脚踏车',
         '手提袋':'手提袋|购物袋|手袋|提包|拎袋|袋子','雨伞':'雨伞|遮阳伞|伞',
         '裤子':'长裤|短裤|裤子|裤','上衣':'棉袄|袄子?|上装|外衣|冲锋衣|羽绒服|棉服|外套|夹克|上衣|衣服|衣|短袖|衬衫|t恤|卫衣|大衣'}
COLORS = ''.join(PALETTE)
def verify(im,region):
    sample=im.crop(region['box']).convert('RGB')
    rgb=ImageColor.getrgb(PALETTE[region['color']])
    return round(sum(n for n,p in sample.getcolors(sample.width*sample.height)
                     if sum((a-b)**2 for a,b in zip(p,rgb))<=45**2)/(sample.width*sample.height),3)

def load_gallery():
    gallery={}
    for row in json.loads((ROOT/'index.json').read_text('utf8')):
        with Image.open(ROOT/f"{row['id']:02}.png") as im:
            row['checks']={k:verify(im,v) for k,v in row['regions'].items()}
        gallery[row['id']]=row
    return gallery

DATA=load_gallery()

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

CREATE TABLE IF NOT EXISTS capture_metadata (
    capture_id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL,
    rel_path TEXT NOT NULL UNIQUE,
    capture_time TEXT NOT NULL,
    camera INTEGER NOT NULL,
    location TEXT NOT NULL,
    tags_json TEXT NOT NULL DEFAULT '[]',
    regions_json TEXT NOT NULL DEFAULT '{}',
    checks_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_capture_metadata_cam_time ON capture_metadata(camera, capture_time);

CREATE TABLE IF NOT EXISTS search_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query_text TEXT NOT NULL DEFAULT '',
    parsed_filters_json TEXT NOT NULL DEFAULT '[]',
    parsed_attrs_json TEXT NOT NULL DEFAULT '{}',
    cameras_json TEXT NOT NULL DEFAULT '[]',
    time_range TEXT NOT NULL DEFAULT '',
    hit_count INTEGER NOT NULL DEFAULT 0,
    unknown_query INTEGER NOT NULL DEFAULT 0,
    elapsed_ms REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_search_logs_time ON search_logs(created_at DESC);

CREATE TABLE IF NOT EXISTS export_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    capture_ids_json TEXT NOT NULL,
    item_count INTEGER NOT NULL,
    archive_bytes INTEGER NOT NULL DEFAULT 0,
    archive_sha256 TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_export_logs_time ON export_logs(created_at DESC);
"""


def _now_iso():
    return datetime.now(TZ_CN).isoformat(timespec='seconds')


def _sha256_file(fp):
    h = _hashlib.sha256()
    with fp.open('rb') as fh:
        for chunk in iter(lambda: fh.read(131072), b''):
            h.update(chunk)
    return h.hexdigest()


def _db_connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = _sqlite3.connect(str(DB_PATH), timeout=10.0, check_same_thread=False)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA synchronous=NORMAL;')
    conn.execute('PRAGMA busy_timeout=5000;')
    conn.execute('PRAGMA foreign_keys=ON;')
    return conn


def _init_db():
    ts = _now_iso()
    with _DB_LOCK:
        conn = _db_connect()
        try:
            conn.executescript(_DB_SCHEMA_SQL)
            existing = {
                r[0]: (r[1], r[2])
                for r in conn.execute('SELECT rel_path, size_bytes, sha256 FROM file_assets').fetchall()
            }
            asset_rows = []
            meta_rows = []
            for cid, row in sorted(DATA.items()):
                fp = ROOT / f'{cid:02}.png'
                if not fp.is_file():
                    continue
                rel = fp.resolve().relative_to(BASE.resolve()).as_posix()
                size_bytes = int(fp.stat().st_size)
                prev = existing.get(rel)
                if prev and prev[0] == size_bytes and prev[1]:
                    digest = prev[1]
                else:
                    digest = _sha256_file(fp) if size_bytes <= 64 * 1024 * 1024 else ''
                mime = _mimetypes.guess_type(fp.name)[0] or 'image/png'
                tags = [v['color'] + '色' + k for k, v in row['regions'].items()]
                meta = {
                    'capture_id': cid,
                    'time': row['time'],
                    'camera': row['camera'],
                    'location': row['location'],
                    'tags': tags,
                }
                asset_rows.append((
                    ORDER_CODE, 'synthetic_capture', fp.name, rel, digest, size_bytes, mime,
                    json.dumps(meta, ensure_ascii=False), ts, ts,
                ))
                meta_rows.append((
                    int(cid), fp.name, rel, str(row['time']), int(row['camera']), str(row['location']),
                    json.dumps(tags, ensure_ascii=False),
                    json.dumps(row['regions'], ensure_ascii=False),
                    json.dumps(row['checks'], ensure_ascii=False),
                    ts,
                ))
            for mname in ('index.json', 'questions.json'):
                fp = ROOT / mname
                if fp.is_file():
                    rel = fp.resolve().relative_to(BASE.resolve()).as_posix()
                    size_bytes = int(fp.stat().st_size)
                    prev = existing.get(rel)
                    if prev and prev[0] == size_bytes and prev[1]:
                        digest = prev[1]
                    else:
                        digest = _sha256_file(fp)
                    mime = _mimetypes.guess_type(fp.name)[0] or 'application/json'
                    asset_rows.append((
                        ORDER_CODE, 'metadata', fp.name, rel, digest, size_bytes, mime, '{}', ts, ts,
                    ))
            if asset_rows:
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
                    asset_rows,
                )
            if meta_rows:
                conn.executemany(
                    """
                    INSERT INTO capture_metadata
                        (capture_id, filename, rel_path, capture_time, camera, location,
                         tags_json, regions_json, checks_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(capture_id) DO UPDATE SET
                        filename=excluded.filename,
                        rel_path=excluded.rel_path,
                        capture_time=excluded.capture_time,
                        camera=excluded.camera,
                        location=excluded.location,
                        tags_json=excluded.tags_json,
                        regions_json=excluded.regions_json,
                        checks_json=excluded.checks_json,
                        updated_at=excluded.updated_at
                    """,
                    meta_rows,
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
                        f'初始化以文搜图数据库，同步 {len(meta_rows)} 张合成抓拍元数据与 {len(asset_rows)} 条文件资产',
                        json.dumps({'captures': len(meta_rows), 'indexed_assets': len(asset_rows)}, ensure_ascii=False),
                        ts,
                    ),
                )
            conn.commit()
        finally:
            conn.close()


def _record_search(q, filters, attrs, cams, lo, hi, hit_count, unknown, elapsed_ms):
    ts = _now_iso()
    time_range = f'{stamp(lo)}-{stamp(hi)}' if hi >= lo else 'empty'
    with _DB_LOCK:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO search_logs
                    (query_text, parsed_filters_json, parsed_attrs_json, cameras_json,
                     time_range, hit_count, unknown_query, elapsed_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(q or '')[:160],
                    json.dumps(filters, ensure_ascii=False),
                    json.dumps(attrs, ensure_ascii=False),
                    json.dumps(sorted(cams), ensure_ascii=False),
                    time_range,
                    int(hit_count),
                    int(bool(unknown)),
                    float(elapsed_ms),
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
                    'text_search',
                    f'语义抓拍检索：query="{str(q or "")[:40]}"，命中 {hit_count} 条',
                    json.dumps(
                        {
                            'query': str(q or '')[:160],
                            'filters': filters,
                            'hit_count': int(hit_count),
                            'unknown': bool(unknown),
                        },
                        ensure_ascii=False,
                    ),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _record_export(unique_ids, payload_bytes):
    ts = _now_iso()
    digest = _hashlib.sha256(payload_bytes).hexdigest()
    with _DB_LOCK:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO export_logs
                    (capture_ids_json, item_count, archive_bytes, archive_sha256, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    json.dumps(unique_ids, ensure_ascii=False),
                    len(unique_ids),
                    len(payload_bytes),
                    digest,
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
                    'export_zip',
                    f'打包导出 {len(unique_ids)} 张抓拍图像（{len(payload_bytes)} 字节）',
                    json.dumps({'ids': unique_ids, 'item_count': len(unique_ids), 'archive_bytes': len(payload_bytes)}, ensure_ascii=False),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


_init_db()

def minute(t):
    return t.hour*60+t.minute

def parse(q):
    s=re.sub(r'\s+','',q.lower().replace('：',':').replace('两','二'))
    s=s.replace('八公房子','巴公房子').replace('黎黄坡路','黎黄陂路').replace('点钟','点').replace('过后','以后')
    digits='零一二三四五六七八九'
    def number(m):
        v=m[0]
        if '十' in v:
            a,b=v.split('十',1)
            return str((digits.find(a) if a else 1)*10+digits.find(b))
        return ''.join(str(digits.index(c)) for c in v)
    s=re.sub('[零一二三四五六七八九十]{1,3}(?=点|时|号|分)',number,s)
    s=re.sub(r'(?<=[点时])[零一二三四五六七八九十]{1,3}(?!号)',number,s)
    lo,hi=0,1439
    times=list(re.finditer(CLOCK,s))
    period=None
    for j,m in enumerate(times):
        period=m[1] or period
        h=int(m[2])
        n=30 if m[3]=='半' else int(m[3] or 0)
        if h>23 or n>59:
            raise HTTPException(422,'时间超出范围')
        if period in ('下午','晚上','傍晚','中午') and 1<=h<12:
            h+=12
        t=h*60+n
        suffix=s[m.end():]
        if re.match('以?前|之?前',suffix) or (j and not re.match('以?后|之?后',suffix)):
            hi=t
        elif len(times)>1 or re.match('以?后|之?后|起',suffix):
            lo=t
        elif suffix.startswith('左右'):
            lo,hi=max(0,t-30),min(1439,t+30)
        else:
            lo,hi=t,t+(0 if m[3] else 59)
    if not times:
        for p,bounds in PERIODS.items():
            if p in s:
                lo,hi=bounds
                break
    cams={i for i,site in enumerate(SITES,1) if site in s or (i==3 and '江滩' in s)}
    cams.update(int(a or b) for a,b in re.findall(r'(?:cam[-_]?|摄像头|监控点)(\d+)|(\d+)号(?:摄像头|监控|点位|机位)',s))
    # Keep place names such as 黎黄陂路 out of the fallback color match.
    for site in SITES:
        s=s.replace(site,' ')
    attrs={}
    pattern='|'.join(f'(?P<{k}>{v})' for k,v in NOUNS.items())
    for m in re.finditer(f'(?:([{COLORS}])色?的?(?:一件|一辆|一个|一把)?)?(?:{pattern})',s):
        attrs[m.lastgroup]=m[1]
    if not attrs and (m:=re.search(f'[{COLORS}]',s)):
        attrs['上衣']=m[0]
    return lo,hi,cams,attrs,bool(times or lo or hi!=1439 or cams or attrs)

@app.middleware('http')
async def local_only(request,call_next):
    response=await call_next(request)
    response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    return response

@app.get('/')
def home():
    return FileResponse(PAGE)

@app.get('/api/health')
def health():
    return dict(status='ok',count=len(DATA),offline=True)

@app.get('/api/options')
def options():
    return dict(sites=SITES,examples=[a['query'] for a in json.loads((ROOT/'questions.json').read_text('utf8'))])

def stamp(n):
    return f'{n//60:02}:{n%60:02}'

@app.get('/api/search')
def search(q:str=Query('',max_length=160),start:time|None=None,end:time|None=None,
           camera:list[int]|None=Query(None)):
    begin=perf_counter()
    lo,hi,cams,attrs,recognized=parse(q)
    unknown=bool(q.strip() and not recognized)
    if start: lo=max(lo,minute(start))
    if end: hi=min(hi,minute(end))
    if camera:
        cams=cams.intersection(camera) if cams else set(camera)
        if not cams: hi=-1
    filters=[(c+'色' if c else '')+k for k,c in attrs.items()]
    if cams: filters.extend(f'CAM {i:02}' for i in sorted(cams))
    if lo or hi!=1439: filters.append(f'{stamp(lo)} – {stamp(hi)}' if hi>=lo else '条件无交集')
    items=[]
    for row in DATA.values():
        if unknown or not stamp(lo)<=row['time']<=stamp(hi) or (cams and row['camera'] not in cams):
            continue
        regions=row['regions']
        if any(k not in regions or (c and (regions[k]['color']!=c or row['checks'][k]<.60))
               for k,c in attrs.items()):
            continue
        reasons=[v['color']+'色'+k for k,v in regions.items() if k in attrs]
        if cams: reasons.append(row['location'])
        if lo or hi!=1439: reasons.append(row['time']+' 在时段内')
        checks={k:round(v*100,1) for k,v in row['checks'].items()}
        checked=[checks[k] for k in attrs if attrs[k]] or list(checks.values())
        items.append(dict(id=row['id'],time=row['time'],camera=row['camera'],location=row['location'],
                          confidence=round(sum(checked)/len(checked),1),checks=checks,
                          tags=[v['color']+'色'+k for k,v in regions.items()],reasons=reasons))
    items.sort(key=lambda a:(-a['confidence'],a['time']),reverse=False)
    elapsed_ms=round((perf_counter()-begin)*1000,2)
    _record_search(q,filters,attrs,cams,lo,hi,len(items),unknown,elapsed_ms)
    return dict(items=items,filters=filters,warning='未解析到支持的条件，请换用示例词。' if unknown else '',
                ms=elapsed_ms)

def photo_path(i):
    if i not in DATA: raise HTTPException(404,'图像不存在')
    return ROOT/f'{i:02}.png'

@app.get('/api/image/{i}')
def photo(i:int,download:bool=False):
    return FileResponse(photo_path(i),filename=f'CAM{DATA[i]["camera"]:02}-{i:02}.png' if download else None,
                        headers={'Cache-Control':'public, max-age=3600'})

@app.post('/api/export')
def export(ids:list[int]):
    if not 1<=len(ids)<=len(DATA): raise HTTPException(422,'请选择有效图片')
    unique_ids=list(dict.fromkeys(ids))
    buf=BytesIO()
    with ZipFile(buf,'w') as z:
        for i in unique_ids:
            z.write(photo_path(i),f'CAM{DATA[i]["camera"]:02}-{i:02}.png')
    payload=buf.getvalue()
    _record_export(unique_ids,payload)
    return Response(payload,media_type='application/zip',headers={'Content-Disposition':'attachment; filename="captures.zip"'})

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8009,access_log=False)

# --- Universal T01 Offline Video Dynamic Tracking Module ---
_vid_sys = __import__('sys')
_vid_root = str(BASE.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
_vid_core = __import__('shared.t01_video_core', fromlist=['mount_video_routes'])
_video_app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_vid_core.mount_video_routes(_video_app, 'search', BASE / 'data' / 'video_jobs.db')


class _VideoRouteDispatcher:
    def __init__(self, inner_app, video_app):
        self.inner_app = inner_app
        self.video_app = video_app

    async def __call__(self, scope, receive, send):
        if scope.get('type') == 'http' and scope.get('path', '').startswith('/api/video'):
            await self.video_app(scope, receive, send)
            return
        await self.inner_app(scope, receive, send)


app.add_middleware(_VideoRouteDispatcher, video_app=_video_app)
