"""Single-process, local FastAPI workbench for order 20."""
from contextlib import asynccontextmanager
from pathlib import Path
from zipfile import BadZipFile

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.concurrency import run_in_threadpool
import uvicorn

from content import DEFAULT, scan, validate
from generate_assets import OUT, ARCHIVE, READ_LOCK, build, read_catalog, verify

STATIC = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app):
    if not (OUT/"catalog.json").exists():
        await run_in_threadpool(build)
    yield


app = FastAPI(title="陶仙居 · 品牌物料工作台", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST":
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail":"请从本机工作台提交"}, status_code=403)
        if int(request.headers.get("content-length", "0")) > 32768:
            return JSONResponse({"detail":"输入内容过长"}, status_code=413)
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Content-Security-Policy"] = ("default-src 'self'; object-src 'none'; base-uri 'self'; "
                                               "form-action 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
    res.headers["Cache-Control"] = "no-cache"
    return res


@app.get("/")
def home():
    return FileResponse(STATIC/"index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "status": "ok", "order": 20, "ready": (OUT/"catalog.json").is_file()}


def public_catalog(cat):
    arch = OUT/ARCHIVE
    if not arch.is_file():
        try:
            cat = build(DEFAULT, fresh=False)
        except Exception:
            pass
    return {**{k:cat[k] for k in ("version","settings","items","created")},
            "defaults":DEFAULT, "archive_size":arch.stat().st_size if arch.is_file() else 0}


@app.get("/api/catalog")
def catalog():
    with READ_LOCK:
        return public_catalog(read_catalog())


@app.post("/api/scan")
def inspect_text(payload: dict):
    reasons = scan(payload.get("text", ""))
    return {"ok": not reasons, "issues": reasons}


@app.post("/api/generate")
def regenerate(payload: dict):
    try:
        settings = validate(payload.get("settings", payload))
        cat = build(settings, fresh=False, expected_version=payload.get("version"))
        return public_catalog(cat)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, "写入失败，请关闭占用输出目录的程序后重试") from exc


@app.get("/api/compliance")
@app.get("/api/check")
@app.post("/api/check")
def compliance():
    with READ_LOCK:
        try:
            return verify()
        except (ValueError, KeyError, OSError, BadZipFile) as exc:
            return {"ok":False, "checks":[str(exc)], "images":0}
        except Exception:
            return {"ok":False, "checks":["文件解析失败，请重新生成物料"], "images":0}


@app.get("/api/download")
def download(version: str = ""):
    with READ_LOCK:
        if version and read_catalog()["version"] != version:
            raise HTTPException(409,"物料已更新，请刷新工作台")
        if not (OUT/ARCHIVE).is_file():
            raise HTTPException(404,"整套文件尚未就绪")
        return FileResponse(OUT/ARCHIVE, media_type="application/zip", filename=ARCHIVE)


@app.get("/outputs/{name:path}")
def asset(name: str, download: bool = False):
    with READ_LOCK:
        if name not in read_catalog()["files"]:
            raise HTTPException(404)
        path = (OUT/name).resolve()
        if not path.is_relative_to(OUT.resolve()) or not path.is_file():
            raise HTTPException(404)
        filename = None
        if download:
            filename = (path.parent.name+"_" if name.startswith("xiaohongshu/note_") else "") + path.name
        return FileResponse(path, filename=filename)




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8020)

# --- SQLite Persistence for #20 Noodle Posters ---
import json as _o20_json, sys as _o20_sys
_o20_root = str(Path(__file__).resolve().parent.parent.parent)
if _o20_root not in _o20_sys.path:
    _o20_sys.path.insert(0, _o20_root)
from shared.sagi_db import connect_db as _o20_conn, init_db as _o20_init, log_audit as _o20_audit, sync_directory_files as _o20_sync

O20_DB = Path(__file__).resolve().parent / "data" / "noodle_posters.db"
_o20_init(O20_DB, """
CREATE TABLE IF NOT EXISTS poster_catalog_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version TEXT NOT NULL,
    item_count INTEGER NOT NULL,
    settings_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
""")
if (OUT / "catalog.json").is_file():
    try:
        _cat = _o20_json.loads((OUT / "catalog.json").read_text("utf-8"))
        with _o20_conn(O20_DB) as _c:
            _cnt = _c.execute("SELECT COUNT(*) FROM poster_catalog_snapshots").fetchone()[0]
            if _cnt == 0:
                _c.execute(
                    "INSERT INTO poster_catalog_snapshots (version, item_count, settings_json, created_at) VALUES (?, ?, ?, ?)",
                    (str(_cat.get("version", "1.0")), len(_cat.get("items", [])), _o20_json.dumps(_cat.get("settings", {}), ensure_ascii=False), str(_cat.get("created", ""))),
                )
        _o20_sync(O20_DB, order_code="#20", directory=OUT, base_dir=Path(__file__).resolve().parent, category="poster_output")
        _o20_audit(O20_DB, order_code="#20", event_type="init_sync", summary="Initialized SQLite persistence for #20 brand posters")
    except Exception:
        pass
