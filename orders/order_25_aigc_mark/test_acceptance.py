import codecs, csv, io, json, re, uuid
from unittest.mock import patch
from urllib.parse import unquote
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from app import app, ROOT, db, metadata_io

folder=ROOT/'sample_images'


def check(c):
    health=c.get('/api/health')
    assert health.status_code==200 and health.json()==dict(status='ok',service='aigc-mark-compliance',port=8025)
    truth=json.loads((folder/'ground_truth.json').read_text('utf8'))
    files=[('files',(t['filename'],(folder/t['filename']).read_bytes())) for t in truth]
    rows=c.post('/api/detect/batch',files=files).raise_for_status().json()['results']
    assert len(rows)==len(truth)==20
    hits=0
    for r,t in zip(rows,truth):
        ok=r['explicit_mark_detected']==t['has_explicit_mark']
        hits+=ok
        print(r['filename'],r['detected_corner'],r['confidence'],'PASS' if ok else 'MISS')
        assert r['filename']==t['filename'] and r['implicit_mark_detected']==t['has_implicit_mark']
        assert r['annotated_preview'].startswith('data:image/jpeg;base64,')
        if ok and t['has_explicit_mark']:
            assert r['detected_corner']==t['expected_corner'] and r['bbox']
    print(f'Explicit {hits}/20 ({hits*5}%)')
    assert hits>=19 and c.post('/api/detect/sample-batch').json()['correct']==hits
    assert c.post('/api/detect/single',files={'file':files[0][1]}).json()['explicit_mark_detected']
    assert c.post('/api/detect/single',files={'file':('bad.png',b'bad')}).status_code==422
    with patch.dict('sys.modules',{'llm_client':None}):
        assert c.post('/api/detect/advice',json={}).json()['source']=='本地规则'
    for name,fmt in [('marked_01.png','PNG'),('marked_02.jpg','JPEG')]:
        data=(folder/name).read_bytes()
        prior=metadata_io.read(data)['parsed_metadata']
        for pid in ['MYWH-0001','墨以-002']:
            values=dict(content_producer='墨以文化',produce_id=pid,label='1',content_propagator='编辑部',
                        propagate_id='传播-01',reserved_code1='SAGI-25',reserved_code2='二',
                        author='王小雨',model_name='测试模型',license_type='原创自制')
            r=c.post('/api/metadata/write',files={'file':(name,data)},data=values).raise_for_status()
            assert r.headers['Content-Disposition'].startswith('attachment')
            assert unquote(r.headers['X-Produce-ID'])==pid and r.headers['X-Output-Format']==fmt
            data=r.content
            d=c.post('/api/metadata/read',files={'file':(name,data)}).json()
            m=d['parsed_metadata']
            assert d['format']==fmt and d['has_implicit_mark']
            assert m['PreviousAIGC']==prior['AIGC'] and m['PreviousMetadata']==prior
            for k,v in metadata_io.FIELDS.items():
                assert m['AIGC'].get(v,m.get(v))==values[k]
            for key in (['AIGC','AIGC_META'] if fmt=='PNG' else ['UserComment','ImageDescription']):
                assert json.loads(d['raw_fields'][key])==m
            prior=m
        print(fmt,'10/10 fields + history PASS')
    path='/api/registry'
    assert c.get(path).json()['total']==5
    item=c.post(path,json={'work_title':'验收测试','author':'张三','notes':'=1+1'}).json()
    c.put(path+'/'+str(item['id']),json={'author':'李四'}).raise_for_status()
    result=c.get(path,params={'q':'李四','status':'风险待核查'}).json()
    assert result['total']==1 and result['items'][0]['work_title']=='验收测试'
    raw=c.get(path+'/export/csv').content
    assert raw.startswith(codecs.BOM_UTF8)
    table=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    assert len(table)==7 and table[0]==db.HEAD and table[1][3]=='李四' and table[1][12]=="'=1+1"
    sheet=load_workbook(io.BytesIO(c.get(path+'/export/xlsx').content)).active
    assert sheet.title=='版权与素材来源台账' and sheet.max_row==8 and sheet['B8'].value==6
    assert [[str(v or '') for v in row] for row in sheet.values][:-1]==table
    print('Registry CRUD (create/read/update), CSV, XLSX PASS')
    html=c.get('/').text
    source=(ROOT/'app.py').read_text('utf8')
    banned=r'remove|erase|strip[_/-]?(?:mark|watermark|aigc)|inpaint|clean[_/-]?mark|delabel|去水印|消除标识'
    assert not re.search(banned,source+' '.join(r.path for r in app.routes)+html,re.I)
    assert not re.search('去除|擦除|删除', ''.join(re.findall(r'<button[^>]*>(.*?)</button>',html,re.S)))
    for s in (html,source):
        assert '严禁且绝不提供任何去除或擦除他人标识的功能' in s
    for name in ('ONE_PAGER.md','DEMO_SCRIPT_5MIN.md'):
        assert len((ROOT/name).read_text('utf8'))>300
    print('Boundary + documents PASS')


if __name__=='__main__':
    from contextlib import ExitStack
    with ExitStack() as stack:
        path=ROOT/('test-'+uuid.uuid4().hex+'.db')
        stack.callback(path.unlink,missing_ok=True)
        stack.enter_context(patch.object(db,'DB',path))
        client=stack.enter_context(TestClient(app))
        check(client)
    print('ALL PASS')


