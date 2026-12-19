"""陶仙居 · 街坊会员与复购助手。所有日期均按北京时间记账。"""
import calendar
import json
import re
import hashlib
import os
import random
import secrets
import sqlite3
from collections import defaultdict
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from decimal import Decimal
from typing import Annotated, Literal
from uuid import uuid4

import httpx
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("LOYALTY_DB", str(ROOT / "loyalty.sqlite3")))
CST = timezone(timedelta(hours=8))
COOKIE = "txj_guest"
WELCOME_POINTS = 20


def now():
    return datetime.now(CST).replace(microsecond=0)


@contextmanager
def database(write=False):
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        # Authorization checks and the corresponding writes share the same writer lock.
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS members(
    id INTEGER PRIMARY KEY, identity_hash TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
    birthday_month INTEGER CHECK(birthday_month BETWEEN 1 AND 12),
    joined_at TEXT NOT NULL, active INTEGER NOT NULL CHECK(active IN (0,1)),
    consent_notify INTEGER NOT NULL CHECK(consent_notify IN (0,1)),
    unsubscribed_at TEXT, exited_at TEXT,
    CHECK(consent_notify=0 OR (active=1 AND unsubscribed_at IS NULL AND exited_at IS NULL))
);
CREATE TABLE IF NOT EXISTS consent_log(
    id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
    action TEXT NOT NULL, consent_notify INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS coupons(
    id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
    kind TEXT NOT NULL CHECK(kind IN ('birthday','welcome')), period TEXT NOT NULL,
    min_cents INTEGER NOT NULL, discount_cents INTEGER NOT NULL,
    starts_on TEXT NOT NULL, expires_on TEXT NOT NULL,
    UNIQUE(member_id,kind,period), UNIQUE(id,member_id),
    CHECK(min_cents>discount_cents AND discount_cents>0 AND expires_on>=starts_on)
);
CREATE TABLE IF NOT EXISTS purchases(
    id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
    request_id TEXT NOT NULL UNIQUE, purchased_at TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK(amount_cents>0),
    discount_cents INTEGER NOT NULL CHECK(discount_cents>=0 AND discount_cents<amount_cents),
    paid_cents INTEGER GENERATED ALWAYS AS (amount_cents-discount_cents) STORED,
    coupon_id INTEGER UNIQUE, FOREIGN KEY(coupon_id, member_id) REFERENCES coupons(id,member_id),
    CHECK((coupon_id IS NULL)=(discount_cents=0))
);
CREATE INDEX IF NOT EXISTS purchases_member ON purchases(member_id,purchased_at,id);
CREATE TABLE IF NOT EXISTS points(
    id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
    purchase_id INTEGER UNIQUE REFERENCES purchases(id), delta INTEGER NOT NULL,
    reason TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_welcome ON points(member_id) WHERE purchase_id IS NULL;
CREATE TABLE IF NOT EXISTS reminders(
    id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
    channel TEXT NOT NULL CHECK(channel='wechat'), message TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS enforce_notify_consent BEFORE INSERT ON reminders
WHEN NOT EXISTS (SELECT 1 FROM members WHERE id=NEW.member_id AND active=1
                 AND consent_notify=1 AND unsubscribed_at IS NULL AND exited_at IS NULL)
BEGIN SELECT RAISE(ABORT,'no active consent'); END;
CREATE TABLE IF NOT EXISTS linked_orders(
    id INTEGER PRIMARY KEY, remote_id INTEGER UNIQUE, pickup_code TEXT, marker TEXT UNIQUE,
    purchase_id INTEGER UNIQUE REFERENCES purchases(id), order_type TEXT NOT NULL,
    paid_cents INTEGER NOT NULL, created_at TEXT NOT NULL, summary TEXT NOT NULL,
    destination TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def rows(db, sql, args=()):
    return [dict(row) for row in db.execute(sql, args)]


def member(db, mid):
    entry = db.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
    if not entry:
        raise HTTPException(404, "找不到这位街坊")
    return entry


def identity(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_customer(db, request):
    token = request.cookies.get(COOKIE)
    if token:
        return db.execute("SELECT * FROM members WHERE identity_hash=?", (identity(token),)).fetchone()


def active_customer(db, request):
    m = current_customer(db, request)
    if not m or not m["active"]:
        raise HTTPException(403, "请先自愿加入会员")
    return m


def allowed(m):
    return bool(m["active"] and m["consent_notify"] and not m["unsubscribed_at"] and not m["exited_at"])


def public_member(m):
    result = {k: m[k] for k in ("id", "name", "birthday_month", "joined_at", "unsubscribed_at", "exited_at")}
    result.update(active=bool(m["active"]), consent_notify=bool(m["consent_notify"]),
                  can_notify=allowed(m), channel="wechat" if allowed(m) else None)
    return result


def log_consent(db, mid, action, stamp):
    db.execute("""INSERT INTO consent_log(member_id,action,consent_notify,created_at)
                  SELECT id,?,consent_notify,? FROM members WHERE id=?""", (action, stamp, mid))


def new_member(db, token, name, birth, notify, at):
    stamp = at.isoformat()
    mid = db.execute("""INSERT INTO members(identity_hash,name,birthday_month,joined_at,active,consent_notify)
                        VALUES(?,?,?,?,1,?)""", (identity(token), name, birth, stamp, notify)).lastrowid
    db.execute("INSERT INTO points(member_id,delta,reason,created_at) VALUES(?,?,?,?)",
               (mid, WELCOME_POINTS, "入会欢迎积分", stamp))
    db.execute("""INSERT INTO coupons(member_id,kind,period,min_cents,discount_cents,starts_on,expires_on)
                  VALUES(?,'welcome','once',2000,500,?,?)""",
               (mid, at.date().isoformat(), (at.date() + timedelta(days=29)).isoformat()))
    log_consent(db, mid, "自愿入会", stamp)
    return mid


def birthday_coupons(db, today):
    last = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    # Month is fixed on first registration. The unique key prevents repeated claims.
    db.execute("""INSERT INTO coupons(member_id,kind,period,min_cents,discount_cents,starts_on,expires_on)
        SELECT id,'birthday',?,1500,800,max(substr(joined_at,1,10),?),? FROM members
        WHERE active=1 AND birthday_month=? AND joined_at<=?
        ON CONFLICT(member_id,kind,period) DO NOTHING""",
               (str(today.year), today.replace(day=1).isoformat(), last.isoformat(),
                today.month, today.isoformat() + "T23:59:59+08:00"))


def coupon_list(db, mid, day):
    return rows(db, """SELECT c.*, p.id AS purchase_id, p.purchased_at AS redeemed_at,
             CASE WHEN p.id IS NOT NULL THEN 'used' WHEN c.expires_on<? THEN 'expired'
                  WHEN c.starts_on>? THEN 'pending' ELSE 'available' END AS status
             FROM coupons c LEFT JOIN purchases p ON p.coupon_id=c.id WHERE c.member_id=?
             ORDER BY status='available' DESC, c.expires_on,c.id""", (day, day, mid))


def checkout(db, mid, cents, coupon_id, request_id, at):
    if not member(db, mid)["active"]:
        raise HTTPException(403, "会员已退出，无法记账或核销")
    if db.execute("SELECT 1 FROM purchases WHERE request_id=?", (request_id,)).fetchone():
        raise HTTPException(409, "这笔消费已入账，请勿重复提交")
    discount = 0
    if coupon_id is not None:
        coupon = next((c for c in coupon_list(db, mid, at.date().isoformat()) if c["id"] == coupon_id), None)
        if not coupon:
            raise HTTPException(404, "该会员没有这张券")
        if coupon["status"] == "used":
            raise HTTPException(409, "这张券已核销，请勿重复使用")
        if coupon["status"] != "available":
            raise HTTPException(400, "优惠券不在有效期内")
        if cents < coupon["min_cents"]:
            raise HTTPException(400, f"需满 {coupon['min_cents']/100:g} 元才能使用这张券")
        discount = coupon["discount_cents"]
    stamp = at.isoformat()
    oid = db.execute("""INSERT INTO purchases(member_id,request_id,purchased_at,amount_cents,discount_cents,coupon_id)
                        VALUES(?,?,?,?,?,?)""", (mid, request_id, stamp, cents, discount, coupon_id)).lastrowid
    earned = (cents - discount) // 100
    db.execute("INSERT INTO points(member_id,purchase_id,delta,reason,created_at) VALUES(?,?,?,?,?)",
               (mid, oid, earned, "用券消费" if coupon_id else "到店消费", stamp))
    return dict(id=oid, member_id=mid, amount_cents=cents, paid_cents=cents - discount,
                discount_cents=discount, coupon_id=coupon_id, points_earned=earned, purchased_at=stamp)


def seed(db, at):
    """Exactly 40 fictitious neighbours, 180 visits with real point and coupon ledgers."""
    rng = random.Random(2108021)
    names = ("张阿姨 李师傅 王奶奶 陈小满 刘爹爹 赵叔 吴晓梅 周伯伯 黄小禾 孙大姐 "
             "马先生 朱婆婆 胡小雨 罗师傅 徐阿姨 何清和 林晓春 郭叔叔 高哥 郑蕾 "
             "唐婶 宋小川 冯伯伯 邓小宁 曹女士 彭师傅 曾悦 肖姨 田大叔 董晓燕 "
             "袁师傅 江婆婆 夏小天 余阿姨 胡师傅 姚远 蔡姐 程伯 方小月 苏晴").split()
    visits = [[] for _ in names]
    # A varied last week, with first visits as well as returning customers.
    for offset, count, first in [(0, 6, 1), (1, 8, 2), (2, 4, 1), (3, 7, 1),
                                 (4, 5, 2), (5, 6, 1), (6, 3, 0)]:
        for index in rng.sample(range(24), count - first):
            visits[index].append(offset)
        for index in [i for i in range(32, 40) if not visits[i]][:first]:
            visits[index].append(offset)
    for i in range(32):
        visits[i].extend(rng.sample(range(7 if i < 27 else 33, 97), 2))
    while sum(map(len, visits)) < 180:
        i = rng.randrange(32)
        offset = rng.randint(7 if i < 27 else 33, 96)
        if offset not in visits[i]:
            visits[i].append(offset)
    today = at.date()
    for i, name in enumerate(names):
        dates = sorted(visits[i], reverse=True)
        # Keep a mix of unused, expired, redeemed and birthday coupons.
        joined = datetime.combine(today - timedelta(days=dates[0]), datetime.min.time(), CST)
        birth = (today.month - 1 + i) % 12 + 1
        mid = new_member(db, secrets.token_hex(24), name, birth, i % 4 != 1, joined)
        if i % 4 == 2:
            db.execute("UPDATE members SET consent_notify=0,unsubscribed_at=? WHERE id=?", (at.isoformat(), mid))
            log_consent(db, mid, "退订提醒", at.isoformat())
        welcome = db.execute("SELECT id FROM coupons WHERE member_id=?", (mid,)).fetchone()[0]
        for j, offset in enumerate(dates):
            purchase_at = joined + timedelta(days=dates[0] - offset, minutes=rng.randint(420, 1190))
            if offset == 0:
                purchase_at = min(purchase_at, at - timedelta(seconds=min(i, at.hour * 3600 + at.minute * 60)))
            use = j == 0 and (i % 3 == 1 or i % 3 == 2)
            amount = rng.choice([22, 24, 26, 28, 32, 36, 42] if use else [12, 16, 18, 20, 24, 28, 32, 38])
            checkout(db, mid, amount * 100, welcome if use else None, f"sample-{mid}-{j}", purchase_at)
    birthday_coupons(db, today)


def initialize():
    with database() as db:
        db.executescript(SCHEMA)
    with database(write=True) as db:
        if not db.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone():
            if not db.execute("SELECT 1 FROM members").fetchone() and os.getenv("LOYALTY_SEED", "1") != "0":
                seed(db, now())
            db.execute("INSERT INTO settings VALUES('initialized','1')")
        birthday_coupons(db, now().date())


@asynccontextmanager
async def lifespan(_app):
    initialize()
    yield


app = FastAPI(title="陶仙居 · 老顾客复购助手", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.middleware("http")
async def protect_requests(request: Request, call_next):
    from fastapi.responses import JSONResponse
    if request.method == "POST" and request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "不允许跨站操作"}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/health")
def health():
    with database() as db:
        db.execute("SELECT 1 FROM settings").fetchone()
    return {"status": "ok", "order": 21, "date": now().date().isoformat(), "delivery": "local_demo"}


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Join(Body):
    name: str = Field(default="新街坊", min_length=1, max_length=18)
    birthday_month: Annotated[StrictInt, Field(ge=1, le=12)] | None = None
    consent_join: StrictBool
    consent_notify: StrictBool = False


class Subscription(Body):
    consent_notify: StrictBool


class Purchase(Body):
    member_id: StrictInt = Field(gt=0)
    amount_cents: StrictInt = Field(gt=0, le=9999999)
    coupon_id: Annotated[StrictInt, Field(gt=0)] | None = None
    request_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1, max_length=80)


class Reminder(Body):
    member_id: StrictInt = Field(gt=0)
    message: str = Field(min_length=1, max_length=180)
    channel: str = "wechat"


def details(db, m, today):
    mid = m["id"]
    data = public_member(m)
    data["coupons"] = coupon_list(db, mid, today.isoformat())
    data["points_log"] = rows(db, "SELECT * FROM points WHERE member_id=? ORDER BY created_at DESC,id DESC", (mid,))
    data["points"] = sum(p["delta"] for p in data["points_log"])
    data["purchases"] = rows(db, """SELECT p.id,p.purchased_at,p.amount_cents,p.discount_cents,p.paid_cents,
        p.coupon_id,c.kind,pt.reason AS note,pt.delta AS points_earned,l.summary,l.pickup_code FROM purchases p
        LEFT JOIN linked_orders l ON l.purchase_id=p.id
        LEFT JOIN coupons c ON c.id=p.coupon_id JOIN points pt ON pt.purchase_id=p.id
        WHERE p.member_id=? ORDER BY p.purchased_at DESC,p.id DESC""", (mid,))
    data["reminders"] = rows(db, "SELECT * FROM reminders WHERE member_id=? ORDER BY id DESC", (mid,))
    data["consent_log"] = rows(db, "SELECT * FROM consent_log WHERE member_id=? ORDER BY id DESC", (mid,))
    return data


@app.post("/api/join")
def join(body: Join, request: Request, response: Response):
    if not body.consent_join:
        raise HTTPException(403, "需要本人明确同意入会")
    with database(write=True) as db:
        at = now()
        m = current_customer(db, request)
        if m and m["active"]:
            raise HTTPException(409, "已是会员，请勿重复入会")
        token = secrets.token_urlsafe(32)
        if m:
            mid = m["id"]
            db.execute("""UPDATE members SET active=1,exited_at=NULL,unsubscribed_at=NULL,
                identity_hash=?,consent_notify=? WHERE id=?""", (identity(token), body.consent_notify, mid))
            log_consent(db, mid, "重新入会", at.isoformat())
        else:
            mid = new_member(db, token, body.name, body.birthday_month, body.consent_notify, at)
        birthday_coupons(db, at.date())
        data = details(db, member(db, mid), at.date())
    response.set_cookie(COOKIE, token, max_age=365 * 86400, httponly=True,
                        samesite="lax", secure=request.url.scheme == "https")
    return data


@app.get("/api/me")
def me(request: Request):
    with database(write=True) as db:
        m = current_customer(db, request)
        today = now().date()
        if not m:
            return None
        if not m["active"]:
            return public_member(m)
        birthday_coupons(db, today)
        return details(db, m, today)


@app.post("/api/me/birthday")
def claim_birthday(request: Request):
    with database(write=True) as db:
        m = active_customer(db, request)
        today = now().date()
        if m["birthday_month"] != today.month:
            raise HTTPException(400, "仅生日当月可领取生日券")
        birthday_coupons(db, today)
        return next(c for c in coupon_list(db, m["id"], today.isoformat())
                    if c["kind"] == "birthday" and c["period"] == str(today.year))


def set_consent(request, action):
    with database(write=True) as db:
        m = active_customer(db, request)
        stamp = now().isoformat()
        is_exit = action == "退出会员"
        subscribe = action == "订阅提醒"
        db.execute("""UPDATE members SET active=?,consent_notify=?,unsubscribed_at=?,exited_at=? WHERE id=?""",
                   (not is_exit, subscribe, None if subscribe else stamp, stamp if is_exit else None, m["id"]))
        log_consent(db, m["id"], action, stamp)
        return public_member(member(db, m["id"]))


@app.post("/api/me/unsubscribe")
def unsubscribe(request: Request):
    return set_consent(request, "退订提醒")


@app.post("/api/me/exit")
def leave(request: Request):
    return set_consent(request, "退出会员")


@app.post("/api/me/subscribe")
def subscribe(body: Subscription, request: Request):
    if not body.consent_notify:
        raise HTTPException(403, "需要明确同意接收微信提醒")
    return set_consent(request, "订阅提醒")


def owner(request: Request):
    pin = os.getenv("LOYALTY_OWNER_PIN")
    if pin and not secrets.compare_digest(request.headers.get("x-owner-pin", "").encode(), pin.encode()):
        raise HTTPException(401, "请输入正确的店主口令")


staff = [Depends(owner)]


@app.get("/api/members/{mid}", dependencies=staff)
def get_member(mid: int):
    with database(write=True) as db:
        today = now().date()
        birthday_coupons(db, today)
        return details(db, member(db, mid), today)


@app.post("/api/purchases", dependencies=staff)
def purchase(body: Purchase):
    with database(write=True) as db:
        at = now()
        birthday_coupons(db, at.date())
        if body.request_id.startswith(("meal:", "order17:")):
            raise HTTPException(422, "请求号使用了联动订单保留前缀")
        return checkout(db, body.member_id, body.amount_cents, body.coupon_id, body.request_id, at)


@app.post("/api/redeem", dependencies=staff)
def redeem(body: Purchase):
    if body.coupon_id is None:
        raise HTTPException(422, "请选择需要核销的券")
    return purchase(body)


@app.post("/api/notify", dependencies=staff)
def notify(body: Reminder):
    with database(write=True) as db:
        m = member(db, body.member_id)
        if body.channel != "wechat" or not allowed(m):
            raise HTTPException(403, "该街坊未授权此渠道、已退订或已退出，禁止发送")
        sent_at = now().isoformat()
        rid = db.execute("INSERT INTO reminders(member_id,channel,message,created_at) VALUES(?,?,?,?)",
                         (m["id"], body.channel, body.message, sent_at)).lastrowid
        return {"id": rid, "member_id": m["id"], "delivery": "local_demo", "created_at": sent_at}


ORDER17 = "http://127.0.0.1:8017"
FALLBACK = [("鱼籽炸酱面", 1800), ("芝麻热干面", 800), ("红烧牛肉面", 2200),
            ("清汤阳春面", 1000), ("三鲜豆皮", 900), ("香酥面窝", 300)]
# Preserve server-verified prices if the kitchen goes offline after a customer adds a dish.
last_quotes = frozenset()
LABEL = {"dine_in": "[堂食]", "takeout": "[外卖]"}


def kitchen(path, payload=None):
    with httpx.Client(trust_env=False, timeout=2.5) as client:
        url = ORDER17 + "/api/" + path
        response = client.get(url) if payload is None else client.post(url, json=payload)
        response.raise_for_status()
        return response.json()


@app.get("/api/menu/linked")
def linked_menu():
    global last_quotes
    try:
        dishes = kitchen("menu")["items"]
        for d in dishes:
            photo = str(int(d["photo"])) + ".webp" if d["photo"] else "empty.svg"
            d["image_url"] = ORDER17 + "/static/images/" + photo
        last_quotes = frozenset((d["id"], d["name"], d["cents"]) for d in dishes if d["available"])
        online = True
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        dishes = [dict(id=i, name=name, cents=cents, available=True, image_url=f"/static/{i}.webp")
                  for i, (name, cents) in enumerate(FALLBACK, 1)]
        online = False
    for dish in dishes:
        dish.update(dish_id=dish["id"], price_yuan=dish["cents"] / 100)
    return dict(online=online, items=dishes)


class DishLine(Body):
    dish_id: StrictInt = Field(gt=0)
    name: str = Field(min_length=1, max_length=20)
    price_yuan: Decimal = Field(gt=0, le=9999, decimal_places=2)
    qty: StrictInt = Field(ge=1, le=99)


class Meal(Body):
    order_type: Literal["dine_in", "takeout"]
    items: list[DishLine] = Field(min_length=1, max_length=50)
    coupon_id: Annotated[StrictInt, Field(gt=0)] | None = None
    address: str | None = Field(None, max_length=100)
    table_no: str | None = Field(None, pattern=r"^[0-9]{0,3}$")
    request_id: str = Field(default_factory=lambda: uuid4().hex, pattern=r"^[a-zA-Z0-9_-]{1,80}$")


def tag_purchase(db, pid, mode):
    db.execute("UPDATE points SET reason=? || replace(reason,'到店消费','点单消费') WHERE purchase_id=?",
               (LABEL[mode], pid))


@app.post("/api/members/{member_id}/order")
def order(member_id: int, body: Meal, request: Request):
    with database() as db:
        if active_customer(db, request)["id"] != member_id:
            raise HTTPException(403, "只能为本人下单")
    if len({x.dish_id for x in body.items}) != len(body.items) or sum(x.qty for x in body.items) > 99:
        raise HTTPException(422, "请合并相同菜品，每单限 99 份")
    menu = linked_menu()
    quotes = {(d["id"], d["name"], d["cents"]) for d in menu["items"] if d["available"]}
    if not menu["online"]:
        quotes.update(last_quotes)
    lines, total = [], 0
    for item in body.items:
        cents = int(item.price_yuan * 100)
        if (item.dish_id, item.name, cents) not in quotes:
            raise HTTPException(409, "菜单或价格已变化，请刷新后重新选菜")
        lines.append(dict(id=item.dish_id, qty=item.qty, quoted_cents=cents))
        total += item.qty * cents
    mode = body.order_type
    table = (body.table_no or "") if mode == "dine_in" else ""
    destination = table if mode == "dine_in" else (body.address or "")
    summary = "、".join(f"{x.name}×{x.qty}" for x in body.items)
    key = f"meal:{member_id}:{body.request_id}"
    marker = secrets.token_hex(8)
    with database(write=True) as db:
        if active_customer(db, request)["id"] != member_id:
            raise HTTPException(403, "会员身份已变更")
        at = now()
        birthday_coupons(db, at.date())
        coupon = body.coupon_id
        if coupon is None:
            valid = [c for c in coupon_list(db, member_id, at.date().isoformat())
                     if c["status"] == "available" and c["min_cents"] <= total]
            if valid:
                coupon = max(valid, key=lambda c: c["discount_cents"])["id"]
        result = checkout(db, member_id, total, coupon, key, at)
        tag_purchase(db, result["id"], mode)
        payload = dict(mode="堂食" if mode == "dine_in" else "打包", table_no=table,
                       note=f"TXJ{member_id:04d} {LABEL[mode]} 实付{result['paid_cents']/100:.2f} L21-{marker}",
                       request_id="L21-" + marker, items=lines)
        remote_id = pickup = None
        # Serialize the push with imports. A timed-out POST can still be matched by marker.
        if menu["online"]:
            try:
                receipt = kitchen("orders", payload)
                remote_id, pickup = receipt["id"], receipt["number"]
            except httpx.HTTPStatusError as exc:
                if 400 <= exc.response.status_code < 500:
                    raise HTTPException(409, "后厨未接受该单，请刷新菜单核对后重试") from exc
            except (httpx.RequestError, ValueError, TypeError, KeyError):
                pass
        db.execute("""INSERT INTO linked_orders(remote_id,pickup_code,marker,purchase_id,order_type,
                   paid_cents,created_at,summary,destination) VALUES(?,?,?,?,?,?,?,?,?)""",
                   (remote_id, pickup, marker, result["id"], mode, result["paid_cents"],
                    at.isoformat(), summary, destination))
        return dict(result, order_type=mode, synced_to_17=remote_id is not None,
                    order17_id=remote_id, pickup_code=pickup)


def live_stats(db):
    counts = dict(db.execute("SELECT order_type,count(*) FROM linked_orders GROUP BY order_type"))
    revenue, pending = db.execute("""SELECT coalesce(sum(paid_cents),0),count(*)-count(remote_id)
                                     FROM linked_orders""").fetchone()
    recent = rows(db, """SELECT l.remote_id AS id,l.pickup_code,l.order_type,l.paid_cents,l.created_at,
                      l.summary,p.member_id FROM linked_orders l LEFT JOIN purchases p ON p.id=l.purchase_id
                      ORDER BY l.created_at DESC,l.id DESC LIMIT 5""")
    state = db.execute("SELECT value FROM settings WHERE key='sync17'").fetchone()
    status = json.loads(state[0]) if state else dict(online=None, checked_at=None)
    return dict(**status, dine_in_count=counts.get("dine_in", 0), takeout_count=counts.get("takeout", 0),
                linked_revenue=revenue / 100, linked_revenue_cents=revenue, pending_count=pending,
                recent_orders=recent)


def import_ticket(db, ticket):
    rid, number = ticket["id"], ticket["number"]
    if db.execute("SELECT 1 FROM linked_orders WHERE remote_id=?", (rid,)).fetchone():
        return 0
    note = ticket["note"]
    marker = re.search(r"L21-([0-9a-f]{16})$", note)
    if marker and db.execute("""UPDATE linked_orders SET remote_id=?,pickup_code=?
                                WHERE marker=? AND remote_id IS NULL""",
                             (rid, number, marker[1])).rowcount:
        return 1
    mode = {"堂食": "dine_in", "打包": "takeout"}[ticket["mode"]]
    amount = ticket["total_cents"]
    at = datetime.fromisoformat(ticket["created_at"]).astimezone(CST).replace(microsecond=0)
    codes = set(re.findall(r"(?<![A-Za-z0-9])TXJ([0-9]{4,18})(?![A-Za-z0-9])", note, re.I))
    pid = None
    if len(codes) == 1:
        mid = int(codes.pop())
        if db.execute("SELECT 1 FROM members WHERE id=? AND active=1 AND joined_at<=?",
                      (mid, at.isoformat())).fetchone():
            pid = checkout(db, mid, amount, None, f"order17:{rid}", at)["id"]
            tag_purchase(db, pid, mode)
    summary = "、".join(f"{x['name']}×{x['qty']}" for x in ticket["items"])
    db.execute("""INSERT INTO linked_orders(remote_id,pickup_code,purchase_id,order_type,paid_cents,
               created_at,summary) VALUES(?,?,?,?,?,?,?)""", (rid, number, pid, mode, amount, at.isoformat(), summary))
    return 1


@app.post("/api/sync/order17", dependencies=staff)
def sync_order17():
    try:
        tickets = kitchen("orders")["orders"]
        online = True
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        tickets, online = [], False
    with database(write=True) as db:
        added = sum(import_ticket(db, t) for t in reversed(tickets))
        state = json.dumps(dict(online=online, checked_at=now().isoformat()))
        db.execute("INSERT OR REPLACE INTO settings VALUES('sync17',?)", (state,))
        return dict(synced_count=added, **live_stats(db))


def fraction(n, d):
    return {"numerator": n, "denominator": d, "rate": n / d if d else 0}


def dashboard_data(db, today):
    start = (today - timedelta(days=29)).isoformat()
    days = [(today - timedelta(days=i)).isoformat() for i in reversed(range(30))]
    daily = {day: [set(), set()] for day in days}
    members = rows(db, """SELECT m.*,coalesce(b.balance,0) AS points,coalesce(c.n,0) AS available
        FROM members m LEFT JOIN (SELECT member_id,sum(delta) AS balance FROM points GROUP BY member_id) b
        ON m.id=b.member_id LEFT JOIN (SELECT member_id,count(*) AS n FROM coupons
        WHERE starts_on<=? AND expires_on>=? AND NOT EXISTS
        (SELECT 1 FROM purchases WHERE purchases.coupon_id=coupons.id) GROUP BY member_id) c
        ON c.member_id=m.id""", (days[-1], days[-1]))
    history = defaultdict(list)
    for p in db.execute("""SELECT member_id,purchased_at,paid_cents,coupon_id FROM purchases
                          WHERE purchased_at<? ORDER BY purchased_at,id""", ((today + timedelta(days=1)).isoformat(),)):
        mid, day = p["member_id"], p["purchased_at"][:10]
        if day in daily:
            daily[day][0].add(mid)
            if history[mid]:
                daily[day][1].add(mid)
        history[mid].append(p)
    result = []
    for m in members:
        visits = history[m["id"]]
        first = next((i for i, p in enumerate(visits) if p["coupon_id"] is not None), None)
        result.append(dict(public_member(m), points=m["points"], available=m["available"] if m["active"] else 0,
                           visits=len(visits), visits_30=sum(p["purchased_at"] >= start for p in visits),
                           paid_cents=sum(p["paid_cents"] for p in visits),
                           last_visit=visits[-1]["purchased_at"] if visits else None,
                           redeemed=sum(p["coupon_id"] is not None for p in visits),
                           returned_after_coupon=first is not None and first < len(visits) - 1))
    result.sort(key=lambda r: (max(r["last_visit"] or "", r["joined_at"]), r["id"]), reverse=True)
    def repeat(field):
        return fraction(sum(m[field] >= 2 for m in result), sum(m[field] > 0 for m in result))
    return {
        "date": days[-1], "members": result, "active_members": sum(m["active"] for m in result),
        "purchases": sum(m["visits"] for m in result), "eligible": sum(m["can_notify"] for m in result),
        "overall": repeat("visits"), "last_30": repeat("visits_30"),
        "coupon": fraction(sum(m["returned_after_coupon"] for m in result), sum(m["redeemed"] > 0 for m in result)),
        "trend": [{"date": day, "visitors": len(a), "returning": len(b)} for day, (a, b) in daily.items()]
    }


@app.get("/api/dashboard", dependencies=staff)
def dashboard():
    with database(write=True) as db:
        today = now().date()
        birthday_coupons(db, today)
        return dict(dashboard_data(db, today), order17_live=live_stats(db))




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8021)

