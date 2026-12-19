from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
import re
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, PageBreak

for filename in ("msyh.ttc","simhei.ttf","simsun.ttc"):
    path = Path("C:/Windows/Fonts")/filename
    if path.exists():
        try:
            pdfmetrics.registerFont(TTFont("CN",str(path),subfontIndex=0))
            break
        except Exception:
            continue
else:
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    pdfmetrics.registerFontFamily("STSong-Light",normal="STSong-Light")

FONT = "CN" if "CN" in pdfmetrics.getRegisteredFontNames() else "STSong-Light"
LABELS = dict(scenario="岗位场景",inputs_outputs="输入与交付",tech_stack="技术路径",data_prerequisites="数据准备",risk_and_mitigation="风险与控制")


def blocks(r):
    m,t = r["maturity_assessment"],r["timeline_and_budget"]
    yield 1,r["company"]
    yield 0,"企业 AI 转型快速诊断   /   "+r["source"]
    yield 2,"01   企业诊断摘要"
    yield 0,r["executive_summary"]
    yield 2,f'成熟度评估   {m["score"]} / 100    {m["level"]}'
    yield 3,[dict(维度=d["name"],分数=d["score"],现状依据=d["basis"]) for d in m["dimensions"]]
    yield 2,"合规免责声明"
    yield 0,r["disclaimer"]
    yield 4,""
    yield 1,"02   智能体落地方案"
    for rec in r["recommendations"]:
        yield 2,rec["priority"]+"   "+rec["name"]+"   /   "+rec["effort_days"]+"   /   "+rec["budget_range_cny"]
        for k,v in LABELS.items():
            yield 0,v+"  ·  "+rec[k]
        yield 0,"实施步骤  ·  "+" → ".join(rec["implementation_steps"])
    yield 4,""
    yield 1,"03   工期与预算"
    yield 2,t["total_weeks"]+"   /   "+t["total_budget_cny"]
    yield 0,t["pricing_basis"]
    yield 2,"人天拆解"
    yield 3,t["effort_breakdown"]
    yield 2,"月度模型调用与算力"
    yield 0,t["runtime_cost_basis"]
    yield 2,"公有云 API 与本地私有化对比"
    yield 3,t["cloud_vs_private_comparison"]


def markdown(r):
    def safe(v):
        return re.sub(r"([\\|*_<>#\[\]!\x60])",r"\\\1",str(v)).replace("\n"," ")
    lines = []
    for kind,val in blocks(r):
        if kind==3:
            for i,row in enumerate([val[0].keys()]+[x.values() for x in val]):
                lines.append("| "+" | ".join(map(safe,row))+" |")
                if not i:
                    lines.append("|"+"---|"*len(row))
        elif kind!=4:
            lines.append(["","# ","## "][kind]+safe(val))
        lines.append("")
    return "\n".join(lines).encode("utf8")


def pdf(r):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf,pagesize=A4,leftMargin=38,rightMargin=38,topMargin=68,bottomMargin=84,title="企业 AI 转型快速诊断")
    navy,teal = "#192E54","#087E79"
    def para(s,size=10,color=navy,gap=4):
        return Paragraph(escape(str(s)),ParagraphStyle("body",fontName=FONT,fontSize=size,leading=size*1.48,textColor=HexColor(color),wordWrap="CJK",spaceAfter=gap))
    def frame(c,d):
        c.setFillColor(HexColor(navy))
        c.rect(0,795,596,48,fill=1,stroke=0)
        c.setFillColorRGB(1,1,1)
        c.setFont(FONT,12)
        c.drawString(43,812,"数命   /   企业 AI 转型诊断                              ADVISORY    ·    31")
        c.setFillColor(HexColor("#FFF6E1"))
        c.setStrokeColor(HexColor("#DE9627"))
        c.roundRect(43,31,508,40,5,fill=1,stroke=1)
        p=para("合规声明   "+r["disclaimer"],9,"#834F0E")
        p.wrap(480,40)
        p.drawOn(c,54,38)
        c.setFillColor(HexColor(navy))
        c.setFont(FONT,8)
        c.drawRightString(550,16,f"第 {d.page} 页")
    story=[]
    for k,v in blocks(r):
        if k==4:
            story.append(PageBreak())
        elif k==3:
            widths = [115,45,345] if len(v[0])==3 else ([130,76,53,97,149] if len(v)==4 else [82,102,115,56,150])
            rows=[[para(x,9,"#FFFFFF" if not i else navy,0) for x in row] for i,row in enumerate([v[0].keys()]+[x.values() for x in v])]
            story.append(Table(rows,colWidths=widths,repeatRows=1,style=TableStyle([
                ("BACKGROUND",(0,0),(-1,0),HexColor(teal)),("ROWBACKGROUNDS",(0,1),(-1,-1),[HexColor("#EDF4F6"),HexColor("#F7F9FC")]),
                ("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)])))
        else:
            p=para(v,[9.6,19,12][k],teal if k==2 else navy)
            if k:
                p.style.spaceBefore=10
                p.keepWithNext=True
            story.append(p)
    doc.build(story,onFirstPage=frame,onLaterPages=frame)
    return buf.getvalue()
