"""Run from this directory with python test_acceptance.py. No external server."""
import ast, io, json, py_compile, uuid, time, zipfile, shutil
from decimal import Decimal, ROUND_HALF_UP
from itertools import combinations
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image, ImageChops
import app, engine as e, renderer

WM="示意 · 仅供参考，非现场实景"
IDS={f"P{i:02}" for i in range(1,11)}
def dec(x):
    return Decimal(str(x))
def rounded(x):
    return x.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
def get(c,url):
    r=c.get(url)
    assert r.status_code==200,(url,r.text[:120])
    return r
def mark(blob):
    with Image.open(io.BytesIO(blob)) as im:
        im.load()
        assert im.info["watermark"]==WM and im.info["is_concept_only"]=="true"
        w,h=im.size
        for region in [(w*.30,0,w*.7,h*.06),(w*.68,h*.925,w,h)]:
            hist=im.crop(region).convert("L").histogram()
            assert sum(hist[:80])>5000 and sum(hist[215:])>1000
        layer=renderer.overlay(im.size)
        mask=layer.convert("L").point(lambda a:255 if a==255 else 0)
        assert mask.histogram()[255]>2000
        assert ImageChops.subtract(mask,im.convert("L")).getextrema()[1]<5

def inspect(c,p,prices):
    pts=p["points"]
    b=p["brief"]
    assert p["watermark"]==WM and len(pts)==10 and {v["point_id"] for v in pts}==IDS
    a=p["aisle"]
    assert a["width_m"]>=1.8 and min(a["width"],a["depth"])==a["width_m"]
    assert a["depth"]==b["width_m"] or a["width"]==b["length_m"]
    for r in pts+[a]:
        for k,t,limit in [("x","width","length_m"),("y","depth","width_m")]:
            assert 0<=r[k]<r[k]+r[t]<=b[limit]
    for r,s in combinations(pts+[a],2):
        assert any(r[k]+r[t]<=s[k] or s[k]+s[t]<=r[k] for k,t in [("x","width"),("y","depth")])
    q=p["quotation"]
    assert {i["point_id"] for i in p["bom"]}==IDS=={obj[0] for obj in p["scene"]}
    assert len(q["lines"])==len(p["bom"])==len(prices["items"])
    rates={i["item_code"]:i for i in prices["items"]}
    total=dec(0)
    for item,row in zip(p["bom"],q["lines"]):
        assert set(item)==set("point_id item_code name category spec_size material unit quantity billable_qty remark".split())
        assert all(row[k]==v for k,v in item.items())
        r=rates[row["item_code"]]
        assert r["unit_price"]==row["unit_price"] and r["point_id"]==row["point_id"]
        value=rounded(dec(row["billable_qty"])*dec(r["unit_price"]))
        assert value==dec(row["subtotal"])
        total+=value
    tax=rounded(total*dec(prices["tax_rate"]))
    assert q["tax_rate"]==prices["tax_rate"] and total==dec(q["pre_tax_total"])
    assert tax==dec(q["tax_amount"]) and total+tax==dec(q["grand_total"])
    assert q["uppercase"]==e.uppercase(total+tax)
    urls=p["downloads"]
    with zipfile.ZipFile(io.BytesIO(get(c,urls["package.zip"]).content)) as z:
        photos=p["site_photos"]
        expected=["01_main.jpg","02_back.jpg","03_left.jpg","04_right.jpg"]
        if p["plan_id"] not in e.PRESETS and not b.get("back_photo"):
            expected=expected[:1]
        assert [r["filename"] for r in photos]==expected
        required=e.FILES+ (["blender_render.png"] if p["rendered"] else [])
        assert z.testzip() is None and sorted(z.namelist())==sorted(required+["site_photos/"+n for n in expected])
        assert json.loads(z.read("plan.json"))["site_photos"]==photos
        for r in photos:
            assert z.read("site_photos/"+r["filename"])==get(c,r["url"]).content
        for name in e.FILES:
            blob=z.read(name)
            assert blob and get(c,urls[name]).content==blob
        assert json.loads(z.read("bom.json"))==p["bom"]
        assert json.loads(z.read("plan.json"))["watermark"]==WM
        svg=z.read("floorplan.svg").decode()
        ElementTree.fromstring(svg)
        assert all(t in svg for t in [WM,"主入口","应急出口","4 m",*IDS])
        Image.open(io.BytesIO(z.read("floorplan.png"))).verify()
        for name in ("four_view.png","concept_render.png"):
            mark(z.read(name))
        script=z.read("blender_scene.py").decode()
        ast.parse(script)
        assert "import bpy" in script and WM in script and p["plan_id"] in script
        wb=load_workbook(io.BytesIO(z.read("quotation.xlsx")))
        assert wb.sheetnames==["方案概览","物料清单","正式报价单","蜂鸟创意价格表"]
        n=len(q["lines"])+1
        ws=wb["正式报价单"]
        assert ws[f"G{n+1}"].value==f"=SUM(G2:G{n})"
        assert ws[f"B{n+4}"].value==q["uppercase"]
        cache=load_workbook(io.BytesIO(z.read("quotation.xlsx")),data_only=True)["正式报价单"]
        for j,line in enumerate(q["lines"],2):
            assert ws[f"G{j}"].value==f"=ROUND(E{j}*F{j},2)"
            assert cache[f"G{j}"].value==line["subtotal"]
        assert [dec(cache[f"G{n+j}"].value) for j in (1,2,3)]==[total,tax,total+tax]
    print("PASS geometry / BOM / quote / Excel / marks / ZIP",p["plan_id"],total+tax)

def run():
    assert e.uppercase(118560)=="壹拾壹万捌仟伍佰陆拾元整"
    assert e.uppercase(100010001.05)=="壹亿零壹万零壹元零伍分"
    assert e.uppercase(0)=="零元整"
    for file in [e.ROOT/"blender_scene_builder.py",*(e.SAMPLES/k/"blender_scene.py" for k in e.PRESETS)]:
        ast.parse(file.read_text(encoding="utf8"))
        py_compile.compile(str(file),doraise=True)
    for k in e.PRESETS:
        for f in e.FILES+["package.zip"]:
            assert (e.SAMPLES/k/f).stat().st_size>0
    for name in ["ONE_PAGER.md","DEMO_SCRIPT_5MIN.md"]:
        doc=(e.ROOT/name).read_text(encoding="utf8")
        assert len(doc)>650 and all(k in doc for k in ["现代多功能无柱峰会展厅","阳光滨水户外创意广场","Blender","Excel",WM])
    root=e.DATA/("acceptance-"+uuid.uuid4().hex)
    root.mkdir()
    try:
        with patch.object(e,"DATA",root),patch.object(e,"CAT",root/"price_catalog.json"),TestClient(app.app) as c:
            assert get(c,"/api/health").json()==dict(status="ok",service="order_26_event_3d",port=8026)
            html=get(c,"/").text
            assert html.count(WM)>=2 and "<canvas" in html and "https://" not in html
            status=get(c,"/api/blender/status").json()
            print("PASS health, docs, HTML, Blender scripts and status",status)
            presets=get(c,"/api/presets").json()
            assert len(presets)==2
            price=get(c,"/api/price-catalog").json()
            for p in presets:
                assert get(c,"/api/presets/"+p["plan_id"]).json()==p
                inspect(c,p,price)
            assert presets[0]["quotation"]["uppercase"]=="柒万贰仟柒佰肆拾伍元贰角陆分"
            assert presets[1]["quotation"]["uppercase"]=="陆万柒仟叁佰捌拾伍元贰角陆分"
            with patch.object(app.blender,"status",return_value={"available":False}):
                r=c.post("/api/blender/render",json={"plan_id":presets[0]["plan_id"]}).json()
                assert r["status"]=="unavailable" and r["script_url"].endswith("blender_scene.py")
            assert c.post("/api/upload-photo",files={"file":("bad.jpg",b"oops")}).status_code==422
            assert c.post("/api/generate",json={"width_m":1}).status_code==422
            body=dict(event_name="汉口设计周",length_m=16.5,width_m=9.4,height_m=3.6,entrance="东",required_points=["P01"],notes="北墙禁钉")
            ref=(e.SAMPLES/"01_summit_hall"/"venue.jpg").read_bytes()
            body["photo_url"]=c.post("/api/upload-photo",files={"file":("new.jpg",ref)}).json()["url"]
            (root/"uploads").mkdir()
            upload=app.UPLOADS/Path(body["photo_url"]).name
            shutil.copyfile(upload,root/"uploads"/upload.name)
            refs=[]
            def fake(prompt,ref_image_bytes,*,out_path,**kwargs):
                refs.append(ref_image_bytes)
                Image.new("RGB",(1440,900),"#ffcc99").save(out_path)
                return dict(ok=True,provider="bailian_i2i",model="test")
            with patch.object(e.visuals,"generate_image_bailian_i2i",return_value={"ok":False,"error":"offline"}):
                failed=c.post("/api/agent/chat",json=dict(brief={**body,"use_llm":False},instruction="预算改为 5.5 万，人数 180 人，入口改为东，风格换成青花夜景")).json()["plan"]
                assert failed["brief"]["theme"]=="青花夜景" and failed["brief"]["budget"]==55000
                assert "four_view.png" not in failed["downloads"] and "concept_render.png" not in failed["downloads"]
                assert c.get(f"/api/plans/{failed['plan_id']}/download/blender_render.png").status_code==404
            def create():
                start=time.perf_counter()
                with patch.object(e.visuals,"generate_image_bailian_i2i",side_effect=fake):
                    r=c.post("/api/generate",json=body)
                d=r.json()["downloads"]
                assert refs[-2]==get(c,body["photo_url"]).content==get(c,d["venue.jpg"]).content
                assert refs[-1]==get(c,d["concept_render.png"]).content
                elapsed=time.perf_counter()-start
                assert r.status_code==200 and elapsed<30,(r.text[:200],elapsed)
                print("PASS generation %.3f s"%elapsed)
                return r.json()
            with patch.object(e,"chat_completion",side_effect=TimeoutError) as llm:
                p=create()
                assert llm.call_args.kwargs["timeout"]==8 and p["analysis_source"]=="规则"
            inspect(c,p,price)
            files={}
            for key,fmt in zip(["file","back_photo","left_photo","right_photo"],["JPEG","WEBP","BMP","PNG"]):
                buf=io.BytesIO()
                with Image.open(e.SAMPLES/"01_summit_hall"/("venue.jpg" if key=="file" else "venue_"+key.split("_")[0]+".jpg")) as im:
                    im.save(buf,fmt)
                files[key]=(key+"."+fmt.lower(),buf.getvalue())
            batch=c.post("/api/upload-photo",files=files).json()
            batch["photo_url"]=batch.pop("url")
            four={**body,"use_llm":False}
            for key in ["photo_url","back_photo","left_photo","right_photo"]:
                four[key]=batch[key]
                upload=app.UPLOADS/Path(batch[key]).name
                shutil.copyfile(upload,root/"uploads"/upload.name)
            with patch.object(e.visuals,"generate_image_bailian_i2i",side_effect=fake) as provider:
                multi=c.post("/api/generate",json=four).json()
            assert provider.call_count==2
            for call in provider.call_args_list:
                assert "共4张勘场照" in call.args[0]
                assert Image.open(io.BytesIO(call.args[1])).size==(1920,1200)
            inspect(c,multi,price)
            for r in multi["site_photos"]:
                key="photo_url" if r["angle"]=="main" else r["angle"]+"_photo"
                assert get(c,r["url"]).content==get(c,four[key]).content
            print("PASS single + four site photos, JPEG/WebP/BMP/PNG, two reference boards and ZIP")
            preset=presets[1]
            pos=[{k:r[k] for k in ("point_id","x","y")} for r in preset["points"]]
            with patch.object(app.blender,"render",return_value={"status":"idle"}):
                moved=c.post("/api/plans/"+preset["plan_id"]+"/layout",json=pos).json()["plan"]
            assert len(moved["site_photos"])==4
            with zipfile.ZipFile(io.BytesIO(get(c,moved["downloads"]["package.zip"]).content)) as z:
                for item in moved["site_photos"]:
                    assert moved["plan_id"] in item["url"]
                    assert z.read("site_photos/"+item["filename"])==get(c,item["url"]).content
            sparse={**preset["brief"],"use_llm":False,"photo_url":preset["site_photos"][0]["url"],"right_photo":preset["site_photos"][3]["url"]}
            with patch.object(e.visuals,"generate_image_bailian_i2i",return_value={"ok":False,"error":"offline"}):
                result=c.post("/api/generate",json=sparse)
                assert [r["filename"] for r in result.json()["site_photos"]]==["01_main.jpg","04_right.jpg"]
            sparse["right_photo"]="/uploads/../../app.py"
            assert c.post("/api/generate",json=sparse).status_code==422
            print("PASS layout snapshot, sparse slots and invalid URL")
            before=p["quotation"]["pre_tax_total"]
            try:
                price["items"][0]["unit_price"]+=13.27
                price["tax_rate"]=.035
                assert c.put("/api/price-catalog",json=price).status_code==200
                assert get(c,"/api/price-catalog").json()==price==e.read(e.CAT)
                body["use_llm"]=False
                new=create()
                inspect(c,new,price)
                assert dec(new["quotation"]["pre_tax_total"])-dec(before)==rounded(dec(p["bom"][0]["billable_qty"])*dec("13.27"))
                assert get(c,p["downloads"]["plan.json"]).json()["quotation"]==p["quotation"]
            finally:
                assert c.post("/api/price-catalog/reset").json()==e.defaults().model_dump()
            print("PASS persisted price change, snapshots, tax, reset and LLM fallback")
    finally:
        assert root.resolve().parent==e.DATA.resolve() and root.name.startswith("acceptance-")
        shutil.rmtree(root)
    print("ALL PASS")

if __name__=="__main__":
    run()

