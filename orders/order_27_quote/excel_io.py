from io import BytesIO
from decimal import Decimal
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from quote_engine import export_review, num
import re

FIELDS = dict(zip("row_id point_code point_name item_name spec pricing_mode length width reported_area quantity unit unit_price reported_subtotal remark standard_price keywords required".split(),
"序号 点位编号 点位名称 物料名称 规格 计价方式 长(m) 宽(m) 面积 数量 单位 单价 小计 备注 标准价 关键词 必配".split()))
TAIL = dict(zip("tax_rate subtotal_excl_tax tax_amount total_incl_tax rmb_upper".split(),"税率 未税合计 税额 含税合计 人民币大写".split()))
ALIASES = {"点位编码":"point_code","编号":"point_code","点位":"point_name","项目名称":"item_name","品名":"item_name","物料":"item_name","规格型号":"spec","长":"length","长度":"length","宽":"width","宽度":"width","填报面积":"reported_area","手填面积":"reported_area","金额":"reported_subtotal","手填小计":"reported_subtotal","标准单价":"standard_price","参考价":"standard_price","标准价格":"standard_price","税点":"tax_rate","不含税合计":"subtotal_excl_tax","未税总额":"subtotal_excl_tax","含税总额":"total_incl_tax","价税合计":"total_incl_tax","大写":"rmb_upper","大写金额":"rmb_upper","金额大写":"rmb_upper","人民币":"rmb_upper","合计":"subtotal_excl_tax","含税总计":"total_incl_tax"}
for k,v in {**FIELDS,**TAIL}.items():
    ALIASES[v]=ALIASES[k]=k

def key(v):
    return ALIASES.get(re.sub(r"[（(].*?[）)]|[\s：:㎡]","",str(v)),"")

def read(data,kind):
    ws=load_workbook(BytesIO(data),data_only=True,read_only=True).worksheets[0]
    result={}
    rows=[]
    header=[]
    for row_number,line in enumerate(ws.values,1):
        if not header:
            keys=list(map(key,line))
            if ("point_code" if kind=="points" else "item_name") in keys:
                header=keys
            continue
        cells=[v for v in line if v is not None and v!=""]
        if not cells:
            continue
        if key(cells[0]) in TAIL:
            if len(cells)>1:
                field="reported_"+key(cells[0])
                result[field]=cells[1]
                col=[i for i,v in enumerate(line,1) if v is not None and v!=""][1]
                result.setdefault("source_tail",{})[field]=f"{get_column_letter(col)}{row_number}"
            continue
        r={k:v for k,v in zip(header,line) if k and v is not None}
        if not r.get("point_code") and not r.get("item_name"):
            continue
        r["source_row"]=row_number
        if kind=="price-book" and "standard_price" not in r:
            r["standard_price"]=r.pop("unit_price",None)
        if "pricing_mode" in r:
            r["pricing_mode"]="area" if str(r["pricing_mode"]).lower() in ("area","按面积","面积","按平方") else "unit"
        rows.append(r)
    if not rows:
        raise ValueError("未识别表头或数据")
    if kind=="quote":
        return dict(result,rows=rows,source_sheet=ws.title,
                    source_cols={k:get_column_letter(i) for i,k in enumerate(header,1) if k})
    return rows

def workbook(q,kind="quote",formal=False,review=None):
    wb=Workbook()
    ws=wb.active
    ws.title={"quote":"正式报价单" if formal else "活动报价单","points":"点位清单","price-book":"标准价格表"}[kind]
    keys=list(FIELDS)[:14] if kind=="quote" else [key for key in q[0] if key in FIELDS]
    ws.append([FIELDS[k] for k in keys])
    if formal:
        review=review or export_review(q)
        if not review["passed"]:
            raise ValueError("导出复核未通过")
        c=review["audit"]
    rows=c["rows"] if formal else q["rows"] if kind=="quote" else q
    formulas=set()
    def formula(i,j,s):
        ws.cell(i,j,s)
        formulas.add(ws.cell(i,j).coordinate)
    for i,r in enumerate(rows,2):
        ws.append([num(r[k]) if k in ("length","width","quantity","unit_price","reported_area","reported_subtotal","standard_price") and r.get(k) not in (None,"") else r.get(k) for k in keys])
        if formal:
            ws.cell(i,9).value=None
            if r["pricing_mode"]=="area":
                formula(i,9,f"=ROUND(G{i}*H{i},4)")
            formula(i,13,f'=ROUND(IF(F{i}="area",I{i},1)*J{i}*L{i},2)')
            ws.cell(i,9).number_format="0.0000"
            for j in (12,13):
                ws.cell(i,j).number_format="#,##0.00"
    if kind=="quote":
        n=len(rows)+2
        for j,(k,title) in enumerate(TAIL.items()):
            v=c.get(k,c["computed_rmb_upper"]) if formal else q.get("reported_"+k)
            ws.append([title,v])
            ws.cell(n+j,2).number_format=["0.00%","#,##0.00","#,##0.00","#,##0.00","General"][j]
        if formal:
            for j,expr in enumerate([f"=SUM(M2:M{n-1})" if rows else "=0",f"=ROUND(B{n+1}*B{n},2)",f"=B{n+1}+B{n+2}"],1):
                formula(n+j,2,expr)
            report=wb.create_sheet("错漏稽核报告")
            report.append(["导出复核","结果","核对依据"])
            basis=[f'{len(rows)} 条物料，按行重算小计',q.get("pointSource") or "当前点位清单",
                   q.get("priceSource") or "当前标准价格表",f'{c["tax_rate"]:.2%} · {c["computed_rmb_upper"]}']
            for item,detail in zip(review["checks"],basis):
                report.append([item["name"],"通过",detail])
                report.cell(report.max_row,2).fill=PatternFill("solid",fgColor="E6F5EE")
            if q.get("changes"):
                log=wb.create_sheet("修改记录")
                log.append(["顺序","原表位置","修改项","原值","修改后","含税合计（元）"])
                for order,change in enumerate(q["changes"],1):
                    log.append([order]+[str(change.get(k,""))[:1000] for k in ("where","title","before","after")]+[num(change.get("total"))])
                    log.cell(order+1,6).number_format="#,##0.00"
    for sheet in wb:
        sheet.freeze_panes="C2"
        sheet.row_dimensions[1].height=26
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width=min(65,max(14,max(len(str(cell.value))*2+3 for cell in col if cell.data_type!="f" or cell.row==1)))
            for cell in col:
                if cell.data_type=="f" and not (sheet==ws and cell.coordinate in formulas):
                    cell.data_type="s"
                if cell.row==1:
                    cell.font=Font(color="FFFFFF",bold=True)
                    cell.fill=PatternFill("solid",fgColor="553F34")
    buf=BytesIO()
    wb.save(buf)
    if not formal:
        return buf.getvalue()
    # Supply cached results for viewers that do not run Excel's calculation engine.
    from zipfile import ZipFile, ZIP_DEFLATED
    from xml.etree import ElementTree as ET
    cache={f"B{n+j}":c[k] for j,k in enumerate(list(TAIL)[1:4],1)}
    for i,r in enumerate(rows,2):
        cache[f"I{i}"]=r["computed_area"]
        cache[f"M{i}"]=r["computed_subtotal"]
    output=BytesIO()
    with ZipFile(buf) as src, ZipFile(output,"w",ZIP_DEFLATED) as dst:
        for path in src.namelist():
            content=src.read(path)
            if path=="xl/worksheets/sheet1.xml":
                tree=ET.fromstring(content)
                for cell in tree.iterfind(".//{*}c"):
                    if cell.get("r") in formulas:
                        cell.find("{*}v").text=str(cache[cell.get("r")])
                content=ET.tostring(tree,encoding="utf-8")
            dst.writestr(path,content)
    return output.getvalue()
