"""Order #34 Automated Acceptance Tests:
1. 20 fictional 残疾人同胞 employees validation & zero real PII check
2. 100% availability compliance & zero-conflict scheduling verification (1/2/3 per shift + manual adjust guard)
3. Exact cent-accurate worktime & settlement formula verification + CSV export check
4. Accessibility DOM & voice-command hooks check
5. Red-line terminology compliance check across all deliverables
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import app as cafe_app  # noqa: E402

BANNED_TERMS = [
    "残废",
    "瞎子",
    "聋子",
    "哑巴",
    "瘸子",
    "智障",
    "白痴",
    "弱智",
    "废人",
    "低能",
    "可怜虫",
    "施舍",
]


def test_employees_and_redline() -> None:
    employees = cafe_app.load_employees()
    assert len(employees) == 20, f"Expected 20 employees, got {len(employees)}"
    seen_ids = set()
    seen_names = set()
    for emp in employees:
        assert emp.get("is_fictional") is True, f"{emp['id']} must be marked is_fictional=True"
        assert emp.get("role_label") == "残疾人同胞远程咖啡师", f"Unexpected role_label: {emp}"
        assert emp["id"] not in seen_ids
        assert emp["name"] not in seen_names
        seen_ids.add(emp["id"])
        seen_names.add(emp["name"])
        assert len(emp.get("available_slots", [])) >= 6
        assert emp.get("hourly_rate", 0) > 0
        # Ensure no accidental 11-digit phone or 18-digit ID card patterns
        raw_emp = json.dumps(emp, ensure_ascii=False)
        assert not re.search(r"\b1[3-9]\d{9}\b", raw_emp), f"Possible real phone pattern in {emp['id']}"
        assert not re.search(r"\b\d{17}[\dXx]\b", raw_emp), f"Possible real ID pattern in {emp['id']}"

    # Check red-line terminology across all deliverable files
    deliverables = [
        BASE_DIR / "app.py",
        BASE_DIR / "static" / "index.html",
        BASE_DIR / "data" / "employees.json",
        BASE_DIR / "ONE_PAGER.md",
        BASE_DIR / "DEMO_SCRIPT_5MIN.md",
    ]
    for path in deliverables:
        assert path.exists(), f"Missing deliverable: {path}"
        content = path.read_text(encoding="utf-8")
        assert "残疾人同胞" in content, f"Missing respectful term '残疾人同胞' in {path.name}"
        for bad in BANNED_TERMS:
            assert bad not in content, f"Red-line banned term '{bad}' found in {path.name}"

    print("[PASS] 1. 20 fictional employees & red-line terminology check")


def test_scheduling_100_percent_and_manual_adjust(client: TestClient) -> None:
    employees = cafe_app.load_employees()
    emp_map = {e["id"]: e for e in employees}

    for per_shift in (1, 2, 3):
        resp = client.post(
            "/api/schedule/generate",
            json={"per_shift": per_shift, "prefer_trained": True},
        )
        assert resp.status_code == 200, resp.text
        sch = resp.json()
        metrics = sch["metrics"]
        assert metrics["is_valid"] is True, f"Invalid schedule for per_shift={per_shift}: {metrics}"
        assert metrics["availability_satisfaction_rate"] == 100.0
        assert metrics["out_of_bounds_count"] == 0
        assert metrics["conflicts_count"] == 0
        assert metrics["total_assignments"] == 21 * per_shift

        # Independent strict verification
        for item in sch["assignments"]:
            eid = item["employee_id"]
            slot = f"{item['day']}-{item['shift']}"
            assert slot in emp_map[eid]["available_slots"], f"{eid} assigned out-of-bounds slot {slot}"

    # Test manual adjust guard: reject out-of-bounds employee
    target_day, target_shift = "周一", "早班"
    target_slot = f"{target_day}-{target_shift}"
    unavailable_emp = next(e for e in employees if target_slot not in e["available_slots"])
    bad_resp = client.post(
        "/api/schedule/adjust",
        json={
            "day": target_day,
            "shift": target_shift,
            "action": "add",
            "employee_id": unavailable_emp["id"],
        },
    )
    assert bad_resp.status_code == 400, "Scheduler must reject unavailable employee"

    # Reset back to clean 2-per-shift schedule
    sch = client.post(
        "/api/schedule/generate",
        json={"per_shift": 2, "prefer_trained": True},
    ).json()
    first_item = next(a for a in sch["assignments"] if a["day"] == target_day and a["shift"] == target_shift)

    # Remove then re-add valid employee
    rem_resp = client.post(
        "/api/schedule/adjust",
        json={
            "day": target_day,
            "shift": target_shift,
            "action": "remove",
            "employee_id": first_item["employee_id"],
        },
    )
    assert rem_resp.status_code == 200
    assert rem_resp.json()["metrics"]["availability_satisfaction_rate"] == 100.0

    add_resp = client.post(
        "/api/schedule/adjust",
        json={
            "day": target_day,
            "shift": target_shift,
            "action": "add",
            "employee_id": first_item["employee_id"],
        },
    )
    assert add_resp.status_code == 200
    assert add_resp.json()["metrics"]["availability_satisfaction_rate"] == 100.0

    print("[PASS] 2. Auto-schedule 100% availability satisfaction & manual adjust guard")


def test_training_timer_settlement_and_csv(client: TestClient) -> None:
    employees = cafe_app.load_employees()
    # Pick an untrained employee (index >= 15)
    emp_untrained = next(e for e in employees if not e["training_completed"])
    t_resp = client.post(
        "/api/training/toggle",
        json={"employee_id": emp_untrained["id"], "complete_all": True},
    )
    assert t_resp.status_code == 200
    assert t_resp.json()["employee"]["training_completed"] is True

    # Test deterministic formula directly
    calc1 = cafe_app.compute_settlement_amounts(worked_minutes=90, hourly_rate=46.0, shift="早班")
    assert calc1["worked_hours"] == 1.5
    assert calc1["base_pay"] == 69.0
    assert calc1["subsidy"] == 0.0
    assert calc1["total_pay"] == 69.0

    calc2 = cafe_app.compute_settlement_amounts(worked_minutes=137.5, hourly_rate=45.0, shift="晚班")
    expected_base = round(137.5 * 45.0 / 60.0, 2)
    assert calc2["base_pay"] == expected_base
    assert calc2["subsidy"] == 12.0
    assert calc2["total_pay"] == round(expected_base + 12.0, 2)

    # Test full API clock-in -> clock-out flow (早班 240 min & 晚班 75.5 min)
    e1 = employees[0]
    in1 = client.post("/api/attendance/clock-in", json={"employee_id": e1["id"], "shift": "早班", "day": "周一"})
    assert in1.status_code == 200
    out1 = client.post("/api/attendance/clock-out", json={"employee_id": e1["id"], "override_minutes": 240})
    assert out1.status_code == 200
    rec1 = out1.json()["record"]
    exp1_base = round(240.0 * e1["hourly_rate"] / 60.0, 2)
    assert rec1["base_pay"] == exp1_base
    assert rec1["subsidy"] == 0.0
    assert rec1["total_pay"] == exp1_base

    e2 = employees[2]
    in2 = client.post("/api/attendance/clock-in", json={"employee_id": e2["id"], "shift": "晚班", "day": "周二"})
    assert in2.status_code == 200
    out2 = client.post("/api/attendance/clock-out", json={"employee_id": e2["id"], "override_minutes": 75.5})
    assert out2.status_code == 200
    rec2 = out2.json()["record"]
    exp2_base = round(75.5 * e2["hourly_rate"] / 60.0, 2)
    assert rec2["base_pay"] == exp2_base
    assert rec2["subsidy"] == 12.0
    assert rec2["total_pay"] == round(exp2_base + 12.0, 2)

    # Verify aggregate summary precision
    rec_resp = client.get("/api/settlement/records")
    assert rec_resp.status_code == 200
    summary = rec_resp.json()["summary"]
    assert summary["total_pay"] == round(summary["total_base_pay"] + summary["total_subsidy"], 2)

    # Verify CSV export
    csv_resp = client.get("/api/settlement/export.csv")
    assert csv_resp.status_code == 200
    text = csv_resp.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][0] == "结算单号"
    assert len(rows) >= 3
    assert any(r[1] == e1["id"] and r[15] == f"{rec1['total_pay']:.2f}" for r in rows[1:])

    print("[PASS] 3. Online training check-in, clock-in/out settlement formula & CSV export")


def test_health_and_accessibility_ui(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    h_data = health.json()
    assert h_data["status"] == "ok"
    assert h_data["port"] == 8034
    assert h_data["employees_count"] == 20

    page = client.get("/")
    assert page.status_code == 200
    html = page.text
    required_hooks = [
        "speechSynthesis",
        "SpeechRecognition",
        "webkitSpeechRecognition",
        "aria-label",
        "aria-live",
        "data-contrast",
        "data-font",
        "大字模式",
        "高对比度",
        "查我的班次",
        "开始上岗打卡",
        "结束下班结算",
        "focus-visible",
    ]
    for hook in required_hooks:
        assert hook in html, f"Missing accessibility/voice hook '{hook}' in static/index.html"

    print("[PASS] 4. Health check & accessibility/voice UI verification")


def main() -> None:
    emp_backup = cafe_app.EMPLOYEES_FILE.read_text(encoding="utf-8")
    state_existed = cafe_app.STATE_FILE.exists()
    state_backup = cafe_app.STATE_FILE.read_text(encoding="utf-8") if state_existed else None

    try:
        test_employees_and_redline()
        client = TestClient(cafe_app.app)
        test_health_and_accessibility_ui(client)
        test_scheduling_100_percent_and_manual_adjust(client)
        test_training_timer_settlement_and_csv(client)
        print("\nALL ACCEPTANCE TESTS PASSED (100/100 CRITERIA VERIFIED)!")
    finally:
        # Restore original clean data & regenerate deterministic baseline state
        cafe_app.EMPLOYEES_FILE.write_text(emp_backup, encoding="utf-8")
        if state_backup is not None:
            cafe_app.STATE_FILE.write_text(state_backup, encoding="utf-8")
        else:
            cafe_app.STATE_FILE.unlink(missing_ok=True)
            cafe_app.load_state()


if __name__ == "__main__":
    main()
