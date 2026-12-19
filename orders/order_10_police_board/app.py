import json
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from fastapi import UploadFile, Form
from PIL import Image, ImageOps
from generate_mock_frames import RAW, FILES, SPECIAL

from fastapi.responses import Response, JSONResponse
from PIL import ImageDraw
import asyncio
from datetime import timedelta
import sqlite3
import re
from collections import Counter
from contextlib import contextmanager, asynccontextmanager
from datetime import datetime
from html import escape
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from generate_mock_frames import ROOT, CATEGORIES, CAMERAS, ensure_frames, samples, DRILLS, scenario

DB = ROOT/'data/police_board.db'
NOTICE = 'AI 风险提示 · 仅供值班人员人工复核 ｜ 100% 本地离线运行 · 不做人脸识别与身份比对 · 不自动定性处置'
STATES = dict(pending='待复核',confirmed='已确认',false_positive='误报',resolved='已处置')
ACTIONS = dict(confirm='confirmed',false_positive='false_positive',resolve='resolved')

@contextmanager
def database(write=False):
    conn = sqlite3.connect(DB,timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield conn
    finally:
        conn.close()

def rows(db,sql,*params):
    return [dict(r) for r in db.execute(sql,params)]

def today():
    return datetime.now().date().isoformat()

def seed(db):
    base = db.execute('SELECT coalesce(max(id),0) FROM alerts').fetchone()[0]
    for a in samples():
        a['id'] += base
        a['created_at'] = today()+' '+a.pop('time')
        db.execute(f"INSERT INTO alerts ({','.join(a)}) VALUES ({','.join('?' for _ in a)})",tuple(a.values()))

@asynccontextmanager
async def lifespan(app):
    ensure_frames()
    DB.parent.mkdir(exist_ok=True)
    with database(True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS alerts(
            id INTEGER PRIMARY KEY,category TEXT,title TEXT,camera_id TEXT,camera_name TEXT,
            description TEXT,tags TEXT,level TEXT,confidence INTEGER,created_at TEXT,frame_url TEXT,
            status TEXT DEFAULT 'pending',note TEXT DEFAULT '',active INTEGER DEFAULT 1)""")
        db.execute("""CREATE TABLE IF NOT EXISTS audit_logs(
            id INTEGER PRIMARY KEY,alert_id INTEGER REFERENCES alerts(id),operator_id TEXT,
            action TEXT,from_status TEXT,to_status TEXT,note TEXT,created_at TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS photos(
            alert_id INTEGER PRIMARY KEY REFERENCES alerts(id), original BLOB, marked BLOB)""")
        for op in ('UPDATE','DELETE'):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS protect_{op} BEFORE {op} ON audit_logs
                BEGIN SELECT RAISE(ABORT,'append only'); END""")
        if not active(db):
            seed(db)
    yield

app = FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None)
app.mount('/static',StaticFiles(directory=ROOT/'static'))

@app.middleware('http')
async def offline(request,call_next):
    res = await call_next(request)
    res.headers['Content-Security-Policy'] = "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    res.headers['Cache-Control'] = 'no-store'
    return res

@app.get('/')
def index():
    return FileResponse(ROOT/'static/index.html')

def active(db):
    return rows(db,'SELECT * FROM alerts WHERE active=1 ORDER BY created_at DESC')

@app.get('/api/health')
def health():
    with database() as db:
        return dict(status='ok',service='order_10_police_board',port=8010,offline_mode=True,
                    face_recognition=False,alert_count=len(active(db)))

@app.get('/api/meta')
def meta():
    return dict(categories=CATEGORIES,cameras=CAMERAS,notice=NOTICE,statuses=STATES,
                roads=['黎黄陂路步行街','洞庭街','鄱阳街','兰陵路','胜利街'],landmarks=['巴公房子','街头博物馆'])

def stats(items):
    counts = Counter(a['status'] for a in items)
    n = len(items)
    return dict(total=n,**{k:counts[k] for k in STATES},
                closure_rate=round(100*(counts['resolved']+counts['false_positive'])/(n or 1),1))

def matches(a,q):
    hay = ' '.join(a[k] for k in ('title','description','tags','camera_name','camera_id')).lower()
    tokens = re.split(r'请帮我|帮我|查找|搜索|查一下|找出|查图|有没有|出现|穿着|的人|[，。？、的在和穿戴背\s]+',q.lower())
    return all(t in hay for t in tokens if t)

@app.get('/api/alerts')
def alerts(category:str='',level:str='',status:str='',camera_id:str='',q:str=''):
    with database() as db:
        data = active(db)
    filters = dict(category=category,level=level,status=status,camera_id=camera_id)
    items = [a for a in data if all(not v or a[k]==v for k,v in filters.items()) and matches(a,q)]
    return dict(items=items,total=len(items),kpi=stats(data),
                today=stats([a for a in data if a['created_at'].startswith(today())]))

def detail(db,aid):
    found = rows(db,'SELECT * FROM alerts WHERE id=?',aid)
    if not found:
        raise HTTPException(404,'提示不存在')
    return dict(**found[0],audit_logs=rows(db,'SELECT * FROM audit_logs WHERE alert_id=? ORDER BY id DESC',aid))

@app.get('/api/alerts/{alert_id}')
def get_alert(alert_id:int):
    with database() as db:
        a=detail(db,alert_id)
        return dict(a,original_url=source(a))

class Review(BaseModel):
    action:Literal['confirm','false_positive','resolve']
    operator_id:str = Field(pattern=r'^[A-Za-z]{1,8}-[0-9]{2,8}$')
    note:str = Field(default='',max_length=400)

@app.post('/api/alerts/{alert_id}/review')
def review(alert_id:int,r:Review):
    if '\u5947\u88c5\u5f02\u670d' in r.note or re.search(r'\d{17}[\dxX]|https?://|身份证|姓名|(?:id|identity|face)_',r.note,re.I):
        raise HTTPException(422,'请使用规范用语，仅记录现场情况')
    with database(True) as db:
        a = detail(db,alert_id)
        if not a['active']:
            raise HTTPException(409,'已归档')
        target = ACTIONS[r.action]
        db.execute('UPDATE alerts SET status=?,note=? WHERE id=?',(target,r.note,alert_id))
        db.execute('INSERT INTO audit_logs VALUES(NULL,?,?,?,?,?,?,?)',
                   (alert_id,r.operator_id,r.action,a['status'],target,r.note,datetime.now().isoformat(' ',timespec='microseconds')))
        return dict(detail(db,alert_id),original_url=source(a))

@app.get('/api/audit-logs')
def logs(alert_id:int|None=None,operator_id:str='',action:str=''):
    with database() as db:
        return rows(db,"""SELECT * FROM audit_logs WHERE (? IS NULL OR alert_id=?)
            AND (?='' OR operator_id=?) AND (?='' OR action=?) ORDER BY id DESC""",
            alert_id,alert_id,operator_id,operator_id,action,action)

@app.post('/api/demo/reset')
def reset():
    with database(True) as db:
        db.execute('UPDATE alerts SET active=0 WHERE active=1')
        seed(db)
    return {'message':'演示批次已更新，历史提示和审计流水保留，全量流水可查。'}

NODE_NAMES = '大客流拥堵 车辆穿行步行区 晕倒/跌倒 肢体冲突 异常聚集 疑似道具/刀具 跨镜轨迹 特殊装束与遮面 一句话查图'.split()
@app.post('/api/drill/run')
def run_drill(payload:dict[str,str]):
    key = payload.get('drill_id') or payload.get('id') or payload.get('scenario') or payload.get('drill')
    if key not in DRILLS:
        raise HTTPException(422, '请选择演练 A、B 或 C')
    with database(True) as db:
        end = datetime.now()
        result = []
        for i, a in enumerate(scenario(key)):
            del a['id'], a['time']
            a['created_at'] = (end-timedelta(seconds=15*(len(DRILLS[key])-1-i))).isoformat(' ',timespec='seconds')
            cur = db.execute(f"INSERT INTO alerts ({','.join(a)}) VALUES ({','.join('?' for _ in a)})",tuple(a.values()))
            result.append(detail(db,cur.lastrowid))
    return dict(drill_id=key,items=result,count=len(result))

async def probe(port):
    reader, writer = await asyncio.open_connection('127.0.0.1',port)
    try:
        writer.write(f'GET / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n'.encode())
        await writer.drain()
        return bool(re.match(rb'HTTP/1\.[01] [23]\d\d ', await reader.readline()))
    finally:
        writer.close()

async def node_status(i):
    port = 8000+i
    start = asyncio.get_running_loop().time()
    try:
        online = await asyncio.wait_for(probe(port),timeout=.8)
    except (OSError, asyncio.TimeoutError, ValueError):
        online = False
    elapsed = round((asyncio.get_running_loop().time()-start)*1000,1)
    return dict(id=f'{i:02}',port=port,name=NODE_NAMES[i-1],online=online,
                latency_ms=elapsed if online else None,url=f'//127.0.0.1:{port}/')

@app.get('/api/nodes/live')
async def live():
    nodes = await asyncio.gather(*(node_status(i) for i in range(1,10)))
    with database() as db:
        counts = dict(db.execute("SELECT category,count(*) FROM alerts WHERE active=1 AND status='pending' GROUP BY category"))
    for node, cat in zip(nodes,CATEGORIES):
        node['alert_count'] = counts.get(cat['id'],0)
    return dict(nodes=nodes,online=sum(n['online'] for n in nodes))


async def local_json(i,path,picture=None):
    port = 8000+i
    body = b''
    headers = ''
    if picture and i in (7,8):
        body = picture
        headers = 'Content-Type: image/png\r\n'
    elif picture:
        boundary = uuid4().hex
        field = 'image' if i==2 else 'file'
        headers = f'Content-Type: multipart/form-data; boundary={boundary}\r\n'
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="scene.png"\r\n'
                'Content-Type: image/png\r\n\r\n').encode()+picture+f'\r\n--{boundary}--\r\n'.encode()
    method = 'POST' if picture else 'GET'
    reader, writer = await asyncio.open_connection('127.0.0.1', port)
    try:
        writer.write((f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n{headers}'
                      f'Content-Length: {len(body)}\r\nX-Local: 1\r\nConnection: close\r\n\r\n').encode())
        writer.write(body)
        await writer.drain()
        head = await reader.readuntil(b'\r\n\r\n')
        if head.split()[1]!=b'200':
            raise ValueError(head[:60])
        length = re.search(rb'(?i)content-length:\s*(\d+)',head)
        if not length:
            raise ValueError('缺少响应长度')
        size = int(length[1])
        if size>16000000:
            raise ValueError()
        data=json.loads(await reader.readexactly(size))
        if i==2:
            name=re.search(rb'(?i)x-engine: *([\w-]+)',head)
            data['_engine']=name[1].decode() if name else '车辆检测'
        return data
    finally:
        writer.close()


REFERENCE = 'AI 专项引擎辅助复算 · 仅作参考，请值班员人工决定'
ENGINES = ('YOLOv11s-CrowdHuman ONNX','YOLOv8s ONNX','YOLOv8n-Pose ONNX','YOLOv8n-Pose ONNX',
           'YOLOv11s-CrowdHuman ONNX','YOLOv8s / 手腕高光','非生物外观匹配','时段授权研判','非生物属性检索')
PATHS = ('analyze','analyze','analyze-photo','analyze-photo','analyze-photo','detect','search','analyze')

def source(a):
    if a['tags']=='现场快检':
        return f"/api/photos/{a['id']}"
    idx = SPECIAL.get(Path(a['frame_url']).stem, int(category_code(a))-1)
    return '/static/scenes_raw/'+FILES[idx]

def category_code(a):
    return next(c['code'][1:] for c in CATEGORIES if c['id']==a['category'])

def summarize(i,d):
    if i==1:
        z=d['zones'][0]
        return f"检出 {d['count']} 人 · 密度 {z['density']:.3f} {d['unit']} · {z['label']}预警"
    if i==2:
        c=d['counts']
        counts=[c.get(k,c.get(v)) for k,v in zip(('机动车','非机动车','行人'),('motor','bike','person'))]
        risks=sum(bool(o['reasons']) for o in d['objects'])
        return f"机动车 {counts[0]} · 非机动车 {counts[1]} · 行人 {counts[2]} · 待复核 {risks}"
    if i==3:
        poses=d['poses']
        angle=max((p['torso_angle_deg'] or 0 for p in poses),default=0)
        ratio=max((p['aspect_wh'] for p in poses),default=0)
        extra=f" · 最大倾角 {angle}° · 最大宽高比 {ratio}" if poses else ''
        return f"检出 {d['count']} 人 · 低姿态 {d['low_posture_count']} 人"+extra
    if i==4:
        return f"检出 {d['count']} 人 · 近距离接触 {d['contact_pairs']} 对 · 最大抬臂强度 {d['max_arm_intensity']}"
    if i==5:
        return f"检出 {d['total_persons']} 人 · 白名单豁免 {d['exempt_count']} 人 · 最大聚集簇 {d['max_cluster']} 人"
    if i==6:
        h=d['hint']
        if not h:
            return '未检出疑似物品提示'
        f=h['features']
        return f"{f['source']} · {f['label']} · 置信度 {h['confidence']:.1%} · 放大 {h['zoom']}×"
    if i==7:
        return f"匹配 {len(set(m['cam'] for m in d['matches']))} 路镜头 · 最高相似度 {max((m['score'] for m in d['ranking']),default=0)}%"
    if i==8:
        if d['status']=='inactive':
            return '值班时段未开启 · 未执行图像研判'
        result={'clear':'未触发提示','unknown':'单帧信息不足','excluded':'已排除','review':'、'.join(d['reasons'])}
        return '值班时段已开启 · '+result[d['status']]
    peak=max((m['confidence'] for m in d['items']),default=None)
    return f"命中 {len(d['items'])} 张候选抓拍"+(f" · 最高置信度 {peak}%" if peak is not None else '')

async def inspect_one(i,picture,description='',boxes=None):
    result=dict(code=f'#{i:02}',port=8000+i,engine=ENGINES[i-1],notice=REFERENCE)
    start=asyncio.get_running_loop().time()
    try:
        async with asyncio.timeout(4.0):
            if i==9:
                query='蓝色' if '蓝色' in description else '红色 黄色'
                path='/api/search?q='+''.join(f'%{b:02X}' for b in query.encode())
                d=await local_json(i,path)
                result['query']=query
            elif i==8:
                state=await local_json(i,'/api/health')
                d=await local_json(i,'/api/analyze',picture) if state['active'] else dict(status='inactive')
                result['active']=d['status']!='inactive'
            else:
                d=await local_json(i,'/api/'+PATHS[i-1],picture)
            if i==1:
                result.update(engine=d['engine'],tiled=d.get('tiled',False))
            if i==2:
                result['engine']=d['_engine']
            summary=summarize(i,d)
            if boxes is not None:
                if i==1:
                    boxes[i]=d.get('boxes',[])
                elif i==2:
                    boxes[i]=[o['box'] for o in d['objects']]
                elif i==6:
                    boxes[i]=[]
                    if d['hint']:
                        # The prop detector returns x, y, width, height.
                        x,y,w,h=d['hint']['bbox']
                        boxes[i]=[(x,y,x+w,y+h)]
                else:
                    boxes[i]=[p['bbox'] for p in d['detections' if i==5 else 'poses']]
            elapsed=round((asyncio.get_running_loop().time()-start)*1000,2)
            return dict(result,online=True,summary=summary,ms=d.get('ms',d.get('elapsed_ms',elapsed)),roundtrip_ms=elapsed)
    except (OSError,asyncio.IncompleteReadError,asyncio.LimitOverrunError,ValueError,TypeError,KeyError,IndexError,AttributeError):
        return dict(result,online=False,summary='专项引擎离线，请先启动对应端口')

def photo_bytes(db,aid,marked=False):
    field='marked' if marked else 'original'
    row=db.execute(f'SELECT {field} FROM photos WHERE alert_id=?',(aid,)).fetchone()
    if not row:
        raise HTTPException(404,'图片不存在')
    return row[0]

@app.get('/api/photos/{aid}')
def photo(aid:int,marked:bool=False):
    with database() as db:
        return Response(photo_bytes(db,aid,marked),media_type='image/png')

@app.post('/api/alerts/{alert_id}/reverify')
async def reverify(alert_id:int):
    with database() as db:
        a=detail(db,alert_id)
        picture=photo_bytes(db,alert_id) if a['tags']=='现场快检' else (ROOT/source(a)[1:]).read_bytes()
    return await inspect_one(int(category_code(a)),picture,a['description'])

# A bounded, temporary preview. Only the explicit queue action persists media.
previews={}

def normalize(raw):
    try:
        with Image.open(BytesIO(raw),formats=['PNG','JPEG','WEBP','BMP']) as image:
            if image.width*image.height>24000000:
                raise HTTPException(413,'图片超过 2400 万像素')
            if image.format=='PNG' and image.getexif().get(274,1)==1 and max(image.size)<=1920 and len(raw)<=5000000:
                image.load()
                return raw
            image=ImageOps.exif_transpose(image).convert('RGB')
            image.thumbnail((1920,1920))
            out=BytesIO()
            image.save(out,'PNG')
            return out.getvalue()
    except (OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,'请上传可读取的街景照片')

@app.post('/api/quick-inspect')
async def quick_inspect(file:UploadFile,engines:str=Form('1,2,3,4,5,6')):
    try:
        ids=sorted(set(int(x.strip().lstrip('#')) for x in engines.split(',')))
        if not ids or min(ids)<1 or max(ids)>6:
            raise ValueError()
    except ValueError:
        raise HTTPException(422,'请选择 #01 至 #06')
    raw=await file.read(12000001)
    if len(raw)>12000000:
        raise HTTPException(413,'图片须在 12 MB 以内')
    picture=await asyncio.to_thread(normalize,raw)
    boxes={}
    loop=asyncio.get_running_loop()
    start=loop.time()
    results=await asyncio.gather(*(inspect_one(i,picture,boxes=boxes) for i in ids))
    token=uuid4().hex
    if len(previews)>=8:
        previews.pop(next(iter(previews)))
    previews[token]=(picture,boxes,{i:r for i,r in zip(ids,results) if r['online']})
    loop.call_later(300,previews.pop,token,None)
    return dict(token=token,results=results,elapsed_ms=round((loop.time()-start)*1000),notice=REFERENCE)

class Enqueue(BaseModel):
    token:str
    engine:int=Field(ge=1,le=6)
    camera_id:str
    level:Literal['low','medium','high']

def enqueue_preview(p,cam,preview):
    picture,boxes,results=preview
    i=p.engine
    cat=CATEGORIES[i-1]
    with Image.open(BytesIO(picture)) as im:
        marked=im.convert('RGB')
    draw=ImageDraw.Draw(marked)
    sx,sy=(marked.width/1000,marked.height/600) if i==2 else (1,1)
    for x,y,u,v in boxes[i]:
        draw.rectangle((x*sx,y*sy,u*sx,v*sy),outline='#22d3ee',width=max(2,marked.width//550))
    out=BytesIO()
    marked.save(out,'PNG')
    with database(True) as db:
        cur=db.execute("""INSERT INTO alerts(category,title,camera_id,camera_name,description,tags,level,created_at)
                       VALUES(?,?,?,?,?,?,?,?)""",(cat['id'],cat['name'],cam['id'],cam['name'],
                       results[i]['summary'],'现场快检',p.level,datetime.now().isoformat(' ',timespec='seconds')))
        aid=cur.lastrowid
        db.execute('INSERT INTO photos VALUES(?,?,?)',(aid,picture,out.getvalue()))
        db.execute('UPDATE alerts SET frame_url=? WHERE id=?',(f'/api/photos/{aid}?marked=true',aid))
        return detail(db,aid)

@app.post('/api/quick-inspect/enqueue')
async def enqueue(p:Enqueue):
    cam=next((c for c in CAMERAS if c['id']==p.camera_id),None)
    preview=previews.get(p.token)
    if not preview:
        raise HTTPException(409,'快检已过期或已入队，请重新快检')
    if not cam or p.engine not in preview[2]:
        raise HTTPException(422,'请选择有效点位与已完成的专项')
    previews.pop(p.token)
    return await asyncio.to_thread(enqueue_preview,p,cam,preview)


def sections(r):
    yield '分类统计',['类别','数量'],list(r['categories'].items())
    yield '状态分布',['状态','数量','占比'],[(v,r['kpi'][k],str(r['percent'][k])+'%') for k,v in STATES.items()]
    yield '高发点位 Top 5',['点位','数量'],list(r['top5'].items())
    yield '人工复核与处置明细',['提示','时间','操作人','流转','备注'],[
        [a['alert_id'],a['created_at'],a['operator_id'],STATES[a['from_status']]+' → '+STATES[a['to_status']],a['note']]
        for a in r['audit_logs']] or [['暂无记录','','','','']]

@app.get('/api/report/daily')
def report(format:Literal['json','html','markdown','txt']='json',download:bool=False):
    day = today()
    with database() as db:
        items = [a for a in active(db) if a['created_at'].startswith(day)]
        audit = rows(db,"""SELECT l.* FROM audit_logs l JOIN alerts a ON l.alert_id=a.id
            WHERE a.active=1 AND substr(l.created_at,1,10)=? ORDER BY l.id DESC""",day)
    n = len(items)
    kpi = stats(items)
    cats = Counter(a['category'] for a in items)
    r = dict(date=day,notice=NOTICE,kpi=kpi,categories={c['name']:cats[c['id']] for c in CATEGORIES},
             percent={k:round(100*kpi[k]/(n or 1),1) for k in STATES},
             top5=dict(Counter(a['camera_name'] for a in items).most_common(5)),audit_logs=audit)
    if format=='json':
        if download:
            return JSONResponse(r,headers={'Content-Disposition':f'attachment; filename="daily-{day}.json"'})
        return r
    title = day+' 江岸区街区值班日报'
    summary = f"提示总数 {n}　人工复核闭环率 {kpi['closure_rate']}%（误报与已处置合计占当日提示比例）"
    md = format=='markdown'
    html = format=='html'
    if html:
        out = [f'<!doctype html><html lang="zh"><meta charset="utf-8"><title>{title}</title><style>body{{font:16px/1.7 sans-serif;max-width:960px;margin:auto}}td,th{{border:1px solid #bacada;padding:5px;overflow-wrap:anywhere}}table{{border-collapse:collapse;width:100%}}</style><h1>{title}</h1><strong>{NOTICE}</strong><p>{summary}</p>']
    else:
        out = [('# ' if md else '')+title,'',NOTICE,'',summary]
    for name,head,body in sections(r):
        if html:
            out.append(f'<h2>{name}</h2><table>')
            for row in [head,*body]:
                out.append('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in row)+'</tr>')
            out.append('</table>')
        else:
            out.extend(['',('## ' if md else '')+name,'',' | '.join(head)])
            if md:
                out.append(' | '.join(['---']*len(head)))
            for row in body:
                cells = [' '.join(str(x).splitlines()) for x in row]
                if md:
                    cells = [re.sub(r'([\\|\[\]!*_~' + chr(96) + r'])',r'\\\1',escape(x)) for x in cells]
                out.append(' | '.join(cells))
    ext = 'md' if md else format
    headers = {'Content-Disposition':f'attachment; filename="daily-{day}.{ext}"'} if download else {}
    return PlainTextResponse('\n'.join(out)+('</html>' if html else ''),headers=headers,
                             media_type='text/'+('plain' if ext=='txt' else format))

# --- Universal T01 Offline Video Dynamic Tracking Module ---
import sys as _vid_sys
from pathlib import Path as _VidPath
_vid_root = str(_VidPath(__file__).resolve().parent.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
from shared.t01_video_core import mount_video_routes as _mount_video_routes
_mount_video_routes(app, "command", _VidPath(__file__).resolve().parent / "data" / "video_jobs.db")

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8010)
