"""陶仙居扫码点单。运行 python app.py，在 8017 端口提供三个视图。"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import io
import ipaddress
import json
import os
import re
import secrets
import socket
import sqlite3
import sys
import tempfile
import unicodedata
from collections import OrderedDict
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import qrcode
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AliasChoices, BaseModel, Field, StrictBool
from starlette.concurrency import run_in_threadpool

import recommend

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DB = Path(os.getenv("NOODLE_DB", ROOT / "noodle.sqlite3"))
sys.path.insert(0, str(ROOT.parents[1]))
try:
    from shared import llm_client
except ImportError:
    llm_client = None

PIN = os.getenv("NOODLE_STAFF_PIN", "")
SESSION = secrets.token_urlsafe(32)
Category = Literal["面食", "小吃", "饮品"]
SEED = [
    ("鱼籽炸酱面", "面食", "鱼籽鲜香，肉酱浓郁", 1800, "招牌"),
    ("芝麻热干面", "面食", "芝麻酱拌面，配脆萝卜丁", 800, "人气"),
    ("红烧牛肉面", "面食", "红烧牛肉配青菜，微辣", 2200, "微辣"),
    ("清汤阳春面", "面食", "清汤细面，葱香清淡", 1000, "清淡"),
    ("三鲜豆皮", "小吃", "蛋皮包糯米，鲜肉香菇馅", 900, ""),
    ("香酥面窝", "小吃", "米浆现炸，外酥内软", 300, ""),
    ("五香卤蛋", "小吃", "带壳慢卤，咸香入味", 250, ""),
    ("桂花米酒", "饮品", "米酿小圆子，含酒精", 600, "热饮"),
    ("冰镇酸梅汤", "饮品", "乌梅酸甜，冰凉爽口", 500, "冷饮"),
]

# Both stored free text and outgoing recommendations pass this boundary.
# The model is only allowed to nominate dish IDs, never to publish its own prose.
FORBIDDEN = re.compile(
    r"最|蕞|第[1一壹①]|首[选创家屈]|唯[一壹]|仅此一家|绝[对佳版无]|独[家创有一]|"
    r"顶[级尖]|极[致品佳]|冠[军绝]|[全国世天]([球国界下])?[领首无]|领先|无[敌可比]|"
    r"前所未有|史无前例|空前|首[席位]|巅峰|国家级|世界级|[零0]风险|百分之百|100[%％]|"
    r"no[1一]|top[1一]|numberone|best|养[生胃肝颜心肺肾]|保[健肝胃]|健[脾胃脑身]|"
    r"滋[补阴养]|壮阳|补[脑气血钙肾铁身]|功效|疗[效愈]|[医治食理]疗|治[愈病]|防[治病癌]|"
    r"抗[衰癌氧炎菌]|减[肥脂重]|瘦身|排毒|排湿|祛[湿火]|去[湿火]|清[热火肺]|[降控调]血?[糖压脂]|"
    r"三高|血糖|血压|血脂|免疫|抵抗力|消[炎化食]|通便|助眠|安神|明目|护[肝胃眼]|"
    r"调理|改善|延年|长寿|美容|美白|药[用效膳]|预防|缓解|增强体质|强身|健[康體]|"
    r"養[生胃肝顏心肺腎]|保健|療|藥|極[品致]|頂[級尖]|絕對|獨家|冠軍|減肥|補[氣腎血]|"
    r"杀菌|化痰|润肺|止[咳痛]|降火|提神|开胃|生津|解暑|解酒|利尿|丰胸|抗老|助消|"
    r"顶[配峰端]|特[效级]|天花板|无与伦比|无人能及|空前绝后|首[发个款]|一流|之王|"
    r"零副作用|无副作用|药到|包治|治百病|治愈|对症|活血|化瘀|益[气肾智]|健脑|"
    r"增强[体抵]|抵御疾病|调节[肠血身]|降[脂压糖]|抗疲劳|修复[肠胃]|润肠|[养護护]肤|"
    r"美[肤颜]|养[颜身]|滋阴|去火|抗[菌炎敏老]|缓[解和]疲劳|促[进進]睡眠|睡眠质量|助[长眠]|"
    r"topone|noone|cure|medicinal|heal(?:ing|th)|immunity|cancer|bloodpressure",
    re.I,
)


def safe(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text)
    return not FORBIDDEN.search(re.sub(r"[^\w%]|_", "", normalized))


def clean(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).strip()
    if not safe(text) or any(unicodedata.category(c).startswith("C") for c in text):
        raise HTTPException(422, "请只填写菜品、口味或用餐需求")
    return text


def price_cents(value: str | int | float) -> int:
    try:
        price = Decimal(str(value))
        if price.is_finite() and Decimal("0.01") <= price <= 9999 and price == price.quantize(Decimal("0.01")):
            return int(price * 100)
    except (InvalidOperation, ValueError):
        pass
    raise HTTPException(422, "价格应为 0.01 至 9999 元，保留不超过两位小数")


def money(cents: int) -> str:
    return format(Decimal(cents) / 100, ".2f")


def now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="milliseconds")


@contextmanager
def database(write=False):
    conn = sqlite3.connect(DB, timeout=6)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
    finally:
        conn.close()


def initialize():
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS dishes (
                id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, category TEXT NOT NULL,
                description TEXT NOT NULL, cents INTEGER NOT NULL CHECK(cents>0),
                tag TEXT NOT NULL DEFAULT '', available INTEGER NOT NULL DEFAULT 1,
                photo INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT NOT NULL UNIQUE,
                request_id TEXT UNIQUE, fingerprint TEXT NOT NULL,
                mode TEXT NOT NULL, table_no TEXT NOT NULL, note TEXT NOT NULL,
                items TEXT NOT NULL, total_cents INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS service_calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_no TEXT NOT NULL, request TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS order_status ON orders(status,id);
        """)
        if not db.execute("SELECT 1 FROM dishes LIMIT 1").fetchone():
            db.executemany(
                "INSERT INTO dishes(name,category,description,cents,tag,photo) VALUES(?,?,?,?,?,?)",
                [(*row, i) for i, row in enumerate(SEED, 1)],
            )


@asynccontextmanager
async def lifespan(_):
    initialize()
    yield


app = FastAPI(title="陶仙居 · 扫码点单", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def same_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD") and origin and urlsplit(origin).netloc != request.headers.get("host"):
        return JSONResponse({"detail": "请从本店页面操作"}, 403)
    result = await call_next(request)
    if request.url.path.startswith("/api/"):
        result.headers["Cache-Control"] = "no-store"
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["Referrer-Policy"] = "same-origin"
    return result


@app.exception_handler(RequestValidationError)
async def bad_request(_, __):
    return JSONResponse({"detail": "请检查菜品、金额、数量及输入内容"}, 422)


@app.get("/")
def customer():
    return FileResponse(STATIC / "index.html")


@app.get("/kitchen")
def kitchen():
    return FileResponse(STATIC / "kitchen.html")


@app.get("/admin")
def admin():
    return FileResponse(STATIC / "admin.html")


@app.get("/api/health")
def health():
    with database() as db:
        db.execute("SELECT id FROM dishes LIMIT 1").fetchone()
    return {"status": "ok", "service": "noodle-order", "port": 8017}


def staff(request: Request):
    if PIN and not hmac.compare_digest(request.cookies.get("staff", "").encode(), SESSION.encode()):
        raise HTTPException(401, "请输入店员口令")


class Login(BaseModel):
    pin: str = Field(max_length=128)


@app.post("/api/staff")
def login(body: Login, response: Response):
    if not PIN or not hmac.compare_digest(body.pin.encode(), PIN.encode()):
        raise HTTPException(403, "店员口令有误")
    response.set_cookie("staff", SESSION, httponly=True, samesite="strict", max_age=43200)
    return {"ok": True}


def store_url(request: Request, table: str) -> str:
    base = os.getenv("NOODLE_PUBLIC_URL", "").rstrip("/")
    if not base:
        host = request.url.hostname
        if host in {"127.0.0.1", "localhost", "::1", "testserver"}:
            try:
                host = next(ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                            if ipaddress.ip_address(ip).is_private and not ipaddress.ip_address(ip).is_loopback)
            except (OSError, StopIteration):
                host = "127.0.0.1"
        if ":" in host:
            host = f"[{host}]"
        base = f"{request.url.scheme}://{host}" + (f":{request.url.port}" if request.url.port else "")
    return base + "/" + (f"?table={table}" if table else "")


@app.get("/api/qr", dependencies=[Depends(staff)])
def qr(request: Request, table: str = Query("", pattern=r"^[0-9]{0,3}$"), image: bool = False):
    target = store_url(request, table)
    if not image:
        return {"url": target}
    buf = io.BytesIO()
    qrcode.make(target).save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


# SSE carries invalidations only. Browsers fetch a fresh snapshot on each reconnect.
listeners: set[asyncio.Queue] = set()


def publish(topic):
    for q in tuple(listeners):
        if q.full():
            while not q.empty():
                q.get_nowait()
            q.put_nowait("sync")
        else:
            q.put_nowait(topic)


@app.get("/api/events")
async def events():
    async def stream():
        q = asyncio.Queue(maxsize=16)
        listeners.add(q)
        try:
            yield "retry: 1500\ndata: sync\n\n"
            while True:
                try:
                    topic = await asyncio.wait_for(q.get(), 15)
                    yield f"data: {topic}\n\n"
                except TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            listeners.discard(q)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


TOPPINGS = {"卤蛋": 250, "煎蛋": 300, "加面": 300, "卤牛肉": 800, "酸萝卜丁": 150}


def spec_groups(row):
    def group(title, labels, multiple=False):
        return {"title": title, "options": labels.split(), "multiple": multiple}

    if row["category"] == "饮品":
        return [group("温度", "冰镇 常温 少冰"), group("甜度", "少糖")]
    if row["category"] == "小吃":
        return [group("做法", "现炸趁热 切小块 撒辣椒粉 不要葱花", True)]
    method = "正常口感 面软一点 面硬一点"
    if "热干面" in row["name"]:
        method = "正常麻酱 多麻酱 少麻酱"
    elif "炸酱面" in row["name"]:
        method = "正常酱汁 多炸酱 面酱分装"
    return [group("特色做法", method), group("辣度", "免辣 微辣 中辣 特辣"),
            group("葱花", "正常葱花 多放葱花 不要葱花"), group("香菜", "不要香菜"),
            {"title": "付费加料", "multiple": True,
             "addons": [{"name": k, "cents": v} for k, v in TOPPINGS.items()]}]


def dish(row):
    return {**dict(row), "available": bool(row["available"]), "price": money(row["cents"]),
            "spec_groups": spec_groups(row)}


@app.get("/api/menu")
def menu():
    with database() as db:
        return {"items": [dish(row) for row in db.execute("SELECT * FROM dishes ORDER BY id")]}


class NewDish(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    category: Category
    description: str = Field(default="", max_length=46)
    price: str | int | float
    photo: int = Field(0, ge=0, le=9, strict=True)


class Change(BaseModel):
    price: str | int | float | None = None
    available: StrictBool | None = None
    version: int | None = None


def insert_dish(body):
    name, desc = clean(body.name), clean(body.description)
    if not name or not safe(name + desc) or not re.fullmatch(r"[\u3400-\u9fff\w ·（）()、-]+", name):
        raise HTTPException(422, "请填写规范的菜名和描述")
    with database(True) as db:
        try:
            key = db.execute("INSERT INTO dishes(name,category,description,cents,photo) VALUES(?,?,?,?,?)",
                             (name, body.category, desc, price_cents(body.price), body.photo)).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "已经有同名菜品")
        return dish(db.execute("SELECT * FROM dishes WHERE id=?", (key,)).fetchone())


@app.post("/api/menu", status_code=201, dependencies=[Depends(staff)])
async def add_dish(body: NewDish):
    result = await run_in_threadpool(insert_dish, body)
    publish("menu")
    return result


def edit_dish(key, body):
    if body.available is None and body.price is None:
        raise HTTPException(422, "请填写新价格或在售状态")
    with database(True) as db:
        row = db.execute("SELECT * FROM dishes WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "找不到这道菜")
        if body.version is not None and row["version"] != body.version:
            raise HTTPException(409, "菜品已变更，请按新菜单操作")
        cents = price_cents(body.price) if body.price is not None else row["cents"]
        available = row["available"] if body.available is None else int(body.available)
        db.execute("UPDATE dishes SET cents=?, available=?, version=version+1 WHERE id=?", (cents, available, key))
        return dish(db.execute("SELECT * FROM dishes WHERE id=?", (key,)).fetchone())


@app.patch("/api/menu/{key}", dependencies=[Depends(staff)])
async def update_dish(key: int, body: Change):
    result = await run_in_threadpool(edit_dish, key, body)
    publish("menu")
    return result


class Addon(BaseModel):
    name: str = Field(max_length=12)
    cents: int = Field(strict=True, gt=0)


class Line(BaseModel):
    id: int = Field(gt=0, le=2147483647, strict=True, validation_alias=AliasChoices("id", "dish_id"))
    qty: int = Field(ge=1, le=99, strict=True)
    quoted_cents: int | None = Field(None, strict=True)
    options: list[str] = Field(default_factory=list, max_length=4)
    addons: list[Addon] = Field(default_factory=list, max_length=len(TOPPINGS))
    note: str = Field(default="", max_length=40)


class Purchase(BaseModel):
    mode: Literal["堂食", "打包"] = "堂食"
    table_no: str = Field(default="", pattern=r"^[0-9]{0,3}$")
    note: str = Field(default="", max_length=60, validation_alias=AliasChoices("note", "order_note"))
    items: list[Line] = Field(min_length=1, max_length=50)
    request_id: str | None = Field(None, pattern=r"^[a-zA-Z0-9_-]{12,80}$")


def receipt(row, private=False):
    result = {k: row[k] for k in ("id", "mode", "table_no", "status", "note", "created_at", "updated_at", "total_cents")}
    result.update(number=f"{row['id']:03d}", items=json.loads(row["items"]), total=money(row["total_cents"]))
    if private:
        result["token"] = row["token"]
    return result


def checkout(body: Purchase):
    note = clean(body.note)
    fingerprint = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    if sum(item.qty for item in body.items) > 99:
        raise HTTPException(422, "每单不超过 99 份")
    # One lock covers price/availability checks and the immutable order snapshot.
    with database(True) as db:
        if body.request_id:
            prev = db.execute("SELECT * FROM orders WHERE request_id=?", (body.request_id,)).fetchone()
            if prev:
                if prev["fingerprint"] != fingerprint:
                    raise HTTPException(409, "这次下单已处理，请查看订单")
                return receipt(prev, True)
        lines, total, seen = [], 0, set()
        for item in body.items:
            row = db.execute("SELECT * FROM dishes WHERE id=?", (item.id,)).fetchone()
            if not row or not row["available"]:
                raise HTTPException(409, (row["name"] if row else "所选菜品") + "已售罄，请重新选菜")
            if item.quoted_cents is not None and item.quoted_cents != row["cents"]:
                raise HTTPException(409, row["name"] + "价格已更新，请核对后下单")
            groups = spec_groups(row)
            options = set(item.options)
            allowed = {s for g in groups for s in g.get("options", [])}
            if (len(options) != len(item.options) or not options <= allowed or
                    any(not g["multiple"] and len(options.intersection(g["options"])) > 1 for g in groups)):
                raise HTTPException(422, "请核对菜品口味和做法")
            prices = {a["name"]: a["cents"] for g in groups for a in g.get("addons", [])}
            names = {a.name for a in item.addons}
            if len(names) != len(item.addons) or any(prices.get(a.name) != a.cents for a in item.addons):
                raise HTTPException(422, "请核对加料名称和价格")
            line_note = clean(item.note)
            if len(line_note) > 40:
                raise HTTPException(422, "单品备注限 40 字")
            variant = (item.id, frozenset(options), frozenset(names), line_note)
            if variant in seen:
                raise HTTPException(422, "同一菜品相同规格请合并")
            seen.add(variant)
            unit = row["cents"] + sum(prices[name] for name in names)
            subtotal = unit * item.qty
            total += subtotal
            lines.append({"id": item.id, "name": row["name"], "qty": item.qty, "price": money(unit),
                          "cents": unit, "subtotal": money(subtotal), "options": item.options,
                          "addons": [a.model_dump() for a in item.addons], "note": line_note})
        stamp = now()
        key = db.execute("""INSERT INTO orders(token,request_id,fingerprint,mode,table_no,note,items,
                          total_cents,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                         (secrets.token_urlsafe(24), body.request_id, fingerprint, body.mode,
                          body.table_no if body.mode == "堂食" else "", note, json.dumps(lines, ensure_ascii=False),
                          total, stamp, stamp)).lastrowid
        return receipt(db.execute("SELECT * FROM orders WHERE id=?", (key,)).fetchone(), True)


@app.get("/api/queue")
def queue_status():
    # The existing kitchen uses accepted for orders being made.
    with database() as db:
        count = db.execute("SELECT COUNT(*) FROM orders WHERE status IN ('pending','accepted','making')").fetchone()[0]
    return {"waiting_orders": count, "est_minutes": max(2, count * 2)}


class ServiceCall(BaseModel):
    table_no: str = Field(pattern=r"^[0-9]{1,3}(号桌)?$")
    request: Literal["要温水", "要纸巾", "要醋与蒜水"]


def insert_call(body):
    table = clean(body.table_no).removesuffix("号桌") + "号桌"
    item = clean(body.request)
    with database(True) as db:
        key = db.execute("INSERT INTO service_calls(table_no,request,created_at) VALUES(?,?,?)",
                         (table, item, now())).lastrowid
        return dict(db.execute("SELECT * FROM service_calls WHERE id=?", (key,)).fetchone())


@app.post("/api/service-call", status_code=201)
async def call_staff(body: ServiceCall):
    result = await run_in_threadpool(insert_call, body)
    publish("calls")
    return result


@app.get("/api/service-calls", dependencies=[Depends(staff)])
def pending_calls():
    with database() as db:
        return {"calls": [dict(row) for row in db.execute("SELECT * FROM service_calls ORDER BY id")]}


def finish_call(key):
    with database(True) as db:
        if not db.execute("DELETE FROM service_calls WHERE id=?", (key,)).rowcount:
            raise HTTPException(404, "呼叫已处理或不存在")


@app.post("/api/service-calls/{call_id}/done", dependencies=[Depends(staff)])
async def deliver(call_id: int):
    await run_in_threadpool(finish_call, call_id)
    publish("calls")
    return {"ok": True}


@app.post("/api/orders", status_code=201)
async def create_order(body: Purchase):
    result = await run_in_threadpool(checkout, body)
    publish("orders")
    return result


@app.get("/api/orders", dependencies=[Depends(staff)])
def kitchen_orders():
    with database() as db:
        rows = db.execute("""SELECT * FROM orders WHERE status!='ready' OR
                          id IN (SELECT id FROM orders WHERE status='ready' ORDER BY id DESC LIMIT 60)
                          ORDER BY id DESC""")
        return {"orders": [receipt(row) for row in rows]}


@app.get("/api/receipt/{token}")
def get_receipt(token: str):
    with database() as db:
        row = db.execute("SELECT * FROM orders WHERE token=?", (token,)).fetchone()
        if not row:
            raise HTTPException(404, "未找到订单")
        return receipt(row)


class Progress(BaseModel):
    status: Literal["accepted", "ready"]


def advance(key, target):
    with database(True) as db:
        before = "pending" if target == "accepted" else "accepted"
        changed = db.execute("UPDATE orders SET status=?,updated_at=? WHERE id=? AND status=?",
                             (target, now(), key, before)).rowcount
        if not changed:
            raise HTTPException(409, "订单状态已变化，请核对后重试")
        return receipt(db.execute("SELECT * FROM orders WHERE id=?", (key,)).fetchone())


@app.patch("/api/orders/{key}", dependencies=[Depends(staff)])
async def update_order(key: int, body: Progress):
    result = await run_in_threadpool(advance, key, body.status)
    publish("orders")
    return result


class VoiceRequest(BaseModel):
    text: str = Field(min_length=1, max_length=240)


voice_cache: OrderedDict[str, bytes] = OrderedDict()
voice_pending: dict[str, asyncio.Task] = {}


def synthesize(text: str) -> bytes:
    from shared.openai_media_client import generate_tts_bailian

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "speech.wav"
        result = generate_tts_bailian(text, voice="Cherry", model="qwen3-tts-flash",
                                      out_path=path, timeout=8)
        audio = path.read_bytes() if result.get("ok") else b""
        if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE" or len(audio) <= 44:
            raise ValueError("Invalid WAV")
        return audio


async def cache_voice(key: str, text: str):
    try:
        audio = await asyncio.to_thread(synthesize, text)
        voice_cache[key] = audio
        while sum(map(len, voice_cache.values())) > 32 * 1024 * 1024:
            voice_cache.popitem(last=False)
        return audio
    except Exception:
        return None
    finally:
        voice_pending.pop(key, None)


@app.post("/api/voice/speak")
async def speak(body: VoiceRequest):
    text = clean(body.text)  # NFKC and safe() before cache lookup or synthesis
    if not text or len(text) > 240:
        raise HTTPException(422, "请提供 1 至 240 字的播报内容")
    key = hashlib.sha256(text.encode()).hexdigest()
    if key in voice_cache:
        voice_cache.move_to_end(key)
        audio = voice_cache[key]
    else:
        if key not in voice_pending:
            if len(voice_pending) >= 4:
                raise HTTPException(503, "语音服务繁忙")
            voice_pending[key] = asyncio.create_task(cache_voice(key, text))
        try:
            audio = await asyncio.wait_for(asyncio.shield(voice_pending[key]), 12)
        except asyncio.TimeoutError:
            audio = None
    if not audio:
        raise HTTPException(503, "语音服务暂不可用")
    return Response(content=audio, media_type="audio/wav")


class Question(BaseModel):
    message: str = Field(min_length=1, max_length=160)
    scene: Literal["light", "quick", "family", ""] = ""
    previous: list[Line] = Field(default_factory=list, max_length=10)


@app.post("/api/chat")
async def chat(body: Question):
    text = body.message.strip()
    if not text or not safe(text) or re.search("药|病|过敏|孕妇|忌口|糖尿|血压|疗效|减脂", text):
        return {"reply": "我可以介绍菜品、价格和口味。有特殊饮食要求，请先和店员确认。", "items": [], "source": "rules"}
    past = list({line.id: line.qty for line in body.previous}.items())
    dishes = (await run_in_threadpool(menu))["items"]
    scene = body.scene
    if not scene and not recommend.match(text, dishes) and not re.search(r"\d+\s*(元|块|以内|以下)", text):
        scene = recommend.infer(text)
    suggested = []
    if not scene and not recommend.match(text, dishes):
        suggested = await recommend.choose(llm_client, text, [d for d in dishes if d["available"]], past)
        dishes = (await run_in_threadpool(menu))["items"]
    result = recommend.answer(text, scene, past, dishes, suggested)
    if not safe(result["reply"]):
        return {"reply": "请查看当前在售菜单。", "items": [], "source": "rules"}
    return result


@app.get("/mobile")
async def mobile_view():
    return FileResponse(ROOT / "mobile_order.html", media_type="text/html; charset=utf-8")


@app.get("/download/mobile-html")
async def download_mobile_html():
    return FileResponse(
        ROOT / "mobile_order.html",
        media_type="text/html; charset=utf-8",
        filename="陶仙居_手机扫码点单_独立可操作版.html",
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

    uvicorn.run(app, host="0.0.0.0", port=8017)
