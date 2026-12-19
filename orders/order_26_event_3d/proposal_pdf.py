"""Delivery documents derived from a saved plan snapshot."""
import io
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from PIL import Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader


def dims(row):
    return [float(n) for n in row["spec_size"].split()[0].split("×")]


def loads(plan):
    lines = plan["quotation"]["lines"]
    led = sum(dims(r)[0]*dims(r)[2]*r["quantity"] for r in lines if r["item_code"]=="H02")
    av = sum(r["quantity"] for r in lines if r["item_code"]=="H03")
    booths = sum(r["quantity"] for r in lines if r["point_id"] in ("P06","P07"))
    return [round(led*.35,2), av*4, round(booths*.3,2)]


def quote(plan):
    q = plan["quotation"]
    names = {p["point_id"]:p["name"] for p in plan["points"]}
    rows, points, book = [], [], []
    for i,r in enumerate(q["lines"],1):
        area = r["remark"]=="按面积计价"
        qty = r["billable_qty"]
        pt = dict(point_code=r["point_id"],point_name=names[r["point_id"]],
                  item_name=r["name"],quantity=qty,required="是")
        points.append(pt)
        rows.append(dict(**pt,row_id=i,spec=r["spec_size"]+" / "+r["material"],
                         unit=r["unit"],unit_price=r["unit_price"],pricing_mode="unit",
                         remark=f"按核定面积结算，原数量 {r['quantity']}，面积取两位小数" if area else r["remark"],reported_area=None,
                         reported_subtotal=r["subtotal"]))
        book.append(dict(item_name=r["name"],standard_price=r["unit_price"],unit=r["unit"],keywords=r["item_code"]))
    return dict(project=plan["brief"]["event_name"],rows=rows,points=points,price_book=book,
                tax_rate=q["tax_rate"],reported_tax_rate=q["tax_rate"],reported_subtotal_excl_tax=q["pre_tax_total"],
                reported_tax_amount=q["tax_amount"],reported_total_incl_tax=q["grand_total"],
                reported_rmb_upper="人民币"+q["uppercase"],pointSource="#26 点位清单",priceSource="#26 方案单价")


def print_rows(plan):
    # Finished sizes, capped by the available point footprint and clear height.
    templates = {
        "P01":("主舞台背景画面",6000,3000,"阻燃喷绘布","分幅拼接"),
        "P02":("合影墙主题背板",None,2400,"哑光写真裱板","无缝拼板"),
        "P05":("签到背景墙",3000,2400,"阻燃喷绘布","四边包边"),
        "P06":("品牌展亭眉板",None,400,"雪弗板","按展亭净宽裁切"),
        "P07":("互动展亭眉板",None,400,"雪弗板","按展亭净宽裁切"),
        "P10":("导视立牌",800,1900,"哑光写真裱板","双面覆膜")}
    board = next((dims(r) for r in plan["bom"] if r["item_code"]=="H04"),None)
    if board:
        templates["P02"] = ("合影墙主题背板",round(board[0]*1000),round(board[2]*1000),"哑光写真裱板","无缝拼板")
    market_names = {"P01":"音乐舞台背景画面","P02":"街区打卡墙背板","P05":"集章处背景墙",
                    "P06":"咖啡一号亭眉板","P07":"咖啡二号亭眉板","P10":"市集导视立牌"}
    rows = []
    for p in plan["points"]:
        key = p["point_id"]
        if key not in templates:
            continue
        name,w,h,mat,note = templates[key]
        if plan["market"]:
            name = market_names[key]
        span = round(p["width"]*1000)
        rows.append(dict(material_id=key,name=name,width_mm=min(span,w or span),
                         height_mm=min(h,int(plan["brief"]["height_m"]*1000)),bleed_mm=3,
                         material=mat,process_note=note+"，制作前现场复尺",image_filename=""))
    return rows


def print_sheet(p,path):
    wb = Workbook()
    ws = wb.active
    ws.title = "印前尺寸表"
    ws.append("物料编号 物料名称 宽(mm) 高(mm) 出血(mm) 材质标注 工艺备注 设计稿文件名".split())
    for row in print_rows(p):
        ws.append(list(row.values()))
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    for col,width in zip("ABCDEFGH",[14,24,12,12,12,22,40,24]):
        ws.column_dimensions[col].width = width
    for cell in ws[1]:
        cell.font = Font(bold=True,color="FFFFFF")
        cell.fill = PatternFill("solid",fgColor="292724")
    wb.save(path)


def fonts():
    if "Ya" in pdfmetrics.getRegisteredFontNames():
        return
    root = Path("C:/Windows/Fonts")
    for alias,file in [("Ya","msyh.ttc"),("YaB","msyhbd.ttc")]:
        pdfmetrics.registerFont(TTFont(alias,str(next(root/f for f in (file,"simhei.ttf","msyh.ttc") if (root/f).exists()))))


def proposal(p,out):
    fonts()
    b,q = p["brief"],p["quotation"]
    c = Canvas(str(out/"proposal.pdf"),pagesize=(595,842),pageCompression=1)
    title = "活动空间布置与执行送审方案书"
    c.setTitle(b["event_name"]+" · "+title)
    orange,ink,gray,pale = "#D84B0B","#242321","#68625C","#F6F4F0"
    def box(x,y,w,h,color=pale):
        c.setFillColor(color)
        c.rect(x,842-y-h,w,h,stroke=0,fill=1)
    def text(x,y,s,size=10,color=ink,bold=False,limit=515,right=False):
        font = "YaB" if bold else "Ya"
        s = " ".join(str(s).split())
        size = min(size,limit*size/max(1,pdfmetrics.stringWidth(s,font,size)))
        c.setFillColor(color)
        c.setFont(font,size)
        (c.drawRightString if right else c.drawString)(x,842-y,s)
    def page(i,name):
        if i>1:
            c.showPage()
        box(0,0,595,6,orange)
        text(40,42,"蜂鸟创意",16,orange,True)
        text(130,41,"空间设计   /   执行送审",10,gray)
        text(555,41,"V%d    /    %02d   —   05"%(p.get("version",1),i),10,ink,True,right=True)
        box(40,58,515,1)
        text(40,101,name,23,ink,True)
        box(40,789,515,1)
        text(40,811,"示意 · 仅供参考，非现场实景",9,gray)
        text(555,811,p["plan_id"],8,gray,right=True)
    def picture(path,x,y,w,h):
        box(x,y,w,h)
        if not path.is_file():
            text(x+15,y+h/2,"暂无图像，待补充",11,gray)
            return
        with Image.open(path) as im:
            im.thumbnail((int(w*4),int(h*4)),Image.Resampling.LANCZOS)
            data = io.BytesIO()
            im.convert("RGB").save(data,"JPEG",quality=93)
            c.drawImage(ImageReader(data),x,842-y-h,w,h,preserveAspectRatio=True,anchor="c")
    page(1,title)
    box(40,138,515,181,ink)
    text(60,178,"项目送审    /    "+b["event_type"],11,"#FFAC78",True,470)
    text(60,231,b["event_name"],26,"#FFFFFF",True,470)
    text(60,282,b["theme"],13,"#FFFFFF",False,470)
    text(40,366,"场地与规模",14,orange,True)
    text(40,399,"长 %(length_m)g m    ×    宽 %(width_m)g m    /    净高 %(height_m)g m       ·       %(attendees)d 人       ·       %(entrance)s侧入口"%b,12)
    text(40,457,"空间点位   /   10",14,orange,True)
    for i,pt in enumerate(p["points"]):
        x,y = 40+i//5*265,493+i%5*27
        text(x,y,pt["point_id"],10,gray)
        text(x+43,y,pt["name"],11)
    box(40,648,515,112,"#FFF0E5")
    text(57,676,"含税总报价   /   CNY",10,orange,True)
    text(57,716,f"¥ {q['grand_total']:,.2f}",24,ink,True)
    text(57,743,"人民币"+q["uppercase"],11)
    page(2,"多角度勘场实景档案")
    photos = p.get("site_photos",[])[:4]
    text(40,132,f"归档影像   {len(photos)} / 4     ·     现场尺寸、疏散出口及吊点须由场馆复核",10,gray)
    for i,r in enumerate(photos):
        x,y = 40+i%2*264,167+i//2*300
        w,h = (515,520) if len(photos)==1 else (251,246)
        picture(out/"site_photos"/r["filename"],x,y,w,h)
        text(x,y+h+21,"0%d    /    "%(i+1)+r["label"],11,ink,True)
    if not photos:
        text(40,200,"未归档勘场照，请在现场复核前补拍。")
    page(3,"空间布局与同源视图")
    text(40,139,"01    平面尺寸图    /    主通道 %.2f m"%p["aisle"]["width_m"],11,orange,True)
    picture(out/"floorplan.png",40,155,515,275)
    moved = "沿用原方案" in p["visual_source"]
    view = next((f for f in ["blender_render.png","four_view.png","concept_render.png"] if (out/f).exists()),"")
    text(40,462,"02    "+{"blender_render.png":"Blender 空间渲染","four_view.png":"同源四视图","concept_render.png":"布置效果示意","":"空间渲染待补充"}[view],11,orange,True)
    picture(out/view,40,477,515,275)
    text(40,774,"沿用原方案视图，调整后点位以本页平面图为准。" if moved and view!="blender_render.png" else "图示用于方案沟通，放线及施工以现场复尺为准。",9,gray)
    page(4,"十点位物料 BOM 与含税报价")
    text(40,131,"金额单位   人民币元     /     规格为长 × 深 × 高，按计费量结算",10,gray)
    lines = q["lines"]
    columns = 1 if len(lines)<=34 else (2 if len(lines)<=68 else 3)
    count = (len(lines)+columns-1)//columns
    step = min(34,465/count)
    for col in range(columns):
        c.saveState()
        c.translate(40+col*520/columns,0)
        c.scale(.99/columns,1)
        box(0,150,515,29,ink)
        def row(y,values,head=False):
            for j,(v,x,w) in enumerate(zip(values,[6,39,136,274,356,438,510],[31,93,133,32,76,77,68])):
                text(x,y,v,min(9.4,step*.72), "#FFFFFF" if head else ink,head,w,j>=4)
        row(169,["点位","物料","规格","数量","计费量","单价","小计"],True)
        for i,r in enumerate(lines[col*count:(col+1)*count]):
            y = 179+i*step
            if i%2==0:
                box(0,y,515,step)
            row(y+step*.65,[r["point_id"],r["name"],r["spec_size"],r["quantity"],f"{r['billable_qty']:g} {r['unit']}",f"{r['unit_price']:,.2f}",f"{r['subtotal']:,.2f}"])
        c.restoreState()
    for i,(name,key) in enumerate([("未税合计","pre_tax_total"),(f"增值税   {q['tax_rate']:.4%}".rstrip("%").rstrip("0").rstrip(".")+"%","tax_amount"),("含税总额","grand_total")]):
        text(40,666+29*i,name,11)
        text(552,666+29*i,f"¥ {q[key]:,.2f}",14,orange if i==2 else ink,True,right=True)
    text(40,760,"人民币"+q["uppercase"],11)
    page(5,"场馆物业报批与施工确认")
    text(40,145,"01    场馆安全与电力核验",13,orange,True)
    width = p["aisle"]["width_m"]
    peak = max(dims(r)[2] for r in lines)
    led,av,light = loads(p)
    checks = [
        f"主通道    图纸净宽 {width:.2f} m    /    以 ≥2.4 m 校核，{'通过' if width>=2.4 else '未通过'}    /    现场实测 ______ m",
        f"净高        场地 {b['height_m']:g} m    /    最高构件 {peak:g} m    /    {'限高内，须复核安装余量' if peak<b['height_m'] else '须调整高度后再报批'}",
        f"用电        估算 {led+av+light:.2f} kW    /    LED {led:.2f} + 灯光音响 {av:g} + 展亭照明 {light:g} kW",
        "估算依据    LED 0.35 kW/㎡，灯光音响 4 kW/组，展亭 0.3 kW/座。由电工复核铭牌及配电。",
        "防火与吊点    提交阻燃证明，严禁遮挡疏散口。未经场馆核准不得吊挂或超限施工。",
        "现场消防、净高及吊点承载由物业复核后放行。物业签认 ____________________"]
    for i,s in enumerate(checks):
        text(40,179+i*28,s,10,ink if i<3 else gray)
    text(40,376,"02    进场施工排期    /    Run-of-Show",13,orange,True)
    for i,(t,s) in enumerate([("前一日  08:00","进场放线，确认消防通道与配电位置"),("10:00","桁架 / LED 搭建，结构与线路检查"),("15:00","画面安装与灯光音响联调"),("18:00","甲方预验收与彩排，签认整改项"),("活动日  09:00","活动执行，安排疏散与用电巡检"),("闭场后","撤场复原，物业交接")]):
        if i%2==0:
            box(40,396+i*31,515,31)
        text(50,416+i*31,t,10,gray)
        text(180,416+i*31,s,10)
    text(40,631,"03    三方签字确认",13,orange,True)
    for i,s in enumerate(["甲方确认","策划负责","施工对接"]):
        x = 40+i*176
        text(x,668,s,11,ink,True)
        box(x,725,150,1,"#AAA6A1")
        text(x,753,"日期  ______ / ____ / ____",9,gray)
    c.save()
