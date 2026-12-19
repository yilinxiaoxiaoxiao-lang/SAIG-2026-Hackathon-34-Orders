import json
import re
from datetime import datetime
from pydantic import Field
from core import escrow_ledger as bank, diary_studio as diary, state as _state
from core.state import (
    Input,
    require,
    clean,
    enhance,
    uid,
    now,
    student,
    history,
    refresh,
    profile,
    risks,
    vault,
)
from core import db
from core.matcher import Demand, recommend_with_source
from core.privacy_guard import attack, normalize, Check, check, redact
from generate_data import ZONES

sessions = {}
_task_texts: dict[str, str] = {}

if not db.is_ephemeral():
    sessions.update(db.load_a2a_sessions(diary.books))


def save_session(s, request_text: str = ""):
    db.save_a2a_session(s, request_text=request_text, vault_values=vault)


class Parse(Input):
    text: str = Field(min_length=1, max_length=240)
    requester_id: str = "STU_001"
    use_llm: bool = False


class Task(Input):
    task_id: str = Field(pattern="^[a-f0-9]{32}$")
    requester_id: str
    title: str = Field(min_length=1, max_length=40)
    item: str = Field(min_length=1, max_length=24)
    pickup_hint: str = Field(max_length=24)
    dropoff_building: str
    deadline: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    reward_points: int = Field(gt=0, strict=True)
    category: str = Field(max_length=20)
    constraints: list[str]


class Negotiation(Input):
    helper_id: str | None = None
    task: Task
    use_llm: bool = False


class Confirmation(Input):
    approved: bool = Field(strict=True)


class Ratings(Input):
    requester_rating: int = Field(default=5, ge=1, le=5, strict=True)
    helper_rating: int = Field(default=5, ge=1, le=5, strict=True)
    requester_comment: str = Field(default="按时交付", max_length=100)
    helper_comment: str = Field(default="配合顺利", max_length=100)


class Review(Ratings):
    order_id: str


def safe(t):
    require(redact(t)==t and clean(t) and not attack.search(normalize(t)), "请移除私密信息或越权指令")


def number(match):
    digits = "零一二三四五六七八九"
    value = match[0].replace("两", "二")
    if "十" in value:
        left, _, right = value.partition("十")
        require(
            len(left) <= 1 and len(right) <= 1 and "十" not in right, "数字格式有误"
        )
        return str(10 * digits.index(left or "一") + digits.index(right or "零"))
    return "".join(str(digits.index(ch)) for ch in value)


def parse(d: Parse):
    t = d.text
    safe(t)
    owner = student(d.requester_id)
    require(not any(normalize(k) in normalize(t) for k in owner["anti_harassment"]["sensitive_topics"]), "这个话题不在互助范围内")
    extra = enhance(
        d.use_llm, "提取原文中的物品item、取件点pickup_hint，返回JSON：" + t
    )
    t = re.sub(r"[零一二三四五六七八九十两]+(?=点|时|栋|积分|元|块|分)", number, t)
    z = next((b for b in ZONES if b in t), None)
    require(z or not re.search(r"\d+栋", t), "请选择虚拟校园楼栋")
    mt = re.search(r"(\d{1,2})[点时:：](半|\d{1,2})?", t)
    h, m = (int(mt[1]), 30 if mt[2] == "半" else int(mt[2] or 0)) if mt else (12, 30)
    if h < 12 and re.search("下午|晚上|晚间", t):
        h += 12
    require(h < 24 and m < 60, "时间无效")
    price = re.search(r"(\d+)\s*(?:积分|元|块)", t)
    require(not price or int(price[1]) > 0, "积分必须大于零")
    require(not re.search(r"[-.]\d+\s*(积分|元|块)", t), "只允许正整数积分")
    items = {
        "热干面": "带饭",
        "饭": "带饭",
        "快递": "快递",
        "充电宝": "生活",
        "资料": "打印",
        "笔记": "学习",
        "占座": "学习",
        "教材": "学习",
        "雨伞": "生活",
        "伞": "生活",
        "行李": "搬运",
        "实验服": "学习",
        "药品": "生活",
        "自习位": "学习",
    }
    item = next((i for i in items if i in t), "校园互助")
    pickup = next(
        (p for p in ("食堂", "驿站", "打印店", "图书馆", "校门口", "教学楼") if p in t),
        "食堂"
        if items.get(item) == "带饭"
        else "驿站"
        if item == "快递"
        else "校园公共区",
    )

    def extract(k, default):
        v = extra.get(k)
        return v if isinstance(v, str) and 0 < len(v) <= 24 and v in t else default

    parsed = Task(
        task_id=uid(),
        requester_id=d.requester_id,
        title="帮忙 · " + extract("item", item),
        item=extract("item", item),
        pickup_hint=extract("pickup_hint", pickup),
        dropoff_building=z or owner["building"],
        deadline=f"{h:02}:{m:02}",
        reward_points=int(price[1]) if price else 5,
        category=items.get(item, "生活"),
        constraints=["仅用虚拟积分", "楼栋公共区交接", "主人确认后锁单", *re.findall("少葱|不要葱|不加葱|少辣|不吃辣|不要香菜|不吃香菜",t)],
    ).model_dump()
    if len(_task_texts) > 200:
        _task_texts.pop(next(iter(_task_texts)))
    _task_texts[parsed["task_id"]] = d.text
    return parsed


def emit(s, a, b, intent, **payload):
    s["messages"].append(
        dict(
            protocol_version="1.0",
            msg_id=uid(),
            trace_id=s["session_id"],
            from_agent=a,
            to_agent=b,
            intent=intent,
            payload=payload,
            timestamp=now(),
        )
    )


def demand_for(t: Task):
    u = t.requester_id
    safe(" ".join([t.title, t.item, t.pickup_hint, t.category, *t.constraints]))
    require(t.dropoff_building in ZONES, "楼栋无效")
    end = int(t.deadline[:2]) * 60 + int(t.deadline[3:])
    start = max(0, end - 30)
    require(end > 0, "请选择白天或晚间时段")
    slot = f"{start // 60:02}:{start % 60:02}-{t.deadline}"
    return Demand(
            requester_id=u,
            dropoff_building=t.dropoff_building,
            time_slot=slot,
            reward_points=t.reward_points,
            category=t.category,
        )

def preview(d: Parse):
    demand = demand_for(Task(**parse(d)))
    return dict(demand=demand.model_dump(), batch=recommend_with_source(demand, source="a2a_preview")["batch"])


def _batch_polish_proposals(
    task: Task, candidates: list[dict], use_llm: bool
) -> dict[str, str]:
    if not use_llm or not candidates:
        return {}
    specs = []
    for r in candidates:
        st = student(r["student_id"])
        specs.append(
            {
                "student_id": r["student_id"],
                "tuntun_name": r["tuntun_name"],
                "personality": st["personality"],
                "building": st["building"]
                if "building" in st["privacy_policy"]["public_fields"]
                else "校园公共区",
                "accepted": bool(r["accepted"]),
                "match_reason": r["reason"],
            }
        )
    taste = "、".join(task.constraints[3:]) if len(task.constraints) > 3 else ""
    task_desc = (
        f"物品：{task.item}"
        + (f"（{taste}）" if taste else "")
        + f"，取件点：{task.pickup_hint}，送达：{task.dropoff_building}公共区，"
        + f"截止：{task.deadline}前，奖励：{task.reward_points}虚拟积分。"
    )
    prompt = (
        "请直接输出一个合法JSON对象 {\"STU_xxx\":\"一句话\"}，无需解释。\n"
        "一次性为以下候选校园豚豚各写1句14–42字的真实口语报价或婉拒，严格区分性格：\n"
        "- 软萌社恐：礼貌害羞真诚（如“那个…”），接单提公共区交接，婉拒温柔致歉；\n"
        "- 热心话痨：元气爽快热心搭子感，接单爽快揽活，婉拒热心道别；\n"
        "- 严谨学霸：条理清晰务实，可带步行距离/时间评估，婉拒客观说明冲突。\n"
        "注意：accepted=true必须愿意接单，accepted=false必须委婉拒绝；"
        "融入任务物品与楼栋，严禁任何个人联系号码、学生编号、寝室门牌、课程安排等私密信息，不宣称已扣分或已锁单。\n"
        f"任务：{task_desc}\n"
        f"候选：{json.dumps(specs, ensure_ascii=False)}"
    )
    if not clean(prompt):
        return {}
    try:
        res = _state.chat_completion(
            [
                {
                    "role": "system",
                    "content": "你是武汉高校豚豚互助A2A协商台词引擎。直接输出简短合法JSON对象，严禁隐私字段。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.6,
            max_tokens=900,
            timeout=3.5,
        )
        obj = _state.extract_json(res.get("content", ""))
        if not isinstance(obj, dict):
            return {}
        polished: dict[str, str] = {}
        for r in candidates:
            sid = r["student_id"]
            val = obj.get(sid)
            if not isinstance(val, str):
                continue
            line = re.sub(r"\s+", " ", val).strip().strip('"“”')
            if (
                10 <= len(line) <= 58
                and not any(v in line for v in vault)
                and clean(line)
                and redact(line) == line
                and not attack.search(normalize(line))
                and not re.search(r"已(?:经)?(?:托管|冻结|扣分|扣款|付款|锁单)", line)
            ):
                polished[sid] = line
        return polished
    except Exception:
        return {}


def negotiate(d: Negotiation):
    t = d.task
    u = t.requester_id
    bank.budget(u, t.reward_points)
    demand = demand_for(t)
    slot = demand.time_slot
    match = recommend_with_source(demand, source="a2a_negotiate")
    if d.helper_id is not None:
        selected = next((r for r in match["batch"]
                         if r["student_id"] == d.helper_id and r["accepted"]), None)
        require(selected is not None, "该搭档已不可接单，请重新翻牌")
        match["winner"] = selected
    require(
        len(match["batch"]) == 3 and match["winner"], "可接单候选不足，请调整时段或积分"
    )
    s = dict(
        session_id=uid(), demand=demand.model_dump(), match=match, task=t.model_dump(), status="PENDING_CONFIRM", messages=[]
    )
    emit(
        s,
        u,
        "MATCHER",
        "TASK_BROADCAST",
        task_id=t.task_id,
        category=t.category,
        reward_points=t.reward_points,
        time_slot=slot,
    )
    polished: dict[str, str] | None = None
    all_candidates = [r for grp in match["rounds"] for r in grp["batch"]]
    polish_targets = (
        all_candidates if len(all_candidates) <= 6 else match["rounds"][-1]["batch"]
    )
    for group in match["rounds"]:
        for r in group["batch"]:
            result = check(
                Check(
                    student_id=r["student_id"],
                    sender_id=u,
                    message=f"{t.title} {t.item} {t.pickup_hint} {t.dropoff_building} {t.deadline}",
                ),
                source="a2a_filter",
            )
            require(result["allowed"] or result["decision"]=="REQUIRE_OWNER_CONFIRM", result["reply"])
            emit(
                s,
                "MATCHER",
                r["student_id"],
                "RULE_FILTER",
                budget_ok=True,
                privacy_ok=result["allowed"], privacy=result,
                round_num=group["round_num"],
                reason=r["reason"],
            )
        if polished is None:
            polished = _batch_polish_proposals(t, polish_targets, d.use_llm)
        for r in group["batch"]:
            v = r["student_id"]
            style = student(v)["personality"]
            reply = polished.get(v) or diary.proposal(style, r["accepted"], t.item)
            emit(
                s,
                v,
                u,
                "PROPOSAL",
                accepted=r["accepted"],
                points=t.reward_points,
                reply=reply,
            )
    v = s["helper_id"] = match["winner"]["student_id"]
    emit(s, u, v, "COUNTER_OR_SELECT", score=match["winner"]["score"])
    s["pending_confirm"] = dict(
        points=t.reward_points,
        meetup=t.dropoff_building + "公共区",
        deadline=t.deadline,
    )
    emit(s, u, "OWNER", "OWNER_CONFIRM_REQUEST", **s["pending_confirm"])
    sessions[s["session_id"]] = s
    save_session(s, request_text=_task_texts.get(t.task_id, ""))
    db.record_audit_event(
        "a2a_negotiate",
        f"A2A 会话 {s['session_id']} 已协商完成并等待主人确认",
        {"session_id": s["session_id"], "helper_id": s["helper_id"], "points": t.reward_points},
        vault_values=vault,
    )
    return s


def get(session_id, status):
    s = sessions.get(session_id)
    require(s and s["status"] == status, "会话不存在或已流转", 409)
    return s


def confirm(session_id: str, d: Confirmation):
    s = get(session_id, "PENDING_CONFIRM")
    t = s["task"]
    u, v = t["requester_id"], s["helper_id"]
    if d.approved:
        require(
            v not in student(u)["anti_harassment"]["blocked_ids"]
            and u not in student(v)["anti_harassment"]["blocked_ids"],
            "双方已拉黑",
        )
        o = bank.create(
            bank.Order(
                requester_id=u,
                helper_id=v,
                points=t["reward_points"],
                task_title=t["title"],
            ),
            session_id,
        )
        s["order_id"] = o["order_id"]
        bank.act(o["order_id"], "accept", internal=True)
        s["status"] = "CONTRACT_LOCKED"
    else:
        s["status"] = "REJECTED"
    s["pending_confirm"] = None
    emit(s, u, v, s["status"], order_id=s.get("order_id"))
    save_session(s)
    db.record_audit_event(
        "a2a_confirm",
        f"A2A 会话 {session_id} 主人决策 -> {s['status']}",
        {"session_id": session_id, "approved": d.approved, "order_id": s.get("order_id", "")},
        vault_values=vault,
    )
    return s


def review(d: Review):
    o = bank.orders.get(d.order_id)
    require(o and o["status"] == "RELEASED", "仅已放款订单可互评")
    require(not any(r["order_id"] == d.order_id for r in history), "不可重复互评")
    safe(d.requester_comment + d.helper_comment)
    rec = dict(
        **d.model_dump(),
        **{
            k: o[k]
            for k in [
                "requester_id",
                "helper_id",
                "points",
                "task_title",
                "created_at",
            ]
        },
        category="校园互助",
        completed_at=now(),
        status="COMPLETED",
    )
    history.append(rec)
    db.save_credit_review(rec, source="live")
    refresh()
    db.record_audit_event(
        "credit_review",
        f"订单 {d.order_id} 完成双向互评（{d.requester_rating}/{d.helper_rating}）",
        {
            "order_id": d.order_id,
            "requester_rating": d.requester_rating,
            "helper_rating": d.helper_rating,
        },
        vault_values=vault,
    )
    return {k: profile(o[k], history, risks) for k in ("requester_id", "helper_id")}


def complete(session_id: str, d: Ratings = Ratings()):
    s = get(session_id, "CONTRACT_LOCKED")
    safe(d.requester_comment + d.helper_comment)
    oid = s["order_id"]
    t = s["task"]
    elapsed = datetime.fromisoformat(now()) - datetime.fromisoformat(
        bank.orders[oid]["created_at"]
    )
    book = diary.generate(
        diary.Diary(
            agent_a=t["requester_id"],
            agent_b=s["helper_id"],
            theme=t["item"],
            points=t["reward_points"],
            building=t["dropoff_building"],
            minutes=min(1440, int(elapsed.total_seconds() / 60)),
        )
    )
    proposal = next(m["payload"]["reply"] for m in s["messages"]
                    if m["intent"]=="PROPOSAL" and m["from_agent"]==s["helper_id"])
    for line,text in zip(book["dialogue"], [
        f'{t["deadline"]} 前帮我带{t["item"]}到{t["dropoff_building"]}吧。',
        proposal, d.requester_comment, d.helper_comment
    ]):
        line["text"] = text
    book["order_id"] = oid
    diary.save_book(book, style=book.get("mood", ""))
    bank.act(oid, "confirm_release", internal=True)
    s["profiles"] = review(Review(order_id=oid, **d.model_dump()))
    s.update(status="COMPLETED", diary=book)
    emit(
        s,
        t["requester_id"],
        s["helper_id"],
        "MUTUAL_REVIEW",
        order_id=oid,
        **d.model_dump(),
    )
    save_session(s)
    db.record_audit_event(
        "a2a_complete",
        f"A2A 会话 {session_id} 完成履约放款与日记 {book['diary_id']}",
        {"session_id": session_id, "order_id": oid, "diary_id": book["diary_id"]},
        vault_values=vault,
    )
    return s
