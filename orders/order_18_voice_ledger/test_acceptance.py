"""Run with python test_acceptance.py. Uses an isolated scratch DB, no model/network required."""
import csv
import io
import json
from datetime import date, timedelta, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from openpyxl import load_workbook

import app


# Expected values are hand-calculated from the ten transcripts, in fen.
CASES = [
    [("收入", "招牌鱼籽炸酱面", 85, "碗", 153000), ("支出", "鲜碱面", 20, "斤", 9000)],
    [("收入", "热干面", 36, "碗", 21600)],
    [("支出", "鲜鱼籽", 8, "斤", 25600)],
    [("收入", "豆浆", 25, "杯", 6250)],
    [("支出", "葱花", 5, "斤", 1850)],
    [("收入", "牛肉面", 12, "碗", 21600)],
    [("收入", "卤蛋", 40, "个", 8000), ("支出", "食用油", 3, "桶", 28500)],
    [("收入", "三鲜豆皮", 15, "份", 12000)],
    [("支出", "猪肉", 12.5, "斤", 17500), ("支出", "黄豆酱", 6, "斤", 4800)],
    [("收入", "鱼籽炸酱面", 60, "碗", 108000), ("收入", "汽水", 20, "瓶", 6000)],
]
FIXED = datetime(2026, 12, 18, 11, 30, tzinfo=app.CHINA)


def ok(r):
    assert r.status_code == 200, (r.status_code, r.text[:200])
    return r.json()


def init(c):
    obj = ok(c.get("/api/session"))
    c.headers["X-Ledger-View"] = obj["view"]
    return obj


def auth(c, name, mode="register"):
    result = ok(c.post("/api/auth/" + mode, json={"name": name, "password": "本机口令#18"}))
    c.headers["X-Ledger-View"] = result["view"]
    assert not result["demo"] and result["name"] == name


def check_parser(c, examples):
    assert len(examples) == len(CASES) == 10
    for index, (text, expected) in enumerate(zip(examples, CASES), 1):
        rows = ok(c.post("/api/parse", json={"text": text}))["entries"]
        actual = [(r["kind"], r["item"], r["qty"], r["unit"], r["amount_cents"]) for r in rows]
        assert actual == expected, (index, text, actual, expected)
        print(f"  PASS {index:02d}  {text}")
    print("PASS 10/10 句口述文本，14 笔收支、品名、数量、单位和分币金额完全匹配")
    for phrase, cents in [
        ("卖了七碗牛肉面每碗卖十九块五", 13650),
        ("卖了六碗热干面，每碗五块五，共收三十三元", 3300),
        ("进了半斤小葱，单价三块五", 175),
        ("进了0.5斤肉末，每斤12.35元", 618),
        ("卖了三碗面，总收入六十元", 6000),
    ]:
        assert ok(c.post("/api/parse", json={"text": phrase}))["entries"][0]["amount_cents"] == cents
    for phrase in ("没卖面", "进了20斤面", "卖了十碗面每斤三元", "进了-20斤面花了90元",
                   "卖了三碗面，每碗六元，合计二十元", "卖了十碗面每碗六元，进了十斤葱花"):
        r = c.post("/api/entries", json={"token": str(uuid4()), "text": phrase})
        assert r.status_code == 422, (phrase, r.text)
    print("PASS 变体、半斤、四舍五入到分、单价与总额冲突、整句原子拒绝")


def check_reports(c):
    seed = json.loads((Path(__file__).parent / "data/ledger_30days.json").read_text(encoding="utf8"))
    assert len(seed) == 30 and sum(len(d["entries"]) for d in seed) == 400
    first = date.fromisoformat(seed[0]["date"])
    for n, d in enumerate(seed):
        current = first + timedelta(days=n)
        assert d["date"] == str(current)
        for period in ("day", "week"):
            start = current if period == "day" else current - timedelta(days=current.weekday())
            end = current if period == "day" else start + timedelta(days=6)
            result = ok(c.get("/api/report", params={"period": period, "day": d["date"]}))
            assert (result["start"], result["end"]) == (str(start), str(end))
            expected = [r for block in seed if str(start) <= block["date"] <= str(end) for r in block["entries"]]
            inc = sum(r["amount_cents"] for r in expected if r["kind"] == "收入")
            cost = sum(r["amount_cents"] for r in expected if r["kind"] == "支出")
            bowls = sum(r["qty"] for r in expected if r["unit"] == "碗" and r["kind"] == "收入")
            assert result["summary"] == dict(income=inc, cost=cost, profit=inc-cost, bowls=bowls, count=len(expected))
            assert len(result["entries"]) == len(expected)
            assert len(result["trend"]) == 7
            assert sum(rank["amount_cents"] for rank in result["ranking"]) == inc
            assert all(a["qty"] >= b["qty"] for a, b in zip(result["ranking"], result["ranking"][1:]))
            if period == "week":
                assert sum(r["profit"] for r in result["trend"]) == inc - cost
            else:
                assert result["trend"][-1]["income"] == inc
    daily = ok(c.get("/api/report"))
    assert daily["summary"] == dict(income=309700, cost=69440, profit=240260, bowls=179, count=13)
    assert daily["ranking"][0]["qty"] == 112
    print("PASS 30 天逐日核对日报与自然周报，收入、成本、毛利分币零误差，趋势和畅销榜一致")
    for period in ("day", "week"):
        data = ok(c.get("/api/report", params={"period": period}))
        response = c.get("/api/export", params={"period": period, "format": "csv"})
        assert response.status_code == 200 and response.content.startswith(b'\xef\xbb\xbf')
        table = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
        assert len(table) == data["summary"]["count"]
        total = sum(Decimal(r["金额（元）"]) * (1 if r["收支"] == "收入" else -1) for r in table)
        assert total * 100 == data["summary"]["profit"]
        book = load_workbook(io.BytesIO(c.get("/api/export", params={"period": period, "format": "xlsx"}).content))
        assert book["流水"].max_row == len(table) + 1
        assert Decimal(str(book["汇总"]["C2"].value))*100 == data["summary"]["profit"]
        book.close()
    print("PASS 日报和周报 CSV / Excel 回读、行数与汇总")


def check_prep(c):
    results = {}
    for weather in ("晴", "雨", "降温", "高温"):
        f = ok(c.get("/api/forecast", params={"weather": weather}))
        results[weather] = f["bowls"]
        assert (f["samples"], f["same_days"], f["weekday"]) == (30, 4, "星期六")
        assert weather in f["reason"] and "60%" in f["reason"] and "日均" in f["reason"]
        assert all(m["jin"] > 0 and "斤/碗" in m["reason"] and "5%" in m["reason"] for m in f["materials"])
        if weather == "晴":
            assert {m["item"]: m["jin"] for m in f["materials"]} == {"鲜碱面":64.4,"鱼籽":4.5,"肉酱":8.3,"葱花":2.5}
    assert results == {"晴":192, "雨":164, "降温":201, "高温":169}, results
    assert c.get("/api/forecast?weather=other").status_code == 422
    print("PASS 近 30 天 + 同星期加权，四种天气、四项配方斤数和增减理由", results)


def check_privacy(c, examples):
    other = TestClient(app.app)
    for path in ("/api/report", "/api/forecast", "/api/entries", "/api/export", "/api/tip"):
        params = {"start": "2026-12-01", "end": "2026-12-18"} if path == "/api/entries" else {}
        assert other.get(path, params=params).status_code == 401
    init(other)
    payload = {"token": str(uuid4()), "text": examples[0]}
    assert ok(c.post("/api/entries", json=payload))["saved"] == 2
    assert ok(other.get("/api/report"))["summary"]["count"] == 13
    assert ok(c.get("/api/report"))["summary"]["count"] == 15
    auth(c, "店主甲")
    auth(other, "店主乙")
    assert ok(c.get("/api/report"))["entries"] == []
    assert ok(c.get("/api/forecast"))["samples"] == 0
    assert ok(c.post("/api/entries", json=payload))["saved"] == 2
    assert ok(c.post("/api/entries", json=payload))["saved"] == 0
    report = ok(c.get("/api/report"))
    assert report["summary"] == dict(income=153000, cost=9000, profit=144000, count=2, bowls=85)
    key = report["entries"][0]["id"]
    assert ok(other.get("/api/report"))["entries"] == []
    assert ok(other.get("/api/forecast"))["samples"] == 0
    assert "鲜碱面" not in other.get("/api/export").text
    assert other.delete(f"/api/entries/{key}").status_code == 404
    assert c.get("/api/report", headers={"X-Ledger-View":other.headers["X-Ledger-View"]}).status_code == 401
    assert c.post("/api/entries", json=payload, headers={"Origin":"https://other.invalid"}).status_code == 403
    assert c.get("/api/report", headers={"Host":"external.invalid"}).status_code == 403
    assert c.get("/data/private.sqlite3").status_code == 404
    assert c.get("/static/../data/private.sqlite3").status_code == 404
    assert c.get("/api/report").headers["cache-control"] == "no-store"
    with app.database() as db:
        assert db.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(DISTINCT salt) FROM owners").fetchone()[0] == 2
    assert "本机口令#18".encode() not in app.DB_PATH.read_bytes()
    seen = []
    def capture(messages, **kw):
        seen.append((messages, kw["model"]))
        return {"content":"雨天少拌一批面，余下的面条分批下锅。"}
    client = SimpleNamespace(get_llm_config=lambda: {"base_url":"http://127.0.0.1:15721/v1"}, chat_completion=capture)
    with patch.object(app, "llm_client", client):
        for browser in (c, other):
            assert ok(browser.get("/api/tip", params={"weather":"雨"}))["source"] == "DeepSeek 1214"
        assert len(seen) == 2 and seen[0] == seen[1]
        assert seen[0][0][1]["content"] == "明天星期六，天气情景：雨。"
        assert seen[0][1].endswith("1214")
        client.chat_completion = lambda *a, **kw: (_ for _ in ()).throw(TimeoutError())
        assert ok(c.get("/api/tip"))["source"] == "本地建议"
    assert ok(c.get("/api/forecast"))["baseline"] == 85
    print("PASS 模型请求不含账目或账户，模拟模型成功与超时，离线估算可用")
    token = c.cookies.get(app.COOKIE)
    ok(c.post("/api/lock"))
    assert c.get("/api/report").status_code == 401 and token not in app.sessions
    init(c)
    assert c.post("/api/auth/login",json={"name":"店主甲","password":"错误密码000"}).status_code == 403
    auth(c, "店主甲", "login")
    assert ok(c.get("/api/report")) == report
    assert ok(c.delete(f"/api/entries/{key}"))["removed"]
    assert ok(c.get("/api/report"))["summary"]["count"] == 1
    app.sessions[c.cookies.get(app.COOKIE)].active -= app.TTL + 1
    assert c.get("/api/export").status_code == 401
    other.close()
    print("PASS 私账隔离、演示隔离、持久化、幂等提交、越权删除、口令锁、过期与跨站拦截")


def main():
    scratch = app.ROOT / "data" / f"acceptance_{uuid4().hex}.sqlite3"
    try:
        with patch.object(app, "DB_PATH", scratch), patch.object(app, "now", return_value=FIXED):
            with TestClient(app.app) as client:
                assert ok(client.get("/api/health"))["status"] == "ok"
                assert "陶仙居" in client.get("/").text
                session = init(client)
                assert session["demo"]
                check_parser(client, session["examples"])
                check_reports(client)
                check_prep(client)
                check_privacy(client, session["examples"])
    finally:
        scratch.unlink(missing_ok=True)
    print("ALL PASS | SAIG #18")


if __name__ == "__main__":
    main()
