"""Offline end-to-end acceptance. Never mutate the working demo."""

from io import BytesIO
import json
from pathlib import Path
import shutil, uuid
from unittest.mock import patch
from fastapi.testclient import TestClient
from PIL import Image
import app
import content


def run(client):
    def get(path):
        r = client.get(path)
        assert r.status_code == 200, (path, r.text[:120])
        return r

    def png(path):
        r = get(path + "/poster.png")
        with Image.open(BytesIO(r.content)) as im:
            assert im.format == "PNG" and im.size == (1080, 1920)
            im.load()

    assert get("/api/health").json() == dict(
        status="ok", service="order_24_event_plan", port=8024
    )
    assert "文化活动策划与报名助手" in get("/").text
    demo = "/api/events/" + app.DEMO
    e = get(demo).json()
    assert all(e["plan"][k] for k in content.SECTIONS)
    assert e["recap"]["stats"]["签到人数"] == 10
    rows = get(demo + "/registrations").json()["registrations"]
    assert len(rows) == 12 and sum(x["checked_in"] for x in rows) == 10
    assert all(x["purpose_authorized"] and x["authorized_at"] for x in rows)
    assert len(get(demo + "/reminders").json()["reminder_logs"]) == 24
    png(demo)
    print("[1/6] 健康检查、样例、12 条报名、24 条提醒及复盘通过")
    data = dict(
        theme="全网最低第一唯一国家级顶级绝对100%极品史上独一无二最美版画课",
        event_time="2027-01-12T10:00",
        location="江岸区文化馆",
        capacity=3,
        budget=853.5,
        audience="亲子家庭",
        use_llm=False,
    )
    with patch.object(content, "chat_completion") as llm:
        e = client.post("/api/events", json=data).json()
        llm.assert_not_called()
    id = e["id"]
    path = "/api/events/" + id
    p = e["plan"]
    assert all(p[k] for k in content.SECTIONS) and p["total"] <= data["budget"]
    assert (
        e["compliance_report"]["passed"]
        and len(e["compliance_report"]["replaced_words"]) >= 10
    )
    assert len(e["copywriting"]) == 3 and len(e["copywriting"]["moments"]) == 2
    assert not content.BLOCK.search(json.dumps(e["copywriting"], ensure_ascii=False))
    assert "风险预案" in get(path + "/export/plan.md").text
    assert get(path + "/export/plan.pdf").content.startswith(b"%PDF")
    assert (app.POSTERS / f"{id}.png").is_file()
    assert client.post(path + "/poster/regenerate").is_success
    png(path)
    print("[2/6] 策划五模块、文案过滤、Markdown、PDF、高清海报通过")
    html = get("/register/" + id).text
    assert "仅用于本场文化活动的签到核验与行前通知" in html
    reg = path + "/registrations"
    person = dict(name="林清", phone="13955551234", companions=1, notes="13955551234")
    for value in [False, None, 1, "true"]:
        assert (
            client.post(reg, json=dict(**person, purpose_authorized=value)).status_code
            == 400
        )
    assert client.post(reg, json=person).status_code == 400
    assert get(reg).json()["registrations"] == []
    person["purpose_authorized"] = True
    rid = client.post(reg, json=person).json()["id"]
    assert get(path).json()["remaining"] == 1
    person["phone"] = "13955551235"
    assert client.post(reg, json=person).status_code == 409
    person["companions"] = 0
    assert client.post(reg, json=person).is_success
    target = reg + "/" + str(rid)
    for flag in [1, 0, 1]:
        row = client.patch(target + "/checkin").json()
        assert row["checked_in"] == flag and bool(row["checked_in_at"]) == bool(flag)
    assert client.patch(target + "/feedback", json={"rating": 6}).status_code == 422
    assert client.patch(
        target + "/feedback", json=dict(rating=5, feedback="讲解有趣，建议延长时间")
    ).is_success
    assert (
        client.patch(demo + "/registrations/" + str(rid) + "/checkin").status_code
        == 404
    )
    print("[3/6] 授权红线、余位、签到切换、反馈、活动隔离通过")
    for kind in ["before_24h", "before_2h"]:
        assert (
            client.post(
                path + "/reminders/trigger", json=dict(reminder_type=kind)
            ).json()["count"]
            == 2
        )
    q = get(path + "/reminders").json()
    assert len(q["reminder_logs"]) == 4 and all(
        x["status"] == "sent" for x in q["reminders"]
    )
    assert all(
        x["status"] == "sent_simulated" and "****" in x["masked_phone"]
        for x in q["reminder_logs"]
    )
    print("[4/6] 双时点模拟发送及日志通过")
    r = client.post(
        path + "/recap/generate", json={"use_llm": False, "actual_spend": 800}
    ).json()
    assert "结余 53.50" in r["sections"]["预算执行"]
    assert r["stats"] == dict(
        报名人数=3, 签到人数=2, 签到率="66.7%", 平均满意度=5, 评分份数=1
    )
    for ext in ("md", "html"):
        doc = get(path + "/export/recap." + ext).text
        assert "66.7%" in doc and "1395555" not in doc and "林清" not in doc
    with patch.object(content, "chat_completion", side_effect=TimeoutError):
        assert client.post(path + "/recap/generate").json()["source"] == "本地模板"
    with patch.object(content, "chat_completion", return_value={"content": "{}"}):
        assert (
            client.post("/api/events", json=dict(data, use_llm=True)).json()["source"]
            == "本地模板"
        )
    print("[5/6] 复盘统计、两种导出、模型超时与错误格式回退通过")
    assert client.post(path + "/privacy/purge-contacts").json()["affected"] == 2
    assert get(path).json()["contacts_purged"]
    result = get(reg).json()
    assert result["privacy_audit_logs"][0]["affected"] == 2
    assert all(
        x["phone"] == "***已脱敏销毁***" and x["name"] == "林*" and not x["notes"]
        for x in result["registrations"]
    )
    with app.db() as c:
        assert (
            c.execute(
                "SELECT count(*) FROM registrations WHERE event_id=? AND phone=?",
                (id, app.MASK),
            ).fetchone()[0]
            == 2
        )
        assert len(app.records(c, "privacy_audit_logs", id)) == 1
    assert client.post(reg, json=person).status_code == 409
    assert (
        client.post(
            path + "/reminders/trigger", json=dict(reminder_type="before_2h")
        ).status_code
        == 409
    )
    assert get(demo + "/registrations").json()["registrations"] == rows
    print("[6/6] 手机覆写、姓名脱敏、备注清除、审计及归档保护通过")


def test_acceptance():
    folder = app.ROOT / uuid.uuid4().hex
    folder.mkdir()
    try:
        root = Path(folder)
        with patch.object(app, "DB", root / "test.db"), patch.object(
            app, "POSTERS", root / "posters"
        ):
            with TestClient(app.app) as client:
                run(client)
            with TestClient(app.app, client=("192.0.2.1", 50000)) as remote:
                assert (
                    remote.get("/api/events/" + app.DEMO + "/registrations").status_code
                    == 403
                )
                assert remote.get("/register/" + app.DEMO).is_success
    finally:
        shutil.rmtree(folder)
    print("全部通过 · 测试库已清理")


if __name__ == "__main__":
    test_acceptance()
