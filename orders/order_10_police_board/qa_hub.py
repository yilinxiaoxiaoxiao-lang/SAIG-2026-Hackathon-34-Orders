"""Run against live specialist engines with an isolated temporary board database."""
import asyncio
from time import monotonic
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import app


async def slow(*args):
    await asyncio.sleep(10)


def check(client):
    for i in range(1,10):
        r=client.post(f'/api/alerts/{i}/reverify')
        assert r.status_code==200 and r.json()['online'],r.text
    for fmt in ('json','markdown','txt','html'):
        r=client.get('/api/report/daily',params={'format':fmt,'download':1})
        assert 'attachment' in r.headers['content-disposition']
    for replacement in (slow,):
        with patch.object(app,'local_json',replacement):
            start=monotonic()
            r=client.post('/api/alerts/1/reverify')
            assert r.status_code==200 and not r.json()['online']
            assert 3.9<monotonic()-start<5
    with patch.object(app,'local_json',side_effect=ConnectionRefusedError):
        assert not client.post('/api/alerts/1/reverify').json()['online']
    raw=(app.RAW/app.FILES[0]).read_bytes()
    files={'file':('img.png',raw)}
    assert client.post('/api/quick-inspect',files=files,data={'engines':'7'}).status_code==422
    d=client.post('/api/quick-inspect',files=files).json()
    assert [r['port'] for r in d['results']]==list(range(8001,8007))
    assert all(r['online'] for r in d['results']),d
    assert client.get('/api/health').json()['alert_count']==24
    params=dict(token=d['token'],engine=1,camera_id='CAM-02',level='medium')
    r=client.post('/api/quick-inspect/enqueue',json=params)
    assert r.status_code==200 and r.json()['status']=='pending'
    assert client.post('/api/quick-inspect/enqueue',json=params).status_code==409
    assert client.get('/api/photos/25').content==raw
    assert client.get('/api/photos/25?marked=true').content!=raw
    import re as _re
    rev_sum = client.post('/api/alerts/25/reverify').json()['summary']
    m = _re.search(r'检出 (\d+) 人', rev_sum)
    assert m and int(m.group(1)) >= 71, rev_sum
    prop=(app.RAW/app.FILES[5]).read_bytes()
    preview=client.post('/api/quick-inspect',files={'file':('prop.png',prop)},data={'engines':'#06'}).json()
    assert len(preview['results'])==1 and preview['results'][0]['online']
    params.update(token=preview['token'],engine=6)
    queued=client.post('/api/quick-inspect/enqueue',json=params).json()
    aid=queued['id']
    assert client.post(f'/api/alerts/{aid}/reverify').json()['summary']==preview['results'][0]['summary']
    assert client.get(f'/api/photos/{aid}?marked=true').content!=prop
    assert not client.get('/api/audit-logs').json()
    client.post('/api/demo/reset')
    assert client.get('/api/alerts/25').json()['active']==0
    assert client.get('/api/health').json()['alert_count']==24
    print('HUB PASS · 9 engines, timeout, offline, 4 downloads, 6-way preview, #06 queue, reset')


if __name__=='__main__':
    app.DB=app.ROOT/'data'/('hub-'+uuid4().hex+'.db')
    try:
        with TestClient(app.app) as client:
            check(client)
    finally:
        app.DB.unlink(missing_ok=True)
