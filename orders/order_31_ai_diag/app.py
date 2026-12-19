import json
import sys
from pathlib import Path
from uuid import uuid4
from collections import OrderedDict
from threading import Lock
import uvicorn
from fastapi import FastAPI, Body, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from compliance import clean
from company_mcp_engine import MCP_TOOLS, research_company_mcp
from diag_engine import ROOT, Q, KEYS, report, enrich
from generate_samples import SAMPLES
from report_exporter import markdown, pdf

SHARED_DIR = ROOT.parents[1] / "shared"
if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
from sagi_db import connect_db, init_db, log_audit, now_iso, register_file_asset, sync_directory_files

app = FastAPI(title="企业 AI 转型快速诊断")
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
reports = OrderedDict()
lock = Lock()

SQLITE_DB = ROOT / "data" / "ai_diag.db"
EXPORT_DIR = ROOT / "data" / "exports"
ORDER_CODE = "#31"

AI_DIAG_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS diagnoses (
    report_id TEXT PRIMARY KEY,
    is_sample INTEGER NOT NULL DEFAULT 0,
    company TEXT NOT NULL,
    industry TEXT NOT NULL DEFAULT '',
    team_size TEXT NOT NULL DEFAULT '',
    pain_point TEXT NOT NULL DEFAULT '',
    answers_json TEXT NOT NULL DEFAULT '{}',
    maturity_score INTEGER NOT NULL DEFAULT 0,
    maturity_level TEXT NOT NULL DEFAULT '',
    dimensions_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT '行业规则',
    executive_summary TEXT NOT NULL DEFAULT '',
    report_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS action_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id TEXT NOT NULL,
    priority TEXT NOT NULL,
    name TEXT NOT NULL,
    scenario TEXT NOT NULL DEFAULT '',
    inputs_outputs TEXT NOT NULL DEFAULT '',
    tech_stack TEXT NOT NULL DEFAULT '',
    data_prerequisites TEXT NOT NULL DEFAULT '',
    implementation_steps_json TEXT NOT NULL DEFAULT '[]',
    risk_and_mitigation TEXT NOT NULL DEFAULT '',
    effort_days TEXT NOT NULL DEFAULT '',
    budget_range_cny TEXT NOT NULL DEFAULT '',
    total_weeks TEXT NOT NULL DEFAULT '',
    total_budget_cny TEXT NOT NULL DEFAULT '',
    roi_advisory_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    UNIQUE(report_id, priority),
    FOREIGN KEY(report_id) REFERENCES diagnoses(report_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_diagnoses_time ON diagnoses(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_action_plans_report ON action_plans(report_id);
"""


def _persist_diagnosis(r: dict, answers: dict[str, str] | None = None, is_sample: bool = False) -> None:
    ans = answers or {}
    rid = r["report_id"]
    company = r.get("company", "")
    industry = ans.get(KEYS[0], company) if KEYS else company
    team_size = ans.get(KEYS[1], "") if len(KEYS) > 1 else ""
    pain_point = ans.get(KEYS[2], "") if len(KEYS) > 2 else ""
    maturity = r.get("maturity_assessment") or {}
    timeline = r.get("timeline_and_budget") or {}
    ts = now_iso()
    roi_advisory = {
        "total_weeks": timeline.get("total_weeks", ""),
        "total_budget_cny": timeline.get("total_budget_cny", ""),
        "pricing_basis": timeline.get("pricing_basis", ""),
        "runtime_cost_basis": timeline.get("runtime_cost_basis", ""),
        "effort_breakdown": timeline.get("effort_breakdown", []),
        "cloud_vs_private_comparison": timeline.get("cloud_vs_private_comparison", []),
        "disclaimer": r.get("disclaimer", ""),
    }
    with connect_db(SQLITE_DB) as conn:
        conn.execute(
            """
            INSERT INTO diagnoses (
                report_id, is_sample, company, industry, team_size, pain_point,
                answers_json, maturity_score, maturity_level, dimensions_json,
                source, executive_summary, report_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(report_id) DO UPDATE SET
                is_sample=excluded.is_sample,
                company=excluded.company,
                industry=excluded.industry,
                team_size=excluded.team_size,
                pain_point=excluded.pain_point,
                answers_json=excluded.answers_json,
                maturity_score=excluded.maturity_score,
                maturity_level=excluded.maturity_level,
                dimensions_json=excluded.dimensions_json,
                source=excluded.source,
                executive_summary=excluded.executive_summary,
                report_json=excluded.report_json,
                updated_at=excluded.updated_at
            """,
            (
                rid,
                1 if is_sample else 0,
                company,
                industry,
                team_size,
                pain_point,
                json.dumps(ans, ensure_ascii=False),
                int(maturity.get("score") or 0),
                str(maturity.get("level") or ""),
                json.dumps(maturity.get("dimensions", []), ensure_ascii=False),
                str(r.get("source") or "行业规则"),
                str(r.get("executive_summary") or ""),
                json.dumps(r, ensure_ascii=False),
                ts,
                ts,
            ),
        )
        for rec in r.get("recommendations", []):
            conn.execute(
                """
                INSERT INTO action_plans (
                    report_id, priority, name, scenario, inputs_outputs,
                    tech_stack, data_prerequisites, implementation_steps_json,
                    risk_and_mitigation, effort_days, budget_range_cny,
                    total_weeks, total_budget_cny, roi_advisory_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(report_id, priority) DO UPDATE SET
                    name=excluded.name,
                    scenario=excluded.scenario,
                    inputs_outputs=excluded.inputs_outputs,
                    tech_stack=excluded.tech_stack,
                    data_prerequisites=excluded.data_prerequisites,
                    implementation_steps_json=excluded.implementation_steps_json,
                    risk_and_mitigation=excluded.risk_and_mitigation,
                    effort_days=excluded.effort_days,
                    budget_range_cny=excluded.budget_range_cny,
                    total_weeks=excluded.total_weeks,
                    total_budget_cny=excluded.total_budget_cny,
                    roi_advisory_json=excluded.roi_advisory_json
                """,
                (
                    rid,
                    str(rec.get("priority") or ""),
                    str(rec.get("name") or ""),
                    str(rec.get("scenario") or ""),
                    str(rec.get("inputs_outputs") or ""),
                    str(rec.get("tech_stack") or ""),
                    str(rec.get("data_prerequisites") or ""),
                    json.dumps(rec.get("implementation_steps", []), ensure_ascii=False),
                    str(rec.get("risk_and_mitigation") or ""),
                    str(rec.get("effort_days") or ""),
                    str(rec.get("budget_range_cny") or ""),
                    str(timeline.get("total_weeks") or ""),
                    str(timeline.get("total_budget_cny") or ""),
                    json.dumps(roi_advisory, ensure_ascii=False),
                    ts,
                ),
            )


def _load_diagnosis_from_db(report_id: str) -> dict | None:
    with connect_db(SQLITE_DB) as conn:
        row = conn.execute(
            "SELECT report_json FROM diagnoses WHERE report_id = ?",
            (report_id,),
        ).fetchone()
    if not row:
        return None
    try:
        return json.loads(row["report_json"])
    except Exception:
        return None


def _bootstrap_sqlite() -> None:
    init_db(SQLITE_DB, AI_DIAG_SCHEMA_SQL)
    sample_synced = 0
    for rid, ans in SAMPLES.items():
        json_path = ROOT / "sample_reports" / f"{rid}.json"
        if json_path.is_file():
            r = clean(json.loads(json_path.read_text(encoding="utf8")))
            _persist_diagnosis(r, answers=ans, is_sample=True)
            sample_synced += 1

    with connect_db(SQLITE_DB) as conn:
        rows = conn.execute(
            "SELECT report_id, report_json FROM diagnoses WHERE is_sample = 0 ORDER BY created_at DESC LIMIT 256"
        ).fetchall()
    for row in reversed(rows):
        try:
            reports[row["report_id"]] = json.loads(row["report_json"])
        except Exception:
            continue

    sync_directory_files(
        SQLITE_DB,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[
            ("sample_reports", "sample_report"),
            ("data/exports", "exported_report"),
            ("questions.json", "questionnaire_schema"),
            ("static/assets", "visual_asset"),
            ("screenshots", "screenshot"),
            ("ONE_PAGER.md", "doc"),
            ("DEMO_SCRIPT_5MIN.md", "doc"),
        ],
    )
    with connect_db(SQLITE_DB) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM audit_events WHERE order_code = ?", (ORDER_CODE,)).fetchone()[0]
    if cnt == 0:
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="db_bootstrap",
            summary=f"初始化 SQLite 并同步 {sample_synced} 份内置样板诊断及行动路线图",
            payload={"sample_synced": sample_synced, "restored_live": len(reports)},
        )


_bootstrap_sqlite()


@app.get("/")
def home():
    return FileResponse(ROOT/"static/index.html")


@app.get("/api/health")
def health():
    return dict(status="ok",service="order_31_ai_diag",port=8031)


@app.post("/api/company/research")
def company_research(payload: dict[str, str] = Body(...)):
    name = str(payload.get("company_name") or "").strip()
    extra = str(payload.get("extra_hint") or "").strip()
    if not name or len(name) > 80:
        raise HTTPException(400, "请输入 1-80 字的企业名称")
    res = research_company_mcp(name, extra)
    log_audit(
        SQLITE_DB,
        order_code=ORDER_CODE,
        event_type="company_research",
        summary=f"企业背调 MCP 检索：{name}",
        payload={"company_name": name, "industry": res.get("industry_category", ""), "claim_state": res.get("claim_state", "")},
    )
    return res


@app.post("/mcp")
def mcp_jsonrpc(payload: dict = Body(...)):
    """Standard Model Context Protocol (MCP) JSON-RPC 2.0 endpoint for Zhixu Company Research."""
    req_id = payload.get("id", "1")
    method = str(payload.get("method") or "")
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
    if method == "tools/call":
        params = payload.get("params") or {}
        if params.get("name") == "company_due_diligence":
            args = params.get("arguments") or {}
            res = research_company_mcp(str(args.get("company_name") or ""), str(args.get("extra_hint") or ""))
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}], "structuredContent": res}}
    return {"jsonrpc": "2.0", "id": req_id, "result": {"serverInfo": {"name": "zhixu-company-mcp", "version": "1.0.0"}, "tools": MCP_TOOLS}}


@app.post("/api/compliance/check")
def check(payload: object = Body(...)):
    safe = clean(payload)
    blocked = safe != payload
    if blocked:
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="compliance_blocked",
            summary="合规过滤拦截夸大/收益承诺表述",
            payload={"blocked": True},
        )
    return dict(blocked=blocked,cleaned=safe)


@app.get("/api/diagnoses")
def list_diagnoses():
    with connect_db(SQLITE_DB) as conn:
        rows = conn.execute(
            """
            SELECT report_id, is_sample, company, industry, team_size,
                   maturity_score, maturity_level, source, created_at, updated_at
            FROM diagnoses ORDER BY created_at DESC LIMIT 100
            """
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/samples")
def samples():
    return [dict(report_id=k,answers=a) for k,a in SAMPLES.items()]


@app.post("/api/interview")
async def interview(answers: dict[str,str]):
    if len(answers)>9 or any(k not in KEYS+["follow_up"] or len(v)>240 for k,v in answers.items()):
        raise HTTPException(400,"请检查字段，每项限 240 字")
    a = clean({k:" ".join(v.split()) for k,v in answers.items()})
    for i,q in enumerate(Q):
        if not a.get(q["id"]):
            return dict(number=i+1,question=q,answers=a)
    if "follow_up" not in a:
        return dict(number=9,question=dict(id="follow_up",text=await enrich(a),options=[]),answers=a)
    rid = uuid4().hex
    r = await enrich(a,report(a,rid))
    with lock:
        reports[rid]=r
        if len(reports)>256:
            reports.popitem(last=False)
    _persist_diagnosis(r, answers=a, is_sample=False)
    log_audit(
        SQLITE_DB,
        order_code=ORDER_CODE,
        event_type="diagnosis_created",
        summary=f"完成企业 AI 转型诊断：{r['company']}（{r['maturity_assessment']['score']}分 / {r['maturity_assessment']['level']}）",
        payload={
            "report_id": rid,
            "maturity_score": r["maturity_assessment"]["score"],
            "maturity_level": r["maturity_assessment"]["level"],
            "source": r["source"],
            "plans": [x["name"] for x in r["recommendations"]],
        },
    )
    return dict(report=r)


@app.get("/api/report/{report_id}")
def preview(report_id: str):
    if report_id in SAMPLES:
        return clean(json.loads((ROOT/"sample_reports"/(report_id+".json")).read_text(encoding="utf8")))
    with lock:
        if report_id in reports:
            return reports[report_id]
    persisted = _load_diagnosis_from_db(report_id)
    if persisted is not None:
        with lock:
            reports[report_id] = persisted
            if len(reports) > 256:
                reports.popitem(last=False)
        return persisted
    raise HTTPException(404,"报告已过期，请重新诊断")


@app.get("/api/report/{report_id}/download/{fmt}")
def download(report_id: str,fmt: str):
    r = preview(report_id)
    if fmt not in ("pdf","md"):
        raise HTTPException(404,"格式无效")
    if report_id in SAMPLES:
        data = (ROOT/"sample_reports"/(report_id+"."+fmt)).read_bytes()
    else:
        data = (pdf if fmt=="pdf" else markdown)(r)
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        safe_rid = Path(report_id).name
        export_path = EXPORT_DIR / f"{safe_rid}.{fmt}"
        export_path.write_bytes(data)
        register_file_asset(
            SQLITE_DB,
            order_code=ORDER_CODE,
            file_path=export_path,
            base_dir=ROOT,
            category="exported_report",
            meta={"report_id": safe_rid, "format": fmt},
        )
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="report_exported",
            summary=f"导出诊断报告：{safe_rid}.{fmt}",
            payload={"report_id": safe_rid, "format": fmt, "size_bytes": len(data)},
        )
    return Response(data,media_type="application/pdf" if fmt=="pdf" else "text/markdown; charset=utf-8",
                    headers={"Content-Disposition":f'attachment; filename="{report_id}.{fmt}"'})


if __name__=="__main__":
    uvicorn.run(app,host="0.0.0.0",port=8031)

# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)
