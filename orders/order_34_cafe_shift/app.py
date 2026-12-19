"""Order #34: 助残机器人咖啡厅远程上岗排班系统 (T06 数命 SPU 社区)."""

from __future__ import annotations

import csv
import io
import json
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"
EMPLOYEES_FILE = DATA_DIR / "employees.json"
STATE_FILE = DATA_DIR / "state.json"

ROOT_DIR = BASE_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.llm_client import async_chat_completion, get_llm_config  # noqa: E402
from shared.sagi_db import (  # noqa: E402
    connect_db,
    init_db,
    log_audit,
    now_iso,
    register_file_asset,
    sync_directory_files,
)

SQLITE_DB = DATA_DIR / "cafe_shift.db"
EXPORT_DIR = DATA_DIR / "exports"
ORDER_CODE = "#34"

CAFE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS baristas (
    employee_id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    role_label TEXT NOT NULL DEFAULT '残疾人同胞远程咖啡师',
    is_fictional INTEGER NOT NULL DEFAULT 1,
    specialty TEXT NOT NULL DEFAULT '',
    accessibility_preference TEXT NOT NULL DEFAULT '',
    support_channel TEXT NOT NULL DEFAULT '',
    intro TEXT NOT NULL DEFAULT '',
    preferred_shift TEXT NOT NULL DEFAULT '',
    hourly_rate REAL NOT NULL DEFAULT 0.0,
    robot_station TEXT NOT NULL DEFAULT '',
    available_slots_json TEXT NOT NULL DEFAULT '[]',
    training_modules_json TEXT NOT NULL DEFAULT '[]',
    training_completed INTEGER NOT NULL DEFAULT 0,
    last_training_checkin TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT NOT NULL,
    shift TEXT NOT NULL,
    slot TEXT NOT NULL,
    time_range TEXT NOT NULL,
    employee_id TEXT NOT NULL,
    employee_code TEXT NOT NULL DEFAULT '',
    employee_name TEXT NOT NULL DEFAULT '',
    robot_station TEXT NOT NULL DEFAULT '',
    preferred_match INTEGER NOT NULL DEFAULT 0,
    training_completed INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'scheduled',
    updated_at TEXT NOT NULL,
    UNIQUE(day, shift, employee_id),
    FOREIGN KEY(employee_id) REFERENCES baristas(employee_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS dispatch_logs (
    log_id TEXT PRIMARY KEY,
    employee_id TEXT NOT NULL,
    employee_name TEXT NOT NULL DEFAULT '',
    robot_station TEXT NOT NULL DEFAULT '',
    day TEXT NOT NULL DEFAULT '',
    shift TEXT NOT NULL DEFAULT '',
    event_type TEXT NOT NULL,
    order_ref TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settlements (
    record_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL DEFAULT '',
    employee_id TEXT NOT NULL,
    employee_code TEXT NOT NULL DEFAULT '',
    employee_name TEXT NOT NULL DEFAULT '',
    day TEXT NOT NULL DEFAULT '',
    shift TEXT NOT NULL DEFAULT '',
    robot_station TEXT NOT NULL DEFAULT '',
    clock_in_at TEXT NOT NULL,
    clock_out_at TEXT NOT NULL,
    worked_minutes REAL NOT NULL,
    worked_hours REAL NOT NULL,
    hourly_rate REAL NOT NULL,
    base_pay REAL NOT NULL,
    subsidy REAL NOT NULL,
    total_pay REAL NOT NULL,
    status TEXT NOT NULL DEFAULT '已核算待发放',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_shifts_slot ON shifts(day, shift);
CREATE INDEX IF NOT EXISTS idx_dispatch_logs_time ON dispatch_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_settlements_emp ON settlements(employee_id, created_at DESC);
"""

DAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
SHIFTS = ["早班", "中班", "晚班"]
SHIFT_TIMES = {
    "早班": "08:00-12:00",
    "中班": "12:30-16:30",
    "晚班": "17:00-21:00",
}
SHIFT_SUBSIDY = {
    "早班": 0.0,
    "中班": 0.0,
    "晚班": 12.0,
}
TRAINING_MODULES = [
    {"id": "M1", "title": "远程机械臂咖啡制作与安全急停规范", "minutes": 25},
    {"id": "M2", "title": "手冲与意式标准化出品协同实操", "minutes": 30},
    {"id": "M3", "title": "无障碍点单播报与顾客温情服务礼仪", "minutes": 20},
]

_LOCK = threading.Lock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def compute_settlement_amounts(
    worked_minutes: float,
    hourly_rate: float,
    shift: str = "早班",
) -> dict[str, float]:
    """Deterministic wage settlement formula (cent-accurate)."""
    minutes_clean = round(float(worked_minutes), 2)
    hours_clean = round(minutes_clean / 60.0, 4)
    base_pay = round(minutes_clean * float(hourly_rate) / 60.0, 2)
    subsidy = round(float(SHIFT_SUBSIDY.get(shift, 0.0)), 2)
    total_pay = round(base_pay + subsidy, 2)
    return {
        "worked_minutes": minutes_clean,
        "worked_hours": hours_clean,
        "hourly_rate": round(float(hourly_rate), 2),
        "base_pay": base_pay,
        "subsidy": subsidy,
        "total_pay": total_pay,
    }


def load_employees() -> list[dict[str, Any]]:
    if not EMPLOYEES_FILE.exists():
        return []
    return json.loads(EMPLOYEES_FILE.read_text(encoding="utf-8"))


def _sync_baristas_db(employees: list[dict[str, Any]]) -> None:
    ts = now_iso()
    with connect_db(SQLITE_DB) as conn:
        for e in employees:
            conn.execute(
                """
                INSERT INTO baristas (
                    employee_id, code, name, role_label, is_fictional,
                    specialty, accessibility_preference, support_channel, intro,
                    preferred_shift, hourly_rate, robot_station,
                    available_slots_json, training_modules_json,
                    training_completed, last_training_checkin, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(employee_id) DO UPDATE SET
                    code=excluded.code,
                    name=excluded.name,
                    role_label=excluded.role_label,
                    is_fictional=excluded.is_fictional,
                    specialty=excluded.specialty,
                    accessibility_preference=excluded.accessibility_preference,
                    support_channel=excluded.support_channel,
                    intro=excluded.intro,
                    preferred_shift=excluded.preferred_shift,
                    hourly_rate=excluded.hourly_rate,
                    robot_station=excluded.robot_station,
                    available_slots_json=excluded.available_slots_json,
                    training_modules_json=excluded.training_modules_json,
                    training_completed=excluded.training_completed,
                    last_training_checkin=excluded.last_training_checkin,
                    updated_at=excluded.updated_at
                """,
                (
                    e["id"],
                    e.get("code", e["id"]),
                    e.get("name", ""),
                    e.get("role_label", "残疾人同胞远程咖啡师"),
                    1 if e.get("is_fictional", True) else 0,
                    e.get("specialty", ""),
                    e.get("accessibility_preference", ""),
                    e.get("support_channel", ""),
                    e.get("intro", ""),
                    e.get("preferred_shift", ""),
                    float(e.get("hourly_rate", 0.0)),
                    e.get("robot_station", ""),
                    json.dumps(e.get("available_slots", []), ensure_ascii=False),
                    json.dumps(e.get("training_modules", []), ensure_ascii=False),
                    1 if e.get("training_completed") else 0,
                    e.get("last_training_checkin"),
                    ts,
                ),
            )


def _sync_shifts_and_settlements_db(state: dict[str, Any]) -> None:
    ts = now_iso()
    schedule = state.get("schedule") or {}
    assignments = schedule.get("assignments") or []
    active = state.get("active_sessions") or {}
    settlements = state.get("settlements") or []
    completed_slots = {(r.get("employee_id"), r.get("day"), r.get("shift")) for r in settlements}
    active_slots = {(s.get("employee_id"), s.get("day"), s.get("shift")) for s in active.values()}
    with connect_db(SQLITE_DB) as conn:
        conn.execute("DELETE FROM shifts")
        for a in assignments:
            key = (a["employee_id"], a["day"], a["shift"])
            st = "in_progress" if key in active_slots else ("completed" if key in completed_slots else "scheduled")
            conn.execute(
                """
                INSERT INTO shifts (
                    day, shift, slot, time_range, employee_id, employee_code,
                    employee_name, robot_station, preferred_match,
                    training_completed, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    a["day"],
                    a["shift"],
                    a.get("slot", f"{a['day']}-{a['shift']}"),
                    a.get("time_range", SHIFT_TIMES.get(a["shift"], "")),
                    a["employee_id"],
                    a.get("employee_code", ""),
                    a.get("employee_name", ""),
                    a.get("robot_station", ""),
                    1 if a.get("preferred_match") else 0,
                    1 if a.get("training_completed") else 0,
                    st,
                    ts,
                ),
            )
        for r in settlements:
            conn.execute(
                """
                INSERT OR IGNORE INTO settlements (
                    record_id, session_id, employee_id, employee_code, employee_name,
                    day, shift, robot_station, clock_in_at, clock_out_at,
                    worked_minutes, worked_hours, hourly_rate, base_pay,
                    subsidy, total_pay, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    r["record_id"],
                    r.get("session_id", ""),
                    r["employee_id"],
                    r.get("employee_code", ""),
                    r.get("employee_name", ""),
                    r.get("day", ""),
                    r.get("shift", ""),
                    r.get("robot_station", ""),
                    r.get("clock_in_at", ts),
                    r.get("clock_out_at", ts),
                    float(r.get("worked_minutes", 0.0)),
                    float(r.get("worked_hours", 0.0)),
                    float(r.get("hourly_rate", 0.0)),
                    float(r.get("base_pay", 0.0)),
                    float(r.get("subsidy", 0.0)),
                    float(r.get("total_pay", 0.0)),
                    r.get("status", "已核算待发放"),
                    r.get("clock_out_at", ts),
                ),
            )


def _record_dispatch_log(
    *,
    employee_id: str,
    employee_name: str,
    robot_station: str,
    day: str,
    shift: str,
    event_type: str,
    summary: str,
    order_ref: str = "",
    status: str = "completed",
    details: dict[str, Any] | None = None,
    log_id: str | None = None,
) -> dict[str, Any]:
    lid = log_id or f"DSP-{uuid.uuid4().hex[:8].upper()}"
    ts = now_iso()
    with connect_db(SQLITE_DB) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO dispatch_logs (
                log_id, employee_id, employee_name, robot_station,
                day, shift, event_type, order_ref, summary, status, details_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lid,
                employee_id,
                employee_name,
                robot_station,
                day,
                shift,
                event_type,
                order_ref,
                summary,
                status,
                json.dumps(details or {}, ensure_ascii=False),
                ts,
            ),
        )
    return {
        "log_id": lid,
        "employee_id": employee_id,
        "employee_name": employee_name,
        "robot_station": robot_station,
        "day": day,
        "shift": shift,
        "event_type": event_type,
        "order_ref": order_ref,
        "summary": summary,
        "status": status,
        "details": details or {},
        "created_at": ts,
    }


def save_employees(employees: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EMPLOYEES_FILE.write_text(
        json.dumps(employees, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _sync_baristas_db(employees)


def verify_schedule(
    assignments: list[dict[str, Any]],
    employees: list[dict[str, Any]],
    per_shift: int = 2,
) -> dict[str, Any]:
    """Verify 100% availability compliance, zero conflicts, and compute fairness stats."""
    emp_map = {e["id"]: e for e in employees}
    avail_violations: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    seen_emp_day: dict[tuple[str, str], str] = {}
    seen_emp_slot: set[tuple[str, str, str]] = set()
    emp_counts: dict[str, int] = {e["id"]: 0 for e in employees}
    pref_matches = 0

    for item in assignments:
        eid = item["employee_id"]
        day = item["day"]
        shift = item["shift"]
        slot_key = f"{day}-{shift}"
        emp = emp_map.get(eid)
        if not emp:
            avail_violations.append({"employee_id": eid, "slot": slot_key, "reason": "员工不存在"})
            continue
        if slot_key not in emp.get("available_slots", []):
            avail_violations.append(
                {
                    "employee_id": eid,
                    "name": emp.get("name", eid),
                    "slot": slot_key,
                    "reason": "超出本人可工作时段",
                }
            )
        if (eid, day, shift) in seen_emp_slot:
            conflicts.append({"employee_id": eid, "slot": slot_key, "reason": "同班次重复排班"})
        seen_emp_slot.add((eid, day, shift))

        if (eid, day) in seen_emp_day:
            conflicts.append(
                {
                    "employee_id": eid,
                    "slot": slot_key,
                    "reason": f"同日已排 {seen_emp_day[(eid, day)]}",
                }
            )
        seen_emp_day[(eid, day)] = shift

        emp_counts[eid] = emp_counts.get(eid, 0) + 1
        if emp.get("preferred_shift") == shift:
            pref_matches += 1

    total_slots = len(DAYS) * len(SHIFTS)
    target_assignments = total_slots * per_shift
    total_assigned = len(assignments)
    valid_count = total_assigned - len(avail_violations)
    satisfaction_rate = round((valid_count / total_assigned * 100.0) if total_assigned else 100.0, 2)
    pref_rate = round((pref_matches / total_assigned * 100.0) if total_assigned else 0.0, 2)
    counts = list(emp_counts.values()) if emp_counts else [0]

    return {
        "total_slots": total_slots,
        "target_assignments": target_assignments,
        "total_assignments": total_assigned,
        "availability_violations": avail_violations,
        "out_of_bounds_count": len(avail_violations),
        "conflicts": conflicts,
        "conflicts_count": len(conflicts),
        "availability_satisfaction_rate": satisfaction_rate,
        "preferred_shift_match_rate": pref_rate,
        "min_shifts_per_employee": min(counts),
        "max_shifts_per_employee": max(counts),
        "employee_shift_counts": emp_counts,
        "is_valid": len(avail_violations) == 0 and len(conflicts) == 0,
    }


def generate_weekly_schedule(
    employees: list[dict[str, Any]],
    *,
    per_shift: int = 2,
    prefer_trained: bool = True,
) -> dict[str, Any]:
    """Deterministic MRV + fairness-balanced scheduler guaranteeing 100% availability compliance."""
    if not employees:
        return {"per_shift": per_shift, "assignments": [], "metrics": verify_schedule([], [], per_shift)}

    all_slots: list[tuple[str, str, str]] = [
        (day, shift, f"{day}-{shift}") for day in DAYS for shift in SHIFTS
    ]
    # Order slots by Minimum Remaining Values (fewest eligible candidates first)
    slot_candidates: dict[str, list[dict[str, Any]]] = {}
    for _, _, slot_key in all_slots:
        slot_candidates[slot_key] = [
            e for e in employees if slot_key in e.get("available_slots", [])
        ]

    ordered_slots = sorted(
        all_slots,
        key=lambda item: (len(slot_candidates[item[2]]), DAYS.index(item[0]), SHIFTS.index(item[1])),
    )

    assigned_counts: dict[str, int] = {e["id"]: 0 for e in employees}
    assigned_days: dict[str, set[str]] = {e["id"]: set() for e in employees}
    slot_assignments: dict[str, list[str]] = {slot_key: [] for _, _, slot_key in all_slots}
    emp_map = {e["id"]: e for e in employees}

    for day, shift, slot_key in ordered_slots:
        candidates = [
            e
            for e in slot_candidates[slot_key]
            if day not in assigned_days[e["id"]] and e["id"] not in slot_assignments[slot_key]
        ]
        # Fairness first, then preferred shift, then training completion, then stable ID
        candidates.sort(
            key=lambda e: (
                assigned_counts[e["id"]],
                0 if e.get("preferred_shift") == shift else 1,
                0 if (not prefer_trained or e.get("training_completed")) else 1,
                e["id"],
            )
        )
        chosen = candidates[:per_shift]
        for emp in chosen:
            eid = emp["id"]
            slot_assignments[slot_key].append(eid)
            assigned_counts[eid] += 1
            assigned_days[eid].add(day)

    # Local 1-step swap repair if any slot is short of per_shift
    for day, shift, slot_key in ordered_slots:
        while len(slot_assignments[slot_key]) < per_shift:
            repaired = False
            for cand in slot_candidates[slot_key]:
                cid = cand["id"]
                if cid in slot_assignments[slot_key]:
                    continue
                if day not in assigned_days[cid]:
                    slot_assignments[slot_key].append(cid)
                    assigned_counts[cid] += 1
                    assigned_days[cid].add(day)
                    repaired = True
                    break
                # Try moving cid from its other shift on the same day if another free employee can take it
                for other_shift in SHIFTS:
                    other_slot = f"{day}-{other_shift}"
                    if other_slot == slot_key or cid not in slot_assignments[other_slot]:
                        continue
                    replacements = [
                        r
                        for r in slot_candidates[other_slot]
                        if day not in assigned_days[r["id"]] and r["id"] not in slot_assignments[other_slot]
                    ]
                    if replacements:
                        replacements.sort(
                            key=lambda r: (
                                assigned_counts[r["id"]],
                                0 if r.get("preferred_shift") == other_shift else 1,
                                r["id"],
                            )
                        )
                        rep = replacements[0]
                        slot_assignments[other_slot].remove(cid)
                        slot_assignments[other_slot].append(rep["id"])
                        assigned_days[rep["id"]].add(day)
                        assigned_counts[rep["id"]] += 1

                        slot_assignments[slot_key].append(cid)
                        repaired = True
                        break
                if repaired:
                    break
            if not repaired:
                break

    assignments: list[dict[str, Any]] = []
    for day in DAYS:
        for shift in SHIFTS:
            slot_key = f"{day}-{shift}"
            for eid in slot_assignments[slot_key]:
                emp = emp_map[eid]
                assignments.append(
                    {
                        "day": day,
                        "shift": shift,
                        "slot": slot_key,
                        "time_range": SHIFT_TIMES[shift],
                        "employee_id": eid,
                        "employee_code": emp.get("code", eid),
                        "employee_name": emp.get("name", eid),
                        "robot_station": emp.get("robot_station", "1号手冲协同工位"),
                        "preferred_match": emp.get("preferred_shift") == shift,
                        "training_completed": bool(emp.get("training_completed", False)),
                    }
                )

    metrics = verify_schedule(assignments, employees, per_shift=per_shift)
    return {
        "generated_at": _now_iso(),
        "per_shift": per_shift,
        "prefer_trained": prefer_trained,
        "assignments": assignments,
        "metrics": metrics,
    }


def _default_state(employees: list[dict[str, Any]]) -> dict[str, Any]:
    schedule = generate_weekly_schedule(employees, per_shift=2, prefer_trained=True)
    return {
        "schedule": schedule,
        "active_sessions": {},
        "settlements": [],
        "last_explanation": None,
    }


def load_state() -> dict[str, Any]:
    employees = load_employees()
    if not STATE_FILE.exists():
        state = _default_state(employees)
        save_state(state)
        return state
    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    if "schedule" not in state or not state["schedule"].get("assignments"):
        state["schedule"] = generate_weekly_schedule(employees, per_shift=2, prefer_trained=True)
        save_state(state)
    return state


def save_state(state: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _sync_shifts_and_settlements_db(state)


def _bootstrap_sqlite() -> None:
    init_db(SQLITE_DB, CAFE_SCHEMA_SQL)
    employees = load_employees()
    _sync_baristas_db(employees)
    state = load_state()
    _sync_shifts_and_settlements_db(state)

    # Seed idempotent baseline robot dispatch/handover/intervention logs for fictional 残疾人同胞 baristas
    demo_logs = [
        ("DSP-DEMO-001", "EMP-001", "星禾晨光", "1号手冲协同工位", "周一", "早班", "handover_in", "SHF-MON-AM", "残疾人同胞「星禾晨光」远程接管 1号手冲协同工位并完成语音自检", "completed", {"channel": "读屏与语音播报"}),
        ("DSP-DEMO-002", "EMP-001", "星禾晨光", "1号手冲协同工位", "周一", "早班", "order_dispatch", "COF-20261218-01", "机械臂接单手冲耶加雪菲（中烘），远程控水三段式注水出品完成", "completed", {"water_temp_c": 92, "cups": 1}),
        ("DSP-DEMO-003", "EMP-002", "云朵拿铁", "2号意式萃取工位", "周二", "中班", "order_dispatch", "COF-20261218-08", "机械臂接单燕麦拿铁拉花，残疾人同胞「云朵拿铁」远程复核奶泡质地合格", "completed", {"milk_temp_c": 60, "cups": 2}),
        ("DSP-DEMO-004", "EMP-004", "暖阳松果", "4号冷萃出品工位", "周二", "早班", "exception_intervention", "COF-20261218-12", "萃取压力触发阈值告警，残疾人同胞「暖阳松果」远程一键暂停并微调研磨度后恢复出品", "resolved", {"pressure_bar": 8.8, "action": "remote_pause_and_recalibrate"}),
        ("DSP-DEMO-005", "EMP-003", "清风麦穗", "3号微奶泡拉花工位", "周一", "晚班", "handover_out", "SHF-MON-PM", "晚班结束完成工位清洗确认与远程交接归档", "completed", {"clean_check": True}),
    ]
    for lid, eid, ename, station, day, shift, etype, oref, summ, st, det in demo_logs:
        _record_dispatch_log(
            log_id=lid,
            employee_id=eid,
            employee_name=ename,
            robot_station=station,
            day=day,
            shift=shift,
            event_type=etype,
            order_ref=oref,
            summary=summ,
            status=st,
            details=det,
        )

    sync_directory_files(
        SQLITE_DB,
        order_code=ORDER_CODE,
        base_dir=BASE_DIR,
        targets=[
            ("data/employees.json", "barista_profiles"),
            ("data/state.json", "schedule_state"),
            ("data/exports", "settlement_export"),
            ("static/index.html", "accessible_ui"),
            ("screenshots", "screenshot"),
            ("ONE_PAGER.md", "doc"),
            ("DEMO_SCRIPT_5MIN.md", "doc"),
        ],
    )
    with connect_db(SQLITE_DB) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM audit_events WHERE order_code = ?", (ORDER_CODE,)).fetchone()[0]
    if cnt == 0:
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="db_bootstrap",
            summary=f"初始化助残机器人咖啡厅 SQLite，同步 {len(employees)} 位残疾人同胞档案与 {len(state['schedule'].get('assignments', []))} 条班次记录",
            payload={"baristas": len(employees), "shifts": len(state["schedule"].get("assignments", []))},
        )


def _deterministic_explanation(schedule: dict[str, Any], employees: list[dict[str, Any]]) -> str:
    m = schedule.get("metrics", {})
    trained_cnt = sum(1 for e in employees if e.get("training_completed"))
    untrained = [e["name"] for e in employees if not e.get("training_completed")]
    untrained_note = (
        f"目前已有 {trained_cnt}/20 位残疾人同胞完成全部岗前无障碍协同培训；"
        + (f"待完成培训确认的同胞（{'、'.join(untrained[:5])}{'等' if len(untrained) > 5 else ''}）建议在上岗前完成在线培训打卡。" if untrained else "全员均已完成培训。")
    )
    return (
        f"【智能排班综合说明】本周共完成 {m.get('total_assignments', 0)} 班次远程协同排班，"
        f"严格遵循每一位残疾人同胞申报的可工作时段，时段满足率 {m.get('availability_satisfaction_rate', 100.0)}%，"
        f"时间冲突 {m.get('conflicts_count', 0)} 项、越界排班 {m.get('out_of_bounds_count', 0)} 项。"
        f"每位同胞每周排班 {m.get('min_shifts_per_employee', 0)}~{m.get('max_shifts_per_employee', 0)} 班，"
        f"偏好班次匹配率达 {m.get('preferred_shift_match_rate', 0)}%，兼顾作息平衡与收入公平。"
        f"{untrained_note}"
    )


class GenerateScheduleReq(BaseModel):
    per_shift: int = Field(default=2, ge=1, le=4)
    prefer_trained: bool = True


class AdjustScheduleReq(BaseModel):
    day: str
    shift: str
    action: Literal["add", "remove", "replace"]
    employee_id: str
    replace_employee_id: str | None = None


class TrainingToggleReq(BaseModel):
    employee_id: str
    module_id: str | None = None
    completed: bool = True
    complete_all: bool = False


class ClockInReq(BaseModel):
    employee_id: str
    shift: str | None = None
    day: str | None = None


class ClockOutReq(BaseModel):
    employee_id: str
    override_minutes: float | None = Field(default=None, gt=0, le=1440)


class DispatchLogReq(BaseModel):
    employee_id: str
    event_type: Literal["order_dispatch", "handover_in", "handover_out", "exception_intervention"]
    summary: str = Field(min_length=2, max_length=300)
    order_ref: str = Field(default="", max_length=60)
    day: str | None = None
    shift: str | None = None
    status: str = Field(default="completed", max_length=32)
    details: dict[str, Any] = Field(default_factory=dict)


_bootstrap_sqlite()


app = FastAPI(
    title="助残机器人咖啡厅远程上岗排班系统",
    description="T06 数命 SPU 社区 · 残疾人同胞远程咖啡师无障碍排班、培训与工时结算平台",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    employees = load_employees()
    cfg = get_llm_config()
    return {
        "status": "ok",
        "service": "order_34_cafe_shift",
        "title": "助残机器人咖啡厅远程上岗排班系统",
        "port": 8034,
        "employees_count": len(employees),
        "llm_model": cfg["model"],
        "timestamp": _now_iso(),
    }


@app.get("/")
def serve_index() -> FileResponse:
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="前端页面未找到")
    return FileResponse(index_path)


@app.get("/api/bootstrap")
def get_bootstrap() -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        state = load_state()
        return {
            "days": DAYS,
            "shifts": SHIFTS,
            "shift_times": SHIFT_TIMES,
            "shift_subsidy": SHIFT_SUBSIDY,
            "training_modules": TRAINING_MODULES,
            "employees": employees,
            "schedule": state["schedule"],
            "active_sessions": state["active_sessions"],
            "settlements": state["settlements"],
            "settlement_summary": _summarize_settlements(state["settlements"]),
            "last_explanation": state.get("last_explanation"),
        }


@app.get("/api/employees")
def list_employees() -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        state = load_state()
        return {
            "count": len(employees),
            "employees": employees,
            "active_sessions": state["active_sessions"],
        }


@app.get("/api/schedule")
def get_schedule() -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        return state["schedule"]


@app.post("/api/schedule/generate")
def api_generate_schedule(req: GenerateScheduleReq) -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        state = load_state()
        schedule = generate_weekly_schedule(
            employees,
            per_shift=req.per_shift,
            prefer_trained=req.prefer_trained,
        )
        state["schedule"] = schedule
        save_state(state)
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="schedule_generated",
            summary=f"生成周排班表（每班 {req.per_shift} 人，共 {schedule['metrics']['total_assignments']} 班次，时段满足率 {schedule['metrics']['availability_satisfaction_rate']}%）",
            payload={"per_shift": req.per_shift, "prefer_trained": req.prefer_trained, "total_assignments": schedule["metrics"]["total_assignments"]},
        )
        return schedule


@app.post("/api/schedule/adjust")
def api_adjust_schedule(req: AdjustScheduleReq) -> dict[str, Any]:
    if req.day not in DAYS or req.shift not in SHIFTS:
        raise HTTPException(status_code=400, detail="无效的星期或班次名称")

    with _LOCK:
        employees = load_employees()
        emp_map = {e["id"]: e for e in employees}
        state = load_state()
        schedule = state["schedule"]
        assignments = list(schedule.get("assignments", []))
        slot_key = f"{req.day}-{req.shift}"

        def _validate_add(eid: str, ignoring_eid: str | None = None) -> dict[str, Any]:
            emp = emp_map.get(eid)
            if not emp:
                raise HTTPException(status_code=404, detail=f"未找到工号 {eid} 的残疾人同胞档案")
            if slot_key not in emp.get("available_slots", []):
                raise HTTPException(
                    status_code=400,
                    detail=f"无法排入：残疾人同胞「{emp['name']}」在 {slot_key} 未登记可工作时段，系统保障 100% 时段契合。",
                )
            for a in assignments:
                if a["employee_id"] == ignoring_eid and a["day"] == req.day and a["shift"] == req.shift:
                    continue
                if a["employee_id"] == eid and a["day"] == req.day:
                    if a["shift"] == req.shift:
                        raise HTTPException(
                            status_code=400,
                            detail=f"「{emp['name']}」已在 {slot_key} 班次中，无需重复排入。",
                        )
                    raise HTTPException(
                        status_code=400,
                        detail=f"无法排入：残疾人同胞「{emp['name']}」在{req.day}已安排{a['shift']}，同一天不建议连班以保障充分休息。",
                    )
            return emp

        if req.action == "remove":
            before = len(assignments)
            assignments = [
                a
                for a in assignments
                if not (
                    a["day"] == req.day
                    and a["shift"] == req.shift
                    and a["employee_id"] == req.employee_id
                )
            ]
            if len(assignments) == before:
                raise HTTPException(status_code=404, detail="该班次中未找到指定员工")

        elif req.action == "add":
            emp = _validate_add(req.employee_id)
            assignments.append(
                {
                    "day": req.day,
                    "shift": req.shift,
                    "slot": slot_key,
                    "time_range": SHIFT_TIMES[req.shift],
                    "employee_id": emp["id"],
                    "employee_code": emp["code"],
                    "employee_name": emp["name"],
                    "robot_station": emp.get("robot_station", "1号手冲协同工位"),
                    "preferred_match": emp.get("preferred_shift") == req.shift,
                    "training_completed": bool(emp.get("training_completed", False)),
                }
            )

        elif req.action == "replace":
            if not req.replace_employee_id:
                raise HTTPException(status_code=400, detail="替换操作必须提供 replace_employee_id")
            new_emp = _validate_add(req.replace_employee_id, ignoring_eid=req.employee_id)
            replaced = False
            new_assignments = []
            for a in assignments:
                if (
                    a["day"] == req.day
                    and a["shift"] == req.shift
                    and a["employee_id"] == req.employee_id
                ):
                    new_assignments.append(
                        {
                            "day": req.day,
                            "shift": req.shift,
                            "slot": slot_key,
                            "time_range": SHIFT_TIMES[req.shift],
                            "employee_id": new_emp["id"],
                            "employee_code": new_emp["code"],
                            "employee_name": new_emp["name"],
                            "robot_station": new_emp.get("robot_station", "1号手冲协同工位"),
                            "preferred_match": new_emp.get("preferred_shift") == req.shift,
                            "training_completed": bool(new_emp.get("training_completed", False)),
                        }
                    )
                    replaced = True
                else:
                    new_assignments.append(a)
            if not replaced:
                raise HTTPException(status_code=404, detail="未找到需要替换的原班次员工")
            assignments = new_assignments

        # Keep assignments neatly sorted
        assignments.sort(
            key=lambda a: (DAYS.index(a["day"]), SHIFTS.index(a["shift"]), a["employee_id"])
        )
        per_shift = schedule.get("per_shift", 2)
        metrics = verify_schedule(assignments, employees, per_shift=per_shift)
        if not metrics["is_valid"]:
            raise HTTPException(status_code=400, detail="排班校验未通过，请检查时段冲突")

        schedule["assignments"] = assignments
        schedule["metrics"] = metrics
        schedule["updated_at"] = _now_iso()
        state["schedule"] = schedule
        save_state(state)
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="schedule_adjusted",
            summary=f"手动调班落盘：{req.day}-{req.shift} {req.action} {req.employee_id}",
            payload={"day": req.day, "shift": req.shift, "action": req.action, "employee_id": req.employee_id, "replace_employee_id": req.replace_employee_id},
        )
        return schedule


@app.post("/api/schedule/explain")
async def api_explain_schedule() -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        state = load_state()
        schedule = state["schedule"]

    metrics = schedule.get("metrics", {})
    trained_cnt = sum(1 for e in employees if e.get("training_completed"))
    prompt = (
        "你是“助残机器人咖啡厅（T06 数命 SPU 社区）”的排班协同助手。\n"
        "重要原则：必须使用“残疾人同胞”这一尊重、温暖、平等的称呼，严禁任何歧视性或居高临下的措辞。\n"
        f"当前排班数据：共 {len(employees)} 位残疾人同胞远程咖啡师，本周共排定 {metrics.get('total_assignments', 0)} 班次，"
        f"可工作时段满足率 {metrics.get('availability_satisfaction_rate', 100.0)}%，"
        f"冲突数 {metrics.get('conflicts_count', 0)}，越界数 {metrics.get('out_of_bounds_count', 0)}，"
        f"偏好班次匹配率 {metrics.get('preferred_shift_match_rate', 0)}%，"
        f"每人每周班次分布 {metrics.get('min_shifts_per_employee', 0)}~{metrics.get('max_shifts_per_employee', 0)} 班，"
        f"已完成全部培训 {trained_cnt}/{len(employees)} 位。\n"
        "请用 150-220 字输出一段适合读屏软件朗读的中文排班点评：1) 肯定可工作时段100%契合与作息均衡；"
        "2) 提示未完成培训模块的同胞记得上线前打卡培训；3) 给出温和的远程上岗协作鼓励。纯文本输出，不要使用 Markdown 符号。"
    )

    source = "deepseek-1214"
    explanation = ""
    try:
        res = await async_chat_completion(
            [{"role": "user", "content": prompt}],
            temperature=0.35,
            max_tokens=1500,
            timeout=25.0,
        )
        explanation = (res.get("content") or "").strip()
        source = res.get("model", "deepseek-1214")
        if not explanation:
            raise ValueError("empty LLM explanation")
    except Exception:
        explanation = _deterministic_explanation(schedule, employees)
        source = "deterministic_fallback"

    with _LOCK:
        state = load_state()
        state["last_explanation"] = {
            "text": explanation,
            "source": source,
            "generated_at": _now_iso(),
        }
        save_state(state)
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="schedule_explained",
            summary=f"生成无障碍排班语音点评（source={source}）",
            payload={"source": source, "length": len(explanation)},
        )
    return state["last_explanation"]


@app.post("/api/training/toggle")
def api_toggle_training(req: TrainingToggleReq) -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        target = next((e for e in employees if e["id"] == req.employee_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="未找到指定残疾人同胞档案")

        modules = target.get("training_modules", [])
        if req.complete_all:
            for m in modules:
                m["completed"] = True
                m["completed_at"] = _now_iso()
        elif req.module_id:
            found = False
            for m in modules:
                if m["id"] == req.module_id:
                    m["completed"] = req.completed
                    m["completed_at"] = _now_iso() if req.completed else None
                    found = True
                    break
            if not found:
                raise HTTPException(status_code=404, detail=f"未找到培训模块 {req.module_id}")
        else:
            raise HTTPException(status_code=400, detail="请指定 module_id 或 complete_all=true")

        target["training_completed"] = all(m.get("completed", False) for m in modules)
        target["last_training_checkin"] = _now_iso()
        save_employees(employees)

        # Sync training flag into current schedule view
        state = load_state()
        for a in state["schedule"].get("assignments", []):
            if a["employee_id"] == target["id"]:
                a["training_completed"] = target["training_completed"]
        save_state(state)
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="training_updated",
            summary=f"更新残疾人同胞「{target['name']}」岗前无障碍培训状态（completed={target['training_completed']}）",
            payload={"employee_id": target["id"], "module_id": req.module_id, "complete_all": req.complete_all, "training_completed": target["training_completed"]},
        )
        return {"employee": target}


@app.get("/api/attendance/status")
def api_attendance_status() -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        return {
            "active_sessions": state["active_sessions"],
            "settlements": state["settlements"],
            "summary": _summarize_settlements(state["settlements"]),
        }


@app.post("/api/attendance/clock-in")
def api_clock_in(req: ClockInReq) -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        emp = next((e for e in employees if e["id"] == req.employee_id), None)
        if not emp:
            raise HTTPException(status_code=404, detail="未找到该残疾人同胞档案")

        state = load_state()
        active = state.setdefault("active_sessions", {})
        if req.employee_id in active:
            raise HTTPException(
                status_code=400,
                detail=f"残疾人同胞「{emp['name']}」已在岗计时中，请勿重复打卡。",
            )

        shift = req.shift or emp.get("preferred_shift", "早班")
        if shift not in SHIFTS:
            shift = "早班"
        day = req.day or DAYS[datetime.now().weekday()]
        session = {
            "session_id": f"SES-{uuid.uuid4().hex[:8].upper()}",
            "employee_id": emp["id"],
            "employee_code": emp["code"],
            "employee_name": emp["name"],
            "day": day,
            "shift": shift,
            "robot_station": emp.get("robot_station", "1号手冲协同工位"),
            "hourly_rate": emp["hourly_rate"],
            "clock_in_at": _now_iso(),
            "training_completed": bool(emp.get("training_completed", False)),
        }
        active[req.employee_id] = session
        save_state(state)
        _record_dispatch_log(
            employee_id=emp["id"],
            employee_name=emp["name"],
            robot_station=session["robot_station"],
            day=day,
            shift=shift,
            event_type="handover_in",
            order_ref=session["session_id"],
            summary=f"残疾人同胞「{emp['name']}」开启 {day}{shift} 远程工位上岗打卡",
            status="active",
            details={"session_id": session["session_id"], "hourly_rate": emp["hourly_rate"]},
        )
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="clock_in",
            summary=f"上岗打卡落盘：{emp['name']}（{day}-{shift} / {session['robot_station']}）",
            payload={"employee_id": emp["id"], "session_id": session["session_id"], "day": day, "shift": shift},
        )
        return {"message": f"已为残疾人同胞「{emp['name']}」开启{day}{shift}上岗计时", "session": session}


@app.post("/api/attendance/clock-out")
def api_clock_out(req: ClockOutReq) -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        emp = next((e for e in employees if e["id"] == req.employee_id), None)
        if not emp:
            raise HTTPException(status_code=404, detail="未找到该残疾人同胞档案")

        state = load_state()
        active = state.setdefault("active_sessions", {})
        session = active.get(req.employee_id)
        if not session:
            raise HTTPException(
                status_code=400,
                detail=f"残疾人同胞「{emp['name']}」当前尚未打卡上岗，无法结算。",
            )

        clock_out_iso = _now_iso()
        if req.override_minutes is not None:
            worked_minutes = round(float(req.override_minutes), 2)
        else:
            t_in = _parse_iso(session["clock_in_at"])
            t_out = _parse_iso(clock_out_iso)
            elapsed_min = (t_out - t_in).total_seconds() / 60.0
            worked_minutes = max(0.01, round(elapsed_min, 2))

        amounts = compute_settlement_amounts(
            worked_minutes=worked_minutes,
            hourly_rate=session["hourly_rate"],
            shift=session["shift"],
        )

        record = {
            "record_id": f"PAY-{uuid.uuid4().hex[:8].upper()}",
            "session_id": session["session_id"],
            "employee_id": session["employee_id"],
            "employee_code": session["employee_code"],
            "employee_name": session["employee_name"],
            "role_label": "残疾人同胞远程咖啡师",
            "day": session["day"],
            "shift": session["shift"],
            "robot_station": session["robot_station"],
            "clock_in_at": session["clock_in_at"],
            "clock_out_at": clock_out_iso,
            "worked_minutes": amounts["worked_minutes"],
            "worked_hours": amounts["worked_hours"],
            "hourly_rate": amounts["hourly_rate"],
            "base_pay": amounts["base_pay"],
            "subsidy": amounts["subsidy"],
            "total_pay": amounts["total_pay"],
            "formula": "round(worked_minutes * hourly_rate / 60, 2) + subsidy",
            "status": "已核算待发放",
        }
        del active[req.employee_id]
        state.setdefault("settlements", []).insert(0, record)
        save_state(state)
        _record_dispatch_log(
            employee_id=emp["id"],
            employee_name=emp["name"],
            robot_station=record["robot_station"],
            day=record["day"],
            shift=record["shift"],
            event_type="handover_out",
            order_ref=record["record_id"],
            summary=f"残疾人同胞「{emp['name']}」完成 {record['day']}{record['shift']} 交接并核算工时 {amounts['worked_minutes']} 分钟（¥{amounts['total_pay']:.2f}）",
            status="completed",
            details={"record_id": record["record_id"], "worked_minutes": amounts["worked_minutes"], "total_pay": amounts["total_pay"]},
        )
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type="clock_out_settled",
            summary=f"下班结算落盘：{emp['name']}（{record['record_id']}，¥{amounts['total_pay']:.2f}）",
            payload={"record_id": record["record_id"], "employee_id": emp["id"], "worked_minutes": amounts["worked_minutes"], "total_pay": amounts["total_pay"]},
        )
        return {
            "message": f"残疾人同胞「{emp['name']}」已下班结算：工时 {amounts['worked_minutes']} 分钟，实结 ¥{amounts['total_pay']:.2f}",
            "record": record,
            "summary": _summarize_settlements(state["settlements"]),
        }


def _summarize_settlements(records: list[dict[str, Any]]) -> dict[str, Any]:
    total_minutes = round(sum(float(r.get("worked_minutes", 0.0)) for r in records), 2)
    total_hours = round(total_minutes / 60.0, 4)
    total_base = round(sum(float(r.get("base_pay", 0.0)) for r in records), 2)
    total_subsidy = round(sum(float(r.get("subsidy", 0.0)) for r in records), 2)
    total_pay = round(sum(float(r.get("total_pay", 0.0)) for r in records), 2)
    return {
        "total_records": len(records),
        "total_minutes": total_minutes,
        "total_hours": total_hours,
        "total_base_pay": total_base,
        "total_subsidy": total_subsidy,
        "total_pay": total_pay,
    }


@app.get("/api/settlement/records")
def api_settlement_records(employee_id: str | None = Query(default=None)) -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        records = state.get("settlements", [])
        if employee_id:
            records = [r for r in records if r["employee_id"] == employee_id]
        return {
            "records": records,
            "summary": _summarize_settlements(records),
        }


@app.get("/api/settlement/export.csv")
def api_export_settlement_csv() -> StreamingResponse:
    with _LOCK:
        state = load_state()
        records = state.get("settlements", [])

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "结算单号",
            "员工编号",
            "工号",
            "称呼",
            "岗位身份",
            "星期",
            "班次",
            "协同工位",
            "上岗时间",
            "下班时间",
            "工时(分钟)",
            "折算工时(小时)",
            "时薪标准(元/时)",
            "基础薪资(元)",
            "班次关怀津贴(元)",
            "结算总额(元)",
            "状态",
        ]
    )
    for r in records:
        writer.writerow(
            [
                r["record_id"],
                r["employee_id"],
                r["employee_code"],
                r["employee_name"],
                r.get("role_label", "残疾人同胞远程咖啡师"),
                r["day"],
                r["shift"],
                r["robot_station"],
                r["clock_in_at"],
                r["clock_out_at"],
                f"{r['worked_minutes']:.2f}",
                f"{r['worked_hours']:.4f}",
                f"{r['hourly_rate']:.2f}",
                f"{r['base_pay']:.2f}",
                f"{r['subsidy']:.2f}",
                f"{r['total_pay']:.2f}",
                r["status"],
            ]
        )
    csv_bytes = ("\ufeff" + output.getvalue()).encode("utf-8")
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    export_file = EXPORT_DIR / "cafe_settlement_report.csv"
    export_file.write_bytes(csv_bytes)
    register_file_asset(
        SQLITE_DB,
        order_code=ORDER_CODE,
        file_path=export_file,
        base_dir=BASE_DIR,
        category="settlement_export",
        meta={"records_count": len(records)},
    )
    log_audit(
        SQLITE_DB,
        order_code=ORDER_CODE,
        event_type="settlement_exported",
        summary=f"导出工时结算 CSV 报表（共 {len(records)} 条记录）",
        payload={"records_count": len(records), "size_bytes": len(csv_bytes)},
    )
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="cafe_settlement_report.csv"'},
    )


@app.get("/api/dispatch/logs")
def api_list_dispatch_logs(
    employee_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if employee_id:
        clauses.append("employee_id = ?")
        params.append(employee_id)
    if event_type:
        clauses.append("event_type = ?")
        params.append(event_type)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect_db(SQLITE_DB) as conn:
        rows = conn.execute(
            f"SELECT * FROM dispatch_logs {where} ORDER BY created_at DESC LIMIT ?",
            [*params, limit],
        ).fetchall()
    logs = [
        {
            "log_id": r["log_id"],
            "employee_id": r["employee_id"],
            "employee_name": r["employee_name"],
            "robot_station": r["robot_station"],
            "day": r["day"],
            "shift": r["shift"],
            "event_type": r["event_type"],
            "order_ref": r["order_ref"],
            "summary": r["summary"],
            "status": r["status"],
            "details": json.loads(r["details_json"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]
    return {"count": len(logs), "logs": logs}


@app.post("/api/dispatch/logs")
def api_create_dispatch_log(req: DispatchLogReq) -> dict[str, Any]:
    with _LOCK:
        employees = load_employees()
        emp = next((e for e in employees if e["id"] == req.employee_id), None)
        if not emp:
            raise HTTPException(status_code=404, detail="未找到指定残疾人同胞档案")
        day = req.day or DAYS[datetime.now().weekday()]
        shift = req.shift or emp.get("preferred_shift", "早班")
        entry = _record_dispatch_log(
            employee_id=emp["id"],
            employee_name=emp["name"],
            robot_station=emp.get("robot_station", "1号手冲协同工位"),
            day=day,
            shift=shift,
            event_type=req.event_type,
            order_ref=req.order_ref,
            summary=req.summary,
            status=req.status,
            details=req.details,
        )
        log_audit(
            SQLITE_DB,
            order_code=ORDER_CODE,
            event_type=f"dispatch_{req.event_type}",
            summary=f"记录机器人协同日志：{emp['name']}（{req.event_type}）",
            payload={"log_id": entry["log_id"], "employee_id": emp["id"], "event_type": req.event_type},
        )
        return {"log": entry}




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8034)
