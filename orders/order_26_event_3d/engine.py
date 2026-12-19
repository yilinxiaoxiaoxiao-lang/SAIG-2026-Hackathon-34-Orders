"""Venue geometry, immutable proposal snapshots and commercial arithmetic."""
import csv, json, sys, time, uuid, zipfile, threading
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from itertools import combinations
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import Literal
import renderer as art
import blender_scene_builder as blender

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
from llm_client import chat_completion, get_llm_config
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
CAT = DATA / "price_catalog.json"
SAMPLES = ROOT / "sample_deliverables"
import visuals
PRESETS = {
    "01_summit_hall": dict(event_name="现代多功能无柱峰会展厅",theme="现代极简科技风",event_type="峰会",length_m=20,width_m=12,height_m=5.5,attendees=150,budget=120000),
    "02_plaza_market": dict(event_name="阳光滨水户外创意广场",theme="原木绿植快闪市集风",event_type="户外市集",length_m=18,width_m=10,height_m=6,attendees=220,budget=85000)
}
# Each tuple defines a purchasable component, its home point, and pricing basis.
PRODUCTS = [
(1,"舞台地台","舞美","钢架 / 地毯",380,"面积",1,.35),
(1,"LED 主屏","视听","P3 模组",680,"面积",1,2.2),
(1,"灯光桁架","灯光","铝合金 / 射灯",8300,"项",1,3.4),
(2,"主题背板","美陈","阻燃喷绘",420,"面积",1,2.4),
(3,"交流桌椅组","家具","胡桃木",980,"件",3,.85),
(4,"展示台","展陈","木饰面",3200,"件",1,1.2),
(5,"签到台","接待","烤漆板",2800,"项",1,1.1),
(6,"品牌展亭","展陈","铝架 / 帆布",7900,"项",1,2.6),
(7,"互动展亭","展陈","铝架 / 帆布",6500,"项",1,2.6),
(8,"茶歇吧台","餐饮","木作 / 亚克力",4800,"项",1,1.1),
(9,"休息桌椅组","家具","实木",850,"件",3,.85),
(10,"导览装置","导视","铝板 / UV",2100,"件",1,1.9)]
NAMES = ["主舞台","合影墙","交流区","作品展台","签到处","品牌展亭","互动展亭","茶歇吧台","休息区","入口导览"]
MARKET = ["音乐舞台","街区打卡墙","品鉴区","手作展台","集章处","咖啡一号亭","咖啡二号亭","甜品吧台","街角休息区","市集导览"]
def D(x):
    return Decimal(str(x))
def money(x):
    return x.quantize(D(".01"), rounding=ROUND_HALF_UP)
def uppercase(amount):
    digits="零壹贰叁肆伍陆柒捌玖"
    n=int(money(D(amount))*100)
    yuan,tail=divmod(n,100)
    s=""
    zero=False
    for idx,ch in enumerate(str(yuan)):
        pos=len(str(yuan))-idx-1
        if int(ch):
            if zero and s:
                s+="零"
            s+=digits[int(ch)]+("", "拾", "佰", "仟")[pos%4]
            zero=False
        else:
            zero=True
        if pos and pos%4==0 and yuan//10**pos%10000:
            s+=["","万","亿","兆","京"][pos//4]
    j,f=divmod(tail,10)
    return (s or "零")+"元"+(("整" if not tail else "") if not j else digits[j]+"角")+((("零" if yuan and not j else "")+digits[f]+"分") if f else "")

def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")
def read(path):
    return json.loads(path.read_text(encoding="utf8"))
class Record(BaseModel):
    model_config=ConfigDict(allow_inf_nan=False,str_strip_whitespace=True,str_max_length=120)
    @model_validator(mode="after")
    def printable(self):
        for value in self.__dict__.values():
            if isinstance(value,str) and any(ord(ch)<32 and ch not in "\n\r\t" for ch in value):
                raise ValueError("文本含不可打印字符")
        return self
class Rate(Record):
    item_code:str=Field(pattern=r"^[A-Za-z0-9_-]{1,24}$")
    name:str=Field(min_length=1)
    unit:str=Field(min_length=1)
    pricing_method:Literal["面积","项","件"]
    unit_price:float=Field(ge=0,le=1e7)
    point_id:str=Field(pattern=r"^P(0[1-9]|10)$")
    category:str="增补"
    material:str="按确认样板"
    quantity:int=Field(default=1,ge=1,le=100)
    height:float=Field(default=1,gt=0,le=10)
class Catalog(Record):
    tax_rate:float=Field(default=.06,ge=0,le=1)
    items:list[Rate]=Field(min_length=12,max_length=100)
    @model_validator(mode="after")
    def check(self):
        codes={i.item_code:i.point_id for i in self.items}
        if len(codes)!=len(self.items) or any(codes.get(f"H{k:02}")!=f"P{row[0]:02}" for k,row in enumerate(PRODUCTS,1)):
            raise ValueError("基础物料编码及点位必须保留，新增编码不得重复")
        for i in self.items:
            i.unit_price=float(money(D(i.unit_price)))
        return self
def defaults():
    return Catalog(items=[Rate(item_code=f"H{k:02}",point_id=f"P{p:02}",name=n,category=c,material=m,unit_price=v,pricing_method=t,unit="㎡" if t=="面积" else t,quantity=q,height=h) for k,(p,n,c,m,v,t,q,h) in enumerate(PRODUCTS,1)])
def save_catalog(c):
    temp=CAT.with_suffix("."+uuid.uuid4().hex)
    dump(temp,c.model_dump())
    temp.replace(CAT)
    try:
        import db as _db
        _db.record_price_catalog(CAT, c.model_dump(), event_type="price_catalog_saved")
    except Exception:
        pass
    return c
def catalog():
    return Catalog(**read(CAT)) if CAT.exists() else save_catalog(defaults())

PHOTO_PATTERN=r"^$|^/uploads/[0-9a-f]{32}\.jpg$|^/api/plans/(01_summit_hall|02_plaza_market|[0-9a-f]{32})/site_photos/(01_main|02_back|03_left|04_right)\.jpg$"

class Brief(Record):
    length_m:float=Field(default=20,ge=8,le=60)
    width_m:float=Field(default=12,ge=6,le=60)
    height_m:float=Field(default=5.5,ge=2.5,le=20)
    entrance:Literal["南","北","东","西"]="南"
    notes:str=Field(default="",max_length=500)
    event_name:str=Field(default="商业活动",min_length=1,max_length=50)
    event_type:str="开幕式"
    theme:str="现代极简科技风"
    attendees:int=Field(default=150,gt=0,le=100000)
    budget:float=Field(default=120000,ge=0,le=1e10)
    required_points:list[str]=Field(default_factory=list,max_length=10)
    preset_id:Literal["","01_summit_hall","02_plaza_market"]=""
    photo_url:str=Field(default="",pattern=PHOTO_PATTERN)
    back_photo:str=Field(default="",pattern=PHOTO_PATTERN)
    left_photo:str=Field(default="",pattern=PHOTO_PATTERN)
    right_photo:str=Field(default="",pattern=PHOTO_PATTERN)
    price_catalog:Catalog|None=None
    use_llm:bool=True

def overlap(a,b):
    return all(a[k]<b[k]+b[w] and b[k]<a[k]+a[w] for k,w in [('x','width'),('y','depth')])
def layout(b,market):
    L,W=b.length_m,b.width_m
    vertical=b.entrance in "南北"
    span,run=(L,W) if vertical else (W,L)
    gap=max(2,round(span*.13,2))
    side=(span-gap)/2
    points=[]
    names=(MARKET if market else NAMES).copy()
    for n in b.required_points:
        if n in names or n in [f"P{i:02}" for i in range(1,11)]:
            continue
        raise ValueError(f"该模板没有「{n}」，请选择已有点位或 P01 至 P10")
    # Local coordinates start at the emergency exit, with the entrance at +v.
    for i,(col,row,count,slot) in enumerate([(0,0,1,0),(0,1,2,0),(0,1,2,1),(0,2,2,0),(0,2,2,1),(1,0,2,0),(1,0,2,1),(1,1,1,0),(1,2,2,1),(1,2,2,0)]):
        u=col*(side+gap)+slot*side/count+.22
        v=[0,.38,.69][row]*run+.23
        w=side/count-.44
        d=[.38,.31,.31][row]*run-.46
        if i==7:
            w*=.75
        if b.entrance in "北西":
            u,v=span-u-w,run-v-d
        x,y,w,d=(u,v,w,d) if vertical else (v,u,d,w)
        points.append(dict(point_id=f"P{i+1:02}",name=names[i],x=round(x,3),y=round(y,3),width=round(w,3),depth=round(d,3),rotation={"南":0,"北":180,"东":90,"西":270}[b.entrance],required=names[i] in b.required_points or f"P{i+1:02}" in b.required_points))
    aisle=dict(x=(L-gap)/2 if vertical else 0,y=0 if vertical else (W-gap)/2,width=gap if vertical else L,depth=W if vertical else gap,width_m=gap)
    if any(p['x']<0 or p['y']<0 or p['x']+p['width']>L or p['y']+p['depth']>W for p in points) or any(overlap(a,c) for a,c in combinations(points+[aisle],2)):
        raise ValueError("空间冲突，请调整尺寸")
    return points,aisle

def estimate(points,c,h):
    bom,lines=[],[]
    total=D(0)
    for r in c.items:
        p=points[int(r.point_id[1:])-1]
        w,d=p['width'],p['depth']
        z=min(h-.35,r.height)
        if r.item_code in ("H02","H04","H12"):
            w,d=(w if p['rotation']%180==0 else d)*.9,.1
        if r.quantity>1:
            w/=r.quantity
        area=D(str(w))*D(z if r.item_code in ("H02","H04","H12") else d)
        qty=money(area*r.quantity) if r.pricing_method=="面积" else D(1 if r.pricing_method=="项" else r.quantity)
        item=dict(point_id=r.point_id,item_code=r.item_code,name=r.name,category=r.category,spec_size=f"{w:.2f}×{d:.2f}×{z:.2f} m",material=r.material,unit=r.unit,quantity=r.quantity,billable_qty=float(qty),remark="按"+r.pricing_method+"计价")
        bom.append(item)
        sub=money(qty*D(r.unit_price))
        total+=sub
        lines.append(dict(**item,unit_price=r.unit_price,subtotal=float(sub)))
    tax=money(total*D(c.tax_rate))
    return bom,dict(lines=lines,pre_tax_total=float(total),tax_rate=c.tax_rate,tax_amount=float(tax),grand_total=float(total+tax),uppercase=uppercase(total+tax))

def workbook(plan,out):
    wb=Workbook()
    wb.remove(wb.active)
    q,b=plan["quotation"],plan["brief"]
    def sheet(name,headers,rows,widths):
        ws=wb.create_sheet(name)
        ws.append(headers)
        for row in rows:
            ws.append(row)
        for idx,width in enumerate(widths,1):
            ws.column_dimensions[get_column_letter(idx)].width=width
        ws.freeze_panes="B2"
        ws.sheet_view.showGridLines=False
        ws.sheet_properties.pageSetUpPr.fitToPage=True
        ws.page_setup.orientation="landscape"
        ws.page_setup.fitToWidth=1
        ws.page_setup.fitToHeight=0
        ws.print_title_rows="1:1"
        for row in ws:
            ws.row_dimensions[row[0].row].height=28
            for cell in row:
                if cell.data_type=="f":
                    cell.data_type="s"
                head=cell.row==1
                cell.font=Font(name="Microsoft YaHei",color="FFFFFF" if head else "183F40",bold=head)
                cell.fill=PatternFill("solid",fgColor="124F50" if head else ("EDF5F2" if cell.row%2==0 else "FFFFFF"))
                cell.border=Border(bottom=Side(style="thin",color="D9E6E3"))
                cell.alignment=Alignment(vertical="center",wrap_text=True)
                if isinstance(cell.value,(int,float)):
                    cell.number_format='#,##0.00'
        return ws
    overview=sheet("方案概览",["蜂鸟创意",b["event_name"]],[
        ["方案编号",plan["plan_id"]],["场地",f"{b['length_m']} × {b['width_m']} × {b['height_m']} m · {b['entrance']}入口"],
        ["人数 / 预算",f"{b['attendees']} 人 / ¥{b['budget']:,.2f}"],["含税报价",q["grand_total"]],["人民币大写",q["uppercase"]],["执行说明",plan["analysis"]],["限制条件",b["notes"]],["图像声明",art.WM]], [22,100])
    overview.row_dimensions[7].height=180
    overview.row_dimensions[8].height=95
    sheet("物料清单","点位 编码 名称 类别 长×宽×高 材料 单位 数量 计费量 备注".split(),[list(i.values()) for i in plan["bom"]],[10,12,22,14,28,24,10,10,12,18])
    end=len(q["lines"])+1
    ws=sheet("正式报价单","点位 编码 项目 单位 计费量 单价（元） 小计（元）".split(),[[i[k] for k in "point_id item_code name unit billable_qty unit_price subtotal".split()] for i in q["lines"]]+[[None,None,"未税合计"],[None,None,"增值税",q["tax_rate"]],[None,None,"含税合计"],["大写",q["uppercase"]],["核定含税金额",None,None,None,None,None,q["grand_total"]]],[18,14,30,12,14,18,22])
    for i in range(2,end+1):
        ws[f"G{i}"]=f"=ROUND(E{i}*F{i},2)"
    ws[f"G{end+1}"]=f"=SUM(G2:G{end})"
    ws[f"D{end+2}"].number_format="0.00%"
    ws[f"G{end+2}"]=f"=ROUND(G{end+1}*D{end+2},2)"
    ws[f"G{end+3}"]=f"=SUM(G{end+1}:G{end+2})"
    ws.merge_cells(f"B{end+4}:G{end+4}")
    for i in range(2,end+6):
        ws[f"G{i}"].number_format='"¥"#,##0.00'
    sheet("蜂鸟创意价格表","编码 名称 单位 计价 单价 点位 类别 材料 数量 高度".split(),[list(i.values()) for i in plan["price_catalog"]["items"]],[14,26,12,12,18,12,16,28,12,12])
    wb.save(out)
    # Preserve formulae while also giving non-calculating readers their initial values.
    from xml.etree import ElementTree as ET
    cache={f"G{i}":row["subtotal"] for i,row in enumerate(q["lines"],2)}
    cache.update({f"G{end+i}":q[k] for i,k in enumerate(("pre_tax_total","tax_amount","grand_total"),1)})
    temp=out.with_suffix(".tmp")
    with zipfile.ZipFile(out) as src,zipfile.ZipFile(temp,"w") as dst:
        for entry in src.infolist():
            data=src.read(entry)
            if entry.filename=="xl/worksheets/sheet3.xml":
                tree=ET.fromstring(data)
                ns="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
                for cell in tree.iter(ns+"c"):
                    if cell.get("r") in cache:
                        cell.find(ns+"v").text=str(cache[cell.get("r")])
                data=ET.tostring(tree,encoding="utf-8")
            dst.writestr(entry,data)
    temp.replace(out)

import proposal_pdf as delivery
from threading import RLock

package_lock = RLock()
FILES=["proposal.pdf","print_spec.xlsx","plan.json","floorplan.svg","floorplan.png","concept_render.png","bom.json","bom.csv","quotation.xlsx","blender_scene.py","README_方案说明.md","venue.png","venue.jpg","four_view.png","quotation.csv"]
def generate(b,ident=None,*,preview=False,progress=lambda n:None,version=1,reflow=False):
    progress(2)
    start=time.monotonic()
    folder=SAMPLES if ident else DATA/"plans"
    ident=ident or uuid.uuid4().hex
    out=folder/ident
    if ident in PRESETS:
        # Never let a failed provider request overwrite an active preset.
        out=folder/("building-"+ident+"-"+uuid.uuid4().hex)
    market=any(word in b.event_type+b.theme for word in ("户外","市集","咖啡"))
    pts,aisle=layout(b,market)
    c=b.price_catalog or catalog()
    bom,q=estimate(pts,c,b.height_m)
    brief=b.model_dump(exclude={"price_catalog"})
    links={name:f"/api/plans/{ident}/download/{name}" for name in FILES+["package.zip","blender_render.png"]}
    p=dict(plan_id=ident,version=version,brief=brief,points=pts,aisle=aisle,market=market,bom=bom,quotation=q,price_catalog=c.model_dump(),downloads=links,watermark=art.WM)
    rule=(f"由{b.entrance}侧入口进入，先在 P10 看导览、P05 分流签到。中央 {aisle['width_m']} m 通道直达对侧拟设应急出口，排队和电缆不得侵占。"
          +("展亭采用绿白布篷，餐饮与手作分区。室外复核风载、配重和防雨供电。" if market else "主屏控制亮度，灯光桁架采用独立落地支架。")
          +f"预计 {b.attendees} 人，按分批到访规划。复核净高、柱位、实际出口、用电和同时在场人数后再施工。")
    result=[]
    def enrich():
        try:
            answer=chat_completion([dict(role="user",content=f"{b.event_type}，{b.theme}，{b.length_m}×{b.width_m}米。仅补写一句具体的动线、灯光与布线建议，限45字。")],model=get_llm_config()["model"],timeout=8.0,max_tokens=450)["content"]
            if isinstance(answer,str) and answer.strip() and all(ord(ch)>=32 or ch in "\n\r\t" for ch in answer):
                result.append(answer.strip()[:500])
        except Exception:
            return
    if b.use_llm:
        thread=threading.Thread(target=enrich,daemon=True)
        thread.start()
    out.mkdir(parents=True,exist_ok=True)
    if not market:
        pts[2]["name"]="观众席"
        # One quoted seating group covers a block of chairs.
        seat=pts[2]
        sw,sd=seat["width"],seat["depth"]
        if seat["rotation"]%180: sw,sd=sd,sw
        seats=min(b.attendees,max(1,int(sw/.58))*max(1,int(sd/.78)))
        for row in bom+q["lines"]:
            if row["item_code"]=="H05":
                row["name"]="观众座椅组" if row["name"]=="交流桌椅组" else row["name"]
                row["remark"]+=f" · 分组合计{seats}席"
        rule+=f" P03 按{seats}个座位分组配置，预计人数不等于同时入座人数。"
    p["scene"]=art.scene(p)
    art.floor(p,out)
    blender.export(p,out)
    progress(3)
    if preview:
        visuals.blender_preview(p,out)
        visuals.archive_demo(p,out)
    else:
        try:
            if reflow:
                visuals.pipeline(p,out,DATA,progress,archive_only=True)
                p["visual_source"]="BEO 快速排布"
                p["visual_error"]="点击生成方案与报价可补充实景图和四视图。"
                for name in ("concept_render.png","four_view.png"):
                    links.pop(name,None)
            else:
                visuals.pipeline(p,out,DATA,progress)
        except (RuntimeError,OSError) as exc:
            if ident in PRESETS or not (out/"venue.png").exists():
                raise
            p["visual_source"]="百炼未完成 · "+str(exc)[:200]
            p["visual_error"]=str(exc)[:200]
            for name in ("concept_render.png","four_view.png")[len(p.get("image_chain",[])):]:
                links.pop(name,None)
    if ident in PRESETS and not preview:
        visuals.run_blender(out)
    progress(5)
    p["rendered"]=(out/"blender_render.png").exists()
    if (out/"scene.glb").exists():
        links["scene.glb"]=f"/api/plans/{ident}/download/scene.glb"
    if b.use_llm:
        thread.join(max(0,8-(time.monotonic()-start)))
    p["analysis"]=rule+("\n"+result[0] if result else "")
    p["analysis_source"]="规则 + LLM" if result else "规则"
    dump(out/"bom.json",bom)
    with (out/"bom.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(bom[0])
        for row in bom:
            writer.writerow(["'"+v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v for v in row.values()])
    with (out/"quotation.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(q["lines"][0])
        for row in q["lines"]:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row.values()])
        for key,label in [("pre_tax_total","未税合计"),("tax_amount","税额"),("grand_total","含税合计")]:
            writer.writerow([label,q[key]])
    workbook(p,out/"quotation.xlsx")
    (out/"README_方案说明.md").write_text(f"""# {b.event_name}

{b.theme} · {b.length_m} × {b.width_m} m · 净高 {b.height_m} m · {b.attendees} 人

{art.WM}。按输入尺寸绘制，图上北下南，原点在西北角。图像来源为 {p["visual_source"]}。现场备注需人工复核。{b.notes}

{p['analysis']}

预算 ¥{b.budget:,.2f}，含税 ¥{q['grand_total']:,.2f}（{q['uppercase']}），预算余量 ¥{b.budget-q['grand_total']:,.2f}。单价为演示价格，请按供应商核价。

按 P01–P10 对照平面图与物料表。用 Excel 打开 quotation.xlsx 重算公式。运行 `blender -b --factory-startup -P blender_scene.py` 输出 blender_render.png。
""",encoding="utf8")
    p["elapsed_seconds"]=round(time.monotonic()-start,3)
    p["power_kw"]=round(sum(delivery.loads(p)),2)
    dump(out/"plan.json",p)
    package(out)
    final_dir=out
    if ident in PRESETS:
        active=folder/ident
        backup=DATA/("previous-"+ident+"-"+uuid.uuid4().hex)
        if active.exists():
            active.rename(backup)
        try:
            out.rename(active)
            final_dir=active
        except OSError:
            if backup.exists():
                backup.rename(active)
            raise
    try:
        import db as _db
        _db.record_plan_bundle(
            p,
            final_dir,
            source_kind="preset" if ident in PRESETS else "generated",
            event_type="preset_generated" if ident in PRESETS else "plan_generated",
        )
    except Exception:
        pass
    return p

def package(out):
    with package_lock:
        _package(out)

def _package(out):
    snapshot=read(out/"plan.json")
    if "proposal.pdf" not in snapshot["downloads"]:
        snapshot.setdefault("version",1)
        snapshot["power_kw"]=round(sum(delivery.loads(snapshot)),2)
        for name in ("proposal.pdf","print_spec.xlsx"):
            snapshot["downloads"][name]=f"/api/plans/{snapshot['plan_id']}/download/{name}"
        dump(out/"plan.json",snapshot)
    delivery.proposal(snapshot,out)
    delivery.print_sheet(snapshot,out/"print_spec.xlsx")
    tmp=out/"package.tmp"
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        downloads=snapshot["downloads"]
        for item in snapshot.get("site_photos",[]):
            name="site_photos/"+item["filename"]
            z.write(out/name,name)
        for name in FILES+["blender_render.png"]:
            if name not in downloads:
                continue
            if name=="blender_render.png" and not (out/name).exists():
                continue
            z.write(out/name,name)
    tmp.replace(out/"package.zip")

def build_samples(preview=False):
    for key,kwargs in PRESETS.items():
        folder=visuals.demo(key)
        folder.mkdir(parents=True,exist_ok=True)
        b=Brief(**kwargs,preset_id=key,use_llm=False,price_catalog=defaults())
        dump(folder/"brief.json",b.model_dump(exclude={"price_catalog","photo_url","preset_id"}))
        dump(folder/"price_catalog.json",b.price_catalog.model_dump())
        if not preview:
            visuals.empty(key)
        p=generate(b,key,preview=preview)
        print(key,p["elapsed_seconds"],p["quotation"]["grand_total"],flush=True)
if __name__=="__main__":
    build_samples("--blender-preview" in sys.argv)
