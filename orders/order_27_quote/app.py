import asyncio,json,sys,os
from contextlib import asynccontextmanager
from pathlib import Path
from collections import Counter
from decimal import DecimalException
from urllib.parse import urlparse
from fastapi import FastAPI,File,Form,UploadFile,HTTPException,Request
from fastapi.responses import Response,FileResponse,JSONResponse
import uvicorn
from quote_engine import audit,fix,inject,export_review
from excel_io import workbook,read
import db

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parents[1]/"shared"))
_BOOT_SYNCED=False

def _ensure_boot_sync():
    global _BOOT_SYNCED
    if not _BOOT_SYNCED:
        db.init_and_sync()
        _BOOT_SYNCED=True

@asynccontextmanager
async def lifespan(_app):
    _ensure_boot_sync()
    yield

app=FastAPI(docs_url=None,redoc_url=None,lifespan=lifespan)
_ensure_boot_sync()

def sample(name):
    return json.loads((root/"sample_data"/f"fengniao_{name}.json").read_text(encoding="utf-8"))

@app.exception_handler(ValueError)
@app.exception_handler(DecimalException)
@app.exception_handler(KeyError)
@app.exception_handler(TypeError)
async def invalid(request:Request,exc):
    return JSONResponse({"detail":"请检查数字、字段及点位清单，出题需要足够的必配点位和面积行。"},422)

@app.get("/")
def index():
    return FileResponse(root/"static/index.html",headers={"Cache-Control":"no-cache"})

@app.get("/api/health")
def health(response:Response):
    response.headers["X-Quote-Review"]="required"
    return dict(status="ok",service="order_27_quote",port=PORT,privacy_mode="local_offline_only")

@app.get("/api/sample/{name}")
def demo(name:str):
    if name not in ("clean","with_5_errors"):
        raise HTTPException(404)
    return sample("quote_"+name)

def unpack(body):
    q=dict(body.get("quote",body))
    for k in ("tax_rate","points","price_book","price_threshold"):
        if k in body:
            q[k]=body[k]
    return q

@app.post("/api/audit")
def check(body:dict):
    q=unpack(body)
    res=audit(q)
    status="audited_pass" if not res["issues"] else "audited_issues"
    order_id=db.save_quote_order(q,res,status=status)
    db.record_audit("audit",f"报价核验完成 ({status}, 错误 {res['error_count']} / 提醒 {res['warning_count']})",{"order_id":order_id,"risk_score":res["risk_score"],"total_incl_tax":res["total_incl_tax"]})
    return res

@app.post("/api/autofix")
def repair(body:dict):
    q=unpack(body)
    before=audit(q)
    fixed=fix(q)
    after=audit(fixed)
    order_id=db.save_quote_order(fixed,after,status="autofixed")
    db.record_audit("autofix",f"自动修复报价单 (修复前 {len(before['issues'])} 项 -> 修复后 {len(after['issues'])} 项)",{"order_id":order_id,"before_issues":len(before["issues"]),"after_issues":len(after["issues"])})
    return dict(quote=fixed,before=before,after=after)

@app.post("/api/inject-errors")
def challenge(body:dict):
    q=unpack(body)
    if audit(q)["issues"]:
        raise HTTPException(422,"请先加载标准单或处理现有错漏")
    q=inject(q)
    result=audit(q)
    if len(result["issues"])!=5:
        raise HTTPException(422,"当前清单无法独立注入五处，请切换标准单")
    db.record_audit("inject_errors",f"出题注入 5 处错漏 ({q.get('project','')})",{"issue_codes":[x["code"] for x in result["issues"]]})
    return dict(quote=q,audit=result)

@app.post("/api/upload/{kind}")
def upload(kind:str,file:UploadFile):
    fname=file.filename or ""
    lower=fname.lower()
    if kind not in ("quote","points","price-book") or not lower.endswith((".xlsx",".csv")):
        raise HTTPException(422,"请选择 .xlsx 或 .csv 文件")
    raw=file.file.read()
    try:
        data=db.read_csv_table(raw,kind) if lower.endswith(".csv") else read(raw,kind)
    except Exception:
        raise HTTPException(422,"无法解析工作簿，请检查首张表的中文表头和数据")
    row_count=len(data.get("rows",[])) if isinstance(data,dict) else len(data)
    asset=db.persist_uploaded_table(raw,fname,kind,meta={"row_count":row_count})
    if kind=="price-book":
        db.upsert_price_catalog(data,source=f"upload:{fname}")
    if kind!="quote":
        db.record_audit(f"upload_{kind}",f"上传 {kind} 表格 {fname} ({row_count} 行)",{"rel_path":asset.get("rel_path",""),"sha256":asset.get("sha256",""),"row_count":row_count})
        return {kind.replace("-","_"):data}
    data.update(points=sample("point_list"),price_book=sample("price_book"),tax_rate=6)
    res=audit(data)
    order_id=db.save_quote_order(data,res,status="uploaded_pass" if not res["issues"] else "uploaded_issues",source_file_path=asset.get("rel_path",""))
    db.record_audit("upload_quote",f"上传报价单 {fname} ({row_count} 行, 错漏 {len(res['issues'])} 项)",{"order_id":order_id,"rel_path":asset.get("rel_path",""),"sha256":asset.get("sha256","")})
    return dict(quote=data,audit=res)

@app.post("/api/export/review")
def preflight(body:dict):
    res=export_review(unpack(body))
    db.record_audit("export_review",f"导出复核 {'通过' if res['passed'] else '拦截'}",{"passed":res["passed"],"error_count":res["audit"]["error_count"],"warning_count":res["audit"]["warning_count"]})
    return res

@app.post("/api/export/excel")
def export(body:dict):
    q=unpack(body)
    review=export_review(q)
    if not review["passed"]:
        reasons=[problem for item in review["checks"] for problem in item["problems"]]
        db.record_audit("export_excel_blocked",f"导出正式报价单被拦截：{'、'.join(reasons[:3])}",{"reasons":reasons[:5]})
        raise HTTPException(422,"导出复核未通过，请先处理以下事项。"+"、".join(reasons[:5]))
    xlsx_bytes=workbook(q,formal=True,review=review)
    db.persist_exported_quote(xlsx_bytes,q,review["audit"])
    return Response(xlsx_bytes,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":"attachment; filename=quote.xlsx","X-Quote-Review":"passed"})

@app.post("/api/link-design")
async def link_design(
    file:UploadFile|None=File(None),
    design_ref:str=Form(""),
    order_key:str=Form(""),
    event_name:str=Form(""),
    note:str=Form(""),
):
    raw=await file.read() if file is not None and (file.filename or "") else None
    if not raw and not design_ref.strip():
        raise HTTPException(422,"请上传设计稿图片或提供设计方案引用路径")
    res=db.persist_design_link(
        raw=raw,
        filename=(file.filename or "") if file is not None else "",
        design_ref=design_ref,
        order_key=order_key,
        event_name=event_name,
        note=note,
    )
    return dict(ok=True,**res)

@app.get("/api/db/summary")
def db_summary():
    return db.db_summary()

@app.post("/api/ai-review")
async def review(body:dict,offline_only:bool=False):
    a=check(body)
    counts=Counter(x["code"] for x in a["issues"])
    conclusion="暂缓签发" if counts else "规则核验通过，签发前复核合同"
    details="；".join(dict.fromkeys(x["category"]+" · "+x["suggestion"] for x in a["issues"]))
    amounts=f'未税 {a["subtotal_excl_tax"]:,.2f} 元，税额 {a["tax_amount"]:,.2f} 元，含税 {a["total_incl_tax"]:,.2f} 元。'
    report=f'总体结论｜{conclusion}，风险 {a["risk_score"]}/100\n金额核对｜{amounts}\n高危错漏｜{a["error_count"]} 错误、{a["warning_count"]} 提醒。{details or "无已检出错漏"}\n修正建议｜先核实数量、重复项及供应商单价，再同步小计和大写。'
    if not (offline_only or body.get("offline_only",False)):
        try:
            from llm_client import async_chat_completion,get_llm_config
            cfg=get_llm_config()
            if urlparse(cfg["base_url"]).hostname not in ("127.0.0.1","localhost","::1") or "1214" not in cfg["model"]:
                raise ValueError()
            stats=dict(rows=len(a["rows"]),risk=a["risk_score"],issues=counts)
            msg="按总体结论、金额核对、高危错漏、议价修正建议写中文财务审单摘要，限180字。金额由本地附加，勿编造。"+json.dumps(stats)
            answer=await asyncio.wait_for(async_chat_completion([dict(role="user",content=msg)],timeout=10,max_tokens=500),12)
            if answer["content"].strip():
                db.record_audit("ai_review","AI 审单完成 (deepseek_1214)",{"mode":"deepseek_1214","risk_score":a["risk_score"]})
                return dict(mode="deepseek_1214",report=amounts+"\n"+answer["content"])
        except Exception:
            pass
    db.record_audit("ai_review","离线规则审单完成 (offline_rule_fallback)",{"mode":"offline_rule_fallback","risk_score":a["risk_score"]})
    return dict(mode="offline_rule_fallback",report=report)

PORT=int(os.getenv("QUOTE_PORT","8027"))
if __name__=="__main__":
    uvicorn.run(app,host=os.getenv("QUOTE_HOST","0.0.0.0"),port=PORT)

# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)
