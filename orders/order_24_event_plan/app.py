import csv
import json
import logging
from io import BytesIO, StringIO
from PIL import Image
import os
import sqlite3
import sys
import uuid
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
if str(ROOT.parents[1]) not in sys.path:
    sys.path.insert(0, str(ROOT.parents[1]))

from shared.sagi_db import (
    init_db as sagi_init_db,
    log_audit as sagi_log_audit,
    register_file_asset as sagi_register_file_asset,
    sync_directory_files as sagi_sync_directory_files,
)

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from art import export, street
from content import package, recap, ORG, research, rewrite, edit_copy
from poster_engine import render as poster, redraw, STYLES, MODEL, DEMO
from threading import Lock
from time import time_ns

STATIC = ROOT / "static"
POSTERS = STATIC / "posters"
DB = ROOT / "event_assistant.db"
DEFAULT_DB = DB
ORDER_CODE = "#24"
poster_lock = Lock()
BASE = os.getenv("EVENT_BASE_URL", "http://127.0.0.1:8024").rstrip("/")
API = "/api/events/{event_id}"
MASK = "***已脱敏销毁***"


class Options(BaseModel):
    use_llm: bool = True


class RecapOptions(Options):
    actual_spend: float | None = Field(default=None, ge=0, le=100000000)


class Event(Options):
    model_config = ConfigDict(str_strip_whitespace=True)
    theme: str = Field(min_length=1, max_length=48)
    event_time: datetime
    location: str = Field(min_length=1, max_length=48)
    capacity: int = Field(ge=1, le=5000)
    budget: float = Field(ge=0, le=10000000)
    audience: str = Field(min_length=1, max_length=80)

    ai_studio: bool = False


class PosterRequest(BaseModel):
    style: str = "红砖木刻版画风"
    custom_prompt: str = Field(default="", max_length=500)


class CopyRequest(BaseModel):
    channel: Literal["wechat_mp", "xiaohongshu", "moments"]
    tone: Literal["文艺策展风", "小红书高互动种草", "朋友圈极简邀约"] = "文艺策展风"
    instruction: str = Field(default="", max_length=2000)
    current_text: str = Field(default="", max_length=12000)
    chat_history: list = Field(default_factory=list)


class Registration(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=30)
    phone: str = Field(pattern=r"^1[3-9][0-9]{9}$")
    companions: int = Field(default=0, ge=0, le=100)
    notes: str = Field(default="", max_length=300)
    purpose_authorized: object = None


class Feedback(BaseModel):
    rating: int = Field(ge=1, le=5)
    feedback: str = Field(default="", max_length=400)


class Reminder(BaseModel):
    reminder_type: Literal["before_24h", "before_2h"]


def now():
    return datetime.now().isoformat(timespec="seconds")


def dump(x):
    return json.dumps(x, ensure_ascii=False)


@contextmanager
def db(write=False):
    c = sqlite3.connect(DB, timeout=12)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA secure_delete=ON")
        with c:
            c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield c
    finally:
        c.close()


def records(c, table, id):
    return [
        dict(r)
        for r in c.execute(
            f"SELECT * FROM {table} WHERE event_id=? ORDER BY rowid", (id,)
        )
    ]


def event(c, id):
    row = c.execute("SELECT * FROM events WHERE id=?", (id,)).fetchone()
    if not row:
        raise HTTPException(404, "活动不存在")
    n = c.execute(
        "SELECT coalesce(sum(1+companions),0) FROM registrations WHERE event_id=?",
        (id,),
    ).fetchone()[0]
    e = json.loads(row["data"])
    return dict(
        **e,
        remaining=e["capacity"] - n,
        contacts_purged=bool(row["contacts_purged"]),
        recap=json.loads(row["recap"]),
    )


def make_event(data, id):
    e = data.model_dump(exclude={"use_llm", "ai_studio"})
    e.update(
        id=id,
        organizer=ORG,
        event_time=data.event_time.strftime("%Y-%m-%d %H:%M"),
        register_url=f"{BASE}/signup/{id}",
    )
    live = data.use_llm and data.ai_studio
    refs = research(e) if live else []
    e.update(package(e, data.use_llm, refs))
    e["references"] = refs
    if live:
        try:
            redraw(e, POSTERS / f"{id}.png", "红砖木刻版画风", "")
            e.update(poster_style="红砖木刻版画风", poster_source=MODEL)
            return e
        except Exception as exc:
            e["poster_warning"] = image_error(exc)
    poster(e, POSTERS / f"{id}.png")
    return e


def insert(c, e):
    c.execute("INSERT INTO events(id,data) VALUES(?,?)", (e["id"], dump(e)))
    for h, tip in [
        (24, "请确认行程，穿舒适的鞋，备好饮用水。"),
        (2, "请提前十分钟抵达，出示电子凭证签到。"),
    ]:
        at = datetime.fromisoformat(e["event_time"]) - timedelta(hours=h)
        msg = f"【墨以文化】《{e['theme']}》将于 {e['event_time']} 在{e['location']}举行。{tip}"
        c.execute(
            "INSERT INTO reminders VALUES(?,?,?,?,'pending')",
            (e["id"], f"before_{h}h", at.isoformat(), msg),
        )


def send(c, id, kind, seed=False):
    task = c.execute(
        "SELECT * FROM reminders WHERE event_id=? AND reminder_type=?", (id, kind)
    ).fetchone()
    targets = records(c, "registrations", id)
    if not targets:
        raise HTTPException(409, "尚无报名人员")
    for r in targets:
        phone = r["phone"]
        c.execute(
            "INSERT INTO reminder_logs VALUES(?,?,?,?,?,?,'sent_simulated')",
            (
                id,
                kind,
                phone[:3] + "****" + phone[-4:],
                "模拟短信",
                task["message"],
                task["scheduled_at"] if seed else now(),
            ),
        )
    c.execute(
        "UPDATE reminders SET status='sent' WHERE event_id=? AND reminder_type=?",
        (id, kind),
    )
    return {"count": len(targets), "status": "sent"}


def init():
    POSTERS.mkdir(exist_ok=True, parents=True)
    if not (STATIC / "street.png").exists():
        street().save(STATIC / "street.png")
    with db(True) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,data TEXT,contacts_purged INTEGER DEFAULT 0,recap TEXT DEFAULT 'null');
        CREATE TABLE IF NOT EXISTS registrations(id INTEGER PRIMARY KEY,event_id TEXT,name TEXT,phone TEXT,companions INTEGER,notes TEXT,
          purpose_authorized INTEGER NOT NULL CHECK(purpose_authorized=1),authorized_at TEXT,checked_in INTEGER DEFAULT 0,
          checked_in_at TEXT,rating INTEGER,feedback TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS reminders(event_id TEXT,reminder_type TEXT,scheduled_at TEXT,message TEXT,status TEXT,PRIMARY KEY(event_id,reminder_type));
        CREATE TABLE IF NOT EXISTS reminder_logs(event_id TEXT,reminder_type TEXT,masked_phone TEXT,channel TEXT,message TEXT,sent_at TEXT,status TEXT);
        CREATE TABLE IF NOT EXISTS privacy_audit_logs(event_id TEXT,action TEXT,affected INTEGER,created_at TEXT);
        """)
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("SELECT 1 FROM events WHERE id=?", (DEMO,)).fetchone():
            e = make_event(
                Event(
                    theme="黎黄陂路老街红砖建筑漫游与版画手作沙龙",
                    location="武汉市江岸区黎黄陂路街头博物馆 · 墨以文化红砖空间",
                    event_time="2026-12-12 14:00",
                    capacity=20,
                    budget=2400,
                    audience="城市漫游爱好者与版画初学者",
                    use_llm=False,
                ),
                DEMO,
            )
            insert(c, e)
            comments = [
                "讲解很生动，建议延长手作时间",
                "手作有趣，老师耐心",
                "氛围轻松，入口指引需要加强",
                "讲解细致，作品很喜欢",
                "路线有趣，希望增加休息时间",
                "老师示范清楚，手作体验好",
                "讲解很棒，建议增加指引",
                "氛围好，作品值得珍藏",
                "手作时间偏短",
                "讲解有趣，组织有序",
                "",
                "",
            ]
            for i, name in enumerate(
                "林知夏 周远 陈墨 许安宁 方可 张子清 贺小雨 吴帆 刘嘉 赵明月 郑然 李乐".split()
            ):
                c.execute(
                    "INSERT INTO registrations VALUES(NULL,?,?,?,0,'',1,?,?,?,?,?)",
                    (
                        DEMO,
                        name,
                        f"139000024{i:02}",
                        "2026-12-09T10:" + str(10 + i),
                        int(i < 10),
                        f"2026-12-12T13:{48 + i}" if i < 10 else None,
                        (4 if i % 3 == 0 else 5) if i < 10 else None,
                        comments[i],
                    ),
                )
            for kind in ("before_24h", "before_2h"):
                send(c, DEMO, kind, True)
            save_recap(c, DEMO, recap(e, records(c, "registrations", DEMO), False))
        for row in c.execute("SELECT id,data FROM events"):
            e = json.loads(row["data"])
            path = POSTERS / f"{e['id']}.png"
            url = f"{BASE}/signup/{e['id']}"
            if e["register_url"] not in (url, f"{BASE}/register/{e['id']}") or not path.exists():
                e["register_url"] = url
                poster(e, path)
                c.execute("UPDATE events SET data=? WHERE id=?", (dump(e), e["id"]))
    _sync_file_assets()


def _register_event_poster(event_id: str, meta: dict | None = None):
    try:
        sagi_init_db(DB)
        for suffix, cat in ((".png", "poster"), (".bg.png", "poster_bg")):
            fp = POSTERS / f"{event_id}{suffix}"
            if fp.is_file():
                sagi_register_file_asset(
                    DB,
                    order_code=ORDER_CODE,
                    file_path=fp,
                    base_dir=ROOT,
                    category=cat,
                    meta={"event_id": event_id, **(meta or {})},
                )
    except Exception:
        logging.getLogger(__name__).warning("Failed to register poster asset", exc_info=True)


def _log_event_audit(event_type: str, summary: str, payload: dict | None = None):
    try:
        sagi_log_audit(
            DB,
            order_code=ORDER_CODE,
            event_type=event_type,
            summary=summary,
            payload=payload or {},
        )
    except Exception:
        logging.getLogger(__name__).warning("Failed to log audit event", exc_info=True)


def _sync_file_assets():
    try:
        sagi_init_db(DB)
        targets: list[tuple[str, str]] = []
        try:
            posters_rel = Path(POSTERS).resolve().relative_to(ROOT.resolve()).as_posix()
            targets.append((posters_rel, "poster"))
        except Exception:
            for fp in sorted(Path(POSTERS).glob("*.png")) if Path(POSTERS).is_dir() else []:
                sagi_register_file_asset(
                    DB,
                    order_code=ORDER_CODE,
                    file_path=fp,
                    base_dir=Path(POSTERS).parent,
                    category="poster",
                )
        for static_img in ("static/street.png", "static/hankou.jpg"):
            if (ROOT / static_img).is_file():
                targets.append((static_img, "static_visual"))
        if Path(DB).resolve() == DEFAULT_DB.resolve() and (ROOT / "evidence").is_dir():
            targets.append(("evidence", "evidence"))
        if targets:
            sagi_sync_directory_files(
                DB,
                order_code=ORDER_CODE,
                base_dir=ROOT,
                targets=targets,
                allowed_exts={".png", ".jpg", ".jpeg", ".webp", ".pdf", ".md", ".json"},
            )
    except Exception:
        logging.getLogger(__name__).warning("Failed to sync file_assets", exc_info=True)


@asynccontextmanager
async def lifespan(app):
    init()
    yield


app = FastAPI(title="墨以文化", lifespan=lifespan)


@app.middleware("http")
async def guard(req: Request, call_next):
    path = req.url.path
    local = (
        req.client
        and req.client.host in ("127.0.0.1", "::1", "testclient")
        and req.url.hostname in ("localhost", "127.0.0.1", "::1", "testserver")
    )
    public = (
        path in ("/api/health", "/street.png", "/style.css")
        or path.startswith(("/register/", "/signup/"))
        or (req.method == "GET" and path.endswith("/poster.png"))
        or (req.method == "POST" and path.endswith("/registrations"))
    )
    import os as _os_m24
    if _os_m24.environ.get("SAIG_BIND_ALL") != "1" and not public and not local:
        return JSONResponse({"detail": "管理端仅限本机访问"}, 403)
    if (
        req.method not in ("GET", "HEAD")
        and req.headers.get("origin")
        and urlsplit(req.headers["origin"]).netloc != req.url.netloc
    ):
        return JSONResponse({"detail": "拒绝跨站提交"}, 403)
    response = await call_next(req)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/api/health")
def health():
    return dict(status="ok", service="order_24_event_plan", port=8024)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/street.png")
def picture():
    return FileResponse(STATIC / "street.png")


@app.get("/roster.js")
def roster_script():
    return FileResponse(STATIC / "roster.js", media_type="text/javascript")


@app.get("/style.css")
def style():
    return FileResponse(STATIC / "style.css")


@app.get("/api/events")
def events():
    with db() as c:
        return [
            dict(id=r["id"], theme=json.loads(r["data"])["theme"])
            for r in c.execute("SELECT * FROM events ORDER BY rowid")
        ]


@app.post("/api/events")
def create(data: Event):
    e = make_event(data, uuid.uuid4().hex[:16])
    with db(True) as c:
        insert(c, e)
        res = event(c, e["id"])
    _register_event_poster(e["id"], {"theme": e["theme"], "poster_style": e.get("poster_style", "默认海报")})
    _log_event_audit("event_created", f"创建活动《{e['theme']}》", {"event_id": e["id"], "theme": e["theme"]})
    return res


@app.get(API)
def detail(event_id: str):
    with db() as c:
        return event(c, event_id)


def image_error(exc):
    if isinstance(exc, ValueError) and str(exc).startswith("百炼"):
        return str(exc)
    return "海报合成失败，请检查图片服务及磁盘。"


@app.post(API + "/ai-poster")
def ai_poster(event_id: str, data: PosterRequest):
    style = data.style if data.style in STYLES else data.style + "风"
    if style not in STYLES:
        raise HTTPException(422, "请选择支持的海报画风")
    with poster_lock:
        e = detail(event_id)
        try:
            redraw(e, POSTERS / f"{event_id}.png", style, data.custom_prompt)
        except Exception as exc:
            raise HTTPException(502, image_error(exc)) from exc
        with db(True) as c:
            c.execute(
                """UPDATE events SET data=json_remove(json_set(data,
                '$.poster_style',?,'$.poster_source',?), '$.poster_warning') WHERE id=?""",
                (style, MODEL, event_id),
            )
    _register_event_poster(event_id, {"style": style, "model": MODEL})
    _log_event_audit("poster_redrawn", f"AI重绘海报（{style}）", {"event_id": event_id, "style": style, "model": MODEL})
    return dict(
        url=f"/api/events/{event_id}/poster.png?v={time_ns()}", style=style, model=MODEL
    )


@app.post(API + "/ai-copy")
def ai_copy(event_id: str, data: CopyRequest):
    e = detail(event_id)
    key = "wechat" if data.channel == "wechat_mp" else data.channel
    previous = e["copywriting"][key]
    displayed = "\n\n".join(previous) if isinstance(previous, list) else previous
    instruction = data.instruction.strip()
    reply = ""
    try:
        if instruction:
            value, report, model, reply = edit_copy(
                e, key, data.tone, instruction, data.current_text.strip() or displayed,
                data.chat_history,
            )
            refs = []
        else:
            key, value, report, refs, model = rewrite(e, data.channel, data.tone)
    except Exception as exc:
        raise HTTPException(
            502, "模型未返回有效文案，已保留原稿，请稍后重试。"
        ) from exc
    meta = dict(tone=data.tone, model=model, references=refs, compliance_report=report)
    with db(True) as c:
        item = json.loads(
            c.execute("SELECT data FROM events WHERE id=?", (event_id,)).fetchone()[0]
        )
        if item["copywriting"][key] != previous:
            raise HTTPException(409, "文案已由其他窗口更新，请刷新后重试。")
        item.setdefault("copy_undo", {})[data.channel] = dict(
            text=previous, meta=item.get("copy_meta", {}).get(data.channel),
            report=item["compliance_report"],
        )
        item["copywriting"][key] = value
        item.setdefault("copy_meta", {})[data.channel] = meta
        item.setdefault("initial_report", item["compliance_report"])
        item["compliance_report"] = report
        c.execute("UPDATE events SET data=? WHERE id=?", (dump(item), event_id))
    _log_event_audit(
        "copy_edited",
        f"更新活动文案（{data.channel}/{data.tone}）",
        {"event_id": event_id, "channel": data.channel, "tone": data.tone, "model": model},
    )
    return dict(channel=data.channel, text=value, previous_text=displayed,
                assistant_reply=reply, **meta)


@app.post(API + "/ai-copy/undo")
def undo_copy(event_id: str, data: CopyRequest):
    key = "wechat" if data.channel == "wechat_mp" else data.channel
    with db(True) as c:
        row = c.execute("SELECT data FROM events WHERE id=?", (event_id,)).fetchone()
        if not row:
            raise HTTPException(404, "活动不存在")
        item = json.loads(row[0])
        saved = item.get("copy_undo", {}).pop(data.channel, None)
        current = item["copywriting"][key]
        displayed = "\n\n".join(current) if isinstance(current, list) else current
        if not saved or displayed != data.current_text:
            raise HTTPException(409, "版本已变化或没有可撤销的版本，请刷新。")
        item["copywriting"][key] = saved["text"]
        item["copy_meta"].pop(data.channel, None)
        if saved["meta"]:
            item["copy_meta"][data.channel] = saved["meta"]
        item["compliance_report"] = saved["report"]
        c.execute("UPDATE events SET data=? WHERE id=?", (dump(item), event_id))
    _log_event_audit("copy_undone", f"撤销活动文案（{data.channel}）", {"event_id": event_id, "channel": data.channel})
    return dict(text=saved["text"])


@app.get(API + "/thumbnail.jpg")
def thumbnail(event_id: str):
    detail(event_id)
    buf = BytesIO()
    with Image.open(POSTERS / f"{event_id}.png") as image:
        image.thumbnail((126, 224))
        image.convert("RGB").save(buf, "JPEG", quality=86)
    return Response(buf.getvalue(), media_type="image/jpeg")


@app.get(API + "/poster.png")
def png(event_id: str):
    detail(event_id)
    return FileResponse(POSTERS / f"{event_id}.png")


@app.post(API + "/poster/regenerate")
def regenerate(event_id: str):
    with poster_lock:
        poster(detail(event_id), POSTERS / f"{event_id}.png")
    _register_event_poster(event_id, {"action": "regenerate"})
    return {"url": f"/api/events/{event_id}/poster.png"}


@app.get("/signup/{event_id}")
@app.get("/register/{event_id}")
def register_page(event_id: str):
    e = detail(event_id)
    public = {
        k: e[k]
        for k in (
            "id",
            "theme",
            "organizer",
            "event_time",
            "location",
            "capacity",
            "remaining",
            "contacts_purged",
        )
    }
    page = (STATIC / "register.html").read_text(encoding="utf-8-sig")
    return Response(
        page.replace("__EVENT__", dump(public).replace("<", r"\u003c")),
        media_type="text/html",
    )


def active(c, id):
    e = event(c, id)
    if e["contacts_purged"]:
        raise HTTPException(409, "联系方式已销毁，活动已归档")
    return e


@app.post(API + "/registrations")
def register(event_id: str, data: Registration):
    if data.purpose_authorized is not True:
        raise HTTPException(
            400, "必须明确授权个人信息仅用于本场文化活动的签到核验与行前通知"
        )
    with db(True) as c:
        e = active(c, event_id)
        if data.companions + 1 > e["remaining"]:
            raise HTTPException(409, "剩余名额不足")
        if c.execute(
            "SELECT 1 FROM registrations WHERE event_id=? AND phone=?",
            (event_id, data.phone),
        ).fetchone():
            raise HTTPException(409, "请勿重复报名")
        reg = c.execute(
            "INSERT INTO registrations(event_id,name,phone,companions,notes,purpose_authorized,authorized_at) VALUES(?,?,?,?,?,1,?)",
            (event_id, data.name, data.phone, data.companions, data.notes, now()),
        )
        return {
            "id": reg.lastrowid,
            "event_id": event_id,
            "remaining": e["remaining"] - data.companions - 1,
            "purpose_authorized": True,
            "seats": 1 + data.companions,
        }


@app.get(API + "/registrations")
def registrations(event_id: str, masked: bool = False):
    with db() as c:
        e = event(c, event_id)
        rows = records(c, "registrations", event_id)
        if masked and not e["contacts_purged"]:
            for r in rows:
                r.update(
                    name=r["name"][0] + "*",
                    phone=r["phone"][:3] + "****" + r["phone"][-4:],
                    notes="",
                )
        return dict(
            registrations=rows,
            remaining=e["remaining"],
            contacts_purged=e["contacts_purged"],
            privacy_audit_logs=records(c, "privacy_audit_logs", event_id),
        )


@app.get(API + "/export/{kind}.csv")
def export_roster(event_id: str, kind: Literal["registrations", "checkins"]):
    rows = registrations(event_id, masked=True)["registrations"]
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["凭证号", "姓名（脱敏）", "手机号（脱敏）", "同行人数", "签到状态", "签到时间", "评分"])
    for row in rows:
        if kind == "checkins" and not row["checked_in"]:
            continue
        name = row["name"]
        if name.lstrip().startswith(("=", "+", "-", "@")):
            name = "'" + name
        writer.writerow([row["id"], name, row["phone"], row["companions"],
                         "已签到" if row["checked_in"] else "待签到",
                         row["checked_in_at"], row["rating"]])
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'})


def update(id, rid, sql, params):
    with db(True) as c:
        active(c, id)
        row = c.execute(
            "UPDATE registrations SET "
            + sql
            + " WHERE event_id=? AND id=? RETURNING *",
            (*params, id, rid),
        ).fetchone()
        if not row:
            raise HTTPException(404, "未找到报名记录")
        return dict(row)


@app.patch(API + "/registrations/{reg_id}/checkin")
def checkin(event_id: str, reg_id: int):
    return update(
        event_id,
        reg_id,
        "checked_in=1-checked_in,checked_in_at=CASE WHEN checked_in=0 THEN ? END",
        (now(),),
    )


@app.patch(API + "/registrations/{reg_id}/feedback")
def feedback(event_id: str, reg_id: int, data: Feedback):
    return update(event_id, reg_id, "rating=?,feedback=?", (data.rating, data.feedback))


@app.post(API + "/privacy/purge-contacts")
def purge(event_id: str):
    with db(True) as c:
        e = active(c, event_id)
        rows = records(c, "registrations", event_id)
        save_recap(c, event_id, recap(e, rows, False))
        n = c.execute(
            "UPDATE registrations SET phone=?,name=substr(name,1,1)||'*',notes='',feedback='' WHERE event_id=?",
            (MASK, event_id),
        ).rowcount
        c.execute(
            "UPDATE reminder_logs SET masked_phone=? WHERE event_id=?", (MASK, event_id)
        )
        c.execute("UPDATE events SET contacts_purged=1 WHERE id=?", (event_id,))
        c.execute(
            "INSERT INTO privacy_audit_logs VALUES(?,'purge_contacts',?,?)",
            (event_id, n, now()),
        )
        return dict(contacts_purged=True, affected=n)


@app.get(API + "/reminders")
def reminders(event_id: str):
    with db() as c:
        event(c, event_id)
        return dict(
            reminders=records(c, "reminders", event_id),
            reminder_logs=records(c, "reminder_logs", event_id),
        )


@app.post(API + "/reminders/trigger")
def trigger(event_id: str, data: Reminder):
    with db(True) as c:
        active(c, event_id)
        return send(c, event_id, data.reminder_type)


def save_recap(c, id, r):
    c.execute("UPDATE events SET recap=? WHERE id=?", (dump(r), id))
    return r


@app.post(API + "/recap/generate")
def generate(event_id: str, data: RecapOptions = RecapOptions()):
    with db() as c:
        e = event(c, event_id)
        if e["contacts_purged"]:
            return e["recap"]
        rows = records(c, "registrations", event_id)
    r = recap(e, rows, data.use_llm, data.actual_spend)
    with db(True) as c:
        active(c, event_id)
        if rows != records(c, "registrations", event_id):
            raise HTTPException(409, "名单已更新，请重新生成")
        return save_recap(c, event_id, r)


@app.get(API + "/export/{kind}")
def download(
    event_id: str, kind: Literal["plan.md", "plan.pdf", "recap.md", "recap.html"]
):
    e = detail(event_id)
    if kind.startswith("recap") and not e["recap"]:
        raise HTTPException(409, "请先生成复盘")
    mime = {"md": "text/markdown", "html": "text/html", "pdf": "application/pdf"}[
        kind.split(".")[-1]
    ]
    _log_event_audit("export_downloaded", f"导出活动文件 {kind}", {"event_id": event_id, "kind": kind})
    return Response(
        export(e, kind),
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{kind}"'},
    )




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

    uvicorn.run(app, host="0.0.0.0", port=8024, proxy_headers=False)
