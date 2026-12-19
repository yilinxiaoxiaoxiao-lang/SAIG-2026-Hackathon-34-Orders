"""SAIG Unified Command Portal (:8000)."""

from __future__ import annotations

import asyncio
import csv
import fnmatch
import io
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from starlette.background import BackgroundTask

ROOT_DIR = Path(__file__).resolve().parent.parent
PORTAL_DIR = Path(__file__).resolve().parent
PORTAL_ADMIN_DB = PORTAL_DIR / "data" / "portal_admin.db"
BACKUPS_DIR = ROOT_DIR / "backups"

app = FastAPI(title="SAIG 赛场总控门户", version="1.0.0")

sys.path.insert(0, str(ROOT_DIR))


class VoiceCORS(CORSMiddleware):
    async def __call__(self, scope, receive, send):
        if scope.get("path") in ("/api/media/stt", "/api/voice-polyfill.js"):
            return await super().__call__(scope, receive, send)
        return await self.app(scope, receive, send)


app.add_middleware(
    VoiceCORS, allow_origin_regex=r"http://(?:127\.0\.0\.1|localhost)(?::[0-9]+)?",
    allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
)


ORDERS: list[dict[str, Any]] = [
    {
        "id": "27",
        "code": "#27",
        "title": "物料清单和报价自动核算",
        "hall": "B厅",
        "mentor": "T05 蜂鸟创意",
        "tier": "A",
        "points": 80,
        "port": 8027,
        "dir": "orders/order_27_quote",
        "wave": "第一波 · 极速一血",
    },
    {
        "id": "29",
        "code": "#29",
        "title": "设计稿一键出印刷文件",
        "hall": "B厅",
        "mentor": "T05 蜂鸟创意",
        "tier": "B",
        "points": 60,
        "port": 8029,
        "dir": "orders/order_29_print",
        "wave": "第一波 · 极速一血",
    },
    {
        "id": "25",
        "code": "#25",
        "title": "AIGC 作品标识和版权自查工具",
        "hall": "B厅",
        "mentor": "T04 墨以文化",
        "tier": "C",
        "points": 40,
        "port": 8025,
        "dir": "orders/order_25_aigc_mark",
        "wave": "第一波 · 极速一血",
    },
    {
        "id": "32",
        "code": "#32",
        "title": "巴公房子中英文住客助手",
        "hall": "B厅",
        "mentor": "T06 数命SPU",
        "tier": "B",
        "points": 60,
        "port": 8032,
        "dir": "orders/order_32_bagong",
        "wave": "第一波 · 双语优势",
    },
    {
        "id": "34",
        "code": "#34",
        "title": "助残机器人咖啡厅远程上岗排班",
        "hall": "B厅",
        "mentor": "T06 数命SPU",
        "tier": "B",
        "points": 60,
        "port": 8034,
        "dir": "orders/order_34_cafe_shift",
        "wave": "第一波 · DeepSeek极速",
    },
    {
        "id": "33",
        "code": "#33",
        "title": "Mark 印时间胶囊：写给十年后的自己",
        "hall": "B厅",
        "mentor": "T06 数命SPU",
        "tier": "B",
        "points": 60,
        "port": 8033,
        "dir": "orders/order_33_capsule",
        "wave": "第一波 · DeepSeek极速",
    },
    {
        "id": "30",
        "code": "#30",
        "title": "OPC 市集摊主一句话开店",
        "hall": "B厅",
        "mentor": "T06 数命SPU",
        "tier": "A",
        "points": 80,
        "port": 8030,
        "dir": "orders/order_30_opc_shop",
        "wave": "第一波 · 6.3 Astra主力",
    },
    {
        "id": "31",
        "code": "#31",
        "title": "企业 AI 转型快速诊断",
        "hall": "B厅",
        "mentor": "T06 数命SPU",
        "tier": "A",
        "points": 80,
        "port": 8031,
        "dir": "orders/order_31_ai_diag",
        "wave": "第一波 · 6.3 Astra主力",
    },
    {
        "id": "10",
        "code": "#10",
        "title": "统一预警看板与人工复核闭环（9路实时探活+6路实图快检）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "A",
        "points": 80,
        "port": 8010,
        "dir": "orders/order_10_police_board",
        "wave": "T01 旗舰总枢 · 十端联动",
    },
    {
        "id": "11",
        "code": "#11",
        "title": "豚豚 A2A 互助协商引擎",
        "hall": "A厅",
        "mentor": "T02 武汉青年卡·豚豚",
        "tier": "S",
        "points": 100,
        "port": 8011,
        "path": "/?tab=11",
        "dir": "orders/order_11_16_tuntun/deliverables/order_11",
        "start_dir": "orders/order_11_16_tuntun",
        "wave": "第一波 · 武汉青年卡"
    },
    {
        "id": "12",
        "code": "#12",
        "title": "豚豚隐私边界与防套话护盾",
        "hall": "A厅",
        "mentor": "T02 武汉青年卡·豚豚",
        "tier": "A",
        "points": 80,
        "port": 8011,
        "path": "/?tab=12",
        "dir": "orders/order_11_16_tuntun/deliverables/order_12",
        "start_dir": "orders/order_11_16_tuntun",
        "wave": "第一波 · 武汉青年卡"
    },
    {
        "id": "13",
        "code": "#13",
        "title": "豚豚虚拟积分担保与复式账本",
        "hall": "A厅",
        "mentor": "T02 武汉青年卡·豚豚",
        "tier": "A",
        "points": 80,
        "port": 8011,
        "path": "/?tab=13",
        "dir": "orders/order_11_16_tuntun/deliverables/order_13",
        "start_dir": "orders/order_11_16_tuntun",
        "wave": "第一波 · 武汉青年卡"
    },
    {
        "id": "14",
        "code": "#14",
        "title": "互评与校园信用规则（反刷分）",
        "hall": "A厅",
        "mentor": "T02 武汉青年卡·豚豚",
        "tier": "B",
        "points": 60,
        "port": 8011,
        "path": "/?tab=14",
        "dir": "orders/order_11_16_tuntun/deliverables/order_14",
        "start_dir": "orders/order_11_16_tuntun",
        "wave": "第一波 · 武汉青年卡"
    },
    {
        "id": "15",
        "code": "#15",
        "title": "豚豚顺路多维需求匹配",
        "hall": "A厅",
        "mentor": "T02 武汉青年卡·豚豚",
        "tier": "B",
        "points": 60,
        "port": 8011,
        "path": "/?tab=15",
        "dir": "orders/order_11_16_tuntun/deliverables/order_15",
        "start_dir": "orders/order_11_16_tuntun",
        "wave": "第一波 · 武汉青年卡"
    },
    {
        "id": "16",
        "code": "#16",
        "title": "豚豚互助日记卡生成工坊",
        "hall": "A厅",
        "mentor": "T02 武汉青年卡·豚豚",
        "tier": "B",
        "points": 60,
        "port": 8011,
        "path": "/?tab=16",
        "dir": "orders/order_11_16_tuntun/deliverables/order_16",
        "start_dir": "orders/order_11_16_tuntun",
        "wave": "第一波 · 武汉青年卡"
    },
    {
        "id": "26",
        "code": "#26",
        "title": "活动布置方案智能体（Blender 3D 渲染）",
        "hall": "B厅",
        "mentor": "T05 蜂鸟创意",
        "tier": "S",
        "points": 100,
        "port": 8026,
        "dir": "orders/order_26_event_3d",
        "wave": "第二波 · 3D核武",
    },
    {
        "id": "22",
        "code": "#22",
        "title": "老街文创图案设计助手（3D样机+印刷稿）",
        "hall": "B厅",
        "mentor": "T04 墨以文化",
        "tier": "A",
        "points": 80,
        "port": 8022,
        "dir": "orders/order_22_cultural_merch",
        "wave": "第二波 · 3D文创",
    },
    {
        "id": "28",
        "code": "#28",
        "title": "施工进度和现场验收打卡",
        "hall": "B厅",
        "mentor": "T05 蜂鸟创意",
        "tier": "B",
        "points": 60,
        "port": 8028,
        "dir": "orders/order_28_site_checkin",
        "wave": "第二波 · DeepSeek极速",
    },
    {
        "id": "23",
        "code": "#23",
        "title": "江岸老街故事讲解智能体（10栋老建筑）",
        "hall": "B厅",
        "mentor": "T04 墨以文化",
        "tier": "B",
        "points": 60,
        "port": 8023,
        "dir": "orders/order_23_old_street_story",
        "wave": "第二波 · DeepSeek极速",
    },
    {
        "id": "24",
        "code": "#24",
        "title": "文化活动策划和报名助手",
        "hall": "B厅",
        "mentor": "T04 墨以文化",
        "tier": "B",
        "points": 60,
        "port": 8024,
        "dir": "orders/order_24_event_plan",
        "wave": "第二波 · Astra+文案精修",
    },
    {
        "id": "17",
        "code": "#17",
        "title": "扫码点单智能体（顾客+后厨+后台）",
        "hall": "A厅",
        "mentor": "T03 陶仙居炸酱面",
        "tier": "A",
        "points": 80,
        "port": 8017,
        "dir": "orders/order_17_noodle_order",
        "wave": "第三波 · T03全家桶",
    },
    {
        "id": "18",
        "code": "#18",
        "title": "店主语音记账和备料建议",
        "hall": "A厅",
        "mentor": "T03 陶仙居炸酱面",
        "tier": "B",
        "points": 60,
        "port": 8018,
        "dir": "orders/order_18_voice_ledger",
        "wave": "第三波 · T03全家桶",
    },
    {
        "id": "19",
        "code": "#19",
        "title": "外卖评价回复助手（50评分类+防泄露）",
        "hall": "A厅",
        "mentor": "T03 陶仙居炸酱面",
        "tier": "C",
        "points": 40,
        "port": 8019,
        "dir": "orders/order_19_review_reply",
        "wave": "第三波 · T03全家桶",
    },
    {
        "id": "20",
        "code": "#20",
        "title": "鱼籽炸酱面门店海报和图文（AI美食大片）",
        "hall": "A厅",
        "mentor": "T03 陶仙居炸酱面",
        "tier": "C",
        "points": 40,
        "port": 8020,
        "dir": "orders/order_20_noodle_posters",
        "wave": "第三波 · AI商业生图",
    },
    {
        "id": "21",
        "code": "#21",
        "title": "老顾客复购助手（一步入会/退订+复购率）",
        "hall": "A厅",
        "mentor": "T03 陶仙居炸酱面",
        "tier": "B",
        "points": 60,
        "port": 8021,
        "dir": "orders/order_21_loyalty",
        "wave": "第三波 · T03全家桶",
    },
    {
        "id": "01",
        "code": "#01",
        "title": "大客流风险识别与预警（YOLO11n 2×2切块+热力图）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "S",
        "points": 100,
        "port": 8001,
        "dir": "orders/order_01_crowd_risk",
        "wave": "T01 旗舰精修 · 本地ONNX",
    },
    {
        "id": "07",
        "code": "#07",
        "title": "人与物图片轨迹溯源（LAB+HSV无脸跨镜检索）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "S",
        "points": 100,
        "port": 8007,
        "dir": "orders/order_07_cross_cam_trace",
        "wave": "T01 旗舰精修 · 非生物特征",
    },
    {
        "id": "09",
        "code": "#09",
        "title": "用一句话查抓拍图片（32图汉口街景+口语近义词）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "A",
        "points": 80,
        "port": 8009,
        "dir": "orders/order_09_text_search_img",
        "wave": "T01 旗舰精修 · 零延迟极速",
    },
    {
        "id": "02",
        "code": "#02",
        "title": "车流统计与人车混行识别（YOLOv8s实景+局部放大）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "A",
        "points": 80,
        "port": 8002,
        "dir": "orders/order_02_traffic_flow",
        "wave": "T01 旗舰精修 · 本地ONNX",
    },
    {
        "id": "06",
        "code": "#06",
        "title": "疑似道具/刀具携带提示（YOLOv8s+3×局部放大）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "A",
        "points": 80,
        "port": 8006,
        "dir": "orders/order_06_knife_detect",
        "wave": "T01 旗舰精修 · 本地ONNX",
    },
    {
        "id": "03",
        "code": "#03",
        "title": "有人晕倒/跌倒识别（17点姿态骨架+10s时序防抖）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "A",
        "points": 80,
        "port": 8003,
        "dir": "orders/order_03_fall_detect",
        "wave": "T01 旗舰精修 · 本地ONNX",
    },
    {
        "id": "04",
        "code": "#04",
        "title": "激烈肢体冲突识别（双人姿态接触+骨架对照放大）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "A",
        "points": 80,
        "port": 8004,
        "dir": "orders/order_04_fight_detect",
        "wave": "T01 旗舰精修 · 本地ONNX",
    },
    {
        "id": "05",
        "code": "#05",
        "title": "异常聚集滞留识别（YOLO11n切块+白名单豁免）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "B",
        "points": 60,
        "port": 8005,
        "dir": "orders/order_05_gathering",
        "wave": "T01 旗舰精修 · 本地ONNX",
    },
    {
        "id": "08",
        "code": "#08",
        "title": "特殊装束与遮面提示（默认关闭+YOLOv8s+街拍排除）",
        "hall": "A厅",
        "mentor": "T01 公共安全视觉AI",
        "tier": "C",
        "points": 40,
        "port": 8008,
        "dir": "orders/order_08_mask_package",
        "wave": "T01 旗舰精修 · 默认关闭",
    },
]


def _get_listening_ports() -> set[int]:
    ports: set[int] = set()
    try:
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True,
            encoding="gbk",
            errors="ignore",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for line in out.splitlines():
            if "LISTENING" not in line:
                continue
            parts = line.split()
            if len(parts) >= 2 and ":" in parts[1]:
                try:
                    ports.add(int(parts[1].rsplit(":", 1)[1]))
                except ValueError:
                    pass
    except Exception:
        pass
    return ports


def _build_order_info(order: dict[str, Any], listening: set[int]) -> dict[str, Any]:
    order_path = ROOT_DIR / order["dir"]
    app_exists = (ROOT_DIR / order.get("start_dir", order["dir"]) / "app.py").exists()
    online = order["port"] in listening
    has_one_pager = (order_path / "ONE_PAGER.md").exists()
    has_demo_script = (order_path / "DEMO_SCRIPT_5MIN.md").exists()
    shots = list((order_path / "screenshots").glob("*.png")) if (order_path / "screenshots").exists() else []
    return {
        **order,
        "online": online,
        "ready_code": app_exists,
        "url": f"http://127.0.0.1:{order['port']}{order.get('path', '')}",
        "has_one_pager": has_one_pager,
        "has_demo_script": has_demo_script,
        "screenshots_count": len(shots),
    }


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return (PORTAL_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "saig-portal"}


@app.get("/api/projects")
@app.get("/api/orders")
async def list_orders() -> list[dict[str, Any]]:
    listening = _get_listening_ports()
    return [_build_order_info(o, listening) for o in ORDERS]


@app.get("/api/doc/{order_id}/{kind}", response_class=PlainTextResponse)
async def get_doc(order_id: str, kind: str) -> str:
    target = next((o for o in ORDERS if o["id"] == order_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Order not found")
    filename = "ONE_PAGER.md" if kind == "onepager" else "DEMO_SCRIPT_5MIN.md"
    path = ROOT_DIR / target["dir"] / filename
    if not path.exists():
        return f"文档尚未生成：{path}"
    return path.read_text(encoding="utf-8")


def _delivery_shot_dir(target: dict[str, Any]) -> Path:
    folder_name = Path(target["dir"]).name
    safe_folder = f"{target['code'].replace('#', 'Order_')}_{folder_name.replace('order_', '')}"
    delivery_dir = ROOT_DIR / "交付截图总库" / safe_folder
    if delivery_dir.is_dir() and any(delivery_dir.glob("*.png")):
        return delivery_dir
    return ROOT_DIR / target["dir"] / "screenshots"


@app.get("/api/screenshots/{order_id}")
async def list_screenshots(order_id: str) -> dict[str, Any]:
    target = next((o for o in ORDERS if o["id"] == order_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Order not found")
    sdir = _delivery_shot_dir(target)
    files = sorted(p.name for p in sdir.glob("*.png")) if sdir.is_dir() else []
    return {
        "order_id": order_id,
        "code": target["code"],
        "title": target["title"],
        "folder": str(sdir),
        "images": [{"name": fn, "url": f"/api/screenshot-file/{order_id}/{fn}"} for fn in files],
    }


@app.get("/api/screenshot-file/{order_id}/{filename}")
async def get_screenshot_file(order_id: str, filename: str) -> FileResponse:
    target = next((o for o in ORDERS if o["id"] == order_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Order not found")
    safe_name = Path(filename).name
    for base in (_delivery_shot_dir(target), ROOT_DIR / target["dir"] / "screenshots"):
        cand = base / safe_name
        if cand.is_file():
            return FileResponse(cand, media_type="image/png")
    raise HTTPException(status_code=404, detail="Screenshot not found")


@app.post("/api/open-screenshots/{order_id}")
async def open_screenshots_folder(order_id: str) -> dict[str, Any]:
    if order_id == "ALL":
        folder = ROOT_DIR / "交付截图总库"
        folder.mkdir(parents=True, exist_ok=True)
    else:
        target = next((o for o in ORDERS if o["id"] == order_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Order not found")
        folder = _delivery_shot_dir(target)
        folder.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["explorer.exe", str(folder)])
    return {"ok": True, "folder": str(folder)}


@app.post("/api/open-demo-inputs/{order_id}")
async def open_demo_inputs_folder(order_id: str) -> dict[str, Any]:
    target = next((o for o in ORDERS if o["id"] == order_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Order not found")
    order_root = ROOT_DIR / target["dir"]
    # Pick the richest ready-to-drag input/sample folder for this order
    candidates = [
        order_root / "demo_inputs",
        order_root / "sample_inputs",
        order_root / "sample_data",
        order_root / "market_corpus",
        order_root / "sample_images",
        order_root / "sample_deliverables",
        order_root / "sample_outputs",
        order_root / "sample_gallery",
        order_root / "sample_captures",
        order_root / "samples",
        order_root / "data",
        order_root,
    ]
    chosen = order_root
    for c in candidates:
        if c.is_dir() and any(c.iterdir()):
            chosen = c
            break
    chosen.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["explorer.exe", str(chosen)])
    return {"ok": True, "folder": str(chosen)}


_port_locks: dict[int, asyncio.Lock] = {}


@app.post("/api/start/{order_id}")
async def start_order(order_id: str) -> dict[str, Any]:
    target = next((o for o in ORDERS if o["id"] == order_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Order not found")
    async with _port_locks.setdefault(target["port"], asyncio.Lock()):
        return await _start_service(target)


async def _start_service(target: dict[str, Any]) -> dict[str, Any]:
    order_dir = ROOT_DIR / target.get("start_dir", target["dir"])
    app_py = order_dir / "app.py"
    if not app_py.exists():
        return {"ok": False, "message": "该订单代码尚在生成中，请稍候..."}
    # Check if already online
    if target["port"] in _get_listening_ports():
        return {"ok": True, "message": "服务已在线"}
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=str(order_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    for _ in range(12):
        await asyncio.sleep(0.35)
        if target["port"] in _get_listening_ports():
            return {"ok": True, "message": f"已在 :{target['port']} 启动成功"}
    return {"ok": False, "message": "进程已拉起，等待端口就绪，请 2 秒后刷新"}


@app.post("/api/start_all")
async def start_all() -> dict[str, Any]:
    started = []
    seen = set()
    for o in ORDERS:
        if o["port"] in seen:
            continue
        if (ROOT_DIR / o.get("start_dir", o["dir"]) / "app.py").exists():
            seen.add(o["port"])
            res = await start_order(o["id"])
            started.append({"id": o["id"], **res})
    return {"started": started}


@app.get("/api/tavily-status")
async def tavily_status() -> dict[str, Any]:
    sys.path.insert(0, str(ROOT_DIR))
    from shared.web_search_client import get_tavily_key

    return {"configured": bool(get_tavily_key())}


@app.get("/api/config/status")
async def config_status() -> dict[str, Any]:
    sys.path.insert(0, str(ROOT_DIR))
    from shared.openai_media_client import (
        get_active_media_provider,
        get_bailian_public_status,
        get_openai_public_status,
    )
    from shared.web_search_client import get_serpapi_key, get_tavily_key

    return {
        "active_media_provider": get_active_media_provider(),
        "tavily_configured": bool(get_tavily_key()),
        "serpapi_configured": bool(get_serpapi_key()),
        "bailian": get_bailian_public_status(),
        "openai": get_openai_public_status(),
    }


@app.post("/api/config/serpapi")
async def save_serpapi_config(payload: dict[str, Any]) -> dict[str, Any]:
    key = str(payload.get("api_key") or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="请粘贴有效的 SerpAPI Key")
    sys.path.insert(0, str(ROOT_DIR))
    from shared.openai_media_client import upsert_dotenv
    from shared.web_search_client import test_serpapi_connection

    upsert_dotenv({"SERPAPI_API_KEY": key})
    test = test_serpapi_connection()
    return {
        "ok": True,
        "test_ok": bool(test.get("ok")),
        "left": test.get("left", ""),
        "message": (
            f"SerpAPI（Google Lens 以图搜图）已保存并实测连通！剩余额度：{test.get('left', '可用')} 次，#25 已自动热切换为原图反查模式！"
            if test.get("ok")
            else f"已保存至本地 .env，连通测试提示：{test.get('error', '请检查 Key 或网络')}"
        ),
    }


@app.post("/api/config/bailian")
async def save_bailian_config(payload: dict[str, Any]) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT_DIR))
    from shared.openai_media_client import get_bailian_config, test_bailian_connection, upsert_dotenv

    updates: dict[str, str] = {"MEDIA_PROVIDER": "bailian"}
    api_key = str(payload.get("api_key") or "").strip()
    if api_key:
        updates["DASHSCOPE_API_KEY"] = api_key
    for field, env_key in (
        ("base_url", "DASHSCOPE_BASE_URL"),
        ("image_model", "DASHSCOPE_IMAGE_MODEL"),
        ("tts_model", "DASHSCOPE_TTS_MODEL"),
        ("tts_voice", "DASHSCOPE_TTS_VOICE"),
        ("stt_model", "DASHSCOPE_STT_MODEL"),
    ):
        val = str(payload.get(field) or "").strip()
        if val:
            updates[env_key] = val
    if "DASHSCOPE_API_KEY" not in updates and not get_bailian_config().get("api_key"):
        raise HTTPException(status_code=400, detail="请粘贴有效的阿里云百炼 API Key（sk-...）")
    upsert_dotenv(updates)
    test = test_bailian_connection()
    return {
        "ok": True,
        "test_ok": bool(test.get("ok")),
        "models_count": test.get("models_count", 0),
        "message": (
            f"阿里云百炼 API 已保存并实测连通（可用模型 {test.get('models_count', 0)} 个），已设为默认生图/语音引擎！"
            if test.get("ok")
            else f"已保存至本地 .env，连通性校验提示：{test.get('error', '请检查 Key 或网络')}"
        ),
    }


@app.post("/api/config/openai")
async def save_openai_config(payload: dict[str, Any]) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT_DIR))
    from shared.openai_media_client import get_openai_config, test_openai_connection, upsert_dotenv

    updates: dict[str, str] = {}
    api_key = str(payload.get("api_key") or "").strip()
    if api_key:
        updates["OPENAI_API_KEY"] = api_key
    for field, env_key in (
        ("base_url", "OPENAI_BASE_URL"),
        ("image_model", "OPENAI_IMAGE_MODEL"),
        ("tts_model", "OPENAI_TTS_MODEL"),
        ("tts_voice", "OPENAI_TTS_VOICE"),
        ("stt_model", "OPENAI_STT_MODEL"),
    ):
        val = str(payload.get(field) or "").strip()
        if val:
            updates[env_key] = val
    if not updates and not get_openai_config().get("api_key"):
        raise HTTPException(status_code=400, detail="请粘贴有效的 OpenAI API Key")
    if updates:
        upsert_dotenv(updates)
    test = test_openai_connection()
    return {
        "ok": True,
        "test_ok": bool(test.get("ok")),
        "models_count": test.get("models_count", 0),
        "message": (
            f"OpenAI 图像/语音 API 已保存并实测连通（可用模型 {test.get('models_count', 0)} 个），所有项目已热生效！"
            if test.get("ok")
            else f"已保存至本地 .env，连通性校验提示：{test.get('error', '请检查 Key 或 Base URL')}"
        ),
    }


@app.post("/api/media/image")
async def portal_generate_image(payload: dict[str, Any]) -> dict[str, Any]:
    prompt = str(payload.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="请输入生图提示词 prompt")
    size = str(payload.get("size") or "1024x1024").strip()
    model = str(payload.get("model") or "").strip() or None
    provider = str(payload.get("provider") or "").strip() or None
    sys.path.insert(0, str(ROOT_DIR))
    from shared.openai_media_client import generate_image_auto

    res = generate_image_auto(prompt, provider=provider, size=size, model=model)
    if not res.get("ok"):
        raise HTTPException(status_code=502, detail=res.get("error") or "生图失败")
    res["url"] = f"/api/media/generated/{res['filename']}"
    return res


@app.post("/api/media/tts")
async def portal_generate_tts(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="请输入要合成的文本 text")
    voice = str(payload.get("voice") or "").strip() or None
    model = str(payload.get("model") or "").strip() or None
    provider = str(payload.get("provider") or "").strip() or None
    sys.path.insert(0, str(ROOT_DIR))
    from shared.openai_media_client import generate_tts_auto

    res = generate_tts_auto(text, provider=provider, voice=voice, model=model)
    if not res.get("ok"):
        raise HTTPException(status_code=502, detail=res.get("error") or "语音合成失败")
    res["url"] = f"/api/media/generated/{res['filename']}"
    return res


@app.get("/api/voice-polyfill.js")
async def voice_polyfill() -> FileResponse:
    return FileResponse(ROOT_DIR / "shared" / "saig_voice_polyfill.js",
                        media_type="application/javascript")


@app.post("/api/media/stt")
async def portal_transcribe_stt(file: UploadFile) -> dict[str, Any]:
    from shared.local_asr import transcribe_audio_bytes

    raw = await file.read(12 * 1024**2 + 1)
    if not raw:
        raise HTTPException(400, "音频文件为空")
    if len(raw) > 12 * 1024**2:
        raise HTTPException(413, "音频上限 12 MB")
    res = await asyncio.to_thread(transcribe_audio_bytes, raw, file.filename or "audio.wav")
    if not res.get("ok"):
        raise HTTPException(502, res.get("error") or "语音转文字失败")
    return res


@app.get("/api/media/generated/{filename}")
async def get_generated_media(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    p = ROOT_DIR / "shared" / "ai_assets" / "generated" / safe_name
    if not p.is_file():
        raise HTTPException(status_code=404, detail="生成文件不存在")
    if safe_name.endswith(".mp3"):
        media_type = "audio/mpeg"
    elif safe_name.endswith(".wav"):
        media_type = "audio/wav"
    else:
        media_type = "image/png"
    return FileResponse(p, media_type=media_type)


@app.post("/api/tavily-key")
async def save_tavily_key(payload: dict[str, Any]) -> dict[str, Any]:
    key = str(payload.get("api_key") or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="请输入有效的 Tavily API Key")
    env_path = ROOT_DIR / ".env"
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    new_lines = [ln for ln in lines if not ln.strip().startswith("TAVILY_API_KEY=")]
    new_lines.append(f"TAVILY_API_KEY={key}")
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    # Immediate live connectivity test without echoing key
    sys.path.insert(0, str(ROOT_DIR))
    from shared.web_search_client import tavily_search

    test = tavily_search("Wuhan Bagong House architecture", max_results=2, include_images=True)
    return {
        "ok": True,
        "test_ok": bool(test.get("ok")),
        "images_found": len(test.get("images") or []),
        "message": "Tavily API 已保存并实测连通，所有项目已热生效！" if test.get("ok") else f"已保存至本地 .env，但连通测试返回异常：{test.get('error', '请检查 Key 或网络')}",
    }


# ============================================================================
# Global Data Management Center (Read-Only SQLite Scanner + File Assets + Hot Backups)
# ============================================================================

from shared.sagi_db import (  # noqa: E402
    TZ_CN,
    connect_db,
    hot_backup_sqlite,
    init_db,
    log_audit,
    now_iso,
    register_file_asset,
    sha256_file,
)

PORTAL_ADMIN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS backup_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL UNIQUE,
    rel_path TEXT NOT NULL,
    sha256 TEXT NOT NULL DEFAULT '',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    db_count INTEGER NOT NULL DEFAULT 0,
    total_tables INTEGER NOT NULL DEFAULT 0,
    total_rows INTEGER NOT NULL DEFAULT 0,
    file_asset_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'completed',
    note TEXT NOT NULL DEFAULT '',
    manifest_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_backup_history_created
    ON backup_history(created_at DESC);
"""

_SQLITE_EXTS = {".db", ".sqlite", ".sqlite3"}
_SKIP_DIR_NAMES = {
    ".qa",
    ".runtime",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".git",
    "backups",
    "screenshots",
    "asr_packages",
    "tmp",
    "temp",
    "smoke",
}
_SKIP_FILE_PATTERNS = (
    "acceptance-*.db",
    "acceptance-*.sqlite",
    "acceptance-*.sqlite3",
    "hub-*.db",
    "hub-*.sqlite",
    "hub-*.sqlite3",
    "tmp_*.db",
    "tmp_*.sqlite*",
    "temp_*.db",
    "temp_*.sqlite*",
    "pytest_*.db",
    "smoke_*.db",
    "*.bak.db",
    "*.bak.sqlite*",
)

_TRACK_SORT_ORDER = {
    "T01": 1,
    "T02": 2,
    "T03": 3,
    "T04": 4,
    "T05": 5,
    "T06": 6,
    "总控": 7,
}

_TRACK_LABELS = {
    "T01": "T01 公共安全视觉AI",
    "T02": "T02 武汉青年卡·豚豚",
    "T03": "T03 陶仙居炸酱面",
    "T04": "T04 墨以文化",
    "T05": "T05 蜂鸟创意",
    "T06": "T06 数命SPU",
    "总控": "总控门户 · 审计与备份",
}

_COMPLIANCE_TAGS: dict[str, str] = {
    "01": "#01 零原图留存",
    "02": "#02 仅存计数 · 局部脱敏",
    "03": "#03 仅存骨架 · 零人脸",
    "04": "#04 双人骨架 · 零生物特征",
    "05": "#05 白名单豁免 · 零人脸",
    "06": "#06 道具提示 · 人工复核",
    "07": "#07 无脸跨镜 · 非生物特征",
    "08": "#08 零人脸/默认关闭",
    "09": "#09 语义标签索引",
    "10": "#10 人工复核闭环 · 审计留痕",
    "11_16": "#12 隐私脱敏 · 复式账本",
    "11": "#11 A2A协商留痕",
    "12": "#12 隐私脱敏 · 零敏感明文",
    "13": "#13 虚拟积分复式账本",
    "14": "#14 校园信用反刷分",
    "15": "#15 顺路需求脱敏匹配",
    "16": "#16 互助日记资产索引",
    "17": "#17 门店点单 · WAL持久化",
    "18": "#18 店主私密账本 · 加盐鉴权",
    "19": "#19 防联系方式泄露守卫",
    "20": "#20 美食海报资产索引",
    "21": "#21 哈希身份 · 退订审计",
    "22": "#22 300DPI文创印刷资产",
    "23": "#23 老街导览知识与资产库",
    "24": "#24 联系人定期清理脱敏",
    "25": "#25 AIGC标识与版权登记",
    "26": "#26 Blender 3D方案资产",
    "27": "#27 报价单与BOM留痕",
    "28": "#28 施工验收现场留证",
    "29": "#29 印刷预检成品归档",
    "30": "#30 摊主开店配置持久化",
    "31": "#31 企业诊断报告留档",
    "32": "#32 零证件入库",
    "33": "#33 十年时间胶囊封存",
    "34": "#34 助残排班上岗留痕",
    "PORTAL": "总控审计 · 事务一致热备",
}

_DATA_URI_RE = re.compile(
    r"data:([a-zA-Z0-9.+/-]+);base64,([A-Za-z0-9+/=\r\n]{80,})",
    re.IGNORECASE,
)


def _ensure_portal_admin_db() -> Path:
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    init_db(PORTAL_ADMIN_DB, extra_schema_sql=PORTAL_ADMIN_SCHEMA_SQL)
    return PORTAL_ADMIN_DB


def _format_bytes(size: int) -> str:
    val = float(max(0, size))
    if val < 1024:
        return f"{int(val)} B"
    if val < 1024 * 1024:
        return f"{val / 1024:.1f} KB"
    if val < 1024 * 1024 * 1024:
        return f"{val / (1024 * 1024):.2f} MB"
    return f"{val / (1024 * 1024 * 1024):.2f} GB"


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _is_valid_sqlite_file(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size < 100:
            return False
        with path.open("rb") as fh:
            return fh.read(16) == b"SQLite format 3\x00"
    except OSError:
        return False


def _open_readonly_sqlite(db_path: Path) -> sqlite3.Connection:
    """Open SQLite strictly read-only without modifying source DBs or WAL files."""
    uri = f"file:{quote(db_path.resolve().as_posix(), safe='/:')}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=3.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=3000;")
        conn.execute("PRAGMA query_only=ON;")
        # Smoke query to verify WAL/shm readability under mode=ro
        conn.execute("SELECT 1 FROM sqlite_master LIMIT 1;").fetchone()
        return conn
    except sqlite3.OperationalError:
        # Fallback for WAL databases without pre-existing -shm on Windows:
        # query_only=ON still enforces read-only semantics at SQLite engine level.
        conn = sqlite3.connect(str(db_path), timeout=3.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=3000;")
        conn.execute("PRAGMA query_only=ON;")
        return conn


def _should_skip_db_path(path: Path, rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts[:-1]:
        if part.lower() in _SKIP_DIR_NAMES:
            return True
    low_name = path.name.lower()
    for pat in _SKIP_FILE_PATTERNS:
        if fnmatch.fnmatch(low_name, pat):
            return True
    return False


def _extract_track(mentor: str) -> str:
    m = re.search(r"(T\d+)", mentor or "", re.IGNORECASE)
    return m.group(1).upper() if m else "总控"


def _resolve_db_metadata(db_path: Path) -> dict[str, Any]:
    rel = db_path.resolve().relative_to(ROOT_DIR.resolve()).as_posix()
    parts = rel.split("/")

    if parts[0] == "portal":
        return {
            "track": "总控",
            "track_label": _TRACK_LABELS["总控"],
            "order_code": "PORTAL",
            "order_id": "PORTAL",
            "order_sort": 999,
            "port": 8000,
            "project_title": "SAIG 赛场总控门户 · 审计与备份中心库",
            "compliance_tag": _COMPLIANCE_TAGS["PORTAL"],
            "scope_folder": "portal",
        }

    top_folder = parts[1] if len(parts) >= 2 and parts[0] == "orders" else parts[0]
    order_prefix = f"orders/{top_folder}"

    # Match exact sub-order inside multi-order workspace (e.g. order_11_16_tuntun/deliverables/order_12/...)
    sub_matches = [
        o for o in ORDERS
        if rel.startswith(o["dir"].rstrip("/") + "/")
    ]
    if len(sub_matches) == 1:
        o = sub_matches[0]
        track = _extract_track(o["mentor"])
        return {
            "track": track,
            "track_label": o["mentor"],
            "order_code": o["code"],
            "order_id": o["id"],
            "order_sort": int(o["id"]) if str(o["id"]).isdigit() else 900,
            "port": o["port"],
            "project_title": o["title"],
            "compliance_tag": _COMPLIANCE_TAGS.get(o["id"], f"{o['code']} 本地持久化留痕"),
            "scope_folder": top_folder,
        }

    # Match orders sharing start_dir / top folder
    folder_matches = [
        o for o in ORDERS
        if o["dir"] == order_prefix or o.get("start_dir") == order_prefix
    ]
    if len(folder_matches) == 1:
        o = folder_matches[0]
        track = _extract_track(o["mentor"])
        return {
            "track": track,
            "track_label": o["mentor"],
            "order_code": o["code"],
            "order_id": o["id"],
            "order_sort": int(o["id"]) if str(o["id"]).isdigit() else 900,
            "port": o["port"],
            "project_title": o["title"],
            "compliance_tag": _COMPLIANCE_TAGS.get(o["id"], f"{o['code']} 本地持久化留痕"),
            "scope_folder": top_folder,
        }
    if len(folder_matches) > 1:
        first = folder_matches[0]
        track = _extract_track(first["mentor"])
        ids = sorted(int(x["id"]) for x in folder_matches if str(x["id"]).isdigit())
        code_range = f"#{ids[0]:02d}–#{ids[-1]:02d}" if ids else first["code"]
        return {
            "track": track,
            "track_label": first["mentor"],
            "order_code": code_range,
            "order_id": f"{ids[0]:02d}_{ids[-1]:02d}" if ids else first["id"],
            "order_sort": ids[0] if ids else 11,
            "port": first["port"],
            "project_title": f"{first['mentor']} · 全栈联调系统（{len(folder_matches)}单合一）",
            "compliance_tag": _COMPLIANCE_TAGS.get("11_16", "#12 隐私脱敏 · 复式账本"),
            "scope_folder": top_folder,
        }

    # Fallback: match order number from folder prefix like order_20_brand_visual
    m = re.match(r"order_(\d+)", top_folder, re.IGNORECASE)
    if m:
        oid = m.group(1).zfill(2)
        o = next((x for x in ORDERS if x["id"] == oid), None)
        if o:
            track = _extract_track(o["mentor"])
            return {
                "track": track,
                "track_label": o["mentor"],
                "order_code": o["code"],
                "order_id": o["id"],
                "order_sort": int(oid),
                "port": o["port"],
                "project_title": o["title"],
                "compliance_tag": _COMPLIANCE_TAGS.get(oid, f"{o['code']} 本地持久化留痕"),
                "scope_folder": top_folder,
            }

    return {
        "track": "总控",
        "track_label": "未归类项目数据库",
        "order_code": top_folder,
        "order_id": top_folder,
        "order_sort": 950,
        "port": 0,
        "project_title": top_folder,
        "compliance_tag": "只读纳管",
        "scope_folder": top_folder,
    }


def _slugify_key(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", text).strip("_")


def _discover_sqlite_databases() -> list[dict[str, Any]]:
    """Dynamically scan portal/ and orders/*/ for valid SQLite databases."""
    _ensure_portal_admin_db()
    candidates: list[Path] = []
    scan_roots = [PORTAL_DIR, ROOT_DIR / "orders"]
    for base in scan_roots:
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in _SQLITE_EXTS:
                continue
            try:
                rel_parts = p.resolve().relative_to(ROOT_DIR.resolve()).parts
            except Exception:
                continue
            if _should_skip_db_path(p, rel_parts):
                continue
            if _is_valid_sqlite_file(p):
                candidates.append(p)

    # First pass: generate clean stable keys like order_10_police_board__police_board
    raw_items: list[tuple[Path, dict[str, Any], str]] = []
    base_key_counts: dict[str, int] = {}
    for p in candidates:
        meta = _resolve_db_metadata(p)
        base_key = f"{_slugify_key(meta['scope_folder'])}__{_slugify_key(p.stem)}"
        base_key_counts[base_key] = base_key_counts.get(base_key, 0) + 1
        raw_items.append((p, meta, base_key))

    results: list[dict[str, Any]] = []
    used_keys: set[str] = set()
    for p, meta, base_key in raw_items:
        rel_posix = p.resolve().relative_to(ROOT_DIR.resolve()).as_posix()
        if base_key_counts[base_key] == 1 and base_key not in used_keys:
            key = base_key
        else:
            key = _slugify_key(rel_posix.rsplit(".", 1)[0].replace("/", "__"))
            while key in used_keys:
                key += "_dup"
        used_keys.add(key)

        stat = p.stat()
        wal_path = Path(str(p) + "-wal")
        wal_size = wal_path.stat().st_size if wal_path.is_file() else 0
        latest_mtime = max(
            stat.st_mtime,
            wal_path.stat().st_mtime if wal_path.is_file() else 0.0,
        )
        updated_at = datetime.fromtimestamp(latest_mtime, tz=TZ_CN).isoformat(timespec="seconds")

        results.append({
            "key": key,
            "path": p,
            "db_name": p.name,
            "db_rel_path": rel_posix,
            "size_bytes": int(stat.st_size + wal_size),
            "main_size_bytes": int(stat.st_size),
            "wal_bytes": int(wal_size),
            "size_human": _format_bytes(int(stat.st_size + wal_size)),
            "updated_at": updated_at,
            **meta,
        })

    results.sort(
        key=lambda d: (
            _TRACK_SORT_ORDER.get(d["track"], 99),
            d.get("order_sort", 999),
            d["db_rel_path"],
        )
    )
    return results


def _inspect_single_db(entry: dict[str, Any]) -> dict[str, Any]:
    db_path: Path = entry["path"]
    journal_mode = "unknown"
    tables_info: list[dict[str, Any]] = []
    total_rows = 0
    file_asset_count = 0
    has_file_assets = False
    inspect_error = ""

    try:
        conn = _open_readonly_sqlite(db_path)
        try:
            jm_row = conn.execute("PRAGMA journal_mode;").fetchone()
            if jm_row and jm_row[0]:
                journal_mode = str(jm_row[0]).lower()
            table_names = [
                str(r[0])
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
                ).fetchall()
            ]
            for tname in table_names:
                try:
                    cnt_row = conn.execute(f"SELECT COUNT(*) FROM {_quote_ident(tname)};").fetchone()
                    cnt = int(cnt_row[0]) if cnt_row else 0
                except Exception:
                    cnt = 0
                tables_info.append({"name": tname, "rows": cnt})
                total_rows += cnt
                if tname == "file_assets":
                    has_file_assets = True
                    file_asset_count = cnt
        finally:
            conn.close()
    except Exception as exc:
        inspect_error = str(exc)

    return {
        "key": entry["key"],
        "track": entry["track"],
        "track_label": entry["track_label"],
        "order_code": entry["order_code"],
        "order_id": entry["order_id"],
        "port": entry["port"],
        "project_title": entry["project_title"],
        "db_name": entry["db_name"],
        "db_rel_path": entry["db_rel_path"],
        "size_bytes": entry["size_bytes"],
        "wal_bytes": entry["wal_bytes"],
        "size_human": entry["size_human"],
        "journal_mode": journal_mode,
        "is_wal": journal_mode == "wal",
        "table_count": len(tables_info),
        "total_rows": total_rows,
        "file_asset_count": file_asset_count,
        "has_file_assets": has_file_assets,
        "tables": tables_info,
        "updated_at": entry["updated_at"],
        "compliance_tag": entry["compliance_tag"],
        "error": inspect_error,
    }


def _describe_blob(raw: bytes | bytearray | memoryview) -> str:
    data = bytes(raw)
    size_str = _format_bytes(len(data))
    if data.startswith(b"\xff\xd8\xff"):
        return f"[二进制图像 JPEG {size_str}]"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return f"[二进制图像 PNG {size_str}]"
    if data.startswith(b"RIFF") and len(data) >= 12 and data[8:12] == b"WEBP":
        return f"[二进制图像 WEBP {size_str}]"
    if data.startswith(b"GIF8"):
        return f"[二进制图像 GIF {size_str}]"
    if data.startswith(b"%PDF-"):
        return f"[二进制 PDF {size_str}]"
    if data.startswith(b"PK\x03\x04"):
        return f"[二进制 ZIP {size_str}]"
    return f"[二进制 BLOB {size_str}]"


def _replace_embedded_data_uris(text: str) -> str:
    def _sub(match: re.Match[str]) -> str:
        mime = match.group(1)
        b64_payload = match.group(2)
        approx_bytes = int(len(b64_payload) * 0.75)
        kind = "图像" if mime.lower().startswith("image/") else "数据"
        sub_type = mime.split("/", 1)[-1].upper()
        return f"[二进制{kind} {sub_type} {_format_bytes(approx_bytes)}]"

    return _DATA_URI_RE.sub(_sub, text)


def _sanitize_cell(value: Any, *, max_len: int | None = 2500) -> Any:
    if value is None or isinstance(value, (int, float, bool)):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return _describe_blob(value)
    text = str(value)
    if text.lower().startswith("data:") and ";base64," in text[:80] and len(text) > 120:
        header, payload = text.split(";base64,", 1)
        mime = header[5:]
        approx_bytes = int(len(payload) * 0.75)
        kind = "图像" if mime.lower().startswith("image/") else "数据"
        sub_type = mime.split("/", 1)[-1].upper()
        return f"[二进制{kind} {sub_type} {_format_bytes(approx_bytes)}]"
    if "data:" in text and ";base64," in text:
        text = _replace_embedded_data_uris(text)
    if max_len is not None and len(text) > max_len:
        return text[:max_len] + f"… [已省略 {len(text) - max_len} 字符]"
    return text


def _get_latest_backup_summary() -> dict[str, Any]:
    _ensure_portal_admin_db()
    with connect_db(PORTAL_ADMIN_DB) as conn:
        cnt = int(conn.execute("SELECT COUNT(*) FROM backup_history;").fetchone()[0])
        row = conn.execute(
            "SELECT filename, created_at, size_bytes, db_count FROM backup_history ORDER BY created_at DESC, id DESC LIMIT 1;"
        ).fetchone()
    if not row:
        return {"backup_count": cnt, "last_backup_at": None, "last_backup_filename": None}
    return {
        "backup_count": cnt,
        "last_backup_at": row["created_at"],
        "last_backup_filename": row["filename"],
        "last_backup_size_human": _format_bytes(int(row["size_bytes"] or 0)),
    }


def _build_data_overview() -> dict[str, Any]:
    discovered = _discover_sqlite_databases()
    databases = [_inspect_single_db(item) for item in discovered]

    total_tables = sum(d["table_count"] for d in databases)
    total_rows = sum(d["total_rows"] for d in databases)
    file_asset_count = sum(d["file_asset_count"] for d in databases)
    total_size_bytes = sum(d["size_bytes"] for d in databases)
    wal_count = sum(1 for d in databases if d["is_wal"])

    track_buckets: dict[str, dict[str, Any]] = {}
    for code in ("T01", "T02", "T03", "T04", "T05", "T06", "总控"):
        track_buckets[code] = {
            "track": code,
            "label": _TRACK_LABELS[code],
            "db_count": 0,
            "table_count": 0,
            "total_rows": 0,
            "file_asset_count": 0,
            "size_bytes": 0,
        }
    for d in databases:
        t = d["track"]
        if t not in track_buckets:
            track_buckets[t] = {
                "track": t,
                "label": d["track_label"],
                "db_count": 0,
                "table_count": 0,
                "total_rows": 0,
                "file_asset_count": 0,
                "size_bytes": 0,
            }
        b = track_buckets[t]
        b["db_count"] += 1
        b["table_count"] += d["table_count"]
        b["total_rows"] += d["total_rows"]
        b["file_asset_count"] += d["file_asset_count"]
        b["size_bytes"] += d["size_bytes"]

    tracks_list = []
    for t in sorted(track_buckets.keys(), key=lambda x: _TRACK_SORT_ORDER.get(x, 99)):
        b = track_buckets[t]
        b["size_human"] = _format_bytes(b["size_bytes"])
        tracks_list.append(b)

    backup_meta = _get_latest_backup_summary()
    return {
        "scanned_at": now_iso(),
        "kpi": {
            "db_count": len(databases),
            "total_tables": total_tables,
            "total_rows": total_rows,
            "file_asset_count": file_asset_count,
            "total_size_bytes": total_size_bytes,
            "total_size_human": _format_bytes(total_size_bytes),
            "wal_count": wal_count,
            "backup_count": backup_meta["backup_count"],
            "last_backup_at": backup_meta["last_backup_at"],
            "last_backup_filename": backup_meta["last_backup_filename"],
        },
        "tracks": tracks_list,
        "databases": databases,
    }


def _find_db_entry(db_key: str) -> dict[str, Any]:
    discovered = _discover_sqlite_databases()
    entry = next((d for d in discovered if d["key"] == db_key), None)
    if not entry:
        raise HTTPException(status_code=404, detail=f"未找到数据库：{db_key}")
    return entry


def _list_table_whitelist(conn: sqlite3.Connection) -> list[str]:
    return [
        str(r[0])
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()
    ]


def _query_db_table(
    db_key: str,
    table_name: str,
    q: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    entry = _find_db_entry(db_key)
    conn = _open_readonly_sqlite(entry["path"])
    try:
        whitelist = _list_table_whitelist(conn)
        if table_name not in whitelist:
            raise HTTPException(status_code=404, detail=f"数据表不存在或不在白名单中：{table_name}")

        qt = _quote_ident(table_name)
        col_rows = conn.execute(f"PRAGMA table_info({qt});").fetchall()
        columns = [
            {
                "name": str(r["name"]),
                "type": str(r["type"] or "TEXT"),
                "pk": bool(r["pk"]),
                "notnull": bool(r["notnull"]),
            }
            for r in col_rows
        ]
        col_names = [c["name"] for c in columns]

        total_rows = int(conn.execute(f"SELECT COUNT(*) FROM {qt};").fetchone()[0])

        where_sql = ""
        params: list[Any] = []
        q_clean = (q or "").strip()
        if q_clean and col_names:
            like_val = f"%{q_clean}%"
            clauses = []
            for cname in col_names:
                qc = _quote_ident(cname)
                clauses.append(
                    f"(CASE WHEN typeof({qc}) IN ('text','integer','real') "
                    f"AND length(CAST({qc} AS TEXT)) <= 65536 "
                    f"THEN CAST({qc} AS TEXT) ELSE '' END LIKE ?)"
                )
                params.append(like_val)
            where_sql = " WHERE " + " OR ".join(clauses)
            filtered_rows = int(
                conn.execute(f"SELECT COUNT(*) FROM {qt}{where_sql};", params).fetchone()[0]
            )
        else:
            filtered_rows = total_rows

        select_cols = ", ".join(_quote_ident(c) for c in col_names) if col_names else "*"
        order_candidates = [" ORDER BY rowid DESC", ""]
        pk_cols = [c["name"] for c in columns if c["pk"]]
        if pk_cols:
            order_candidates.insert(0, f" ORDER BY {_quote_ident(pk_cols[0])} DESC")

        fetched = None
        for order_sql in order_candidates:
            try:
                fetched = conn.execute(
                    f"SELECT {select_cols} FROM {qt}{where_sql}{order_sql} LIMIT ? OFFSET ?;",
                    [*params, limit, offset],
                ).fetchall()
                break
            except sqlite3.OperationalError:
                continue
        if fetched is None:
            fetched = []

        rows_out = []
        for row in fetched:
            obj: dict[str, Any] = {}
            for cname in col_names:
                obj[cname] = _sanitize_cell(row[cname], max_len=2500)
            rows_out.append(obj)

        return {
            "db_key": entry["key"],
            "track": entry["track"],
            "order_code": entry["order_code"],
            "project_title": entry["project_title"],
            "db_rel_path": entry["db_rel_path"],
            "table": table_name,
            "columns": columns,
            "total_rows": total_rows,
            "filtered_rows": filtered_rows,
            "limit": limit,
            "offset": offset,
            "q": q_clean,
            "rows": rows_out,
        }
    finally:
        conn.close()


def _aggregate_file_assets(
    track: str = "",
    order: str = "",
    category: str = "",
    q: str = "",
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    discovered = _discover_sqlite_databases()
    track_f = (track or "").strip().upper()
    if (track or "").strip() == "总控":
        track_f = "总控"
    order_f = (order or "").strip().lower().lstrip("#")
    cat_f = (category or "").strip().lower()
    q_f = (q or "").strip().lower()

    all_items: list[dict[str, Any]] = []
    cat_counts: dict[str, int] = {}

    for entry in discovered:
        if track_f and track_f != "ALL" and entry["track"] != track_f:
            continue
        if order_f:
            oc_clean = entry["order_code"].lower().lstrip("#")
            oid_clean = str(entry["order_id"]).lower()
            if order_f not in oc_clean and order_f not in oid_clean:
                continue
        try:
            conn = _open_readonly_sqlite(entry["path"])
        except Exception:
            continue
        try:
            tables = _list_table_whitelist(conn)
            if "file_assets" not in tables:
                continue
            col_set = {
                str(r["name"])
                for r in conn.execute('PRAGMA table_info("file_assets");').fetchall()
            }
            order_clause = " ORDER BY id DESC" if "id" in col_set else ""
            rows = conn.execute(f'SELECT * FROM "file_assets"{order_clause};').fetchall()
            for r in rows:
                rdict = dict(r)
                cat_val = str(rdict.get("category") or "general")
                cat_counts[cat_val] = cat_counts.get(cat_val, 0) + 1
                if cat_f and cat_f != "all" and cat_val.lower() != cat_f:
                    continue
                filename = str(rdict.get("filename") or "")
                rel_path = str(rdict.get("rel_path") or "")
                sha = str(rdict.get("sha256") or "")
                mime = str(rdict.get("mime_type") or "application/octet-stream")
                oc = str(rdict.get("order_code") or entry["order_code"])
                size_b = int(rdict.get("size_bytes") or 0)
                created_at = str(rdict.get("created_at") or "")
                updated_at = str(rdict.get("updated_at") or created_at)
                meta_json = str(rdict.get("meta_json") or "{}") if "meta_json" in col_set else "{}"

                if q_f:
                    hay = (
                        f"{entry['track']} {oc} {entry['project_title']} "
                        f"{cat_val} {filename} {rel_path} {sha} {mime}"
                    ).lower()
                    if q_f not in hay:
                        continue

                all_items.append({
                    "id": rdict.get("id"),
                    "db_key": entry["key"],
                    "track": entry["track"],
                    "track_label": entry["track_label"],
                    "order_code": oc,
                    "project_title": entry["project_title"],
                    "category": cat_val,
                    "filename": filename,
                    "rel_path": rel_path,
                    "sha256": sha,
                    "sha256_short": sha[:12] if sha else "—",
                    "size_bytes": size_b,
                    "size_human": _format_bytes(size_b),
                    "mime_type": mime,
                    "meta_json": _sanitize_cell(meta_json, max_len=500),
                    "created_at": created_at,
                    "updated_at": updated_at,
                })
        except Exception:
            continue
        finally:
            conn.close()

    all_items.sort(key=lambda x: (x["updated_at"], x["created_at"], x["filename"]), reverse=True)
    total_size = sum(x["size_bytes"] for x in all_items)
    sliced = all_items[offset : offset + limit]
    return {
        "total": len(all_items),
        "total_size_bytes": total_size,
        "total_size_human": _format_bytes(total_size),
        "limit": limit,
        "offset": offset,
        "categories": [{"name": k, "count": v} for k, v in sorted(cat_counts.items())],
        "items": sliced,
    }


def _export_table_payload(db_key: str, table_name: str, fmt: str) -> tuple[bytes, str, str]:
    entry = _find_db_entry(db_key)
    conn = _open_readonly_sqlite(entry["path"])
    try:
        whitelist = _list_table_whitelist(conn)
        if table_name not in whitelist:
            raise HTTPException(status_code=404, detail=f"数据表不存在或不在白名单中：{table_name}")
        qt = _quote_ident(table_name)
        col_names = [str(r["name"]) for r in conn.execute(f"PRAGMA table_info({qt});").fetchall()]
        select_cols = ", ".join(_quote_ident(c) for c in col_names) if col_names else "*"
        rows = conn.execute(f"SELECT {select_cols} FROM {qt};").fetchall()

        safe_stem = f"{_slugify_key(db_key)}__{_slugify_key(table_name)}"
        if fmt == "json":
            records = [
                {cname: _sanitize_cell(row[cname], max_len=None) for cname in col_names}
                for row in rows
            ]
            payload = json.dumps(
                {
                    "db_key": db_key,
                    "order_code": entry["order_code"],
                    "project_title": entry["project_title"],
                    "table": table_name,
                    "exported_at": now_iso(),
                    "row_count": len(records),
                    "rows": records,
                },
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8")
            content_type = "application/json; charset=utf-8"
            download_name = f"{safe_stem}.json"
        else:
            buf = io.StringIO()
            buf.write("\ufeff")
            writer = csv.writer(buf)
            writer.writerow(col_names)
            for row in rows:
                writer.writerow([
                    "" if row[cname] is None else _sanitize_cell(row[cname], max_len=None)
                    for cname in col_names
                ])
            payload = buf.getvalue().encode("utf-8")
            content_type = "text/csv; charset=utf-8"
            download_name = f"{safe_stem}.csv"
    finally:
        conn.close()

    try:
        log_audit(
            PORTAL_ADMIN_DB,
            order_code=entry["order_code"],
            event_type="export_table",
            summary=f"导出 {db_key}.{table_name} ({fmt.upper()}, {len(rows)} 行)",
            payload={"db_key": db_key, "table": table_name, "format": fmt, "rows": len(rows)},
        )
    except Exception:
        pass
    return payload, content_type, download_name


def _create_single_db_hot_snapshot(db_key: str) -> tuple[Path, Path, str, dict[str, Any]]:
    entry = _find_db_entry(db_key)
    tmp_dir = Path(tempfile.mkdtemp(prefix="sagi_db_dl_"))
    download_name = f"{_slugify_key(entry['key'])}.db"
    dst = tmp_dir / download_name
    try:
        hot_backup_sqlite(entry["path"], dst)
    except Exception as exc:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"在线热备份失败：{exc}") from exc

    try:
        log_audit(
            PORTAL_ADMIN_DB,
            order_code=entry["order_code"],
            event_type="download_db",
            summary=f"在线热备份并下载 {entry['db_rel_path']}",
            payload={"db_key": db_key, "size_bytes": dst.stat().st_size},
        )
    except Exception:
        pass
    return tmp_dir, dst, download_name, entry


def _run_backup_all_sync(note: str = "") -> dict[str, Any]:
    _ensure_portal_admin_db()
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    discovered = _discover_sqlite_databases()
    ts_str = datetime.now(TZ_CN).strftime("%Y%m%d_%H%M%S")
    zip_name = f"sagi_all_dbs_{ts_str}.zip"
    zip_path = BACKUPS_DIR / zip_name
    suffix_idx = 1
    while zip_path.exists():
        zip_name = f"sagi_all_dbs_{ts_str}_{suffix_idx}.zip"
        zip_path = BACKUPS_DIR / zip_name
        suffix_idx += 1

    tmp_dir = Path(tempfile.mkdtemp(prefix="sagi_backup_all_"))
    manifest_dbs: list[dict[str, Any]] = []
    failed_dbs: list[dict[str, str]] = []
    total_tables = 0
    total_rows = 0
    total_file_assets = 0

    try:
        with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for entry in discovered:
                inspected = _inspect_single_db(entry)
                arc_rel = entry["db_rel_path"]
                snap_path = tmp_dir / arc_rel
                snap_path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    hot_backup_sqlite(entry["path"], snap_path)
                    snap_size = snap_path.stat().st_size
                    snap_sha = sha256_file(snap_path)
                    zf.write(snap_path, arcname=arc_rel)
                    total_tables += inspected["table_count"]
                    total_rows += inspected["total_rows"]
                    total_file_assets += inspected["file_asset_count"]
                    manifest_dbs.append({
                        "key": entry["key"],
                        "track": entry["track"],
                        "order_code": entry["order_code"],
                        "project_title": entry["project_title"],
                        "db_rel_path": arc_rel,
                        "snapshot_size_bytes": snap_size,
                        "sha256": snap_sha,
                        "journal_mode": inspected["journal_mode"],
                        "table_count": inspected["table_count"],
                        "total_rows": inspected["total_rows"],
                        "file_asset_count": inspected["file_asset_count"],
                        "compliance_tag": entry["compliance_tag"],
                        "status": "ok",
                    })
                except Exception as exc:
                    failed_dbs.append({"key": entry["key"], "db_rel_path": arc_rel, "error": str(exc)})
                    manifest_dbs.append({
                        "key": entry["key"],
                        "track": entry["track"],
                        "order_code": entry["order_code"],
                        "project_title": entry["project_title"],
                        "db_rel_path": arc_rel,
                        "status": "failed",
                        "error": str(exc),
                    })

            created_at = now_iso()
            manifest = {
                "backup_time": created_at,
                "zip_filename": zip_name,
                "db_count": len(manifest_dbs) - len(failed_dbs),
                "failed_count": len(failed_dbs),
                "total_tables": total_tables,
                "total_rows": total_rows,
                "file_asset_count": total_file_assets,
                "note": note or "总控门户一键全站 SQLite 事务一致热备份",
                "databases": manifest_dbs,
            }
            zf.writestr(
                "backup_manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
            )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    zip_size = int(zip_path.stat().st_size)
    zip_sha = sha256_file(zip_path)
    zip_rel = zip_path.resolve().relative_to(ROOT_DIR.resolve()).as_posix()
    status = "completed" if not failed_dbs else "partial"

    with connect_db(PORTAL_ADMIN_DB) as conn:
        conn.execute(
            """
            INSERT INTO backup_history (
                filename, rel_path, sha256, size_bytes, db_count, total_tables,
                total_rows, file_asset_count, status, note, manifest_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                zip_name,
                zip_rel,
                zip_sha,
                zip_size,
                manifest["db_count"],
                total_tables,
                total_rows,
                total_file_assets,
                status,
                manifest["note"],
                json.dumps(manifest, ensure_ascii=False),
                created_at,
            ),
        )

    register_file_asset(
        PORTAL_ADMIN_DB,
        order_code="PORTAL",
        file_path=zip_path,
        base_dir=ROOT_DIR,
        category="backup_zip",
        meta={"db_count": manifest["db_count"], "total_rows": total_rows},
        compute_hash=True,
    )
    log_audit(
        PORTAL_ADMIN_DB,
        order_code="PORTAL",
        event_type="backup_all",
        summary=f"全站热备份完成：{zip_name}（{manifest['db_count']} 库，{_format_bytes(zip_size)}）",
        payload={
            "filename": zip_name,
            "db_count": manifest["db_count"],
            "total_tables": total_tables,
            "total_rows": total_rows,
            "size_bytes": zip_size,
            "failed_count": len(failed_dbs),
        },
    )

    return {
        "ok": True,
        "status": status,
        "filename": zip_name,
        "rel_path": zip_rel,
        "download_url": f"/api/data/backups/{zip_name}",
        "sha256": zip_sha,
        "sha256_short": zip_sha[:12],
        "size_bytes": zip_size,
        "size_human": _format_bytes(zip_size),
        "db_count": manifest["db_count"],
        "total_tables": total_tables,
        "total_rows": total_rows,
        "file_asset_count": total_file_assets,
        "failed_dbs": failed_dbs,
        "created_at": created_at,
        "manifest": manifest,
    }


def _list_backup_history() -> dict[str, Any]:
    _ensure_portal_admin_db()
    items: list[dict[str, Any]] = []
    seen_files: set[str] = set()

    with connect_db(PORTAL_ADMIN_DB) as conn:
        rows = conn.execute(
            """
            SELECT id, filename, rel_path, sha256, size_bytes, db_count, total_tables,
                   total_rows, file_asset_count, status, note, manifest_json, created_at
            FROM backup_history
            ORDER BY created_at DESC, id DESC
            LIMIT 100;
            """
        ).fetchall()

    for r in rows:
        fname = str(r["filename"])
        seen_files.add(fname)
        disk_path = BACKUPS_DIR / fname
        exists = disk_path.is_file()
        manifest_obj: dict[str, Any] = {}
        try:
            manifest_obj = json.loads(r["manifest_json"] or "{}")
        except Exception:
            manifest_obj = {}
        sha = str(r["sha256"] or "")
        size_b = int(disk_path.stat().st_size if exists else (r["size_bytes"] or 0))
        items.append({
            "id": r["id"],
            "filename": fname,
            "rel_path": str(r["rel_path"]),
            "download_url": f"/api/data/backups/{fname}",
            "sha256": sha,
            "sha256_short": sha[:12] if sha else "—",
            "size_bytes": size_b,
            "size_human": _format_bytes(size_b),
            "db_count": int(r["db_count"] or 0),
            "total_tables": int(r["total_tables"] or 0),
            "total_rows": int(r["total_rows"] or 0),
            "file_asset_count": int(r["file_asset_count"] or 0),
            "status": str(r["status"] or "completed"),
            "note": str(r["note"] or ""),
            "exists_on_disk": exists,
            "created_at": str(r["created_at"]),
            "manifest": manifest_obj,
        })

    # Also expose any unindexed ZIP backups present in backups/
    if BACKUPS_DIR.is_dir():
        for zp in sorted(BACKUPS_DIR.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True):
            if zp.name in seen_files:
                continue
            stat = zp.stat()
            items.append({
                "id": None,
                "filename": zp.name,
                "rel_path": f"backups/{zp.name}",
                "download_url": f"/api/data/backups/{zp.name}",
                "sha256": "",
                "sha256_short": "—",
                "size_bytes": int(stat.st_size),
                "size_human": _format_bytes(int(stat.st_size)),
                "db_count": 0,
                "total_tables": 0,
                "total_rows": 0,
                "file_asset_count": 0,
                "status": "disk_only",
                "note": "磁盘现有备份包",
                "exists_on_disk": True,
                "created_at": datetime.fromtimestamp(stat.st_mtime, tz=TZ_CN).isoformat(timespec="seconds"),
                "manifest": {},
            })

    return {
        "backups_dir": str(BACKUPS_DIR),
        "total": len(items),
        "items": items,
    }


@app.get("/api/data/overview")
async def data_overview() -> dict[str, Any]:
    return await asyncio.to_thread(_build_data_overview)


@app.get("/api/data/db/{db_key}/table/{table_name}")
async def data_read_table(
    db_key: str,
    table_name: str,
    q: str = Query(default="", max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    return await asyncio.to_thread(_query_db_table, db_key, table_name, q, limit, offset)


@app.get("/api/data/files")
async def data_list_files(
    track: str = Query(default=""),
    order: str = Query(default=""),
    category: str = Query(default=""),
    q: str = Query(default="", max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    return await asyncio.to_thread(_aggregate_file_assets, track, order, category, q, limit, offset)


@app.get("/api/data/db/{db_key}/export")
async def data_export_table(
    db_key: str,
    table: str = Query(..., min_length=1),
    format: str = Query(default="csv"),
) -> Response:
    fmt = (format or "csv").strip().lower()
    if fmt not in {"csv", "json"}:
        raise HTTPException(status_code=400, detail="format 仅支持 csv 或 json")
    payload, content_type, download_name = await asyncio.to_thread(
        _export_table_payload, db_key, table, fmt
    )
    headers = {
        "Content-Disposition": f"attachment; filename=\"{download_name}\"; filename*=UTF-8''{quote(download_name)}",
        "Cache-Control": "no-store",
    }
    return Response(content=payload, media_type=content_type, headers=headers)


@app.get("/api/data/db/{db_key}/download")
async def data_download_db(db_key: str) -> FileResponse:
    tmp_dir, dst, download_name, _ = await asyncio.to_thread(
        _create_single_db_hot_snapshot, db_key
    )
    return FileResponse(
        path=dst,
        media_type="application/vnd.sqlite3",
        filename=download_name,
        background=BackgroundTask(shutil.rmtree, tmp_dir, True),
    )


@app.post("/api/data/backup-all")
async def data_backup_all(request: Request) -> dict[str, Any]:
    note = ""
    try:
        raw = await request.body()
        if raw:
            payload = json.loads(raw.decode("utf-8"))
            if isinstance(payload, dict):
                note = str(payload.get("note") or "").strip()[:200]
    except Exception:
        note = ""
    return await asyncio.to_thread(_run_backup_all_sync, note)


@app.get("/api/data/backups")
async def data_list_backups() -> dict[str, Any]:
    return await asyncio.to_thread(_list_backup_history)


@app.get("/api/data/backups/{filename}")
async def data_download_backup(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="非法备份文件名")
    target = (BACKUPS_DIR / safe_name).resolve()
    try:
        target.relative_to(BACKUPS_DIR.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="非法备份路径") from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return FileResponse(path=target, media_type="application/zip", filename=safe_name)


# Ensure portal_admin.db exists on startup
try:
    _ensure_portal_admin_db()
except Exception:
    pass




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

    uvicorn.run(app, host="0.0.0.0", port=8000)
