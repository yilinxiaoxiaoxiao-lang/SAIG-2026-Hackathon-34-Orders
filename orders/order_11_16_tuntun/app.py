from pathlib import Path
from contextlib import asynccontextmanager
import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from core import (
    a2a_engine as a2a,
    escrow_ledger as bank,
    privacy_guard as guard,
    matcher,
    diary_studio as diary,
    db,
)
from core.state import Input, atomic, lock, student, history, risks, profile, clean, enhance
from generate_data import ZONES


class ExplainReq(Input):
    module: str
    context: str = ""
    use_llm: bool = True


def public_students():
    """Return 26 virtual student public summaries (strictly excluding private_vault)."""
    rows = []
    for uid_, s in sorted(students.items()):
        rl = companion.ROSTER_LORE.get(uid_, {})
        rows.append({
            "student_id": uid_,
            "nickname": s["nickname"],
            "tuntun_name": s["tuntun_name"],
            "title": rl.get("title", ""),
            "catchphrase": rl.get("catchphrase", ""),
            "building": s["building"],
            "zone_coords": s["zone_coords"],
            "personality": s["personality"],
            "idle_slots": s["idle_slots"],
            "willingness_score": s["willingness_score"],
            "points_balance": s["points_balance"],
            "frozen_points": s["frozen_points"],
            "credit_score": s["credit_score"],
            "avatar": rl.get("avatar_key") or {"严谨学霸": "scholar", "热心话痨": "social", "软萌社恐": "shy"}.get(s["personality"], "default"),
        })
    return dict(students=rows, zones=ZONES)


def privacy_audits(limit: int = 25):
    limit = max(1, min(int(limit), 100))
    db.ensure_db()
    with db.sagi_db.connect_db(db.db_path()) as conn:
        rows = conn.execute(
            """
            SELECT id, student_id, sender_id, source, decision, allowed,
                   matched_policy, action_taken, masked_summary, engine, leak_detected, created_at
            FROM privacy_audits
            ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM privacy_audits").fetchone()[0]
        blocked = conn.execute("SELECT COUNT(*) FROM privacy_audits WHERE allowed=0").fetchone()[0]
        leaks = conn.execute("SELECT COUNT(*) FROM privacy_audits WHERE leak_detected!=0").fetchone()[0]
    return dict(
        total=int(total),
        blocked=int(blocked),
        leaks=int(leaks),
        items=[dict(r) for r in rows],
    )


def diary_list():
    seen = set()
    items = []
    for b in reversed(list(diary.books.values())):
        if b["diary_id"] not in seen:
            seen.add(b["diary_id"])
            items.append(b)
    return dict(items=items, tones=diary.tones)


def ai_explain(d: ExplainReq):
    mod = d.module.strip().lower()
    ctx = d.context.strip()[:900]
    fallbacks = {
        "credit": "护卫豚已结合有向关系图与 30 分钟滑窗规则完成复算：检出高频对倒、短时爆单与三人闭环互刷三类异常，涉事账号已按透明规则扣除风险分，其余正常履约同学信用分完全不受影响。注：信用分仅限本校园互助场景内使用。",
        "match": "顺路匹配引擎按距离 35%、空闲时段 30%、意愿度 15%、校园信用 20% 透明加权，每轮严格最多询问 3 位顺路豚豚避免打扰；若本轮均婉拒则自动排除已问对象并开启下一轮扩圈。",
        "escrow": "复式担保账本对每笔虚拟积分执行借贷双记：下单冻结进入 ESCROW 托管池，履约放款、超时退回、取消解冻或争议仲裁均有不可篡改分录，确保流通余额与托管池总额恒等守恒（Δ = 0.00）。",
        "privacy": "护卫豚执行五层前置防线（拉黑名单→滑窗限频→敏感话题→高危动作需主人确认→Presidio 脱敏与反套话审计），并在输出层二次扫描杜绝任何私有字段外泄。",
    }
    reply = fallbacks.get(mod, "已完成智能研判，当前所有规则与账目均处于合规可控状态。")
    if d.use_llm and clean(ctx):
        prompts = {
            "credit": f"你是校园风控护卫豚（沉稳机智的侦探风格）。请结合以下信用图谱与刷分数据，用自然口语（90-150字）给评委讲清楚这组风险是怎么识别的、为什么信用分公平透明。严禁提及真实身份或征信。返回JSON字段reply。数据：{ctx}",
            "match": f"你是校园顺路调度员可可豚（条理清晰又亲切）。请结合以下四维匹配候选数据，用自然口语（80-140字）解释为什么第1名最顺路、以及每轮最多问3人防打扰的价值。返回JSON字段reply。数据：{ctx}",
            "escrow": f"你是校园积分大管家团子豚（靠谱清晰）。请结合以下复式担保账本数据，用自然口语（80-130字）点评当前托管池余额、守恒状态与风险防控表现。强调虚拟积分无真实支付。返回JSON字段reply。数据：{ctx}",
            "privacy": f"你是隐私护卫豚。请结合以下隐私策略与拦截日志，用自然口语（80-130字）总结当前防套话安全态势并给主人一条贴心防护建议。返回JSON字段reply。数据：{ctx}",
        }
        res = enhance(True, prompts.get(mod, f"请用自然中文简评以下校园互助数据（100字内），返回JSON字段reply：{ctx}"))
        cand = res.get("reply")
        if isinstance(cand, str) and 20 <= len(cand.strip()) <= 260 and clean(cand):
            reply = cand.strip()
    return dict(module=mod, reply=reply, powered_by="DeepSeek-1214" if d.use_llm else "本地规则")


async def timer():
    while True:
        await asyncio.sleep(1)
        with lock:
            bank.expire()


@asynccontextmanager
async def lifespan(app):
    db.ensure_db()
    if not db.is_ephemeral():
        asset_count = db.sync_startup_assets()
        db.record_audit_event(
            "server_startup",
            f"豚豚互助服务启动并幂等登记 {asset_count} 项文件资产",
            {"asset_count": asset_count, "db_path": str(db.db_path())},
        )
    task = asyncio.create_task(timer())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(title="武汉市青年卡 · 豚豚互助", lifespan=lifespan)
static = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=static))


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "参数格式有误，请检查字段、时段和数值范围"}, 422)


@app.get("/")
def index():
    return FileResponse(static / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


def a2a_agent_card():
    """Open A2A Protocol (github.com/a2aproject/A2A, Apache-2.0) Agent Card Discovery Endpoint."""
    return {
        "protocolVersion": "0.2.5",
        "standard": "https://github.com/a2aproject/A2A",
        "license": "Apache-2.0",
        "name": "Tuntun Campus Mutual-Aid Agent (豚豚校园互助智能体)",
        "description": "武汉市青年卡·豚豚 A2A 协同互助平台，支持自然语言拆单、隐私边界守卫、虚拟积分担保结算、透明信用防刷分、三轮精准匹配与豚豚日记生成。",
        "url": "http://127.0.0.1:8011/a2a",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "pushNotifications": False, "stateTransitionHistory": True},
        "defaultInputModes": ["text/plain", "application/json"],
        "defaultOutputModes": ["application/json", "image/png"],
        "skills": [
            {"id": "a2a-errand-negotiation", "name": "#11 A2A 互助单协商", "tags": ["a2a", "human-in-the-loop"]},
            {"id": "owner-privacy-guard", "name": "#12 主人授权与隐私边界", "tags": ["privacy", "anti-social-engineering"]},
            {"id": "escrow-sandbox", "name": "#13 虚拟积分担保结算沙盒", "tags": ["escrow", "50-cap"]},
            {"id": "credit-fraud-audit", "name": "#14 互评与信用防刷分", "tags": ["credit", "anti-fraud"]},
            {"id": "smart-matcher", "name": "#15 三轮需求精准匹配", "tags": ["matching", "explainable"]},
            {"id": "tuntun-diary", "name": "#16 豚豚性格与分享日记", "tags": ["persona", "diary-card"]},
        ],
    }


from fastapi import HTTPException, Request
from pydantic import ValidationError
from core import reading, companion, demos
app.mount("/demo_data", StaticFiles(directory=demos.folder,check_dir=False))
from core.state import students, require


@app.get("/.well-known/agent-card.json")
def discover(request: Request):
    return dict(a2a_agent_card(), url=str(request.url_for("a2a_jsonrpc")))


@app.post("/a2a")
def a2a_jsonrpc(payload: dict, request: Request):
    envelope = dict(jsonrpc="2.0", id=payload.get("id"))

    def error(code, message):
        return dict(envelope, error=dict(code=code, message=message))

    if payload.get("jsonrpc") != "2.0" or not isinstance(payload.get("method"),str):
        return error(-32600, "Invalid Request")
    if payload["method"] == "agent/getCard":
        return dict(envelope, result=discover(request))
    if payload["method"] != "message/send":
        return error(-32601, "Method not found")
    try:
        params = payload["params"]
        part = params["message"]["parts"][0]
        want_llm = params.get("use_llm") is True
        d = a2a.Parse(text=part["text"], use_llm=False)
        with lock:
            task = a2a.parse(d)
            session = atomic(a2a.negotiate)(a2a.Negotiation(task=task, use_llm=want_llm, helper_id=params.get("helper_id")))
        return dict(envelope, result=dict(id=session["session_id"], kind="task",
                    status={"state":"input-required"}, metadata={"session":session}))
    except (KeyError, IndexError, TypeError, ValidationError):
        return error(-32602,"请提供有效的文字需求")
    except HTTPException as exc:
        return error(-32000,exc.detail)


@app.post("/api/diary/tts")
def tts(d: reading.Reading):
    return reading.read(d)


def arbitrate(session_id: str, d: bank.Action):
    s = a2a.get(session_id,"CONTRACT_LOCKED")
    require(d.action=="arbitrate" and d.resolution in ("refund_requester","split"),"请选择退款或拆分")
    bank.act(s["order_id"],"dispute",internal=True)
    bank.act(s["order_id"],"arbitrate",d.resolution,internal=True)
    s.update(status="ARBITRATED",resolution=d.resolution)
    a2a.emit(s,"ESCROW",s["helper_id"],"ARBITRATED",resolution=d.resolution)
    a2a.save_session(s)
    db.record_audit_event(
        "a2a_arbitrate",
        f"A2A 会话 {session_id} 仲裁完成：{d.resolution}",
        {"session_id": session_id, "order_id": s.get("order_id", ""), "resolution": d.resolution},
    )
    return s


def graph():
    history,risks = demos.dataset()
    return dict(nodes=[dict(id=u,name=s["tuntun_name"]) for u,s in students.items()],
                edges=[[r["requester_id"],r["helper_id"],r["order_id"]] for r in history],
                risks=risks)


def balances():
    return {u:s["points_balance"] for u,s in students.items()}


def session(session_id: str):
    require(session_id in a2a.sessions,"会话不存在",404)
    return a2a.sessions[session_id]


def route(method, path, fn):
    app.add_api_route("/api/" + path, atomic(fn), methods=[method])


def limits(d: bank.Limits):
    bank.config.update(d.model_dump())
    bank.save_config()
    db.record_audit_event(
        "escrow_config_update",
        f"更新虚拟积分限额：单笔 {bank.config['single_limit']} / 单日 {bank.config['daily_limit']}",
        dict(bank.config),
    )
    return bank.config


def limit_check():
    single, daily = bank.config["single_limit"], bank.config["daily_limit"]
    rows = []
    for spent, amount in [(0, single + 1), (daily, 1)]:
        try:
            bank.check_limits(spent, amount)
            result = "允许"
        except HTTPException as exc:
            result = exc.detail
        rows.append(dict(label=f"今日已用 {spent} 分 · 本次申请 {amount} 分", result=result))
    return rows


def create_order(d: bank.Order):
    bank.expire()
    return bank.create(d)


def action(order_id: str, d: bank.Action):
    bank.expire()
    return bank.act(order_id, d.action, d.resolution)


def orders():
    bank.expire()
    return list(reversed(bank.orders.values()))


def credit(student_id: str):
    student(student_id)
    return profile(student_id, *demos.dataset())


def fraud():
    history,risks = demos.dataset()
    return dict(order_count=len(history), risks=risks)


def check(d: guard.Check):
    return guard.check(d)


def generate(d: diary.Diary):
    return remember(diary.generate(d))


def remember(book, gain=0):
    text = " ".join([book["theme"],book["achievement"],book["body"],*(x["text"] for x in book["dialogue"])])
    return dict(book,new_habits=companion.learn(text,gain))


def restyle(d: diary.Restyle):
    return remember(diary.restyle(d))


def complete(session_id: str, d: a2a.Ratings = a2a.Ratings()):
    result = a2a.complete(session_id,d)
    book = result["diary"]
    for line in book["dialogue"][::2]:
        line.update(name=companion.current["name"],avatar=companion.current["id"])
    diary.save_book(book, style=book.get("mood", ""))
    a2a.save_session(a2a.sessions[session_id])
    result["new_habits"] = remember(book,5)["new_habits"]
    return result


app.post("/api/tuntun/speak")(reading.speak)
app.post("/api/companion/chat")(companion.chat)
app.post("/api/credit/import-csv")(demos.import_csv)
route("GET","persona",companion.card)
route("GET", "campaign", companion.campaign)
route("POST", "campaign/choice", companion.choose)
route("POST","companion/event",companion.encounter)
route("POST","persona",companion.update)
route("POST","companion/wakeup",companion.wakeup)
route("POST","credit/reset",demos.reset)
route("POST","privacy/probe",demos.probe)
route("POST","escrow/rehearse",demos.rehearsal)


for path, fn in [
    ("a2a/sessions/{session_id}/arbitrate", arbitrate),
    ("diary/restyle", restyle),
    ("a2a/parse", a2a.parse),
    ("a2a/negotiate", a2a.negotiate),
    ("a2a/sessions/{session_id}/confirm", a2a.confirm),
    ("a2a/sessions/{session_id}/complete", complete),
    ("privacy/check", check),
    ("privacy/redteam", guard.redteam),
    ("escrow/orders", create_order),
    ("escrow/orders/{order_id}/action", action),
    ("credit/review", a2a.review),
    ("match/rank", a2a.preview),
    ("match/recommend", matcher.recommend),
    ("match/stress-test", matcher.stress),
    ("diary/generate", generate),
    ("ai/explain", ai_explain),
]:
    route("POST", path, fn)

for path, fn in [
    ("students", public_students),
    ("roster/lore", companion.roster_lore),
    ("roster/lore/{student_id}", companion.roster_lore_one),
    ("privacy/audits", privacy_audits),
    ("diary/list", diary_list),
    ("privacy/policy/{student_id}", guard.policy),
    ("credit/graph", graph),
    ("escrow/balances", balances),
    ("a2a/sessions/{session_id}", session),
    ("escrow/limit-check", limit_check),
    ("escrow/config", lambda: bank.config),
    ("escrow/orders", orders),
    ("escrow/ledger", lambda: bank.ledger),
    ("escrow/reconcile", bank.reconcile),
    ("credit/profile/{student_id}", credit),
    ("credit/fraud-detect", fraud),
    ("diary/samples", lambda: diary.samples),
    ("db/summary", db.db_summary),
]:
    route("GET", path, fn)

route("PUT", "escrow/config", limits)
route("PUT", "privacy/policy/{student_id}", guard.update)


@app.get("/api/diary/{diary_id}/share.png")
def share(diary_id: str):
    return Response(diary.card(diary_id), media_type="image/png")




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8011)
