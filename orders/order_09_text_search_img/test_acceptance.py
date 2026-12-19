"""本地验收。对库外网络连接设陷阱，逐题按独立期望 ID 核验。"""
import ast
import json
import re
from io import BytesIO
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from zipfile import ZipFile
from fastapi.testclient import TestClient
from PIL import Image
from gallery_config import ROOT

def check():
    import app
    records=json.loads((ROOT/'index.json').read_text('utf8'))
    quiz=json.loads((ROOT/'questions.json').read_text('utf8'))
    assert len(records)==len(app.DATA)==32 and len(quiz)==10
    assert all(set(r)=={'id','time','camera','location','regions'} for r in records)
    assert all(len(r['checks'])==3 and min(r['checks'].values())>=.60 for r in app.DATA.values())
    assert app.verify(Image.new('RGB',(640,360),'lime'),records[0]['regions']['上衣'])==0
    for file in ['app.py','generate_gallery.py','gallery_config.py']:
        tree=ast.parse((ROOT.parent/file).read_text('utf-8-sig'))
        allowed={'pathlib','datetime','io','zipfile','time','json','re','fastapi','PIL','gallery_config','uvicorn','random'}
        for n in ast.walk(tree):
            if isinstance(n,(ast.Import,ast.ImportFrom)):
                for module in ([n.module] if isinstance(n,ast.ImportFrom) else [a.name for a in n.names]):
                    assert module.split('.')[0] in allowed,module
    with TestClient(app.app) as client:
        assert client.get('/api/health').status_code==200
        page=client.get('/')
        assert page.status_code==200 and "default-src 'self'" in page.headers['content-security-policy']
        assert not re.search(r'https?://|wss?://|sendBeacon|type=.file|WebSocket',page.text,re.I)
        assert all(r.path in {'/','/api/health','/api/options','/api/search','/api/image/{i}','/api/export'} for r in app.app.routes)
        assert len(client.get('/api/options').json()['examples'])==10
        def find(**params):
            r=client.get('/api/search',params=params)
            assert r.status_code==200,r.text
            return r.json()['items']
        hits=0
        times=[]
        for case in quiz:
            t=perf_counter()
            items=find(q=case['query'])
            times.append((perf_counter()-t)*1000)
            ids=[a['id'] for a in items[:5]]
            hits+=case['expected'] in ids
            assert all(a['reasons'] and 0<=a['confidence']<=100 for a in items)
            print(case['query'],ids,round(times[-1],2),'ms')
        assert hits>=9 and max(times)<=1000
        print(f'PASS Top-5 {hits}/10, max {max(times):.2f} ms')
        for cams in [[1],[2,3],[1,4]]:
            for start,end in [('00:00','23:59'),('15:24','18:02'),('07:15','07:15')]:
                expected={a['id'] for a in records if a['camera'] in cams and start<=a['time']<=end}
                assert {a['id'] for a in find(camera=cams,start=start,end=end)}==expected
        assert not find(q='黎黄陂路',camera=2)
        assert not find(q='不存在的描述')
        assert [a['id'] for a in find(q='下午三点以后红衣服黑书包',camera=1,end='15:24')]==[1]
        assert len(find())==32
        assert client.get('/api/image/0').status_code==404
        assert client.post('/api/export',json=[]).status_code==422
        assert client.post('/api/export',json=[99]).status_code==404
        ids=[a['id'] for a in find(camera=[1,3],start='12:00')]
        assert len(ids)>1
        r=client.post('/api/export',json=ids)
        assert r.headers['content-type']=='application/zip'
        with ZipFile(BytesIO(r.content)) as z:
            assert z.testzip() is None and len(z.namelist())==len(ids)
            for i in ids:
                r=client.get(f'/api/image/{i}?download=true')
                assert 'attachment' in r.headers['content-disposition']
                assert z.read(f'CAM{app.DATA[i]["camera"]:02}-{i:02}.png')==r.content==(ROOT/f'{i:02}.png').read_bytes()
        print('PASS filters / pixel checks / downloads / ZIP / offline & identity guard checks')

if __name__=='__main__':
    import socket
    original=socket.socket.connect
    def local(sock,address):
        assert address[0] in ('127.0.0.1','::1'),address
        return original(sock,address)
    with patch('socket.socket.connect',local):
        check()
    print('ALL PASS')
