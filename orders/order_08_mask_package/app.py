"""Order 08. Loopback-only, no persistent raw media or identity data."""
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
import hashlib
import json
import mimetypes
import sqlite3
from generate_samples import ROOT, CASES, generate
from vision import analyze

BASE=Path(__file__).resolve().parent
CONFIG=BASE/'settings.json'
DB_PATH=BASE/'data'/'mask_package.db'
ORDER_CODE='order_08'
TZ_CN=timezone(timedelta(hours=8))
PACK=BASE/'verify_pack'
MEDIA={'.gif':'image/gif','.jpg':'image/jpeg','.webp':'image/webp','.png':'image/png'}
LOCK=RLock()
DB_LOCK=RLock()
LIMIT=8*1024*1024
REAL={'real_attire.png':'宽檐帽与披风','real_luggage.png':'路边行李箱'}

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

CREATE TABLE IF NOT EXISTS duty_window_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    enabled INTEGER NOT NULL,
    active INTEGER NOT NULL,
    window_start TEXT NOT NULL,
    window_end TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'api',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_duty_window_logs_time ON duty_window_logs(created_at DESC);

CREATE TABLE IF NOT EXISTS analysis_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    status TEXT NOT NULL,
    reasons_summary TEXT NOT NULL DEFAULT '',
    reasons_json TEXT NOT NULL DEFAULT '[]',
    frames INTEGER NOT NULL DEFAULT 0,
    observed INTEGER NOT NULL DEFAULT 0,
    dwell_sec REAL NOT NULL DEFAULT 0.0,
    movement REAL NOT NULL DEFAULT 0.0,
    window_start TEXT NOT NULL DEFAULT '',
    window_end TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analysis_logs_time ON analysis_logs(created_at DESC);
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


def _record_duty_window(action: str, state: dict, source: str = 'api_settings'):
    ts = _now_iso()
    with DB_LOCK:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO duty_window_logs
                    (action, enabled, active, window_start, window_end, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    action,
                    int(bool(state.get('enabled'))),
                    int(bool(state.get('active'))),
                    str(state.get('start', '')),
                    str(state.get('end', '')),
                    source,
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
                    'duty_window',
                    f'值班时段变更({action})：enabled={bool(state.get("enabled"))}, active={bool(state.get("active"))}',
                    json.dumps(
                        {
                            'action': action,
                            'enabled': bool(state.get('enabled')),
                            'active': bool(state.get('active')),
                            'start': str(state.get('start', '')),
                            'end': str(state.get('end', '')),
                            'source': source,
                        },
                        ensure_ascii=False,
                    ),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _record_analysis_log(outcome: dict, window_state: dict):
    ts = _now_iso()
    reasons = [str(r) for r in (outcome.get('reasons') or [])]
    status = str(outcome.get('status', 'unknown'))
    reasons_summary = '；'.join(reasons) if reasons else '无异常提示'
    with DB_LOCK:
        conn = _db_connect()
        try:
            conn.execute(
                """
                INSERT INTO analysis_logs
                    (status, reasons_summary, reasons_json, frames, observed,
                     dwell_sec, movement, window_start, window_end, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    status,
                    reasons_summary,
                    json.dumps(reasons, ensure_ascii=False),
                    int(outcome.get('frames', 0)),
                    int(outcome.get('observed', 0)),
                    float(outcome.get('dwell', 0.0)),
                    float(outcome.get('movement', 0.0)),
                    str(window_state.get('start', '')),
                    str(window_state.get('end', '')),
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
                    'authorized_analysis',
                    f'授权时段匿名研判完成：status={status}，摘要={reasons_summary}',
                    json.dumps(
                        {
                            'status': status,
                            'reasons': reasons,
                            'frames': int(outcome.get('frames', 0)),
                            'observed': int(outcome.get('observed', 0)),
                            'raw_media_retained': False,
                        },
                        ensure_ascii=False,
                    ),
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _init_db():
    ts = _now_iso()
    items = []
    for key, label in CASES.items():
        fp = ROOT / (key + '.gif')
        if fp.is_file():
            items.append((fp, 'demo_sample', {'case_key': key, 'label': label}))
    for name, title in REAL.items():
        fp = BASE / 'real_samples' / name
        if fp.is_file():
            items.append((fp, 'real_sample', {'title': title}))
    if PACK.is_dir():
        for fp in sorted(PACK.iterdir()):
            if fp.is_file() and fp.suffix.lower() in {'.gif', '.jpg', '.jpeg', '.png', '.json'}:
                items.append((fp, 'verify_pack', {}))
    with DB_LOCK:
        conn = _db_connect()
        try:
            conn.executescript(DB_SCHEMA_SQL)
            existing = {
                r[0]: (r[1], r[2])
                for r in conn.execute('SELECT rel_path, size_bytes, sha256 FROM file_assets').fetchall()
            }
            rows = []
            for fp, cat, meta in items:
                rel = fp.resolve().relative_to(BASE.resolve()).as_posix()
                size_bytes = int(fp.stat().st_size)
                prev = existing.get(rel)
                if prev and prev[0] == size_bytes and prev[1]:
                    digest = prev[1]
                else:
                    digest = _sha256_file(fp) if size_bytes <= 64 * 1024 * 1024 else ''
                mime = mimetypes.guess_type(fp.name)[0] or 'application/octet-stream'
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
            if conn.execute('SELECT COUNT(*) FROM duty_window_logs').fetchone()[0] == 0:
                now = datetime.now()
                try:
                    cur_cfg = json.loads(CONFIG.read_text(encoding='utf8'))
                    st, ed = validate(cur_cfg)
                    en = bool(cur_cfg['enabled']) and now < ed
                    act = en and st <= now < ed
                    st_s = st.isoformat(timespec='minutes')
                    ed_s = ed.isoformat(timespec='minutes')
                except Exception:
                    en, act = False, False
                    st_s = now.isoformat(timespec='minutes')
                    ed_s = (now + timedelta(hours=1)).isoformat(timespec='minutes')
                conn.execute(
                    """
                    INSERT INTO duty_window_logs
                        (action, enabled, active, window_start, window_end, source, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    ('startup_init', int(en), int(act), st_s, ed_s, 'startup', ts),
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
                        f'初始化值班时段与匿名摘要数据库，索引 {len(rows)} 个演示与验真元数据',
                        json.dumps({'indexed_assets': len(rows), 'raw_media_retained': False}, ensure_ascii=False),
                        ts,
                    ),
                )
            conn.commit()
        finally:
            conn.close()

def validate(d):
    if not isinstance(d,dict) or type(d.get('enabled')) is not bool:
        raise ValueError('开关参数无效')
    start,end=(datetime.strptime(d[k],'%Y-%m-%dT%H:%M') for k in ('start','end'))
    if not timedelta(0)<end-start<=timedelta(days=1):
        raise ValueError('结束须晚于开始，单次最长 24 小时')
    return start,end

def settings(now=None,update=None):
    now=now or datetime.now()
    with LOCK:
        if update is None:
            try:
                d=json.loads(CONFIG.read_text(encoding='utf8'))
                start,end=validate(d)
            except (OSError,ValueError,TypeError,KeyError):
                start,end=now,now+timedelta(hours=1)
                d={'enabled':False}
        else:
            start,end=validate(update)
            if update['enabled'] and end<=now: raise ValueError('该时段已结束')
            d=update
        enabled=d['enabled'] and now<end
        result=dict(enabled=enabled,start=start.isoformat(timespec='minutes'),end=end.isoformat(timespec='minutes'))
        state=dict(result,active=enabled and start<=now<end)
        if update is not None or enabled!=d['enabled']:
            tmp=CONFIG.with_suffix('.tmp')
            tmp.write_text(json.dumps(result),encoding='utf8')
            tmp.replace(CONFIG)
            action=('window_enable' if enabled else 'window_disable') if update is not None else 'window_auto_expire'
            _record_duty_window(action,state,'api_settings' if update is not None else 'expiry_check')
        return state

def inspect_clip(data,excluded=False):
    before=settings()
    if not before['active']: return dict(status='inactive',reasons=[])
    if excluded: return dict(status='excluded',reasons=[])
    result=analyze(data)
    if before!=settings(): return dict(status='inactive',reasons=[])
    outcome=dict(status='review' if result['reasons'] else 'clear' if result['observed'] else 'unknown',**result)
    _record_analysis_log(outcome,before)
    return outcome


_init_db()

class Handler(BaseHTTPRequestHandler):
    def send(self,obj,code=200,kind='application/json'):
        if not isinstance(obj,bytes): obj=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(obj)))
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(obj)

    def do_GET(self):
        if self.path.startswith('/api/video/'):
            import sys as _vs
            _vr = str(Path(__file__).resolve().parent.parent.parent)
            if _vr not in _vs.path:
                _vs.path.insert(0, _vr)
            from shared.t01_video_core import handle_video_http
            if handle_video_http(self, 'mask', Path(__file__).resolve().parent / 'data' / 'video_jobs.db'):
                return
        prefix='/api/verify-pack'
        if self.path==prefix or self.path.startswith(prefix+'/'):
            try:
                items=json.loads((PACK/'manifest.json').read_text(encoding='utf-8-sig'))
                for item in items:
                    name=item['file']
                    path=PACK/name
                    if path.name!=name or path.suffix not in MEDIA or path.resolve().parent!=PACK.resolve():
                        raise ValueError
                    item['url']=prefix+'/'+name
                    if self.path==item['url']:
                        return self.send(path.read_bytes(),kind=MEDIA[path.suffix])
                if self.path==prefix: return self.send(items)
            except (OSError,ValueError,KeyError,TypeError):
                return self.send({'error':'验真素材不可用'},503)
            return self.send({'error':'无此素材'},404)
        if self.path=='/api/health': return self.send(dict(status='ok',order='08',**settings()))
        if self.path=='/api/settings': return self.send(settings())
        if self.path=='/api/real-samples': return self.send(REAL)
        for name in REAL:
            if self.path=='/api/real-samples/'+name:
                return self.send((BASE/'real_samples'/name).read_bytes(),kind='image/png')
        if self.path=='/api/samples': return self.send(CASES)
        if self.path=='/': return self.send((BASE/'index.html').read_bytes(),kind='text/html; charset=utf-8')
        if self.path=='/favicon.ico': return self.send((BASE/'icon.png').read_bytes(),kind='image/png')
        for key in CASES:
            if self.path=='/samples/'+key+'.gif':
                return self.send((ROOT/(key+'.gif')).read_bytes(),kind='image/gif')
        self.send({'error':'无此资源'},404)

    def do_POST(self):
        if self.path.startswith('/api/video/'):
            import sys as _vs
            _vr = str(Path(__file__).resolve().parent.parent.parent)
            if _vr not in _vs.path:
                _vs.path.insert(0, _vr)
            from shared.t01_video_core import handle_video_http
            if handle_video_http(self, 'mask', Path(__file__).resolve().parent / 'data' / 'video_jobs.db'):
                return
        import os as _os_m8
        _m8_cloud = _os_m8.environ.get('SAIG_BIND_ALL') == '1'
        if self.headers.get('X-Local')!='1' or (not _m8_cloud and self.headers.get('Host') not in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')):
            return self.send({'error':'仅限本机值班台'},403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=LIMIT: return self.send({'error':'文件须在 8 MB 以内'},413)
            data=self.rfile.read(n)
            if self.path=='/api/settings': return self.send(settings(update=json.loads(data)))
            if self.path=='/api/analyze':
                return self.send(inspect_clip(data,self.headers.get('X-Exclude')=='1'))
            self.send({'error':'无此接口'},404)
        except (ValueError,KeyError,TypeError,OSError,EOFError,IndexError,SyntaxError) as e:
            self.send({'error':str(e) if type(e)==ValueError else '请检查时段或图片文件'},400)

if __name__=='__main__':
    import os as _os
    _host = '0.0.0.0' if _os.environ.get('SAIG_BIND_ALL') == '1' else '127.0.0.1'
    if any(not (ROOT/(k+'.gif')).exists() for k in CASES): generate()
    ThreadingHTTPServer((_host,8008),Handler).serve_forever()
