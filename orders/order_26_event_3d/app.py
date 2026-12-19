from contextlib import asynccontextmanager
import json, re, uuid, shutil
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import Request as HttpRequest
from fastapi import Body, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
import engine as e
import brief_parser
import blender_scene_builder as blender
import db

UPLOADS=e.DATA/"uploads"
UPLOADS.mkdir(exist_ok=True)

@asynccontextmanager
async def lifespan(app):
    e.catalog()
    for key in e.PRESETS:
        ensure_delivery(e.SAMPLES/key)
    db.init_and_sync()
    yield

app=FastAPI(title="蜂鸟创意 · 活动布置", lifespan=lifespan)
app.mount("/static",StaticFiles(directory=e.ROOT/"static"))
app.mount("/uploads",StaticFiles(directory=UPLOADS))

@app.middleware("http")
async def local_handoff(request:HttpRequest,call_next):
    response=await call_next(request)
    origin=request.headers.get("origin","")
    if request.method=="GET" and "/handoff/" in request.url.path and re.fullmatch(
            r"https?://[a-zA-Z0-9.-]+:(8027|8029)",origin):
        if urlsplit(origin).hostname in {"127.0.0.1","localhost",request.url.hostname}:
            response.headers["Access-Control-Allow-Origin"]=origin
            response.headers.append("Vary","Origin")
    return response

def ensure_delivery(path):
    with e.package_lock:
        source=Path(e.delivery.__file__).stat().st_mtime_ns
        if any(not (path/name).is_file() or (path/name).stat().st_mtime_ns<source
               for name in ("proposal.pdf","print_spec.xlsx","package.zip")):
            e.package(path)
    return path

@app.get("/")
def index():
    return FileResponse(e.ROOT/"static/index.html")

@app.post("/api/parse-brief")
async def parse_brief(payload:dict=Body(...)):
    return await brief_parser.parse(str(payload.get("text") or ""))

@app.get("/api/health")
def health():
    return dict(status="ok",service="order_26_event_3d",port=8026)

@app.get("/api/presets")
def presets():
    return [preset(k) for k in e.PRESETS]

@app.get("/api/presets/{preset_id}")
def preset(preset_id:str):
    if preset_id not in e.PRESETS:
        raise HTTPException(404,"没有该场地")
    return e.read(e.SAMPLES/preset_id/"plan.json")

@app.get("/api/price-catalog")
def rates():
    return e.catalog()

@app.put("/api/price-catalog")
def change(c:e.Catalog):
    return e.save_catalog(c)

@app.post("/api/price-catalog/reset")
def reset():
    return e.save_catalog(e.defaults())

@app.post("/api/upload-photo")
def photo(file:UploadFile,back_photo:UploadFile|None=None,left_photo:UploadFile|None=None,right_photo:UploadFile|None=None):
    result=save_photo(file)
    for angle,extra in (("back_photo",back_photo),("left_photo",left_photo),("right_photo",right_photo)):
        if extra is not None:
            result[angle]=save_photo(extra)["url"]
    return result

def save_photo(file):
    if file.size and file.size>12*1024**2:
        raise HTTPException(413,"图片上限 12 MB")
    name=uuid.uuid4().hex+".jpg"
    try:
        with Image.open(file.file,formats=["PNG","JPEG","WEBP","BMP"]) as src:
            if src.width*src.height>24000000:
                raise HTTPException(413,"图片超过 2400 万像素")
            im=ImageOps.exif_transpose(src).convert("RGB")
            out_photo=UPLOADS/name
            im.save(out_photo,quality=92)
            db.record_uploaded_photo(out_photo,width=im.width,height=im.height)
            return dict(url="/uploads/"+name,width=im.width,height=im.height)
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,"请提供有效的 JPG、PNG、WebP 或 BMP")

STEPS=["场地与需求","十点位与通道","实景布置","同源四视图","BOM 与含税报价"]
progress={}

@app.get("/api/progress/{token}")
def current(token:str):
    return {"step":progress.get(token,1)}

@app.post("/api/generate")
def generate(b:e.Brief,token:str="",parent:str="",reflow:bool=False):
    if any(url and not e.visuals.source(url,e.DATA).is_file() for url in (b.photo_url,b.back_photo,b.left_photo,b.right_photo)):
        raise HTTPException(422,"照片不存在，请重新上传")
    def update(n):
        if re.fullmatch("[a-f0-9]{32}",token):
            if len(progress)>256:
                progress.pop(next(iter(progress)),None)
            progress[token]=n
    try:
        version=e.read(folder(parent)/"plan.json").get("version",1)+1 if parent else 1
        return e.generate(b,progress=update,version=version,reflow=reflow)
    except ValueError as ex:
        raise HTTPException(422,str(ex))

@app.post("/api/agent/chat")
def agent_chat(payload:dict=Body(...),token:str="",parent:str=""):
    instruction=str(payload.get("instruction") or "").strip()
    if not instruction or len(instruction)>500:
        raise HTTPException(422,"请输入 1 至 500 字的修改指令")
    brief=payload.get("brief") or {}
    if not isinstance(brief,dict):
        raise HTTPException(422,"需求格式错误")
    fields="event_type event_name theme entrance length_m width_m height_m attendees budget notes".split()
    patch={}
    if brief.get("use_llm",True):
        try:
            result=e.chat_completion([dict(role="system",content="仅返回JSON对象，只列用户要求修改的字段："+",".join(fields)+"。入口用东南西北单字，金额为元，尺寸为米，人数为整数。"),dict(role="user",content=json.dumps({k:brief.get(k) for k in fields},ensure_ascii=False)+instruction)],timeout=16,max_tokens=450,model=e.get_llm_config()["model"])
            raw=result["content"]
            edits=json.loads(raw[raw.index("{"):raw.rindex("}")+1])
            patch={k:v for k,v in edits.items() if k in fields and v is not None}
        except Exception:
            pass
    for key,pattern in [("budget",r"预算[^0-9]{0,8}([\d.]+)\s*(万?)"),("attendees",r"(\d+)\s*人"),("length_m",r"长[^0-9]{0,6}([\d.]+)\s*米"),("width_m",r"宽[^0-9]{0,6}([\d.]+)\s*米"),("height_m",r"高[^0-9]{0,6}([\d.]+)\s*米"),("entrance",r"入口[^东西南北]{0,6}([东西南北])")]:
        m=re.search(pattern,instruction)
        if m and key not in patch:
            patch[key]=m[1]+"0000" if key=="budget" and m[2] and m[1].isdigit() else m[1]
            if key=="budget" and m[2] and re.fullmatch(r"\d+\.\d+",m[1]):
                patch[key]=float(m[1])*10000
    if "theme" not in patch and any(x in instruction for x in ("风","换","夜景","配色","科技","青花")):
        for clause in re.split("[，,。；;]",instruction):
            if re.search("风格|夜景|配色|科技|青花|市集|风$",clause):
                patch["theme"]=re.sub(r"^(把)?(主题)?(风格)?(调整为|换成|改为|换|改成)?","",clause.strip())[:120]
                break
    if not patch:
        patch["notes"]=(str(brief.get("notes",""))+" "+instruction).strip()[:500]
    try:
        b=e.Brief(**{**brief,**patch})
    except ValueError as ex:
        raise HTTPException(422,str(ex))
    p=generate(b,token,parent)
    db.record_audit("agent_chat",f"自然语言调优方案 {p['plan_id']}: {instruction[:80]}",{"plan_id":p["plan_id"],"instruction":instruction,"patch":patch})
    total=p["quotation"]["grand_total"]
    reply=f"{b.theme} · {b.attendees} 人 · 预算 ¥{b.budget:,.2f}，含税 ¥{total:,.2f}。"+("超出预算，请调整单价或数量。" if total>b.budget else "在预算内。")
    missing={3:"concept_render.png",4:"four_view.png"}
    workflow=[dict(step=name,status="failed" if i in missing and missing[i] not in p["downloads"] else "done") for i,name in enumerate(STEPS,1)]
    return dict(ok=True,plan=p,reply=reply,visual_updated="visual_error" not in p,workflow_steps=workflow)

def folder(plan_id):
    if plan_id in e.PRESETS:
        return e.SAMPLES/plan_id
    if re.fullmatch("[a-f0-9]{32}",plan_id) and (e.DATA/"plans"/plan_id/"package.zip").exists():
        return ensure_delivery(e.DATA/"plans"/plan_id)
    raise HTTPException(404,"没有该方案")

@app.get("/api/plans/{plan_id}/site_photos/{filename}")
def site_photo(plan_id:str,filename:str):
    path=folder(plan_id)/"site_photos"/filename
    if filename not in e.visuals.PHOTO_NAMES or not path.is_file():
        raise HTTPException(404,"勘场照不存在")
    return FileResponse(path)

@app.get("/api/plans/{plan_id}/proposal.pdf")
def proposal(plan_id:str):
    return FileResponse(folder(plan_id)/"proposal.pdf",media_type="application/pdf",
                        filename="proposal.pdf",content_disposition_type="inline")

@app.get("/api/plans/{plan_id}/handoff/quote")
def handoff_quote(plan_id:str):
    db.record_audit("handoff_quote",f"跨端联动报价至 #27: {plan_id}",{"plan_id":plan_id})
    return e.delivery.quote(e.read(folder(plan_id)/"plan.json"))

@app.get("/api/plans/{plan_id}/handoff/print-spec")
def handoff_print(plan_id:str):
    p=e.read(folder(plan_id)/"plan.json")
    db.record_audit("handoff_print_spec",f"跨端联动印刷规格至 #29: {plan_id}",{"plan_id":plan_id})
    return dict(project=p["brief"]["event_name"],rows=e.delivery.print_rows(p))

@app.get("/api/plans/{plan_id}/download/{artifact}")
def download(plan_id:str,artifact:str):
    path=folder(plan_id)/artifact
    if artifact in ("concept_render.png","four_view.png") and artifact not in e.read(path.parent/"plan.json")["downloads"]:
        raise HTTPException(404,"图生图未完成")
    if artifact not in e.FILES+["scene.glb","package.zip","blender_render.png","four_view.png"] or not path.is_file():
        raise HTTPException(404,"文件不存在")
    return FileResponse(path,filename=artifact,content_disposition_type="inline" if path.suffix in (".png",".svg") else "attachment")

@app.get("/api/blender/status")
def status(plan_id:str=""):
    return dict(**blender.status(),job=blender.jobs.get(plan_id,"idle"))

class Request(e.Record):
    plan_id:str

class Position(e.Record):
    point_id:str
    x:float
    y:float

@app.post("/api/plans/{plan_id}/layout")
def layout(plan_id:str, positions:list[Position]):
    src=folder(plan_id)
    plan=e.read(src/"plan.json")
    points=plan["points"]
    by_id={r["point_id"]:r for r in points}
    if len(positions)!=len(points) or {v.point_id for v in positions}!=set(by_id):
        raise HTTPException(422,"请提交全部十个点位")
    b=plan["brief"]
    for pos in positions:
        r=by_id[pos.point_id]
        r.update(x=round(pos.x,4),y=round(pos.y,4))
        if min(r["x"],r["y"])<0 or r["x"]+r["width"]>b["length_m"]+1e-8 or r["y"]+r["depth"]>b["width_m"]+1e-8:
            raise HTTPException(422,pos.point_id+" 超出场地")
    for a,c in e.combinations(points+[plan["aisle"]],2):
        if e.overlap(a,c):
            raise HTTPException(422,a["point_id"]+" 与 "+c.get("point_id","主通道")+" 重叠")
    ident=uuid.uuid4().hex
    out=e.DATA/"plans"/ident
    out.mkdir(parents=True)
    plan.update(plan_id=ident,version=plan.get("version",1)+1,rendered=False,scene=e.art.scene(plan))
    plan["downloads"]={k:f"/api/plans/{ident}/download/{k}" for k in plan["downloads"] if k!="scene.glb"}
    note="效果图和四视图沿用原方案，调整后的点位以平面图及 3D 为准。"
    if note not in plan["visual_source"]:
        plan["visual_source"]+=" · "+note
    for name in ("venue.png","venue.jpg","concept_render.png","four_view.png","bom.csv","quotation.csv","bom.json"):
        if name in plan["downloads"]:
            shutil.copyfile(src/name,out/name)
    if plan.get("site_photos"):
        e.visuals.archive(plan,out,{r["angle"]:src/"site_photos"/r["filename"] for r in plan["site_photos"]})
    readme=(src/"README_方案说明.md").read_text(encoding="utf8")
    (out/"README_方案说明.md").write_text(readme if note in readme else readme+"\n"+note,encoding="utf8")
    e.art.floor(plan,out)
    e.workbook(plan,out/"quotation.xlsx")
    blender.export(plan,out)
    e.dump(out/"plan.json",plan)
    e.package(out)
    db.record_plan_bundle(plan,out,source_kind="layout_revision",event_type="layout_updated")
    return dict(plan=plan,job=blender.render(out))

class CadPointItem(e.Record):
    point_id:str
    name:str
    x:float
    y:float
    width:float
    depth:float
    height_m:float=3.2
    quantity:int=1
    material:str="标准活动搭建物料"
    unit_price:float=0.0
    category:str="布置物料"
    kind:str=""
    rotation:float=0.0
    required:bool=False

@app.post("/api/plans/{plan_id}/cad-layout")
def save_cad_layout(plan_id:str, items:list[CadPointItem]):
    if not items:
        raise HTTPException(422,"请至少保留 1 个有效点位")
    src=folder(plan_id)
    plan=e.read(src/"plan.json")
    b=plan["brief"]
    new_points=[]
    new_lines=[]
    pre_tax=0.0
    for idx,item in enumerate(items,1):
        w=round(max(0.4,float(item.width)),2)
        d=round(max(0.4,float(item.depth)),2)
        h=round(max(0.3,float(item.height_m)),2)
        qty=max(1,int(item.quantity))
        up=round(max(0.0,float(item.unit_price)),2)
        sub=round(up*qty,2)
        pre_tax+=sub
        pid=item.point_id.strip() or f"P{idx:02d}"
        new_points.append({
            "point_id":pid,
            "name":item.name.strip() or f"点位 {idx:02d}",
            "x":round(float(item.x),2),
            "y":round(float(item.y),2),
            "width":w,
            "depth":d,
            "height_m":h,
            "quantity":qty,
            "material":item.material.strip() or "标准活动搭建物料",
            "unit_price":up,
            "subtotal":sub,
            "category":item.category or "布置物料",
            "kind":item.kind or "",
            "rotation":round(float(item.rotation or 0.0),1),
            "required":bool(item.required),
        })
        new_lines.append({
            "point_id":pid,
            "item_code":f"C{idx:02d}",
            "name":item.name.strip() or f"点位 {idx:02d}",
            "category":item.category or "布置物料",
            "spec_size":f"{w:.2f}×{d:.2f}×{h:.2f} m",
            "material":item.material.strip() or "标准活动搭建物料",
            "unit":"套",
            "quantity":qty,
            "billable_qty":float(qty),
            "remark":"蓝图点位属性自定义",
            "unit_price":up,
            "subtotal":sub,
        })
    tax_rate=float((plan.get("quotation") or {}).get("tax_rate",0.06))
    pre_tax=round(pre_tax,2)
    tax_amount=round(pre_tax*tax_rate,2)
    grand_total=round(pre_tax+tax_amount,2)
    ident=uuid.uuid4().hex
    out=e.DATA/"plans"/ident
    out.mkdir(parents=True,exist_ok=True)
    plan["points"]=new_points
    q=dict(plan.get("quotation") or {})
    q.update(lines=new_lines,pre_tax_total=pre_tax,tax_rate=tax_rate,tax_amount=tax_amount,grand_total=grand_total)
    plan["quotation"]=q
    plan.update(plan_id=ident,version=plan.get("version",1)+1,rendered=False)
    try:
        plan["scene"]=e.art.scene(plan)
    except Exception:
        pass
    plan["downloads"]={k:f"/api/plans/{ident}/download/{k}" for k in plan.get("downloads",{}) if k!="scene.glb"}
    for name in ("venue.png","venue.jpg","concept_render.png","four_view.png","blender_render.png","bom.csv","quotation.csv","bom.json"):
        if (src/name).is_file():
            shutil.copyfile(src/name,out/name)
    if (src/"site_photos").is_dir():
        shutil.copytree(src/"site_photos",out/"site_photos",dirs_exist_ok=True)
    if plan.get("site_photos"):
        for r in plan["site_photos"]:
            if r.get("filename"):
                r["url"]=f"/api/plans/{ident}/site_photos/{r['filename']}"
    if (src/"README_方案说明.md").is_file():
        shutil.copyfile(src/"README_方案说明.md",out/"README_方案说明.md")
    try:
        e.art.floor(plan,out)
    except Exception:
        pass
    try:
        e.workbook(plan,out/"quotation.xlsx")
    except Exception:
        pass
    e.dump(out/"plan.json",plan)
    try:
        e.package(out)
    except Exception:
        pass
    db.record_plan_bundle(plan,out,source_kind="cad_blueprint_edit",event_type="cad_layout_saved")
    return dict(ok=True,plan=plan)

@app.post("/api/blender/render")
def render(req:Request):
    path=folder(req.plan_id)
    res=blender.render(path)
    db.update_blender_status(req.plan_id,str(res.get("status","queued")))
    return dict(**res,script_url=f"/api/plans/{req.plan_id}/download/blender_scene.py")

@app.post("/api/import-materials")
async def import_materials(file:UploadFile,plan_id:str=""):
    raw=await file.read()
    fname=Path(file.filename or "materials.xlsx").name
    try:
        rows=db.parse_material_table_bytes(fname,raw)
    except Exception as exc:
        raise HTTPException(422,f"物料表解析失败：{exc}") from exc
    dest_dir=e.DATA/"uploads"
    dest_dir.mkdir(parents=True,exist_ok=True)
    safe_name=re.sub(r'[\\/:*?"<>|\s]+',"_",fname)
    dest=dest_dir/f"{uuid.uuid4().hex[:10]}_{safe_name}"
    dest.write_bytes(raw)
    asset=db.record_material_upload(dest,rows,plan_id=plan_id)
    return dict(ok=True,filename=fname,row_count=len(rows),rows=rows,asset=asset)

@app.get("/api/db/summary")
def db_summary():
    return db.db_summary()

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="0.0.0.0",port=8026)

# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)
