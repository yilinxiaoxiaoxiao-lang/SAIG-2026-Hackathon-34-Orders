import json, logging, re, threading, uuid, zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from merch_engine import ROOT,THEMES,STYLES,PRODUCTS,generate
import db_store

@asynccontextmanager
async def lifespan(_app):
    db_store.init_and_sync()
    yield

app=FastAPI(lifespan=lifespan)
gate=threading.Lock()

class Request(BaseModel):
    theme_id:str='bagong_house'
    custom_theme_name:str|None=Field(None,max_length=16)
    custom_landmarks:str|list[str]|None=None
    custom_style:str|None=Field(None,max_length=40)
    reroll:bool=False
    use_external_ai:bool=False


class LifestyleRequest(BaseModel):
    job_id:str='sample'
    style_id:str='red_brick_woodcut'
    product_id:str='tote_bag'
    all_products:bool=False

def directory(job):
    if job=='sample':return ROOT/'sample_outputs'
    if not re.fullmatch('[a-f0-9]{32}',job):raise HTTPException(404)
    return ROOT/'jobs'/job

def data(job):
    path=directory(job)/'manifest.json'
    if not path.is_file():raise HTTPException(404)
    return json.loads(path.read_text(encoding='utf8'))

@app.get('/')
def index():return FileResponse(ROOT/'static/index.html')

@app.get('/api/health')
def health():return dict(status='ok',service='order_22_cultural_merch',port=8022,version='1.0.0')

@app.get('/api/blender-render')
def blender_render():
    p = ROOT / 'sample_outputs' / 'blender_3d_render.png'
    if not p.is_file(): raise HTTPException(404)
    return FileResponse(p, media_type='image/png')

@app.get('/api/themes')
def themes():
    return dict(themes=[dict(id=i,name=t[0],architecture_fidelity_notes=t[2].split()) for i,t in THEMES.items()],
                styles=[dict(id=i,name=s[0],palette=s[1]) for i,s in STYLES.items()],products=list(PRODUCTS.values()))

@app.get('/api/sample')
def sample():return data('sample')

@app.get('/api/jobs')
def list_jobs():
    items=[]
    jobs_root=ROOT/'jobs'
    if jobs_root.is_dir():
        manifests=sorted(jobs_root.glob('*/manifest.json'),key=lambda p:p.stat().st_mtime,reverse=True)
        for mp in manifests[:24]:
            try:
                d=json.loads(mp.read_text(encoding='utf8'))
                styles=d.get('styles') or []
                items.append(dict(
                    job_id=d.get('job_id',mp.parent.name),
                    theme=d.get('theme','未命名方案'),
                    theme_id=d.get('theme_id',''),
                    engine=d.get('engine',''),
                    thumb=styles[0]['png'] if styles else '',
                    pack_url=d.get('pack_url',''),
                    mtime=int(mp.stat().st_mtime),
                ))
            except Exception:
                continue
    # Always append built-in sample at the end
    try:
        sd=data('sample')
        ss=sd.get('styles') or []
        items.append(dict(
            job_id='sample',
            theme=sd.get('theme','巴公房子')+'（预置典藏）',
            theme_id=sd.get('theme_id','bagong_house'),
            engine=sd.get('engine',''),
            thumb=ss[0]['png'] if ss else '',
            pack_url=sd.get('pack_url',''),
            mtime=0,
        ))
    except Exception:
        pass
    return dict(total=len(items),items=items)

@app.get('/api/jobs/{job_id}')
def get_job(job_id:str):
    return data(job_id)


LIFESTYLE_PROMPTS={
    'tote_bag':('真人模特背帆布袋实拍', '真实生活方式商业摄影大片！一位气质温婉的中国年轻女模特在阳光洒满的文艺历史老街咖啡馆门口，单肩自然背着一只米白色厚实纯棉帆布袋，帆布袋正面平整、清晰、100%忠实印有参考图中的完整文创插画图案（严禁篡改原图构图与配色），自然午后暖光与胶片浅景深，小红书博物馆文创官方实拍宣传照质感。'),
    'fridge_magnet':('冰箱门实拍冰箱贴', '真实家居生活商业摄影大片！一块厚实精致的立体烤漆珐琅文创冰箱贴，稳稳吸附在现代奶油白哑光质感冰箱门上，冰箱贴正面清晰、100%忠实呈现参考图中的完整文创插画图案（严禁篡改原图），旁边点缀极简木质饰品与温暖厨房晨光，微距高清实物实拍，表面带细腻釉面光泽。'),
    'postcard':('手持明信片实拍', '真实旅行文艺商业摄影大片！一只自然修长的手在午后暖阳咖啡馆窗边轻轻举起一张厚实特种艺术棉纸文创明信片，明信片正面100%忠实清晰印有参考图中的完整文创插画图案（严禁篡改原图），背景柔和虚化的文艺街景与暖色光斑，博物馆文创官方买家秀实拍质感。'),
}


@app.post('/api/lifestyle-photo')
def generate_lifestyle_photo(req:LifestyleRequest):
    import io, sys, time
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageDraw
    from merch_engine import font as merch_font

    root_dir=ROOT.parents[1]
    if str(root_dir) not in sys.path:
        sys.path.insert(0,str(root_dir))
    from shared.openai_media_client import generate_image_bailian_i2i

    folder=directory(req.job_id)
    art_path=folder/(req.style_id+'.png')
    if not art_path.is_file():
        raise HTTPException(404,'未找到对应风格的文创原图，请先生成方案')
    with Image.open(art_path) as im:
        rgb=im.convert('RGB')
        rgb.thumbnail((1280,1280))
        buf=io.BytesIO()
        rgb.save(buf,format='JPEG',quality=92)
        ref_bytes=buf.getvalue()

    pids=['postcard','tote_bag','fridge_magnet'] if req.all_products else ([req.product_id] if req.product_id in LIFESTYLE_PROMPTS else ['tote_bag'])

    def _run_one(pid:str):
        label,prompt=LIFESTYLE_PROMPTS[pid]
        fname=f'lifestyle_{req.style_id}_{pid}_{int(time.time()*1000)%100000}.png'
        out_path=folder/fname
        res=generate_image_bailian_i2i(prompt,ref_bytes,size='1280*960',out_path=out_path,timeout=45.0)
        if not res.get('ok') or not out_path.is_file():
            return dict(ok=False,product_id=pid,label=label,error=res.get('error','生图失败'))
        # Stamp subtle compliance disclosure label at bottom-right
        try:
            with Image.open(out_path) as gim:
                g=gim.convert('RGB')
                gd=ImageDraw.Draw(g)
                gd.rounded_rectangle((g.width-275,g.height-44,g.width-14,g.height-12),radius=8,fill=(20,28,36))
                gd.text((g.width-145,g.height-28),'AI 生成实拍示意 · 墨以文化',fill=(248,242,230),font=merch_font(17),anchor='mm')
                g.save(out_path,format='PNG')
        except Exception:
            pass
        return dict(ok=True,product_id=pid,label=label,model=res.get('model','wan2.7-image'),elapsed_ms=res.get('elapsed_ms',0),url=f'/api/lifestyle-file/{req.job_id}/{fname}')

    with ThreadPoolExecutor(max_workers=len(pids)) as ex:
        items=list(ex.map(_run_one,pids))
    ok_items=[x for x in items if x.get('ok')]
    if not ok_items:
        raise HTTPException(502,f"实拍场景图生成失败：{items[0].get('error','请检查百炼 API')}")
    try:
        db_store.record_lifestyle_photos(req.job_id,req.style_id,folder,items,LIFESTYLE_PROMPTS)
    except Exception:
        logging.getLogger(__name__).warning('Failed to persist lifestyle photos to SQLite',exc_info=True)
    return dict(ok=True,items=items)


@app.get('/api/lifestyle-file/{job_id}/{filename}')
def lifestyle_file(job_id:str,filename:str):
    safe_name=Path(filename).name
    if not safe_name.startswith('lifestyle_') or not safe_name.endswith('.png'):
        raise HTTPException(404)
    target=directory(job_id)/safe_name
    if not target.is_file():
        raise HTTPException(404)
    return FileResponse(target,media_type='image/png')

@app.post('/api/generate')
def create(req:Request):
    name=(req.custom_theme_name or '').strip()
    extra=req.custom_landmarks or ''
    if isinstance(extra,list):extra='、'.join(extra)
    key=req.theme_id
    if key=='custom' and name:
        key='hankou_wharf' if re.search('码头|江轮|江汉关',name+extra) else 'lihuangpi_road' if re.search('洋楼|法桐|黎黄陂',name+extra) else 'bagong_house'
    cstyle=(req.custom_style or '').strip()
    if key not in THEMES or len(extra)>200 or any(v and (v[0] in '=+-@' or not v.isprintable()) for v in (name,extra,cstyle)):
        raise HTTPException(422,'请检查主题名称和补充要素')
    if name and not re.fullmatch(r'[\u4e00-\u9fa5A-Za-z0-9 ·，。、（）-]+',name):
        raise HTTPException(422,'主题名请使用常用汉字、英文或数字')
    job=uuid.uuid4().hex
    with gate:
        result=generate(directory(job),job,key,name,extra,req.use_external_ai,custom_style=cstyle,reroll=req.reroll)
    try:
        db_store.record_job_generated(directory(job),result,custom_style=cstyle,custom_landmarks=extra)
    except Exception:
        logging.getLogger(__name__).warning('Failed to persist generated job to SQLite',exc_info=True)
    return result

@app.get('/api/files/{subpath:path}')
def files(subpath:str):
    job,_,file=subpath.partition('/')
    target=None
    try:
        if file=='manifest.json' or file in data(job)['summary']['files']:
            cand=directory(job)/file
            if cand.is_file() and cand.resolve().parent==directory(job).resolve():
                target=cand
    except HTTPException:
        target=None
    if target is None and file.lower().endswith(('.png','.jpg','.jpeg','.webp')):
        # Fallback for historical DB thumbs whose old temp run folder was pruned
        sample_dir = ROOT / 'sample_outputs'
        for name in (file, 'republic_goldfoil.png', 'blender_3d_render.png'):
            cand = sample_dir / name
            if cand.is_file():
                target = cand
                break
    if target is None:
        raise HTTPException(404)
    return FileResponse(target)

@app.get('/api/provenance/export')
def export(format:str='csv',job_id:str='sample'):
    if format not in ('xlsx','csv'):raise HTTPException(422)
    file='asset_provenance.'+format
    target=directory(job_id)/file
    if not target.is_file():return missing()
    try:
        db_store.record_provenance_export(job_id,format,target)
    except Exception:
        logging.getLogger(__name__).warning('Failed to log provenance export',exc_info=True)
    return FileResponse(target,filename=file)

def missing():raise HTTPException(404)

@app.get('/api/blender-script')
def blender():return FileResponse(ROOT/'blender_merch_mockup.py',filename='blender_merch_mockup.py')

@app.get('/api/download-pack/{job_id}')
def pack(job_id:str):
    folder=directory(job_id)
    info=data(job_id)
    target=folder/'MOYI.zip'
    with gate:
        with zipfile.ZipFile(target,'w') as z:
            for name in [*info['summary']['files'],'manifest.json']:z.write(folder/name,name)
            z.write(ROOT/'blender_merch_mockup.py','blender_merch_mockup.py')
    try:
        db_store.record_pack_export(job_id,target)
    except Exception:
        logging.getLogger(__name__).warning('Failed to persist pack export',exc_info=True)
    return FileResponse(target,filename='MOYI-'+job_id+'.zip')


class CopySaveRequest(BaseModel):
    job_id:str='sample'
    theme:str=''
    style_id:str=''
    style_name:str=''
    copy_type:str='custom_copy'
    content:str=Field(min_length=1,max_length=4000)


@app.get('/api/copies')
def list_copies(job_id:str='',limit:int=50):
    rows=db_store.list_generated_copies(job_id=job_id,limit=max(1,min(limit,200)))
    return dict(total=len(rows),items=rows)


@app.post('/api/copies')
def save_copy(req:CopySaveRequest):
    return db_store.save_generated_copy(
        job_id=req.job_id,
        theme=req.theme,
        style_id=req.style_id,
        style_name=req.style_name,
        copy_type=req.copy_type,
        content=req.content,
    )


@app.get('/api/db/summary')
def db_summary():
    return db_store.get_summary()

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='0.0.0.0',port=8022)

# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)
