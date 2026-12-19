"""Run offline. Only temporary configuration is modified."""
import json
import socket
import uuid
import time
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import app
from generate_traffic_samples import scene


def iou(a,b):
    common=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    area=lambda p:(p[2]-p[0])*(p[3]-p[1])
    return common/(area(a)+area(b)-common)


def run(client):
    assert client.get('/api/health').status_code==200
    page=client.get('/').text
    assert 'https://' not in page and 'http://' not in page and 'canvas' in page
    truth=json.loads((app.SAMPLES/'ground_truth.json').read_text())
    tp,gt,pred=Counter(),Counter(),Counter()
    hits=events=fp=0
    times=[]
    for name,labels in truth['frames'].items():
        files={'image':(name,(app.SAMPLES/name).read_bytes()),'previous':('prev.jpg',(app.SAMPLES/'previous'/name).read_bytes())}
        start=time.perf_counter()
        r=client.post('/api/analyze',files=files)
        times.append(time.perf_counter()-start)
        assert r.status_code==200,r.text
        result=r.json()
        assert set(result)=={'points','objects','counts','ms'}
        objects=result['objects']
        assert Counter(o['kind'] for o in objects)==result['counts']
        gt.update(t['kind'] for t in labels)
        events+=sum(t['restricted'] for t in labels)
        remaining=labels.copy()
        for o in objects:
            assert set(o)=={'kind','box','center','reasons','speed','nearby'}
            kind=o['kind']
            pred[kind]+=1
            best=max((t for t in remaining if t['kind']==kind),key=lambda t:iou(t['box'],o['box']),default=None)
            matched=best and iou(best['box'],o['box'])>=.5
            if matched:
                tp[kind]+=1
                remaining.remove(best)
            if '车辆进入禁行区' in o['reasons']:
                if matched and best['restricted']:
                    hits+=1
                else:
                    fp+=1
        print(name,result['counts'],'miss:',[t['kind'] for t in remaining],round(times[-1]*1000,1),'ms')
        if name=='01.jpg':
            sample=files
            first=objects
    print('TP / truth / predicted',tp,gt,pred,'zone',hits,events,'FP',fp)
    assert len(times)==10 and max(times)<=1
    for k in gt:
        assert tp[k]/(gt[k]+pred[k]-tp[k])>=.90,k
    assert hits/events>=.90 and fp==0
    risk=next(o for o in first if '高速穿行风险' in o['reasons'])
    assert '密集人车交汇' in risk['reasons'] and abs(risk['speed']-18)<2
    assert client.post('/api/review',json=dict(decision='确认风险',box=risk['box'],reasons=risk['reasons'])).is_success
    assert app.read('reviews.json',[])[0]['decision']=='确认风险'
    assert client.post('/api/zone',json={'points':[[0,0],[1,1],[0,1],[1,0]]}).status_code==422
    points=[[0,0],[.02,0],[.02,.02],[0,.02]]
    assert client.post('/api/zone',json={'points':points}).is_success
    assert json.loads((app.DATA/'zone.json').read_text())==client.get('/api/zone').json()['points']==points
    single=client.post('/api/analyze',files={'image':sample['image']}).json()
    assert all('车辆进入禁行区' not in o['reasons'] and o['speed'] is None for o in single['objects'])
    assert client.post('/api/zone',json={'points':app.DEFAULT}).is_success
    assert client.post('/api/analyze',files={'image':('bad.jpg',b'bad')}).status_code==400
    false=0
    for minute in range(60):
        frame,_,labels=scene(100+minute,negative=True)
        assert not any(t['restricted'] for t in labels)
        false+=sum('车辆进入禁行区' in o['reasons'] for o in app.analyze(frame)['objects'])
    print('Simulated 1h, 1 capture/min, restricted-zone false alarms:',false)
    assert false<=1
    assert {p.name for p in app.DATA.iterdir()}=={'zone.json','reviews.json'}
    print('PASS offline API, schema, detection, zone, motion, review, latency, simulated negatives')


if __name__=='__main__':
    tmp=app.ROOT/('.test-'+uuid.uuid4().hex)
    tmp.mkdir()
    try:
        with patch.object(app,'DATA',tmp), TestClient(app.app) as client:
            with patch.object(socket.socket,'connect',side_effect=AssertionError('network disabled')):
                run(client)
    finally:
        for name in ('zone.json','reviews.json'):
            (tmp/name).unlink(missing_ok=True)
        tmp.rmdir()
