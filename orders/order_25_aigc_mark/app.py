import io, json, sys
from PIL import Image
from pathlib import Path
from urllib.parse import quote
from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, Form, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import detector, metadata_io, registry_db as db, similarity_engine as sim, web_audit

ROOT=Path(__file__).resolve().parent
sys.path.append(str(ROOT.parents[1]/'shared'))


@asynccontextmanager
async def lifespan(app):
    db.init()
    yield


app=FastAPI(title='墨以文化 · AIGC 作品自查',lifespan=lifespan,
            description='仅供合规自查与增补登记，严禁且绝不提供任何去除或擦除他人标识的功能。')


app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')

@app.get('/')
def index():
    return FileResponse(ROOT/'static/index.html')


@app.get('/api/samples')
def sample_list():
    return json.loads((ROOT/'sample_images/ground_truth.json').read_text('utf8'))


@app.get('/api/samples/{filename}')
def sample_image(filename:str):
    if filename not in {item['filename'] for item in sample_list()}:
        raise HTTPException(404,'样本不存在')
    return FileResponse(ROOT/'sample_images'/filename)


@app.get('/api/health')
def health():
    return dict(status='ok',service='aigc-mark-compliance',port=8025)


@app.get('/api/corpus')
def list_corpus():
    return dict(total=len(sim.get_corpus()),items=[{k:v for k,v in it.items() if k in ('id','filename','title','platform','model_hint','license','phash_hex','dhash_hex')} for it in sim.get_corpus()])


@app.get('/api/corpus/image/{filename}')
def corpus_image(filename:str):
    p=sim.CORPUS_DIR/Path(filename).name
    if not p.is_file():
        raise HTTPException(404,'样本不存在')
    return FileResponse(p)


@app.post('/api/similarity/check')
def similarity_check(file:UploadFile):
    data=file.file.read(60*1024*1024+1)
    if len(data)>60*1024*1024:
        raise HTTPException(413,'单文件上限 60 MB')
    try:
        res=sim.analyze_similarity(file.filename or 'upload.png',data)
    except Exception as e:
        raise HTTPException(422,f'作品解析失败：{e}') from e
    db.record_media_asset(
        'similarity_uploads',
        file.filename or 'upload.png',
        data,
        event_type='similarity_check',
        summary=f"相似度与来源核查：{file.filename or 'upload.png'}",
        meta={
            'predicted_class':(res.get('forensics') or {}).get('predicted_class',''),
            'top_duplicate_rate':res.get('top_duplicate_rate',0),
        },
    )
    return res


@app.post('/api/similarity/demo/{sample_id}')
def similarity_demo(sample_id:str):
    corpus=sim.get_corpus()
    target=next((it for it in corpus if it['id']==sample_id), corpus[0] if corpus else None)
    if not target:
        raise HTTPException(404,'参考库为空')
    return sim.analyze_similarity(target['filename'],target['path'].read_bytes())


@app.post('/api/similarity/web-audit')
def similarity_web_audit(file:UploadFile|None=None, sample_id:str=Form('')):
    if file is not None and file.filename:
        raw=file.file.read(60*1024*1024+1)
        if len(raw)>60*1024*1024:
            raise HTTPException(413,'单文件上限 60 MB')
        fname=file.filename
    else:
        corpus=sim.get_corpus()
        target=next((it for it in corpus if it['id']==sample_id), corpus[0] if corpus else None)
        if not target:
            raise HTTPException(404,'请先上传图片或选择样本')
        raw=target['path'].read_bytes()
        fname=target['filename']
    try:
        frame,kind,_=sim._extract_frame_from_bytes(fname,raw)
        if kind=='video':
            raw=sim.cv2.imencode('.jpg',frame)[1].tobytes()
            fname='frame.jpg'
        elif not fname.lower().endswith(('.png','.jpg','.jpeg','.webp')):
            raw=sim.cv2.imencode('.png',frame)[1].tobytes()
            fname='image.png'
    except Exception as exc:
        raise HTTPException(422,'媒体解析失败') from exc
    return web_audit.run_codex_web_audit(raw,fname)


def process(file,func,**kw):
    data=file.file.read(25*1024*1024+1)
    if len(data)>25*1024*1024:
        raise HTTPException(413,'单图上限 25 MB')
    try:
        return func(data,**kw)
    except Exception as e:
        raise HTTPException(422,f'{file.filename} 图片或元数据无效，请检查格式、尺寸和字段长度') from e


@app.post('/api/detect/single')
def single(file:UploadFile):
    captured=[]
    def _detect(raw,**kw):
        captured.append(raw)
        return detector.detect(raw,**kw)
    res=process(file,_detect,filename=file.filename)
    if captured:
        db.record_media_asset(
            'verified_uploads',
            file.filename or 'upload.png',
            captured[0],
            event_type='detect_single',
            summary=f"单图标识检测：{file.filename or 'upload.png'} -> {res.get('compliance_status','')}",
            meta={
                'compliance_status':res.get('compliance_status',''),
                'explicit_mark_detected':bool(res.get('explicit_mark_detected')),
                'implicit_mark_detected':bool(res.get('implicit_mark_detected')),
                'predicted_class':(res.get('forensics') or {}).get('predicted_class',''),
            },
        )
    return res


@app.post('/api/detect/batch')
def batch(files:list[UploadFile]):
    results=[single(f) for f in files]
    db.record_audit('detect_batch',f'批量标识检测 {len(results)} 张',{'total':len(results)})
    return dict(total=len(files),results=results)


@app.post('/api/detect/sample-batch')
def samples():
    folder=ROOT/'sample_images'
    results=[]
    for expected in json.loads((folder/'ground_truth.json').read_text('utf8')):
        name=expected['filename']
        r=detector.detect((folder/name).read_bytes(),name)
        r.update(correct=r['explicit_mark_detected']==expected['has_explicit_mark'],expected=expected)
        results.append(r)
    correct=sum(r['correct'] for r in results)
    db.record_audit('detect_sample_batch',f'标准样本批检 {correct}/{len(results)}',{'total':len(results),'correct':correct})
    return dict(total=len(results),results=results,correct=correct,accuracy=correct/len(results))


@app.post('/api/detect/advice')
def advice(body:dict):
    status=body.get('compliance_status')
    if status not in detector.STATUS:
        status=detector.STATUS[2*bool(body.get('explicit_mark_detected'))+bool(body.get('implicit_mark_detected'))]
    rule=['暂缓发布，确认来源后补齐醒目提示和生成主体、编号。','请在图片适当位置添加清晰的 AI 生成提示。',
          '向生成方核实主体及编号，增补元数据并回读。','请人工确认角标文义和生成编号。'][detector.STATUS.index(status)]
    rule+='核对素材授权，发布时主动声明并使用平台标识功能。'
    try:
        from llm_client import chat_completion
        answer=chat_completion([dict(role='user',content='依据《人工智能生成合成内容标识办法》，仅建议补充标识和核对版权，80字内。图片自查结果为'+status)],timeout=15,max_tokens=200)['content']
        if answer.strip():
            return dict(source='DeepSeek',advice=answer)
    except Exception:
        pass
    return dict(source='本地规则',advice=rule)


@app.post('/api/metadata/read')
def read(file:UploadFile):
    res=process(file,metadata_io.read)
    db.record_audit(
        'metadata_read',
        f"读取隐式元数据：{file.filename or 'upload'}",
        {'filename':file.filename or 'upload','format':res.get('format',''),'has_implicit_mark':bool(res.get('has_implicit_mark'))},
    )
    return res


@app.post('/api/metadata/write')
def write(file:UploadFile,content_producer:str=Form('墨以文化创作中心'),produce_id:str=Form(''),label:str=Form('1'),
          content_propagator:str=Form(''),propagate_id:str=Form(''),reserved_code1:str=Form(''),
          reserved_code2:str=Form(''),author:str=Form(''),model_name:str=Form(''),license_type:str=Form('')):
    values={k:v.strip() for k,v in locals().items() if k in metadata_io.FIELDS}
    if not values['content_producer']:
        raise HTTPException(422,'请填写生成主体')
    def encode(raw):
        with Image.open(io.BytesIO(raw)) as image:
            source = image.format
        return (*metadata_io.write(raw,**values),source)
    data,pid,fmt,source=process(file,encode)
    out_name=f"{Path(file.filename or 'aigc').stem}_{pid or 'meta'}.{fmt.lower()}"
    db.record_media_asset(
        'marked_outputs',
        out_name,
        data,
        event_type='metadata_write',
        summary=f'写入隐式标识：{pid} ({fmt})',
        meta={'produce_id':pid,'content_producer':values['content_producer'],'output_format':fmt,'input_format':source},
    )
    return Response(data,media_type='image/'+fmt.lower(),headers={
        'Content-Disposition':'attachment; filename="aigc.'+fmt.lower()+'"',
        'X-Produce-ID':quote(pid,safe=''),'X-Output-Format':fmt,'X-Input-Format':source})


@app.get('/api/registry')
def registry(q:str='',status:str=''):
    rows=db.query(q,status)
    return dict(total=len(rows),items=rows)


@app.post('/api/registry')
def create(body:dict[str,str]):
    return update_row(body,None)


def update_row(body,item_id):
    try:
        saved=db.save(body,item_id)
    except KeyError:
        raise HTTPException(404,'记录不存在')
    except ValueError as e:
        raise HTTPException(422,str(e))
    db.record_audit(
        'registry_saved',
        f"登记台账记录 #{saved['id']}：《{saved['work_title']}》",
        {'id':saved['id'],'work_title':saved['work_title'],'compliance_status':saved['compliance_status']},
    )
    return saved


@app.put('/api/registry/{item_id}')
def update(item_id:int,body:dict):
    return update_row({k:v for k,v in body.items() if k in db.KEYS and isinstance(v,str)},item_id)


@app.get('/api/registry/export/{kind}')
def export(kind:str,q:str='',status:str=''):
    types={'csv':'text/csv','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
    if kind not in types:
        raise HTTPException(404)
    return Response(db.export(kind,q,status),media_type=types[kind],
                    headers={'Content-Disposition':f'attachment; filename="registry.{kind}"'})


if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='0.0.0.0',port=8025)

# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)
