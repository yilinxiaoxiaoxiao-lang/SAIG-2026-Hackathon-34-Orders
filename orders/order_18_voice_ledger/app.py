"""陶仙居 · 店主账本. Run a single local process with python app.py."""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import re
import secrets
import sqlite3
import sys
import time
from collections import defaultdict, deque
from contextlib import contextmanager, asynccontextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from threading import RLock
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

# The contest launcher runs "python app.py" with the global interpreter.

if __name__ == "__main__":
    venv_python = Path(__file__).resolve().parent / ".venv/Scripts/python.exe"
    if venv_python.is_file() and Path(sys.executable).resolve() != venv_python.resolve():
        import subprocess
        raise SystemExit(subprocess.call([str(venv_python), __file__]))

from fastapi import UploadFile, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from pydantic import BaseModel, Field

from ledger import EXAMPLES, WEATHER, forecast, parse_text, report

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "private.sqlite3"
sys.path.insert(0, str(ROOT.parents[1]))
try:
    from shared import llm_client
except ImportError:
    llm_client = None

import voice
import smart
from tempfile import TemporaryDirectory
from threading import Lock

CHINA = timezone(timedelta(hours=8))
TTL = 30 * 60
COOKIE = "txj_session"
MODEL = "ccs-p48398b/deepseek-v4.1-flash-1214"
Period = Literal["day", "week"]
Weather = Literal["晴", "雨", "降温", "高温"]
SAMPLE = json.loads((ROOT / "data/ledger_30days.json").read_text(encoding="utf-8"))
LOCK = RLock()


def now():
    return datetime.now(CHINA)


@contextmanager
def database():
    db = sqlite3.connect(DB_PATH, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app):
    with database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS owners (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
                salt BLOB NOT NULL, digest BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS batches (
                owner INTEGER NOT NULL REFERENCES owners(id), token TEXT NOT NULL,
                PRIMARY KEY(owner,token));
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL REFERENCES owners(id),
                date TEXT NOT NULL, time TEXT NOT NULL, kind TEXT NOT NULL, item TEXT NOT NULL,
                qty REAL NOT NULL, unit TEXT NOT NULL, amount_cents INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS owner_date ON entries(owner,date,id);
        """)
    yield


app = FastAPI(title="陶仙居店主账本", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Bind as requested, but refuse LAN clients, DNS rebinding and cross-origin writes.
    import os as _os_m18
    _cloud_18 = _os_m18.environ.get("SAIG_BIND_ALL") == "1"
    hosts = {"127.0.0.1", "localhost", "::1"}
    peer = request.client.host if request.client else ""
    if peer == "testclient":
        hosts.update(("testclient", "testserver"))
    host = request.headers.get("host", "")
    origin = request.headers.get("origin")
    if ((not _cloud_18 and (peer not in hosts or request.url.hostname not in hosts))
            or (origin and origin != f"{request.url.scheme}://{host}")
            or request.headers.get("sec-fetch-site") == "cross-site" and request.url.path.startswith("/api/")):
        return JSONResponse({"detail": "账本仅限本机同源访问。"}, status_code=403)
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; media-src 'self' blob:; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
    return resp


@dataclass
class Session:
    owner: int | None = None
    name: str = "演示账本"
    view: str = field(default_factory=lambda: secrets.token_hex(16))
    active: float = field(default_factory=time.monotonic)
    demo_rows: list = field(default_factory=list)
    demo_deleted: set = field(default_factory=set)
    demo_batches: set = field(default_factory=set)
    drafts: dict = field(default_factory=dict)


sessions: dict[str, Session] = {}
failures = defaultdict(deque)


def get_session(request, check_view=True):
    with LOCK:
        clock = time.monotonic()
        for key in list(sessions):
            if clock - sessions[key].active >= TTL:
                del sessions[key]
        s = sessions.get(request.cookies.get(COOKIE))
        if check_view and (not s or s.view != request.headers.get("x-ledger-view")):
            raise HTTPException(401, "账本已锁定或已切换账户，请重新打开。")
        if s:
            s.active = clock
        return s


def new_session(request, response, s):
    token = secrets.token_urlsafe(32)
    with LOCK:
        sessions.pop(request.cookies.get(COOKIE), None)
        sessions[token] = s
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=request.url.scheme == "https")
    return s


def describe(s):
    return dict(name=s.name, demo=s.owner is None, view=s.view, today=str(now().date()),
                expires_in=TTL, examples=EXAMPLES)


@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "order": 18}


@app.get("/api/voice/status")
def voice_status():
    return {"fallback": [urlsplit(cfg["base_url"]).hostname for _, cfg in voice.providers()]}


@app.post("/api/voice/transcribe")
def voice_transcribe(file: UploadFile):
    return voice.transcribe(file)


@app.get("/api/session")
def current(request: Request, response: Response):
    return describe(get_session(request, False) or new_session(request, response, Session()))


class Credentials(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    password: str = Field(min_length=6, max_length=128)


def digest(password, salt):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)


@app.post("/api/auth/{mode}")
def authenticate(mode: Literal["register", "login"], body: Credentials, request: Request, response: Response):
    get_session(request)
    name = body.name.strip()
    if not re.fullmatch(r"[\w·-]{1,24}", name) or len(body.password.strip()) < 6:
        raise HTTPException(422, "账户名可用中英文、数字、短横线或下划线，口令至少 6 位。")
    with LOCK, database() as db:
        if mode == "register":
            salt = secrets.token_bytes(16)
            try:
                uid = db.execute("INSERT INTO owners(name,salt,digest) VALUES(?,?,?)",
                                 (name, salt, digest(body.password, salt))).lastrowid
            except sqlite3.IntegrityError:
                raise HTTPException(409, "该账户名已使用，请直接登录或换个名称。")
        else:
            attempts = failures[name]
            clock = time.monotonic()
            while attempts and clock - attempts[0] > 60:
                attempts.popleft()
            if len(attempts) >= 6:
                raise HTTPException(429, "尝试次数过多，请一分钟后再试。")
            row = db.execute("SELECT * FROM owners WHERE name=?", (name,)).fetchone()
            result = digest(body.password, row["salt"] if row else bytes(16))
            if not row or not hmac.compare_digest(row["digest"], result):
                attempts.append(clock)
                raise HTTPException(403, "账户名或口令不正确。")
            failures.pop(name, None)
            uid = row["id"]
    return describe(new_session(request, response, Session(uid, name)))


@app.post("/api/lock")
def lock(request: Request, response: Response):
    with LOCK:
        get_session(request)
        sessions.pop(request.cookies.get(COOKIE), None)
    response.delete_cookie(COOKIE)
    return {"locked": True}


def records(s: Session, start: date, end: date):
    if s.owner is not None:
        with database() as db:
            result = db.execute("""SELECT id,date,time,kind,item,qty,unit,amount_cents FROM entries
                WHERE owner=? AND date BETWEEN ? AND ? ORDER BY date DESC,time DESC,id DESC""",
                                (s.owner, str(start), str(end)))
            return [dict(row) for row in result]
    # A guest reads only fixtures + their transient edits. Never query an owner's table.
    with LOCK:
        result = [r for r in s.demo_rows if str(start) <= r["date"] <= str(end)]
        delta = now().date() - date.fromisoformat(SAMPLE[-1]["date"])
        for day in SAMPLE:
            d = date.fromisoformat(day["date"]) + delta
            if start <= d <= end:
                for i, r in enumerate(day["entries"]):
                    key = -(d.toordinal() * 100 + i)
                    if key not in s.demo_deleted:
                        result.append(dict(r, date=str(d), id=key))
    return sorted(result, key=lambda r: (r["date"], r["time"], r["id"]), reverse=True)


class Transcript(BaseModel):
    text: str = Field(min_length=1, max_length=400)
    draft_id: str | None = None


class Commit(Transcript):
    token: UUID


def parsed(text):
    try:
        return parse_text(text)
    except (ArithmeticError, ValueError) as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, ValueError) else "请核对数量和金额。")


@app.post("/api/parse")
def preview(body: Transcript, request: Request):
    s = get_session(request)
    text = body.text
    try:
        if body.draft_id:
            text, previous = get_draft(s, body.draft_id)
            result = smart.complete(previous, body.text, llm_client, MODEL)
        else:
            result = smart.parse_speech(text, llm_client, MODEL)
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, ValueError) else "请核对金额。")
    key = secrets.token_hex(16)
    with LOCK:
        if len(s.drafts) >= 24:
            s.drafts.pop(next(iter(s.drafts)))
        s.drafts[key] = (text, result)
    return dict(result, draft_id=key)


def get_draft(s, key):
    with LOCK:
        if key not in s.drafts:
            raise HTTPException(409, "核对记录已失效，请重新识别。")
        return s.drafts[key]


tts_lock = Lock()


@app.post("/api/voice/speak")
def speak(body: Transcript, request: Request):
    get_session(request)
    text = body.text.strip()
    if not text or len(text) > 200:
        raise HTTPException(422, "请提供简短的追问。")
    model = "qwen3-tts-flash"
    digest = hashlib.sha256(f"{model}:Cherry:{text}".encode()).hexdigest()
    cache = ROOT / "data" / "speech" / digest
    try:
        with tts_lock:
            if not cache.exists():
                cache.parent.mkdir(parents=True, exist_ok=True)
                with TemporaryDirectory(dir=cache.parent) as tmp:
                    target = Path(tmp) / "audio.wav"
                    result = voice.media.generate_tts_bailian(
                        text, voice="Cherry", model=model, out_path=target, timeout=10)
                    if not result["ok"] or target.stat().st_size < 128:
                        raise ValueError()
                    target.replace(cache)
            audio = cache.read_bytes()
    except Exception:
        raise HTTPException(503, "百炼语音暂不可用，请使用浏览器朗读。")
    return Response(audio, media_type="audio/wav" if audio.startswith(b"RIFF") else "audio/mpeg",
                    headers={"X-Voice-Model": model})


@app.post("/api/entries")
def save(body: Commit, request: Request):
    s = get_session(request)
    token, stamp = str(body.token), now()
    if body.draft_id:
        text, data = get_draft(s, body.draft_id)
        if text != body.text or data["missing_items"]:
            raise HTTPException(422, "请先补齐并核对本次流水。")
        rows = [dict(r) for r in data["entries"]]
    else:
        rows = parsed(body.text)
    for r in rows:
        r.update(date=str(stamp.date()), time=stamp.strftime("%H:%M"))
    if s.owner is None:
        with LOCK:
            if token in s.demo_batches:
                return {"saved": 0}
            for r in rows:
                s.demo_rows.append(dict(r, id=secrets.randbits(48)))
            s.demo_batches.add(token)
    else:
        with database() as db:
            if not db.execute("INSERT OR IGNORE INTO batches(owner,token) VALUES(?,?)", (s.owner, token)).rowcount:
                return {"saved": 0}
            db.executemany("""INSERT INTO entries(owner,date,time,kind,item,qty,unit,amount_cents)
                VALUES(:owner,:date,:time,:kind,:item,:qty,:unit,:amount_cents)""",
                           [dict(r, owner=s.owner) for r in rows])
    return {"saved": len(rows)}


@app.delete("/api/entries/{entry_id}")
def remove(entry_id: int, request: Request):
    s = get_session(request)
    if s.owner is not None:
        with database() as db:
            found = db.execute("DELETE FROM entries WHERE owner=? AND id=?", (s.owner, entry_id)).rowcount
    else:
        with LOCK:
            today = now().date()
            found = any(row["id"] == entry_id for row in records(s, today-timedelta(days=29), today))
            if found:
                s.demo_deleted.add(entry_id)
                s.demo_rows = [r for r in s.demo_rows if r["id"] != entry_id]
    if not found:
        raise HTTPException(404, "未找到这笔流水。")
    return {"removed": True}


def make_report(s, day, period):
    day = day or now().date()
    if not 1900 <= day.year <= 9998:
        raise HTTPException(422, "日期超出范围。")
    return report(records(s, day-timedelta(days=14), day+timedelta(days=6)), day, period)


@app.get("/api/report")
def get_report(request: Request, period: Period = "day", day: date | None = None):
    return make_report(get_session(request), day, period)


@app.get("/api/entries")
def history(request: Request, start: date, end: date):
    s = get_session(request)
    if start > end or (end-start).days > 365:
        raise HTTPException(422, "请选择先后顺序正确、最长 366 天的日期范围。")
    return {"entries": records(s, start, end)}


@app.get("/api/forecast")
def prep(request: Request, weather: Weather = "晴"):
    s, day = get_session(request), now().date()
    return forecast(records(s, day-timedelta(days=29), day), day, weather)


@app.get("/api/tip")
def kitchen_tip(request: Request, weather: Weather = "晴"):
    get_session(request)
    # By construction this function has no rows, amounts, account names or user text.
    # Only a pre-defined weather value and calendar weekday reach the shared client.
    weekday = "一二三四五六日"[(now().weekday()+1) % 7]
    fallback = {"tip": WEATHER[weather][2], "source": "本地建议"}
    try:
        if not llm_client or urlsplit(llm_client.get_llm_config()["base_url"]).hostname not in {"127.0.0.1", "::1", "localhost"}:
            return fallback
        result = llm_client.chat_completion([
            {"role": "system", "content": "你是武汉面馆后厨师傅。针对天气用一句中文给面条、葱花或肉酱的分批备料建议。只写20至55字，不写数字、用量、标题或推理。"},
            {"role": "user", "content": f"明天星期{weekday}，天气情景：{weather}。"}],
            model=MODEL, temperature=0.2, max_tokens=512, timeout=15)
        tip = result["content"].strip()
        if 8 <= len(tip) <= 100 and re.fullmatch(r"[\u3400-\u9fff，。！？、；： ]+", tip):
            return {"tip": tip, "source": "DeepSeek 1214"}
    except Exception:
        # Offline use, timeouts or a non-conforming model response never block the estimate.
        pass
    return fallback


@app.get("/api/export")
def export(request: Request, format: Literal["csv", "xlsx"] = "csv", period: Period = "day",
           day: date | None = None):
    s = get_session(request)
    data = make_report(s, day, period)
    fields = ["日期", "时间", "收支", "品名", "数量", "单位", "金额（元）"]
    rows = [[r[k] for k in ("date", "time", "kind", "item", "qty", "unit")] +
            [Decimal(r["amount_cents"]).scaleb(-2)] for r in data["entries"]]
    summary = data["summary"]
    totals = [["营收", "进货成本", "毛利", "售出碗数", "流水笔数"],
              [Decimal(summary[k]).scaleb(-2) for k in ("income", "cost", "profit")] +
              [summary["bowls"], summary["count"]]]
    filename = f"{'demo' if s.owner is None else 'ledger'}-{data['start']}-{period}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    if format == "csv":
        buf = io.StringIO(newline="")
        csv.writer(buf).writerows([fields, *rows])
        return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv", headers=headers)
    wb = Workbook()
    ws = wb.active
    ws.title = "流水"
    overview = wb.create_sheet("汇总")
    for sheet, values in ((ws, [fields, *rows]), (overview, totals)):
        for row in values:
            sheet.append(row)
        for cell in sheet[1]:
            sheet.column_dimensions[cell.column_letter].width = 24 if cell.value == "品名" else 16
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="9A3412")
        sheet.freeze_panes = "A2"
    for cell in ws["G"][1:]:
        cell.number_format = "0.00"
    for cell in overview[2][:3]:
        cell.number_format = "0.00"
    overview.append(["起始日期", data["start"], "截止日期", data["end"]])
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers=headers)


# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8018, proxy_headers=False, access_log=False)
