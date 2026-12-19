from decimal import Decimal as D, ROUND_HALF_UP
import re
from copy import deepcopy
from random import SystemRandom

digits = "零壹贰叁肆伍陆柒捌玖"
def num(v):
    n = D(str(v or 0).strip().replace(",", ""))
    if not n.is_finite() or abs(n)>=10**16:
        raise ValueError("数字超出范围")
    return n

def money(v):
    return num(v).quantize(D(".01"), rounding=ROUND_HALF_UP)

def rate(v):
    s=str(v).strip().replace("％","%")
    n=num(s.rstrip("%"))
    return n/100 if "%" in s or abs(n)>=1 else n

def amount_to_rmb_upper(amount: D) -> str:
    n=int(money(amount)*100)
    yuan,jiao,fen=abs(n)//100,abs(n)//10%10,abs(n)%10
    out=""
    gap=False
    for g in range(3,-1,-1):
        block=yuan//10000**g%10000
        if not block:
            gap=bool(out)
            continue
        if out and (gap or block<1000):
            out+="零"
        gap=False
        part=""
        for k in range(3,-1,-1):
            x=block//10**k%10
            if x:
                part+=("零" if gap else "")+digits[x]+["","拾","佰","仟"][k]
                gap=False
            elif part:
                gap=True
        out+=part+["","万","亿","万亿"][g]
        gap=False
    tail=digits[jiao]+"角" if jiao else ("零" if fen else "")
    if fen:
        tail+=digits[fen]+"分"
    return "人民币"+("负" if n<0 else "")+(out or "零")+"元"+(tail or "整")

def rmb_upper_to_amount(text: str) -> D | None:
    s=str(text).strip().removeprefix("人民币").replace("圆","元").replace("正","整")
    m=re.fullmatch(f"负?([{digits}拾佰仟万亿]+)元(?:整|([{digits}])角(?:整)?(?:([{digits}])分)?|零?([{digits}])分)",s)
    if not m:
        return None
    total=group=x=0
    if len(m[1])>48:
        return None
    if "万亿" in m[1]:
        high,low=m[1].split("万亿",1)
        if not high or "万亿" in low:
            return None
        top=rmb_upper_to_amount(high+"元整")
        bottom=rmb_upper_to_amount((low.lstrip("零") or "零")+s[s.index("元"):])
        if top is None or bottom is None or top>=10000 or bottom>=10**12:
            return None
        value=(top*10**12+bottom)*(-1 if s.startswith("负") else 1)
        return value if amount_to_rmb_upper(value)[3:]==s else None
    for c in m[1]:
        if c in digits:
            x=digits.index(c)
        elif c in "拾佰仟":
            group+=x*10**(" 拾佰仟".index(c))
            x=0
        else:
            total=(total+group+x)*10**8 if c=="亿" else total+(group+x)*10000
            group=x=0
    n=D((total+group+x)*100+digits.index(m[2] or "零")*10+digits.index(m[3] or m[4] or "零"))/100
    if s.startswith("负"):
        n=-n
    if abs(n)>=10**16:
        return None
    canonical=amount_to_rmb_upper(n)[3:]
    return n if s in (canonical,canonical+"整" if canonical.endswith("角") else canonical,canonical.replace("元零","元")) else None

def present(x):
    return x is not None and x!=""

def calculate(q):
    rows=[]
    for i,src in enumerate(q["rows"],1):
        r=dict(src)
        r.setdefault("row_id",i)
        l,w,count,price=[num(r.get(k)) for k in ("length","width","quantity","unit_price")]
        area=r.get("pricing_mode")=="area" or (not r.get("pricing_mode") and re.search("㎡|m2|m²|平米|平方",str(r.get("unit")),re.I) and l and w)
        a=(l*w).quantize(D(".0001"),rounding=ROUND_HALF_UP) if area else None
        qty=(a if area else 1)*count
        rows.append(dict(r,pricing_mode="area" if area else "unit",computed_area=a,billable_qty=qty,computed_subtotal=money(qty*price)))
    base=sum((r["computed_subtotal"] for r in rows),D("0.00"))
    t=rate(q.get("tax_rate",6))
    tax=money(base*t)
    return dict(rows=rows,tax_rate=t,subtotal_excl_tax=base,tax_amount=tax,total_incl_tax=base+tax,computed_rmb_upper=amount_to_rmb_upper(base+tax))

def standard(name,book):
    def key(s):
        return re.sub(r"\s+","",str(s)).lower()
    name=key(name)
    best=0
    price=None
    for p in book:
        item=key(p.get("item_name",""))
        words=[item]+re.split("[,，、|;；]",key(p.get("keywords","")))
        score=9999 if item==name and name else max([len(w) for w in words if w and name and (w in name or name in w)] or [0])
        if score>best:
            best,price=score,num(p.get("standard_price",p.get("unit_price")))
    return price

def source_location(q,code,title,row):
    """Return coordinates from the original worksheet, never a renumbered UI row."""
    if code=="MISSING_POINT":
        return "报价缺行"
    if row is not None:
        n=row.get("source_row")
        if not n:
            return str(row.get("point_code") or "物料明细")
        fields={"DUPLICATE_ITEM":["point_code","item_name"],"DIM_MISMATCH":["length","width"],
                "QUANTITY_INVALID":["quantity"],"PRICE_ANOMALY":["unit_price"],
                "SUBTOTAL_MISMATCH":["reported_subtotal"],"AREA_MISMATCH":["reported_area"]}.get(code,[])
        if title=="尺寸无效":
            fields=["length","width"]
        if title=="面积及小计错误":
            fields.append("reported_subtotal")
        cols=q.get("source_cols",{})
        return "、".join(f"{cols[k]}{n}" for k in fields if k in cols) or f"第 {n} 行"
    label={"大写不符":"rmb_upper","声明税率不符":"tax_rate","未税合计不符":"subtotal_excl_tax",
           "税额不符":"tax_amount","含税合计不符":"total_incl_tax","反推税率异常":"total_incl_tax"}
    return q.get("source_tail",{}).get("reported_"+label.get(title,""),"表尾")

def audit(q):
    c=calculate(q)
    rows=c["rows"]
    issues=[]
    def add(code,title,expected,actual,hint,i=None,fix=False,point=None):
        r=rows[i] if i is not None else point or {}
        issues.append(dict(code=code,severity="warning" if code=="PRICE_ANOMALY" and num(r.get("unit_price"))>0 else "error",
            category=title,row_index=i,point_code=r.get("point_code",""),item_name=r.get("item_name",""),
            location=source_location(q,code,title,rows[i] if i is not None else None),
            message=f"{title} · 应为 {expected}，实际 {actual}",expected=expected,actual=actual,suggestion=hint,auto_fixable=fix))
    seen=set()
    for i,r in enumerate(rows):
        name=str(r.get("item_name","")).strip()
        k=(str(r.get("point_code","")).strip(),name)
        if k in seen:
            add("DUPLICATE_ITEM","重复计费","1 条","重复","核对规格后删除多余行",i)
        seen.add(k)
        a=r["computed_area"]
        bad=lambda k,v: present(r.get(k)) and (money(r[k]) if k=="reported_subtotal" else num(r[k]).quantize(D(".0001"),rounding=ROUND_HALF_UP))!=v
        linked=False
        if a is not None:
            if min(num(r.get("length")),num(r.get("width")))<=0:
                add("AREA_MISMATCH","尺寸无效","长宽均为正数","尺寸缺失或非正","实测后补全长宽",i)
            elif bad("reported_area",a):
                linked=bad("reported_subtotal",r["computed_subtotal"]) and money(num(r["reported_area"])*num(r.get("quantity"))*num(r.get("unit_price")))==num(r["reported_subtotal"])
                add("AREA_MISMATCH","面积及小计错误" if linked else "面积错误",f"{a} ㎡"+(f' / {r["computed_subtotal"]} 元' if linked else ""),str(r["reported_area"])+(f' / {r["reported_subtotal"]} 元' if linked else ""),"按长 × 宽重算面积和小计",i,True)
        if not linked and bad("reported_subtotal",r["computed_subtotal"]):
            add("SUBTOTAL_MISMATCH","小计不符",r["computed_subtotal"],r["reported_subtotal"],"按计费量 × 单价修正",i,True)
        count=num(r.get("quantity"))
        if count<=0:
            add("QUANTITY_INVALID","数量无效","> 0",count,"核实数量",i)
        ref=standard(name,q.get("price_book",[]))
        price=num(r.get("unit_price"))
        if price<=0 or (ref and abs(price-ref)>ref*rate(q.get("price_threshold",15))):
            add("PRICE_ANOMALY","单价异常",ref or "> 0",price,"核实供应商报价"+(f"，偏离 {(price/ref-1):+.1%}" if ref else ""),i)
    for p in q.get("points",[]):
        if p.get("required",True) in (False,"否","false","0"):
            continue
        matches=[i for i,r in enumerate(rows) if r.get("point_code")==p.get("point_code") and (not p.get("item_name") or p["item_name"]==r.get("item_name"))]
        if not matches:
            add("MISSING_POINT","点位漏项",p.get("point_name") or p.get("point_code"),"未列入","补录所需物料",point=p)
        for i in matches:
            r=rows[i]
            for keys,code,title in [(("length","width"),"DIM_MISMATCH","尺寸不符"),(("quantity",),"QUANTITY_INVALID","数量不符")]:
                fields=[k for k in keys if present(p.get(k)) and num(p[k])!=num(r.get(k))]
                if fields and (code!="QUANTITY_INVALID" or num(r.get("quantity"))>0):
                    add(code,title," × ".join(str(p.get(k) or "—") for k in keys)," × ".join(str(r.get(k) or "—") for k in keys),"按点位清单复核",i)
    for k,title in zip(("subtotal_excl_tax","tax_amount","total_incl_tax"),("未税合计","税额","含税合计")):
        v=q.get("reported_"+k)
        if present(v) and num(v)!=c[k]:
            add("TOTAL_MISMATCH",title+"不符",c[k],v,"更新表尾金额",fix=True)
    t=q.get("reported_tax_rate")
    b,h=q.get("reported_subtotal_excl_tax"),q.get("reported_total_incl_tax")
    if present(t) and rate(t)!=c["tax_rate"]:
        add("TAX_RATE_MISMATCH","声明税率不符",c["tax_rate"],t,"同步约定税点",fix=True)
    elif present(b) and present(h) and num(b) and money(num(b)*c["tax_rate"])!=num(h)-num(b):
        add("TAX_RATE_MISMATCH","反推税率异常",c["tax_rate"],f"{(num(h)-num(b))/num(b):.4%}","核实税额与合计",fix=True)
    raw=q.get("reported_rmb_upper")
    parsed=rmb_upper_to_amount(raw)
    delta=None if parsed is None else parsed-c["total_incl_tax"]
    if present(raw) and delta!=0:
        add("RMB_UPPER_MISMATCH","大写不符",c["computed_rmb_upper"],raw,"修正为标准大写，差额 "+(str(delta) if delta is not None else "无法解析"),fix=True)
    errors=sum(x["severity"]=="error" for x in issues)
    return dict(c,issues=issues,error_count=errors,warning_count=len(issues)-errors,risk_score=min(100,errors*20+(len(issues)-errors)*10),reported_rmb_upper=raw,parsed_amount=parsed,difference=delta)

def export_review(q):
    """Recalculate the actual export payload. Missing comparison data cannot count as a pass."""
    a=audit(q)
    rows=a["rows"]
    pts=q.get("points",[])
    book=q.get("price_book",[])
    checks=[
        dict(name="面积与小计",view="rows",problems=[]),
        dict(name="点位与数量",view="points",problems=[]),
        dict(name="单价与标准价",view="price_book",problems=[]),
        dict(name="税额与大写",view="tax",problems=[]),
    ]
    groups={"MISSING_POINT":1,"DUPLICATE_ITEM":1,"DIM_MISMATCH":1,"QUANTITY_INVALID":1,
            "PRICE_ANOMALY":2,"TOTAL_MISMATCH":3,"TAX_RATE_MISMATCH":3,"RMB_UPPER_MISMATCH":3}
    for x in a["issues"]:
        label=x["point_code"] if x["code"]=="MISSING_POINT" else x["location"]
        checks[groups.get(x["code"],0)]["problems"].append(f'{label} {x["category"]}')
    if not rows:
        checks[0]["problems"].append("请先录入物料")
    if not pts:
        checks[1]["problems"].append("请导入点位清单")
    if not book:
        checks[2]["problems"].append("请导入标准价格表")
    for i,r in enumerate(rows,1):
        code=r.get("point_code")
        name=str(r.get("item_name") or "").strip()
        label=code or f'第 {r.get("source_row",i)} 行'
        if not name:
            checks[0]["problems"].append(f"{label} 缺少物料名称")
        if pts and (not code or not any(p.get("point_code")==code and
                (not p.get("item_name") or p["item_name"]==name) for p in pts)):
            checks[1]["problems"].append(f"{label} 未匹配点位清单")
        if book and (standard(name,book) or 0)<=0:
            checks[2]["problems"].append(f"{label} 缺少有效标准价")
    if not 0<=a["tax_rate"]<=1:
        checks[3]["problems"].append("请检查约定税率")
    passed=all(not item["problems"] for item in checks)
    return dict(audit=a,checks=checks,passed=passed)

def fix(q):
    q=deepcopy(q)
    c=calculate(q)
    for r,v in zip(q["rows"],c["rows"]):
        r.update(reported_area=v["computed_area"],reported_subtotal=v["computed_subtotal"])
    for k in ("subtotal_excl_tax","tax_amount","total_incl_tax","tax_rate"):
        q["reported_"+k]=("100%" if k=="tax_rate" and c[k]==1 else c[k])
    q["reported_rmb_upper"]=c["computed_rmb_upper"]
    return q

def inject(q,demo=False):
    q=deepcopy(q)
    rows=q["rows"]
    rand=SystemRandom()
    if demo:
        missing,dup,area,price=[rows[i] for i in (7,1,2,3)]
    else:
        candidates=[r for r in rows if any(p["point_code"]==r["point_code"] for p in q.get("points",[])) and sum(x["point_code"]==r["point_code"] for x in rows)==1]
        areas=[r for r,v in zip(rows,calculate(q)["rows"]) if v["computed_area"]]
        if not areas or not candidates or len(rows)<4:
            raise ValueError("需要至少四行，含必配点位及面积物料")
        available=[a for a in areas if any(x!=a for x in candidates)]
        if not available:
            raise ValueError("缺少可独立修改的点位")
        area=rand.choice(available)
        missing=rand.choice([x for x in candidates if x!=area])
        dup,price=rand.sample([x for x in rows if x not in (area,missing)],2)
    rows.remove(missing)
    j=rows.index(area)
    rows.append(dict(dup,row_id=len(rows)+2))
    price["unit_price"]=780 if demo else (num(price["unit_price"])*2 if standard(price["item_name"],q.get("price_book",[])) else 0)
    q=fix(q)
    a=q["rows"][j]
    a["reported_area"]=45 if demo else a["reported_area"]+2
    a["reported_subtotal"]=money(num(a["reported_area"])*num(a["quantity"])*num(a["unit_price"]))
    q["reported_rmb_upper"]=amount_to_rmb_upper(q["reported_total_incl_tax"]+100)
    return q
