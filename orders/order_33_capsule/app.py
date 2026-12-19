"""Order #33: Mark 印时间胶囊：写给十年后的自己 (Port 8033)."""

from __future__ import annotations

import base64
import os
import httpx
import json
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from capsule_engine import (
    INTERVIEW_STAGES,
    THEME_PALETTES,
    build_nfc_payload,
    generate_capsule_image_bytes,
    generate_companion_turn,
    generate_qr_png_bytes,
    hash_passcode,
    hash_token,
    now_iso,
    organize_faithful_letter,
    sanitize_base_url,
    slug_code,
    verify_passcode,
)

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
DATA_DIR = APP_DIR / "data"
CAPSULES_ASSET_DIR = DATA_DIR / "capsules"
DB_PATH = DATA_DIR / "capsules.db"

STATIC_DIR.mkdir(parents=True, exist_ok=True)
CAPSULES_ASSET_DIR.mkdir(parents=True, exist_ok=True)

# In-memory temporary draft store ONLY.
# Nothing enters SQLite or disk capsule storage until explicit "本人确认封存".
DRAFTS: dict[str, dict[str, Any]] = {}


def _db_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _db_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS capsules (
                capsule_id TEXT PRIMARY KEY,
                capsule_code TEXT NOT NULL,
                nickname TEXT NOT NULL,
                title TEXT NOT NULL,
                letter_body TEXT NOT NULL,
                faithful_anchors_json TEXT NOT NULL,
                mood_keywords_json TEXT NOT NULL,
                theme TEXT NOT NULL,
                passcode_salt TEXT NOT NULL,
                passcode_hash TEXT NOT NULL,
                owner_token_hash TEXT NOT NULL,
                is_public INTEGER NOT NULL DEFAULT 0,
                public_consent INTEGER NOT NULL DEFAULT 0,
                public_consented_at TEXT,
                confirmed_seal INTEGER NOT NULL DEFAULT 1,
                sealed_at TEXT NOT NULL,
                sealed_date TEXT NOT NULL,
                unlock_year INTEGER NOT NULL,
                memorial_path TEXT NOT NULL
            )
            """
        )
        conn.commit()


init_db()

app = FastAPI(
    title="Mark 印时间胶囊：写给十年后的自己",
    version="1.0.0",
    description="Order #33 · 3分钟温和陪聊整理忠实信件 + AI纪念图 + Mark印NFC可写入页 + 隐私红线门禁",
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ---------- Pydantic Models ----------


class DraftStartRequest(BaseModel):
    nickname: str = Field(default="我", max_length=24)
    preferred_theme: str = Field(default="starlight")


class ChatTurnRequest(BaseModel):
    mood: str = Field(default="", max_length=40)
    message: str = Field(..., min_length=1, max_length=1200)
    elapsed_seconds: int = Field(default=0, ge=0, le=600)


class OrganizeLetterRequest(BaseModel):
    mood: str | None = Field(None, max_length=40)
    current_body: str | None = Field(None, max_length=5000)
    current_title: str | None = Field(None, max_length=40)
    nickname: str | None = Field(default=None, max_length=24)
    preferred_theme: str | None = Field(default=None)


class UpdateDraftLetterRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=40)
    letter_body: str = Field(..., min_length=5, max_length=5000)
    theme: str = Field(default="starlight")
    nickname: str | None = Field(default=None, max_length=24)


class SealCapsuleRequest(BaseModel):
    draft_id: str = Field(..., min_length=4)
    confirmed_seal: bool = Field(default=False)
    passcode: str = Field(default="", max_length=32)
    title: str | None = Field(default=None, max_length=40)
    letter_body: str | None = Field(default=None, max_length=5000)
    theme: str | None = Field(default=None)


class UnlockRequest(BaseModel):
    passcode: str = Field(..., min_length=1, max_length=32)


class VisibilityRequest(BaseModel):
    is_public: bool
    secondary_consent: bool = Field(default=False)
    consent_phrase: str = Field(default="")
    passcode: str | None = Field(default=None)


# ---------- Auth & Helpers ----------


def _get_capsule_row(capsule_id: str) -> sqlite3.Row:
    with _db_conn() as conn:
        row = conn.execute(
            "SELECT * FROM capsules WHERE capsule_id = ?", (capsule_id,)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="未找到该时间胶囊（未确认封存的草稿不会保存）")
    return row


def _is_owner_authorized(
    row: sqlite3.Row,
    passcode: str | None = None,
    owner_token: str | None = None,
) -> bool:
    if owner_token and secrets.compare_digest(hash_token(owner_token), row["owner_token_hash"]):
        return True
    if passcode and verify_passcode(passcode, row["passcode_salt"], row["passcode_hash"]):
        return True
    return False


def _can_read_capsule(
    row: sqlite3.Row,
    passcode: str | None = None,
    owner_token: str | None = None,
) -> tuple[bool, bool]:
    """Return (can_read, is_owner)."""
    is_owner = _is_owner_authorized(row, passcode=passcode, owner_token=owner_token)
    if is_owner:
        return True, True
    if int(row["is_public"]) == 1 and int(row["public_consent"]) == 1:
        return True, False
    return False, False


def _public_base_url(request: Request) -> str:
    return sanitize_base_url(str(request.base_url))


def _serialize_capsule(
    row: sqlite3.Row,
    base_url: str,
    is_owner: bool,
    passcode: str | None = None,
    owner_token: str | None = None,
) -> dict[str, Any]:
    capsule_id = row["capsule_id"]
    is_public = bool(int(row["is_public"]) == 1 and int(row["public_consent"]) == 1)
    nfc_url = f"{base_url}/nfc/{capsule_id}"
    query_suffix = ""
    if owner_token:
        query_suffix = f"?token={owner_token}"
    elif passcode:
        query_suffix = f"?passcode={passcode}"

    nfc_payload = build_nfc_payload(
        capsule_id=capsule_id,
        capsule_code=row["capsule_code"],
        nfc_url=nfc_url,
        sealed_date=row["sealed_date"],
        unlock_year=int(row["unlock_year"]),
        is_public=is_public,
    )
    return {
        "capsule_id": capsule_id,
        "capsule_code": row["capsule_code"],
        "nickname": row["nickname"],
        "title": row["title"],
        "letter_body": row["letter_body"],
        "faithful_anchors": json.loads(row["faithful_anchors_json"]),
        "mood_keywords": json.loads(row["mood_keywords_json"]),
        "theme": row["theme"],
        "theme_name": THEME_PALETTES.get(row["theme"], THEME_PALETTES["starlight"])["name"],
        "is_public": is_public,
        "visibility": "public" if is_public else "private",
        "public_consent": bool(row["public_consent"]),
        "public_consented_at": row["public_consented_at"],
        "confirmed_seal": bool(row["confirmed_seal"]),
        "sealed_at": row["sealed_at"],
        "sealed_date": row["sealed_date"],
        "unlock_year": int(row["unlock_year"]),
        "is_owner": is_owner,
        "nfc_url": nfc_url,
        "qr_url": f"{base_url}/api/capsules/{capsule_id}/qr.png",
        "memorial_image_url": f"{base_url}/api/capsules/{capsule_id}/memorial.png{query_suffix}",
        "memorial_ai_label": "AI 生成示意",
        "nfc_payload": nfc_payload,
    }


def _render_draft_preview_png(draft: dict[str, Any]) -> None:
    png_bytes = generate_capsule_image_bytes(
        title=draft["title"] or "写给十年后的自己",
        letter_body=draft["letter_body"] or "（正在记录此刻真实心境）",
        mood_keywords=draft.get("mood_keywords") or ["真实心境", "十年之约"],
        theme=draft.get("theme", "starlight"),
        capsule_code=draft["draft_code"],
        sealed_date=datetime.now().strftime("%Y.%m.%d"),
        unlock_year=datetime.now().year + 10,
    )
    draft["preview_png"] = png_bytes


# ---------- Routes ----------


@app.middleware("http")
async def prevent_draft_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


@app.post("/api/media/tts")
async def speak(req: SpeechRequest):
    # The shared media writer saves audio to disk. Keep drafts in RAM instead.
    key = os.getenv("DASHSCOPE_API_KEY")
    if not key:
        raise HTTPException(503, "请使用浏览器朗读")
    origin = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com").split("/compatible-mode")[0]
    try:
        async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
            result = await client.post(origin.rstrip("/") + "/api/v1/services/aigc/multimodal-generation/generation",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": os.getenv("DASHSCOPE_TTS_MODEL", "qwen3-tts-flash"),
                      "input": {"text": req.text, "voice": os.getenv("DASHSCOPE_TTS_VOICE", "Cherry"),
                                "language_type": "Chinese"}})
            result.raise_for_status()
            audio = result.json()["output"]["audio"]
            if audio.get("data"):
                data = base64.b64decode(audio["data"])
            else:
                url = httpx.URL(audio["url"])
                if not url.host or url.scheme not in ("http", "https"):
                    raise ValueError
                data = (await client.get(url.copy_with(scheme="https"))).raise_for_status().content
            return Response(data, media_type="audio/wav" if data.startswith(b"RIFF") else "audio/mpeg")
    except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError):
        raise HTTPException(503, "请使用浏览器朗读") from None


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "order_33_capsule",
        "title": "Mark 印时间胶囊：写给十年后的自己",
        "port": 8033,
        "timestamp": now_iso(),
    }


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/nfc/{capsule_id}", response_class=HTMLResponse)
async def nfc_page(capsule_id: str) -> str:
    return (STATIC_DIR / "nfc.html").read_text(encoding="utf-8")


@app.get("/api/themes")
async def list_themes() -> list[dict[str, Any]]:
    return [
        {"id": key, "name": val["name"], "dark": val["dark"]}
        for key, val in THEME_PALETTES.items()
    ]


@app.post("/api/drafts/start")
async def start_draft(req: DraftStartRequest) -> dict[str, Any]:
    draft_id = "drf_" + secrets.token_hex(8)
    theme = req.preferred_theme if req.preferred_theme in THEME_PALETTES else "starlight"
    first_stage = INTERVIEW_STAGES[0]
    greeting = (
        f"你好呀{'' if req.nickname in ('', '我') else '，' + req.nickname}。"
        "接下来的 3 分钟里，我们只做几轮轻松的小聊天，帮你把此刻真实的心情留给十年后的自己。\n\n"
        f"{first_stage['question']}"
    )
    draft = {
        "draft_id": draft_id,
        "draft_code": slug_code(draft_id),
        "nickname": (req.nickname or "我").strip() or "我",
        "theme": theme,
        "created_at": now_iso(),
        "history": [{"role": "assistant", "content": greeting}],
        "title": f"写给 {datetime.now().year + 10} 年的自己",
        "letter_body": "",
        "faithful_anchors": [],
        "mood_keywords": [],
        "preview_png": None,
        "persisted": False,
    }
    DRAFTS[draft_id] = draft
    return {
        "draft_id": draft_id,
        "persisted": False,
        "status": "draft_only",
        "round": 1,
        "total_rounds": len(INTERVIEW_STAGES),
        "stage_key": first_stage["key"],
        "stage_title": first_stage["title"],
        "reply": greeting,
        "chips": first_stage["chips"],
        "duration_limit_seconds": 180,
        "ready_to_draft": False,
    }


@app.post("/api/drafts/{draft_id}/chat")
async def chat_in_draft(draft_id: str, req: ChatTurnRequest) -> dict[str, Any]:
    draft = DRAFTS.get(draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="草稿会话不存在或已封存")

    user_msg = req.message.strip()
    if not user_msg:
        raise HTTPException(status_code=400, detail="输入内容不能为空")

    turn_res = await generate_companion_turn(
        draft["history"],
        user_msg,
        elapsed_seconds=req.elapsed_seconds,
        mood=req.mood,
    )
    draft["mood"] = req.mood
    draft["title"] = turn_res["draft_preview"]["title"]
    draft["letter_body"] = turn_res["draft_preview"]["body"]
    draft["preview_png"] = None
    draft["history"].append({"role": "user", "content": user_msg})
    draft["history"].append({"role": "assistant", "content": turn_res["reply"]})

    user_turns_count = sum(1 for m in draft["history"] if m["role"] == "user")
    return {
        "draft_id": draft_id,
        "persisted": False,
        "status": "draft_only",
        "user_turns_count": user_turns_count,
        "total_rounds": len(INTERVIEW_STAGES),
        **turn_res,
    }


@app.post("/api/drafts/{draft_id}/organize")
async def organize_draft(draft_id: str, req: OrganizeLetterRequest | None = None) -> dict[str, Any]:
    draft = DRAFTS.get(draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="草稿会话不存在或已封存")

    if req and req.nickname:
        draft["nickname"] = req.nickname.strip() or draft["nickname"]
    if req and req.preferred_theme and req.preferred_theme in THEME_PALETTES:
        draft["theme"] = req.preferred_theme

    try:
        organized = await organize_faithful_letter(
            draft["history"],
            nickname=draft["nickname"],
            preferred_theme=draft["theme"],
            current_body=req.current_body if req else None,
            current_title=req.current_title if req else None,
            mood=(req and req.mood) or draft.get("mood", ""),
            edited=bool(req and req.current_body and req.current_body != draft["letter_body"]),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    draft["title"] = organized["title"]
    draft["letter_body"] = organized["letter_body"]
    draft["faithful_anchors"] = organized["faithful_anchors"]
    draft["mood_keywords"] = organized["mood_keywords"]
    draft["theme"] = organized["capsule_theme"]
    _render_draft_preview_png(draft)

    return {
        "draft_id": draft_id,
        "persisted": False,
        "status": "draft_only_not_saved",
        "title": draft["title"],
        "letter_body": draft["letter_body"],
        "faithful_anchors": draft["faithful_anchors"],
        "mood_keywords": draft["mood_keywords"],
        "theme": draft["theme"],
        "theme_name": THEME_PALETTES[draft["theme"]]["name"],
        "body": organized["body"],
        "raw_body": organized["raw_body"],
        "source": organized.get("source", "deepseek_1214"),
        "preview_image_url": f"/api/drafts/{draft_id}/preview.png?ts={int(datetime.now().timestamp())}",
        "ai_label": "AI 生成示意",
    }


@app.put("/api/drafts/{draft_id}/letter")
async def update_draft_letter(draft_id: str, req: UpdateDraftLetterRequest) -> dict[str, Any]:
    draft = DRAFTS.get(draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="草稿会话不存在或已封存")

    draft["title"] = req.title.strip()
    draft["letter_body"] = req.letter_body.strip()
    if req.theme in THEME_PALETTES:
        draft["theme"] = req.theme
    if req.nickname:
        draft["nickname"] = req.nickname.strip() or draft["nickname"]
    _render_draft_preview_png(draft)

    return {
        "draft_id": draft_id,
        "persisted": False,
        "status": "draft_updated_not_saved",
        "title": draft["title"],
        "letter_body": draft["letter_body"],
        "theme": draft["theme"],
        "preview_image_url": f"/api/drafts/{draft_id}/preview.png?ts={int(datetime.now().timestamp())}",
    }


@app.get("/api/drafts/{draft_id}/preview.png")
async def get_draft_preview_png(draft_id: str) -> Response:
    draft = DRAFTS.get(draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="草稿预览不存在")
    if not draft.get("preview_png"):
        _render_draft_preview_png(draft)
    return Response(content=draft["preview_png"], media_type="image/png")


@app.post("/api/capsules/seal")
async def seal_capsule(req: SealCapsuleRequest, request: Request) -> dict[str, Any]:
    """ONLY endpoint that persists a capsule. Requires confirmed_seal=True and owner passcode."""
    if not req.confirmed_seal:
        raise HTTPException(
            status_code=400,
            detail="必须由本人明确点击「本人确认封存」（confirmed_seal=true）才会保存，当前仅暂存草稿",
        )
    passcode = (req.passcode or "").strip()
    if len(passcode) < 4:
        raise HTTPException(
            status_code=400,
            detail="为保障「内容仅本人可见」，请设置至少 4 位私密访问口令",
        )

    draft = DRAFTS.get(req.draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="未找到待封存草稿，或该草稿已被封存")

    title = (req.title or draft.get("title") or "").strip() or f"写给 {datetime.now().year + 10} 年的自己"
    letter_body = (req.letter_body if req.letter_body is not None else draft.get("letter_body") or "").strip()
    if len(letter_body) < 5:
        raise HTTPException(status_code=400, detail="信件正文过短，请先整理或填写信件内容")

    theme = req.theme if (req.theme and req.theme in THEME_PALETTES) else draft.get("theme", "starlight")
    capsule_id = "cap_" + secrets.token_hex(8)
    capsule_code = slug_code(capsule_id)
    sealed_at = now_iso()
    sealed_date = datetime.now().strftime("%Y.%m.%d")
    unlock_year = datetime.now().year + 10

    salt, pass_hash = hash_passcode(passcode)
    owner_token = "own_" + secrets.token_urlsafe(24)
    owner_token_h = hash_token(owner_token)

    # Render final sealed memorial PNG with sealed capsule_code
    png_bytes = generate_capsule_image_bytes(
        title=title,
        letter_body=letter_body,
        mood_keywords=draft.get("mood_keywords") or ["真实心境", "十年之约"],
        theme=theme,
        capsule_code=capsule_code,
        sealed_date=sealed_date,
        unlock_year=unlock_year,
    )
    cap_folder = CAPSULES_ASSET_DIR / capsule_id
    cap_folder.mkdir(parents=True, exist_ok=True)
    memorial_path = cap_folder / "memorial.png"
    memorial_path.write_bytes(png_bytes)

    with _db_conn() as conn:
        conn.execute(
            """
            INSERT INTO capsules (
                capsule_id, capsule_code, nickname, title, letter_body,
                faithful_anchors_json, mood_keywords_json, theme,
                passcode_salt, passcode_hash, owner_token_hash,
                is_public, public_consent, public_consented_at,
                confirmed_seal, sealed_at, sealed_date, unlock_year, memorial_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, NULL, 1, ?, ?, ?, ?)
            """,
            (
                capsule_id,
                capsule_code,
                draft["nickname"],
                title,
                letter_body,
                json.dumps(letter_body.splitlines(), ensure_ascii=False),
                json.dumps(draft.get("mood_keywords", []), ensure_ascii=False),
                theme,
                salt,
                pass_hash,
                owner_token_h,
                sealed_at,
                sealed_date,
                unlock_year,
                str(memorial_path),
            ),
        )
        conn.commit()

    # Clear temporary draft after sealing
    DRAFTS.pop(req.draft_id, None)

    row = _get_capsule_row(capsule_id)
    base_url = _public_base_url(request)
    payload = _serialize_capsule(row, base_url, is_owner=True, owner_token=owner_token)
    payload["owner_token"] = owner_token
    payload["persisted"] = True
    payload["privacy_notice"] = "已安全封存！默认【仅本人可见】，公开分享开关已默认关闭。"
    return payload


@app.post("/api/capsules/{capsule_id}/unlock")
async def unlock_capsule(capsule_id: str, req: UnlockRequest, request: Request) -> dict[str, Any]:
    row = _get_capsule_row(capsule_id)
    if not verify_passcode(req.passcode.strip(), row["passcode_salt"], row["passcode_hash"]):
        raise HTTPException(status_code=403, detail="私密口令错误，无法解锁该时间胶囊")

    # Issue a fresh session owner_token and update hash so owner can stay authenticated
    new_token = "own_" + secrets.token_urlsafe(24)
    with _db_conn() as conn:
        conn.execute(
            "UPDATE capsules SET owner_token_hash = ? WHERE capsule_id = ?",
            (hash_token(new_token), capsule_id),
        )
        conn.commit()

    updated = _get_capsule_row(capsule_id)
    data = _serialize_capsule(updated, _public_base_url(request), is_owner=True, owner_token=new_token)
    data["owner_token"] = new_token
    return data


@app.get("/api/capsules/{capsule_id}")
async def get_capsule(
    capsule_id: str,
    request: Request,
    passcode: str | None = Query(default=None),
    token: str | None = Query(default=None),
    x_owner_token: str | None = Header(default=None),
    x_capsule_passcode: str | None = Header(default=None),
) -> Any:
    row = _get_capsule_row(capsule_id)
    effective_pass = passcode or x_capsule_passcode
    effective_token = token or x_owner_token
    allowed, is_owner = _can_read_capsule(row, passcode=effective_pass, owner_token=effective_token)
    if not allowed:
        return JSONResponse(
            status_code=403,
            content={
                "locked": True,
                "capsule_id": row["capsule_id"],
                "capsule_code": row["capsule_code"],
                "is_public": False,
                "visibility": "private",
                "sealed_date": row["sealed_date"],
                "unlock_year": int(row["unlock_year"]),
                "detail": "此时间胶囊默认「仅本人可见」，请输入本人封存口令后查看",
            },
        )
    return _serialize_capsule(
        row,
        _public_base_url(request),
        is_owner=is_owner,
        passcode=effective_pass,
        owner_token=effective_token,
    )


@app.get("/api/capsules/{capsule_id}/memorial.png")
async def get_capsule_memorial(
    capsule_id: str,
    passcode: str | None = Query(default=None),
    token: str | None = Query(default=None),
    x_owner_token: str | None = Header(default=None),
    x_capsule_passcode: str | None = Header(default=None),
) -> Response:
    row = _get_capsule_row(capsule_id)
    allowed, _ = _can_read_capsule(
        row,
        passcode=passcode or x_capsule_passcode,
        owner_token=token or x_owner_token,
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="私密胶囊配图仅本人可见")
    path = Path(row["memorial_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="纪念图不存在")
    return Response(content=path.read_bytes(), media_type="image/png")


@app.get("/api/capsules/{capsule_id}/qr.png")
async def get_capsule_qr(capsule_id: str, request: Request) -> Response:
    row = _get_capsule_row(capsule_id)
    nfc_url = f"{_public_base_url(request)}/nfc/{row['capsule_id']}"
    qr_bytes = generate_qr_png_bytes(nfc_url)
    return Response(content=qr_bytes, media_type="image/png")


@app.get("/api/capsules/{capsule_id}/nfc")
async def get_capsule_nfc(
    capsule_id: str,
    request: Request,
    passcode: str | None = Query(default=None),
    token: str | None = Query(default=None),
    x_owner_token: str | None = Header(default=None),
    x_capsule_passcode: str | None = Header(default=None),
) -> dict[str, Any]:
    row = _get_capsule_row(capsule_id)
    allowed, is_owner = _can_read_capsule(
        row,
        passcode=passcode or x_capsule_passcode,
        owner_token=token or x_owner_token,
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="该时间胶囊仅本人可见，请先验证私密口令")
    is_public = bool(int(row["is_public"]) == 1 and int(row["public_consent"]) == 1)
    nfc_url = f"{_public_base_url(request)}/nfc/{capsule_id}"
    return {
        "is_owner": is_owner,
        "is_public": is_public,
        **build_nfc_payload(
            capsule_id=capsule_id,
            capsule_code=row["capsule_code"],
            nfc_url=nfc_url,
            sealed_date=row["sealed_date"],
            unlock_year=int(row["unlock_year"]),
            is_public=is_public,
        ),
    }


@app.post("/api/capsules/{capsule_id}/visibility")
async def set_capsule_visibility(
    capsule_id: str,
    req: VisibilityRequest,
    request: Request,
    x_owner_token: str | None = Header(default=None),
    x_capsule_passcode: str | None = Header(default=None),
) -> dict[str, Any]:
    """Toggle public sharing. Turning ON strictly requires owner auth + secondary_consent=True."""
    row = _get_capsule_row(capsule_id)
    effective_pass = req.passcode or x_capsule_passcode
    if not _is_owner_authorized(row, passcode=effective_pass, owner_token=x_owner_token):
        raise HTTPException(status_code=403, detail="仅胶囊本人验证口令或凭证后可修改可见性")

    if req.is_public:
        if not req.secondary_consent:
            raise HTTPException(
                status_code=400,
                detail="红线拦截：公开分享必须由本人二次同意（secondary_consent=true）才可开启",
            )
        with _db_conn() as conn:
            conn.execute(
                """
                UPDATE capsules
                SET is_public = 1, public_consent = 1, public_consented_at = ?
                WHERE capsule_id = ?
                """,
                (now_iso(), capsule_id),
            )
            conn.commit()
    else:
        with _db_conn() as conn:
            conn.execute(
                """
                UPDATE capsules
                SET is_public = 0, public_consent = 0, public_consented_at = NULL
                WHERE capsule_id = ?
                """,
                (capsule_id,),
            )
            conn.commit()

    updated = _get_capsule_row(capsule_id)
    return _serialize_capsule(
        updated,
        _public_base_url(request),
        is_owner=True,
        passcode=effective_pass,
        owner_token=x_owner_token,
    )


@app.get("/api/public/capsules")
async def list_public_capsules(request: Request) -> list[dict[str, Any]]:
    """Community showcase: strictly returns ONLY capsules explicitly consented for public display."""
    with _db_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM capsules
            WHERE is_public = 1 AND public_consent = 1 AND confirmed_seal = 1
            ORDER BY sealed_at DESC
            LIMIT 20
            """
        ).fetchall()
    base_url = _public_base_url(request)
    return [
        {
            "capsule_id": r["capsule_id"],
            "capsule_code": r["capsule_code"],
            "nickname": r["nickname"],
            "title": r["title"],
            "excerpt": (r["letter_body"][:110] + "…") if len(r["letter_body"]) > 110 else r["letter_body"],
            "mood_keywords": json.loads(r["mood_keywords_json"]),
            "theme": r["theme"],
            "sealed_date": r["sealed_date"],
            "unlock_year": int(r["unlock_year"]),
            "nfc_url": f"{base_url}/nfc/{r['capsule_id']}",
            "memorial_image_url": f"{base_url}/api/capsules/{r['capsule_id']}/memorial.png",
        }
        for r in rows
    ]




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8033)
