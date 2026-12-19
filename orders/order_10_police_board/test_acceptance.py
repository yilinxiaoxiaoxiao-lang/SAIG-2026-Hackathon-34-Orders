from collections import Counter
from datetime import datetime
from io import BytesIO
from uuid import uuid4
import re
import sqlite3
from PIL import Image
from fastapi.testclient import TestClient
import app

def check(name,condition):
    if not condition:
        raise AssertionError(name)
    print('PASS',name)

def run(client):
    captured = []
    def get(path,**params):
        r = client.get(path,params=params)
        assert r.status_code==200,(path,r.text[:100])
        captured.append(r.text)
        return r
    def post(path,**body):
        r = client.post(path,json=body)
        assert r.status_code==200,r.text
        captured.append(r.text)
        return r.json()

    page = get('/').text
    h = get('/api/health').json()
    check('offline health',h==dict(status='ok',service='order_10_police_board',port=8010,
                                    offline_mode=True,face_recognition=False,alert_count=24))
    m = get('/api/meta').json()
    def listing(**args):
        return get('/api/alerts',**args).json()['items']
    data = listing()
    cats = Counter(a['category'] for a in data)
    check('9 categories / 9 cameras / 24 alerts',len(data)==24 and len(cats)==len(m['categories'])==9
          and set(cats)=={c['id'] for c in m['categories']} and set(cats.values())=={2,3}
          and {a['camera_id'] for a in data}=={c['id'] for c in m['cameras']} and len(m['cameras'])==9)
    for a in data:
        path = a['frame_url']
        assert path.startswith('/static/frames/') and (app.ROOT/path[1:]).is_file()
        with Image.open(BytesIO(client.get(path).content)) as im:
            assert im.format=='PNG' and im.size==(640,360)
            im.verify()
    check('24 valid unique PNG files',len({a['frame_url'] for a in data})==24)
    for key in ('category','level','status','camera_id'):
        for val in {a[key] for a in data}:
            assert listing(**{key:val})==[a for a in data if a[key]==val]
    check('filters and sentence search',len(listing(q='查找红色外套的人'))==4 and
          len(listing(q='电动自行车',level='medium'))==3 and listing(q='巴公房子') and
          listing(q='倒地',camera_id='CAM-03') and not listing(q='空结果测试'))
    path = '/api/alerts/1'
    expected = []
    before = 'pending'
    for action,after in [('confirm','confirmed'),('false_positive','false_positive'),('resolve','resolved')]:
        note = '模拟现场核实 '+action
        result = post(path+'/review',action=action,operator_id='JA-0108',note=note)
        log = result['audit_logs'][0]
        datetime.fromisoformat(log['created_at'])
        assert log==dict(id=len(expected)+1,alert_id=1,operator_id='JA-0108',action=action,
                         from_status=before,to_status=after,note=note,created_at=log['created_at'])
        expected.insert(0,log)
        assert result['status']==after and result['note']==note and result['audit_logs']==expected
        assert get(path).json()==result and listing(status=after)[0]['id']==1
        before = after
    check('audit API',get('/api/audit-logs',operator_id='JA-0108',alert_id=1).json()==expected
          and not get('/api/audit-logs',operator_id='JA-9999').json()
          and get('/api/audit-logs',action='resolve').json()==expected[:1])
    with app.database() as db:
        assert app.rows(db,'SELECT * FROM audit_logs ORDER BY id DESC')==expected
        assert tuple(db.execute('SELECT status,note FROM alerts WHERE id=1').fetchone())==('resolved',note)
        for sql in ("UPDATE audit_logs SET note=''","DELETE FROM audit_logs"):
            try:
                db.execute(sql)
            except sqlite3.IntegrityError:
                continue
            raise AssertionError('audit mutation allowed')
    check('SQLite review and append-only triggers',True)
    url = '/api/report/daily'
    r = get(url).json()
    check('JSON daily report',r['kpi']['closure_rate']==4.2 and r['percent']['pending']==95.8
          and len(r['categories'])==9 and sum(r['categories'].values())==24 and len(r['top5'])==5
          and r['audit_logs']==expected and app.NOTICE in r['notice'])
    for fmt in ('markdown','html','txt'):
        res = get(url,format=fmt,download=1)
        check(fmt+' download','attachment' in res.headers['content-disposition'] and
              all(t in res.text for t in [app.NOTICE,'分类统计','占比','95.8%','高发点位','处置明细',note,*r['categories']]))
    post('/api/demo/reset')
    check('archive reset',len(listing(status='pending'))==24 and get('/api/audit-logs').json()==expected
          and not get(url).json()['audit_logs'] and get(path).json()['active']==0)
    files = [app.ROOT/p for p in ('app.py','generate_mock_frames.py','ONE_PAGER.md','DEMO_SCRIPT_5MIN.md')]
    files.extend(p for p in (app.ROOT/'static').rglob('*') if p.is_file() and p.suffix!='.png')
    sources = [p.read_text(encoding='utf-8-sig') for p in files]
    combined = '\n'.join(sources+captured)
    check('notice and terminology',app.NOTICE in page and all('AI 风险提示' in s and '人工复核' in s
          for s in (page,sources[2],sources[3])) and '\u5947\u88c5\u5f02\u670d' not in combined)
    check('no CDN or cloud requests',not re.search(r'https?://|googleapis\.com|jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com',
          '\n'.join(sources[4:]+captured),re.I) and not re.search(r'\b(requests|httpx|aiohttp|urllib|socket)\b|https?://',''.join(sources[:2])))
    check('no identity fields or recognition routes',not re.search(
          r'身份证号|真实姓名|id_card|identity_number|face_id|/api/[^"\s]*(?:face|biometric)|\b\d{17}[\dxX]\b',combined,re.I))

if __name__=='__main__':
    app.DB = app.ROOT/'data'/('acceptance-'+uuid4().hex+'.db')
    try:
        with TestClient(app.app) as client:
            run(client)
        print('ALL PASS')
    except Exception as exc:
        print('FAIL',repr(exc))
        raise
    finally:
        app.DB.unlink(missing_ok=True)
