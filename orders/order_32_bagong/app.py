import asyncio
import base64
import hashlib
import json
import re
import sys
import time
import unicodedata
import uuid
from pathlib import Path

import uvicorn
import httpx
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "shared"))
from sagi_db import connect_db, init_db, log_audit, now_iso, register_file_asset, sync_directory_files
try:
    from llm_client import async_chat_completion, get_llm_config
    MODEL = get_llm_config()["model"]
except (ImportError, OSError, KeyError):
    async_chat_completion = None
    MODEL = "offline"

app = FastAPI()
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
KB = json.loads((ROOT / "knowledge_base.json").read_text(encoding="utf-8-sig"))
INDEX = {k["id"]: k for k in KB}
tickets = {}
SQLITE_DB = ROOT / "data" / "bagong.db"
ORDER_CODE = "#32"

BAGONG_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS chat_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'foreign',
    lang TEXT NOT NULL DEFAULT 'zh',
    mode TEXT NOT NULL DEFAULT 'local',
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    matched_ids_json TEXT NOT NULL DEFAULT '[]',
    citations_json TEXT NOT NULL DEFAULT '[]',
    unknown_history INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS concierge_tickets (
    ticket_id TEXT PRIMARY KEY,
    lang TEXT NOT NULL DEFAULT 'zh',
    urgency TEXT NOT NULL DEFAULT 'normal',
    summary TEXT NOT NULL,
    history_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'queued',
    created_epoch REAL NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chat_logs_time ON chat_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_tickets_epoch ON concierge_tickets(created_epoch DESC);
"""


def _log_privacy_blocked(endpoint: str) -> None:
    """Strictly anonymous privacy-interception counter; NEVER stores raw sensitive text."""
    log_audit(
        SQLITE_DB,
        order_code=ORDER_CODE,
        event_type="privacy_blocked",
        summary=f"隐私漏斗拦截敏感证件请求（/{endpoint}，原文零留存）",
        payload={"endpoint": endpoint, "reason": "privacy_id_redline", "raw_stored": False},
    )


def _record_chat_log(
    role: str,
    lang: str,
    mode: str,
    q: str,
    answer: str,
    matched_ids: list[str],
    citations: list[str],
    unknown_history: bool,
) -> None:
    # Belt-and-suspenders privacy redline check before any DB write.
    if detect_sensitive_id(q) or detect_sensitive_id(answer):
        _log_privacy_blocked("chat_guard")
        return
    with connect_db(SQLITE_DB) as conn:
        conn.execute(
            """
            INSERT INTO chat_logs (
                created_at, role, lang, mode, question, answer,
                matched_ids_json, citations_json, unknown_history
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now_iso(),
                role,
                lang,
                mode,
                q,
                answer,
                json.dumps(matched_ids, ensure_ascii=False),
                json.dumps(citations, ensure_ascii=False),
                1 if unknown_history else 0,
            ),
        )


def _save_ticket_to_db(t: dict, created_epoch: float) -> None:
    ts = now_iso()
    with connect_db(SQLITE_DB) as conn:
        conn.execute(
            """
            INSERT INTO concierge_tickets (
                ticket_id, lang, urgency, summary, history_json,
                status, created_epoch, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ticket_id) DO UPDATE SET
                status=excluded.status,
                updated_at=excluded.updated_at
            """,
            (
                t["ticket_id"],
                t["lang"],
                t["urgency"],
                t["summary"],
                json.dumps(t["history"], ensure_ascii=False),
                "queued",
                created_epoch,
                ts,
                ts,
            ),
        )


def _update_ticket_status_db(ticket_id: str, new_status: str) -> None:
    with connect_db(SQLITE_DB) as conn:
        conn.execute(
            "UPDATE concierge_tickets SET status = ?, updated_at = ? WHERE ticket_id = ? AND status != ?",
            (new_status, now_iso(), ticket_id, new_status),
        )


def _bootstrap_sqlite() -> None:
    init_db(SQLITE_DB, BAGONG_SCHEMA_SQL)
    with connect_db(SQLITE_DB) as conn:
        rows = conn.execute(
            """
            SELECT ticket_id, lang, urgency, summary, history_json, created_epoch
            FROM concierge_tickets ORDER BY created_epoch ASC LIMIT 200
            """
        ).fetchall()
    now_epoch = time.time()
    now_mono = time.monotonic()
    for row in rows:
        try:
            age = max(0.0, now_epoch - float(row["created_epoch"]))
            tickets[row["ticket_id"]] = dict(
                ticket_id=row["ticket_id"],
                lang=row["lang"],
                urgency=row["urgency"],
                summary=row["summary"],
                history=json.loads(row["history_json"]),
                _created=now_mono - age,
            )
        except Exception:
            continue
    sync_directory_files(
        SQLITE_DB,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=[
            ("knowledge_base.json", "knowledge_base"),
            ("static", "static_asset"),
            ("data/tts_cache", "tts_cache"),
            ("screenshots", "screenshot"),
        ],
    )
    with connect_db(SQLITE_DB) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM audit_events WHERE order_code = ?", (ORDER_CODE,)).fetchone()[0]
    if cnt == 0:
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="db_bootstrap",
            summary=f"初始化巴公房子 SQLite 数据库并索引知识库、立绘及 Ethan TTS 缓存（恢复工单 {len(tickets)} 条）",
            payload={"kb_count": len(KB), "restored_tickets": len(tickets), "tts_voice": "Ethan"},
        )


_bootstrap_sqlite()
PRIVACY = ("请勿输入身份证号、护照号等证件信息。请到 1F 大堂前台现场出示原件。\n"
           "Please do not share ID or passport numbers. Show the original at the 1F front desk.")
UNKNOWN = dict(zh="暂无确切资料。现有史料无法证实这一说法。",
               en="No verified historical record is currently available in our knowledge base for this claim.")
QUICK = [
    ("几点入住和退房？", "When can I check in and check out?"),
    ("如何连接 Wi-Fi？", "How do I connect to Wi-Fi?"),
    ("早餐有什么？", "What’s on the breakfast buffet?"),
    ("黎黄陂路怎么逛？", "What can I see on Lihuangpi Road?"),
    ("怎么去天河机场？", "How do I get to Tianhe Airport?"),
    ("巴公房子是谁建的？", "Who built Bagong House?"),
]


def detect_sensitive_id(text):
    s = unicodedata.normalize("NFKC", str(text)).lower()
    s = re.sub(r"[\u200b-\u200f\ufeff]", "", s)
    # Separate dates and service hours across words, while still joining spaced ID digits.
    s = s.replace("|", "")
    scan = re.sub(r"(?<![a-z0-9])(?:[01]\d|2[0-3]):[0-5]\d(?![a-z0-9])", "|", s)
    scan = re.sub(r"(?<![a-z0-9])(?:18|19|20)\d{2}(?=\s*年|\s*[/、和与至到–-]\s*(?:18|19|20)\d{2}(?!\d))", "|", scan)
    scan = re.sub(r"分钟|号线|[。！？；]", "|", scan)
    compact = re.sub(r"[^a-z0-9|]", "", scan)
    if re.search(r"\d{7,}|[egpsdhmwtckl][a-z]?\d{6,}|[a-z]{1,3}\d{5,}[a-z]\d", compact):
        return True
    if re.search(r"护照|证件|身份证|通行证|台胞|港澳|回乡证|居住证|passport|identity|\bid(?:\s*(?:no|number|card)|\b)|permit\b", s):
        if re.search(r"\d", re.sub(r"\b1f\b|1f(?=[^a-z0-9])", "", s)):
            return True
        if re.search(r"(?:护照号|证件号|passport number|id number)\s*[:：是]?\s*[a-z]{6,}", s):
            return True
    return bool(re.search(r"(?<![a-z0-9])(?=[a-z0-9]{7,14}(?![a-z0-9]))(?:[a-z]*\d){4,}[a-z0-9]*(?![a-z0-9])", s))


def fields(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from fields(item)
    elif isinstance(value, list):
        for item in value:
            yield from fields(item)
    else:
        yield str(value)


async def intake(request, *, narration=False):
    try:
        raw = await request.body()
        if len(raw) > 65536:
            raise HTTPException(413)
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError
        checked = data.copy()
        if checked.get("role") in ("lady1910", "gent1910"):
            del checked["role"]
        if any(detect_sensitive_id(v) for v in fields(checked)):
            return None
        return data
    except (ValueError, RecursionError):
        raise HTTPException(400, "Invalid JSON") from None


def blocked():
    return JSONResponse(dict(blocked=True, reason="privacy_id_redline", answer=PRIVACY, message=PRIVACY,
                             sources=[], mode="blocked"), headers={"Cache-Control": "no-store"})


def language(q, pref):
    if pref in ("zh", "en"):
        return pref
    return "zh" if 3 * len(re.findall("[\u3400-\u9fff]", q)) >= len(re.findall("[A-Za-z]", q)) else "en"


def question(d):
    for key in ("message", "question", "query", "text", "summary", "issue", "problem"):
        if isinstance(d.get(key), str) and d[key].strip():
            return d[key].strip()
    return ""


def normalize(q):
    return re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", q).lower()).strip()


def score(q, k):
    zh = sum(len(w) * 2 for w in k["keywords_zh"] if w in q)
    en = sum(len(w) for w in k["keywords_en"]
             if re.search(r"\b" + re.escape(normalize(w)) + r"s?\b", q))
    return zh + en


BAGONG_CORPUS = """
武汉市政府《巴公房子复活记》记载，1901 年始建、1910 年建成。汉口人称俄国茶商
J.K. Panoff（巴诺夫）为大巴公，弟弟齐诺·巴诺夫为小巴公。巴取自姓氏音译，
公是敬称，房子随主人得名。不要编造授衔、取名仪式或人物对白。
汉口曾是茶叶集散港，也是茶叶从水路转运北上的重要出发地，并非万里茶道唯一源头。
从江南茶区到汉口，再经蒙古、俄罗斯通往欧洲，茶商在汉口投资的公寓留下了商路的痕迹。
鄱阳街、洞庭街、兰陵路、黎黄陂路之间的三角地块上，大、小巴公两栋公寓各围天井。
近代古典复兴式，清水红砖、砖木结构、锐角转角、拱券与立柱。可引导观察拱窗、阳台铁艺，
别断言铸铁阳台等构件全为原物。清晨或傍晚站在街角对面人行道，让两翼在画面中央交汇，
略抬镜头留出屋顶，侧光适合拍砖纹。避开车道，不堵门、不拍住客。
最初为银行和洋行职员等提供高档公寓，后来多户人家在这里生活。修缮团队回访老住户，
记录老汉口日常。武汉市推动汉口历史风貌区保护，2020 年底项目开工，2021 年列为省级文保单位，
至 2024 年保护修缮、活化利用，武汉文旅集团旗下城市风貌公司运营的巴公邸酒店于当年
12 月开业。另有万里茶道展览馆，不承诺开放时段。
可逛黎黄陂路街头博物馆、咸安坊里巷，到江汉关看钟楼，去汉口江滩吹风，古德寺另安排一程。
武汉人叫吃早餐为过早。芝麻酱热干面趁热拌，三鲜豆皮外脆内糯，胡椒味糊汤粉配油条，
面窝边脆心软。街头小吃与酒店自助分开推荐，不编店名、距离、价格或供应承诺。
"""
UNVERIFIED = re.compile(
    r"密室|秘密|秘道|密道|暗道|宝藏|藏宝|地下|地道(?!的?(?:武汉|美食|小吃|过早|早餐|汉味|热干面|豆皮|面窝|糊汤粉|汉口|本地|湖北))|隧道|闹鬼|幽灵|鬼魂|暗杀|刺杀|间谍|总部|某某|独角兽|密谋|会晤|传闻|谣言|"
    r"lord imaginary|\ba\s*k\s*panoff|unicorn|secret|tunnel|treasure|chamber|underground|ghost|haunt|rumou?r|\bspy\b|espionage|assassina|bunker|murder|hidden passage|headquarters")
TOPICS = {
    "origin": r"巴公.{0,8}(叫|名|称|来历)|巴诺夫|1901|1910|panoff|why.*bagong|name.*bagong|这栋老楼",
    "brick": r"拍照|机位|留影|摄影|photo|camera|红砖|阳台|拱窗",
    "tea": r"茶道|茶港|茶商|tea (road|trade)",
    "people": r"老住户|老居民|老汉口生活|居民|residents",
    "reuse": r"修缮|活化|修复|restor",
}
FOOD = re.compile(r"过早|好吃|美食|小吃|面窝|糊汤粉|local food|street food|wuhan breakfast")


def retrieve(text):
    q = normalize(text)
    if UNVERIFIED.search(q) or re.search(r"曾住|曾在此|在此会面|buried|stayed at|met at", q):
        return None
    ranked = sorted(KB, key=lambda k: score(q, k), reverse=True)
    hits = [k["id"] for k in ranked if score(q, k)]
    if re.search(r"巴公房子|bagong house", q) and re.search(r"多少年|哪一年|谁盖|how old|funded|financed", q) and "origin" not in hits:
        hits.append("origin")
    if "street" in hits and len(hits) > 1 and not re.search("黎黄陂|lihuangpi|street museum", q):
        hits.remove("street")
    if re.search(r"used for originally|original purpose|originally used|原来是做什么|最初用途|以前是做什么", q):
        hits.append("people")
        q = re.sub(r"original purpose|原来是做什么|最初用途|以前是做什么", " ", q)
    if "metro" in hits:
        hits = [h for h in hits if h not in ("street", "shops")]
    if any(h in hits for h in ("air", "rail", "boat")):
        hits = [h for h in hits if h not in ("metro", "laundry", "shops")]
    if "late" in hits and "入住" not in q and "check in" not in q:
        hits = [h for h in hits if h != "stay"]
    for key, pattern in TOPICS.items():
        if re.search(pattern, q):
            hits.append(key)
    if FOOD.search(q):
        hits.append("food")
    return list(dict.fromkeys(hits))[:4]


@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")


TTS_DIR = ROOT / "data" / "tts_cache"
TTS_MODEL, VOICE = "qwen3-tts-flash", "Ethan"
tts_locks = [asyncio.Lock() for _ in range(16)]


def synthesize(text, lang, target):
    import openai_media_client as media

    if lang == "zh":
        result = media.generate_tts_bailian(text, model=TTS_MODEL, voice=VOICE,
                                            out_path=target, timeout=12)
        if not result["ok"]:
            raise RuntimeError("Speech unavailable")
        return
    # The shared helper hardcodes Chinese. Use its credentials and native URL
    # for English without changing the provider for other orders.
    cfg = media.get_bailian_config()
    if not cfg["api_key"]:
        raise RuntimeError("Speech unavailable")
    _, origin = media._split_bailian_urls(cfg["base_url"])
    with httpx.Client(timeout=12, trust_env=False) as client:
        response = client.post(
            origin + "/api/v1/services/aigc/multimodal-generation/generation",
            headers={"Authorization": "Bearer " + cfg["api_key"]},
            json={"model": TTS_MODEL, "input": {"text": text, "voice": VOICE,
                                                "language_type": "English"}})
        audio = response.raise_for_status().json()["output"]["audio"]
        if audio.get("url"):
            url = audio["url"].replace("http://", "https://", 1)
            content = client.get(url).raise_for_status().content
        else:
            content = base64.b64decode(audio["data"])
        target.write_bytes(content)


def cache_speech(text, lang, key):
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    temp = TTS_DIR / (uuid.uuid4().hex + ".part")
    try:
        synthesize(text, lang, temp)
        with temp.open("rb") as stream:
            head = stream.read(12)
        if head.startswith(b"RIFF") and head[8:] == b"WAVE":
            ext = ".wav"
        elif head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 255 and head[1] >= 224):
            ext = ".mp3"
        else:
            raise ValueError("Invalid audio")
        return temp.replace(TTS_DIR / (key + ext))
    finally:
        temp.unlink(missing_ok=True)


@app.post("/api/concierge/tts")
@app.post("/api/tts")
async def speech(request: Request):
    data = await intake(request, narration=True)
    if data is None:
        _log_privacy_blocked("tts")
        return blocked()
    text, lang = data.get("text"), data.get("lang")
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 600 or lang not in ("zh", "en"):
        raise HTTPException(400, "Expected 1–600 characters and zh/en")
    text = text.strip()
    key = hashlib.sha256(json.dumps([TTS_MODEL, VOICE, lang, text]).encode()).hexdigest()
    async with tts_locks[int(key[0], 16)]:
        try:
            path = next((p for p in (TTS_DIR / (key + ext) for ext in (".wav", ".mp3"))
                         if p.is_file()), None)
            hit = path is not None
            if not hit:
                path = await asyncio.to_thread(cache_speech, text, lang, key)
                register_file_asset(
                    SQLITE_DB,
                    order_code=ORDER_CODE,
                    file_path=path,
                    base_dir=ROOT,
                    category="tts_cache",
                    meta={"model": TTS_MODEL, "voice": VOICE, "lang": lang},
                )
            return FileResponse(path, media_type="audio/wav" if path.suffix == ".wav" else "audio/mpeg",
                                headers={"X-TTS-Cache": "HIT" if hit else "MISS", "Cache-Control": "no-store"})
        except Exception:
            return JSONResponse({"ok": False, "fallback": "text"}, headers={"Cache-Control": "no-store"})


@app.get("/api/health")
def health():
    return dict(status="ok", port=8032, kb_count=len(KB), llm_model=MODEL, privacy_redline="enabled")


@app.get("/api/kb")
def knowledge():
    categories = {k["category"]: [] for k in KB}
    sources = {}
    for k in KB:
        categories[k["category"]].append(k)
        for s in k["sources"]:
            sources[s["url"]] = s
    return dict(categories=categories, sources=list(sources.values()), kb_count=len(KB),
                stats={c: len(v) for c, v in categories.items()})


@app.get("/api/quick-questions")
def quick():
    return [dict(zh=z, en=e, category=c) for (z, e), c in zip(QUICK, knowledge()["categories"])]


SALUTATIONS = {"lady1910": ("小姐", "Miss"), "gent1910": ("少爷", "Sir"),
               "student": ("同学", "student guest"), "foreign": ("贵宾", "Guest")}


def recent(history):
    if not isinstance(history, list):
        return []
    messages = []
    for m in history:
        if isinstance(m, str):
            m = dict(role="user", content=m)
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str):
            messages.append(dict(role=m["role"], content=m["content"][:600]))
    starts = [i for i, message in enumerate(messages) if message["role"] == "user"]
    return messages[starts[-4]:][-8:] if len(starts) >= 4 else messages[-8:]


async def concierge(q, lang, role, history, items, local, scene=""):
    role = role if str(role) in SALUTATIONS else "foreign"
    name = SALUTATIONS[role][lang == "en"]
    # Sanitize booking/guest name patterns before sending to LLM.
    fixed = items and not any(k["is_history"] for k in items) and not FOOD.search(normalize(q)) and not re.search(
        r"推荐|聊聊|建议|安排一下|故事|好吃|吃什么|地道的|适合|带我|怎么逛|想去|散步|拍照|那边|刚才|上面|接着|路线|怎么走|多久|哪个|值得|recommend|suggest|story|plan a|what else|how about|walk around|itinerary|route|how to get", q, re.I)
    scene_hint = f"\n访客当前正在漫游的位置：{scene}。" if scene else ""
    instructions = f"""你是武汉汉口「巴公房子（建于1901–1910年）」的专属男礼宾管家。当前回复语言：{lang}；访客角色：{role}（请自然称呼为「{name}」）。{scene_hint}
请用自然、温暖、有老汉口人文气息的视觉小说剧场对话口吻，**只针对访客最新提出的这一条问题**直接作答（严禁跑题复述上一轮别的景点！）：
1. 若下方给出【知识库核心事实】，请务必准确保留其中的关键时间、楼层、步行分钟数、地铁线路与规则，并结合画面场景做贴心延伸建议（中文 70–170 字，英文 45–105 词）。
2. 历史与人文问题严格依据下方史料回答，绝不编造野史或未证实的传说；无史料依据则坦诚说明暂无确切资料。
3. 严禁索取身份证号、护照号等证件信息；只输出纯口语自然段，不要输出 Markdown 标记、网址链接或编号列表。
【巴公房子与汉口周边史料】
{BAGONG_CORPUS}
【本次检索到的知识库核心事实】
{local or "（当前为开放式周边/历史/行程交流，请结合上方巴公房子与老汉口史料自然回应）"}"""
    q_for_llm = " / ".join(k["title_"+lang] for k in items) if fixed else re.sub(r"\bfor\s+[a-zA-Z0-9_-]{2,24}\b", "", q, flags=re.I).strip()
    # Keep at most last 2 turns of history so DeepSeek stays laser-focused on the new question
    messages = [dict(role="system", content=instructions), *history[-4:], dict(role="user", content=q_for_llm or q)]
    result = await asyncio.wait_for(async_chat_completion(messages, timeout=16, max_tokens=600), 18)
    answer = result["content"].strip()
    if not answer or len(answer) > 620 or detect_sensitive_id(answer) or re.search(r"https?://", answer):
        raise ValueError("Invalid narration")
    if fixed:
        # Preserve critical numeric/time operational facts (e.g. 07:00, 10:00, 14:00, 12:00, 220V) against hallucination
        must_keep = set(re.findall(r"\b\d{1,2}:\d{2}\b|\b\d{3}V\b", local))
        if must_keep and not all(tok in answer for tok in must_keep):
            raise ValueError("Service facts changed")
    return answer


@app.post("/api/chat")
async def chat(request: Request):
    d = await intake(request)
    if d is None:
        _log_privacy_blocked("chat")
        return blocked()
    q = question(d)
    if not q:
        raise HTTPException(400, "Missing question")
    lang = language(q, d.get("lang", "auto"))
    role_val = str(d.get("role")) if str(d.get("role")) in SALUTATIONS else "foreign"
    scene_val = str(d.get("scene") or "")[:60]
    ids = retrieve(q)
    items = [INDEX[i] for i in ids or []]
    sources = {s["url"]: s for k in items for s in k["sources"]}
    history = recent(d.get("history"))
    mode = "local"
    if ids is None:
        answer, mode = UNKNOWN[lang], "unknown_history"
    else:
        answer = "\n\n".join(k["answer_"+lang] for k in items)
        if d.get("use_llm", True) is True and async_chat_completion:
            try:
                answer = await concierge(q, lang, d.get("role"), history, items, answer, scene=scene_val)
                mode = "rag"
                for key, pattern in TOPICS.items():
                    if re.search(pattern, normalize(answer)):
                        for source in INDEX[key]["sources"]:
                            sources[source["url"]] = source
            except Exception:
                mode = "fallback"
        if not answer:
            answer = "这项信息请向 1F 前台确认。" if lang == "zh" else "Our front desk on 1F can help you confirm that."
            if mode == "local":
                mode = "unmatched"
    citations = [s[lang] for s in sources.values()]
    _record_chat_log(role_val, lang, mode, q, answer, ids or [], citations, ids is None)
    # Infer best visual-novel stage backdrop from question & matched knowledge IDs
    q_low = normalize(q)
    id_set = set(ids or [])
    if re.search(r"江滩|长江|落日|江风|轮渡|river beach|yangtze", q_low) or "river" in id_set:
        suggested_scene = "jiangtan"
    elif re.search(r"黎黄陂|街头博物馆|咸安坊|咖啡|老洋房|拍照|机位|lihuangpi|street museum", q_low) or "street" in id_set or "brick" in id_set:
        suggested_scene = "lihuangpi"
    elif re.search(r"地铁|天河|机场|武汉站|高铁|江汉路|江汉关|大智路|三阳路|metro|airport|rail|jianghan", q_low) or bool(id_set & {"metro", "air", "rail", "boat", "shops"}):
        suggested_scene = "jianghan"
    elif re.search(r"早餐|过早|热干面|豆皮|面窝|糊汤粉|餐厅|吃什么|美食|小吃|breakfast|food|noodle", q_low) or bool(id_set & {"breakfast", "food"}):
        suggested_scene = "breakfast"
    elif re.search(r"茶道|茶商|巴诺夫|建的|兴建|建成|1901|1910|历史|来历|老住户|修缮|活化|文保|展馆|tea|panoff|built|history|origin", q_low) or bool(id_set & {"origin", "tea", "people", "reuse"}):
        suggested_scene = "tea"
    elif re.search(r"入住|退房|大堂|前台|行李|wi-?fi|插座|电压|洗衣|健身|check.?in|check.?out|luggage|lobby", q_low) or bool(id_set & {"stay", "late", "luggage", "wifi", "plug", "laundry"}):
        suggested_scene = "lobby"
    else:
        suggested_scene = ""
    return dict(answer=answer, lang=lang, mode=mode, llm_model=MODEL, blocked=False, matched_ids=ids or [],
                sources=list(sources.values()), citations=citations, suggested_scene=suggested_scene,
                unknown_history=ids is None, is_history=bool(sources) or ids is None)


def status(t):
    elapsed = time.monotonic() - t["_created"]
    position = max(0, 2 - int(elapsed // 60))
    eta = "2–3" if position == 2 else "1–2" if position else "0"
    return {**{k: v for k, v in t.items() if not k.startswith("_")}, "queue_position": position,
            "status": "queued" if position else "assigned", "estimated_wait_minutes": eta,
            "phone": "+86-27-8288-XXXX (占位 / Placeholder)", "location": "1F 大堂礼宾台 / Lobby concierge",
            "simulated": True, "blocked": False}


@app.post("/api/handoff")
async def handoff(request: Request):
    d = await intake(request)
    if d is None:
        _log_privacy_blocked("handoff")
        return blocked()
    history = d.get("history", d.get("messages", d.get("context", [])))
    questions = [m if isinstance(m, str) else m.get("content") or question(m)
                 for m in (history if isinstance(history, list) else [history])
                 if isinstance(m, str) or isinstance(m, dict) and m.get("role", "user") == "user"]
    questions = [q for q in questions + [question(d)] if isinstance(q, str) and q.strip()]
    lang = language(questions[-1] if questions else "", d.get("lang"))
    general = "请前台联系住客确认需求" if lang == "zh" else "Please contact the guest for details"
    recent = []
    for q in questions[-4:]:
        ids = retrieve(q)
        topic = " / ".join(INDEX[i]["title_"+lang] for i in ids or []) or general
        reply = " ".join(INDEX[i]["answer_"+lang] for i in ids or []) or (UNKNOWN[lang] if ids is None else general)
        recent.extend([dict(role="user", content=topic), dict(role="assistant", content=reply)])
    tid = "BG-" + uuid.uuid4().hex[:12].upper()
    t = dict(ticket_id=tid, lang=lang, urgency="urgent" if d.get("urgency") in ("urgent", "high") else "normal",
             summary=recent[-2]["content"] if recent else general, history=recent, _created=time.monotonic())
    if len(tickets) >= 200:
        tickets.pop(next(iter(tickets)))
    tickets[tid] = t
    _save_ticket_to_db(t, time.time())
    log_audit(
        SQLITE_DB,
        order_code=ORDER_CODE,
        event_type="ticket_created",
        summary=f"1F 前台礼宾工单落盘：{tid}（{t['urgency']}/{lang}）",
        payload={"ticket_id": tid, "lang": lang, "urgency": t["urgency"]},
    )
    return status(t)


@app.get("/api/handoff")
async def queue():
    return {"tickets": [status(t) for t in tickets.values()]}


@app.get("/api/handoff/{ticket_id}")
async def lookup(ticket_id: str):
    if ticket_id not in tickets:
        raise HTTPException(404, "Ticket not found")
    res = status(tickets[ticket_id])
    if res["status"] == "assigned":
        _update_ticket_status_db(ticket_id, "assigned")
    return res




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8032)



