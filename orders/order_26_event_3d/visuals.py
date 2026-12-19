from pathlib import Path
import sys, hashlib, io, shutil
from PIL import Image, ImageDraw
import renderer as art
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/"shared"))
from openai_media_client import generate_image_bailian, generate_image_bailian_i2i

VENUES={"01_summit_hall":"venue_A_summit_hall","02_plaza_market":"venue_B_plaza_market"}
def demo(key):
    return ROOT/"demo_venues"/VENUES[key]

def check(res):
    if not res.get("ok"):
        raise RuntimeError("百炼生成失败："+str(res.get("error","未返回图像"))[:240])

def empty(key):
    folder=demo(key)
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/"venue.jpg"
    if path.exists() and not (ROOT/"data"/(key+".preview")).exists():
        return
    desc=("20米宽12米深净高5.5米现代多功能无柱峰会展厅，银灰色吸音板端墙，右侧整排通高玻璃窗，浅灰石材地面，黑色开放式格栅顶与线性灯" if key.startswith("01") else "18米宽10米深阳光滨水户外创意广场，浅色大块石板铺地，地面完整开阔，远端低矮金属栏杆外是河面与远处城市天际线，两侧边缘有树木")
    tmp=folder/"empty.tmp"
    check(generate_image_bailian("真实建筑摄影，"+desc+"。从南侧入口正中略高机位看向北侧，广角平视，完整呈现地面四角，地面占画面三分之二。空场地，无人，无活动设施、家具、舞台、广告、文字或水印。",size="1472*832",out_path=tmp,timeout=180))
    with Image.open(tmp) as im:
        im.convert("RGB").save(path,quality=97)
    tmp.unlink()
    (ROOT/"data"/(key+".preview")).unlink(missing_ok=True)
    print(key,path,flush=True)
if __name__=="__main__":
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(empty,VENUES))
def stamp(im,path):
    from PIL.PngImagePlugin import PngInfo
    meta=PngInfo()
    meta.add_text("watermark",art.WM)
    meta.add_text("is_concept_only","true")
    im=im.convert("RGB")
    layer=art.overlay(im.size)
    im.paste(layer,mask=layer.getchannel("A"))
    im.save(path,format="PNG",pnginfo=meta)

def run_blender(out,preview=False):
    import subprocess, blender_scene_builder as blender
    exe=blender.status()["executable"]
    for arg,name in [([],"blender")]+([(["--","--preview"],"preview")] if preview else []):
        with (out/(name+".log")).open("w") as log:
            subprocess.run([exe,"--background","--factory-startup","--python-exit-code","1","--python",str(out/"blender_scene.py"),*arg],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
    if not (out/"blender_render.png").is_file():
        raise RuntimeError("Blender 未输出渲染图")

def blender_preview(p,out):
    run_blender(out,True)
    im=Image.open(out/"empty.png").convert("RGB")
    im.save(out/"venue.jpg",quality=96)
    folder=demo(p["plan_id"])
    (folder/"venue.jpg").write_bytes((out/"venue.jpg").read_bytes())
    (ROOT/"data"/(p["plan_id"]+".preview")).write_text("Blender",encoding="utf8")
    Image.open(out/"venue.jpg").save(out/"venue.png")
    stamp(Image.open(out/"arranged.png"),out/"concept_render.png")
    sheet=Image.new("RGB",(1960,1360),"#fafafa")
    draw=ImageDraw.Draw(sheet)
    for i,(name,title) in enumerate(zip(["blender_render","front","top","side"],["鸟瞰","正立面","俯视平面","侧立面"])):
        x,y=12+i%2*976,80+i//2*622
        tile=Image.open(out/(name+".png")).convert("RGB").resize((960,600))
        if i==0: tile=tile.crop((0,38,960,550)).resize((960,512))
        sheet.paste(tile,(x,y+(600-tile.height)//2))
        draw.rectangle((x,y,x+152,y+42),"#103f3c")
        draw.text((x+15,y+5),title,font=art.font(24),fill="white")
    stamp(sheet,out/"four_view.png")
    p["visual_source"]="Blender 同场景预览 · 百炼图生图未完成"
def strict_edit(prompt,ref,target,size):
    # The shared helper silently falls back to text generation. Isolate its globals
    # so concurrent portal requests retain their own provider policy.
    from types import FunctionType
    fn=generate_image_bailian_i2i
    if isinstance(fn,FunctionType) and "generate_image_bailian" in fn.__code__.co_names:
        def reject(*args,**kwargs):
            return {"ok":False,"error":"图生图没有返回有效结果，已禁止文生图回退。请检查百炼额度和模型权限。"}
        env={**fn.__globals__,"generate_image_bailian":reject}
        local=FunctionType(fn.__code__,env,fn.__name__,fn.__defaults__,fn.__closure__)
        local.__kwdefaults__=fn.__kwdefaults__
        fn=local
    result=fn(prompt,ref,size=size,out_path=target,timeout=180)
    check(result)
    if result.get("provider")!="bailian_i2i" or not target.is_file():
        raise RuntimeError("未获得百炼图生图结果")
    with Image.open(target) as im:
        stamp(im.copy(),target)
    return dict(model=result["model"],reference_sha256=hashlib.sha256(ref).hexdigest(),
                output_sha256=hashlib.sha256(target.read_bytes()).hexdigest())

ANGLES={"main":"主视角","back":"背面/入口","left":"左侧墙面","right":"右侧/吊点"}
PHOTO_NAMES=[f"{i:02}_{angle}.jpg" for i,angle in enumerate(ANGLES,1)]

def source(url,data):
    # Brief limits URLs to local uploads and known snapshot filenames.
    if url.startswith("/uploads/"):
        return data/"uploads"/Path(url).name
    ident=url.split("/")[3]
    root=ROOT/"sample_deliverables" if ident in VENUES else data/"plans"
    return root/ident/"site_photos"/Path(url).name

def archive(p,out,paths):
    folder=out/"site_photos"
    folder.mkdir(exist_ok=True)
    records=[]
    for (angle,label),name in zip(ANGLES.items(),PHOTO_NAMES):
        if angle in paths:
            shutil.copyfile(paths[angle],folder/name)
            records.append(dict(angle=angle,label=label,filename=name,
                                url=f"/api/plans/{p['plan_id']}/site_photos/{name}"))
    p["site_photos"]=records

def archive_demo(p,out):
    for a in ("back","left","right"):
        name=f"venue_{a}.jpg"
        with Image.open(out/f"empty_{a}.png") as im:
            im.convert("RGB").save(out/name,quality=95)
        shutil.copyfile(out/name,demo(p["plan_id"])/name)
    archive(p,out,{a:out/("venue.jpg" if a=="main" else f"venue_{a}.jpg") for a in ANGLES})

def reference(primary,extras):
    if not extras:
        return primary.read_bytes()
    # The shared image endpoint accepts one image. Keep the hero large and uncropped.
    board=Image.new("RGB",(1920,1200),"#f5f4f0")
    width=1920//len(extras)
    for i,path in enumerate([primary,*extras]):
        x,y,w,h=(0,0,1920,816) if i==0 else ((i-1)*width,824,width,376)
        with Image.open(path) as im:
            im.thumbnail((w,h),Image.Resampling.LANCZOS)
            board.paste(im, (x+(w-im.width)//2,y+(h-im.height)//2))
    buf=io.BytesIO()
    board.save(buf,"JPEG",quality=94)
    return buf.getvalue()

def pipeline(p,out,data,progress,*,archive_only=False):
    b=p["brief"]
    if b["photo_url"]:
        src=source(b["photo_url"],data)
    elif b["preset_id"]:
        src=demo(b["preset_id"])/"venue.jpg"
    else:
        raise ValueError("请上传场地照片或选择预置场地")
    paths={"main":src}
    for angle in ("back","left","right"):
        if url:=b.get(angle+"_photo"):
            paths[angle]=source(url,data)
        elif p["plan_id"] in VENUES:
            paths[angle]=demo(p["plan_id"])/f"venue_{angle}.jpg"
    archive(p,out,paths)
    ref=src.read_bytes()
    (out/"venue.jpg").write_bytes(ref)
    with Image.open(src) as im:
        im.save(out/"venue.png")
        ratio=im.width/im.height
        size=f"{round(1280*ratio**.5/16)*16}*{round(1280/ratio**.5/16)*16}"
    if archive_only:
        return
    layout="；".join(f"{r['point_id']}{r['name']}({r['x']},{r['y']})占地{r['width']}×{r['depth']}" for r in p["points"])
    specs="；".join(f"{r['point_id']}{r['name']}{r['spec_size']}{r['material']}×{r['quantity']}" for r in p["bom"])
    context=(f"{b['event_name']}，{b['event_type']}，{b['theme']}。{b['attendees']}人分批到场，预算{b['budget']}元。"
             f"场地长宽高{b['length_m']}×{b['width_m']}×{b['height_m']}米，{b['entrance']}入口，沿中轴留出{p['aisle']['width_m']}米连续净通道。"
             f"西北角为原点，向东向南坐标以米计：{layout}。{specs}。{b['notes']}")
    photos=p["site_photos"]
    extra=[out/"site_photos"/r["filename"] for r in photos[1:]]
    context+=f"。共{len(photos)}张勘场照："+ "、".join(r["label"] for r in photos)
    if extra:
        context+="。上方为主参考，下方由左至右为"+ "、".join(r["label"] for r in photos[1:])+"。结合补拍核对入口、立柱、通道与吊点，不复制参考拼版或边框。"
    concept=out/"concept_render.png"
    p["image_chain"]=[strict_edit("对这张空场地照片做局部实景布置。锁定机位、透视、建筑、墙地面、窗户、采光和背景，保留原画幅，仅置入以下设施，舞台面向入口，座椅朝向LED，禁止添加文字水印和人物。"+context,reference(out/"venue.jpg",extra),concept,size)]
    progress(4)
    p["image_chain"].append(strict_edit("严格以参考图中已经布置的场地为唯一设计，生成等宽等高2×2四格标准工程四视图。左上鸟瞰、右上正立面、左下正交俯视平面、右下侧立面。四格完全相同的结构、位置、数量、色彩、材质，禁止重新设计。忽略参考图水印，不加字。"+context,reference(concept,extra),out/"four_view.png","1536*1024"))
    base="上传照片" if b["photo_url"] else ("Blender 空场" if (ROOT/"data"/(b["preset_id"]+".preview")).exists() else "百炼空场")
    p["visual_source"]=f"百炼图生图 · {base} → 布置 → 四视图"
