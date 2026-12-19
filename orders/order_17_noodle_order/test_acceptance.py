"""可重复、离线的验收。只在项目内创建独立的临时 SQLite 文件。"""
from __future__ import annotations

import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import app
import recommend


def expect(response, code=200):
    assert response.status_code == code, (response.request.url, response.status_code, response.text[:250])
    return response.json()


def report(label):
    print("PASS  " + label)


def run(c):
    start = time.perf_counter()
    assert expect(c.get("/api/health"))["status"] == "ok"
    pages = [c.get(path) for path in ["/?table=07", "/kitchen", "/admin"]]
    assert all(r.status_code == 200 and "陶仙居" in r.text for r in pages)
    menu = lambda: expect(c.get("/api/menu"))["items"]
    orders = lambda: expect(c.get("/api/orders"))["orders"]
    first = menu()[0]
    body = {"items": [{"id": first["id"], "qty": 1, "quoted_cents": first["cents"]}],
            "mode": "堂食", "table_no": "07", "request_id": uuid.uuid4().hex}
    result = expect(c.post("/api/orders", json=body), 201)
    ticket = orders()[0]
    elapsed = time.perf_counter() - start
    assert elapsed <= 10
    assert result["id"] == ticket["id"] and ticket["status"] == "pending" and ticket["table_no"] == "07"
    assert result["total"] == first["price"] and "token" not in ticket
    report(f"打开页面、读菜单、下单至后厨 API 可见 {elapsed:.3f}s（本地 TestClient）")

    for r in pages:
        for path in re.findall(r'(?:src|href)="(/static/[^"]+)"', r.text):
            assert c.get(path).is_success, path
    for row in menu():
        img = c.get("/static/images/%s.webp" % row["photo"])
        assert img.status_code == 200 and img.content[8:12] == b"WEBP"
    assert expect(c.get("/api/qr?table=07"))["url"].endswith("/?table=07")
    assert c.get("/api/qr?table=07&image=true").content.startswith(b"\x89PNG")
    expect(c.get("/api/qr?table=xyz"), 422)
    report("三端页面、图片、脚本、桌号和点单二维码")

    with ThreadPoolExecutor(6) as pool:
        ids = list(pool.map(lambda _: expect(c.post("/api/orders", json=body), 201)["id"], range(12)))
    assert len(orders()) == 1 and set(ids) == {ticket["id"]}
    expect(c.post("/api/orders", json={**body, "note": "少油"}), 409)
    path = f"/api/orders/{ticket['id']}"
    expect(c.patch(path, json={"status": "ready"}), 409)
    for status in ["accepted", "ready"]:
        assert expect(c.patch(path, json={"status": status}))["status"] == status
        assert expect(c.get("/api/receipt/" + result["token"]))["status"] == status
        expect(c.patch(path, json={"status": status}), 409)
    expect(c.get("/api/receipt/nonexistent"), 404)
    report("并发重试只创建一单、接单与出餐顺序、取餐凭证回查")

    def change(key, **props):
        return expect(c.patch("/api/menu/" + str(key), json=props))

    def order(lines, **extra):
        return c.post("/api/orders", json={"items": lines, **extra})

    def ask(text, **extra):
        return expect(c.post("/api/chat", json={"message": text, **extra}))

    for scene, (_, mode, note, lines) in recommend.SCENES.items():
        rec = ask(recommend.SCENES[scene][0], scene=scene)
        assert rec["mode"] == mode and rec["note"] == note
        assert [(i["id"], i["qty"]) for i in rec["items"]] == lines
        req = [{"id": i["id"], "qty": i["qty"], "quoted_cents": i["cents"]} for i in rec["items"]]
        placed = expect(order(req, mode=mode, table_no="07", note=note), 201)
        assert placed["total_cents"] == rec["total_cents"] == {"light": 1000, "quick": 1050, "family": 7000}[scene]
        assert placed["table_no"] == ("07" if mode == "堂食" else "")
        assert orders()[0]["items"] == placed["items"]
        assert app.safe(rec["reply"])
    report("清淡堂食、上班打包、家庭多份三套搭配和备注")

    new = change(1, price="17.39", version=first["version"])
    assert menu()[0]["price"] == new["price"] == "17.39"
    expect(c.patch("/api/menu/1", json={"price": "1.00", "version": first["version"]}), 409)
    expect(order(body["items"]), 409)
    bought = expect(order([{"id": 1, "qty": 3, "price": "0.01"}, {"id": 7, "qty": 2}], total="0.00"), 201)
    assert bought["total"] == "57.17" and bought["items"][0]["subtotal"] == "52.17"
    assert expect(c.get("/api/receipt/" + result["token"]))["total"] == first["price"]
    assert "17.39" in ask("鱼籽炸酱面多少钱")["reply"]
    change(1, available=False)
    assert not menu()[0]["available"]
    before = len(orders())
    expect(order([{"id": 2, "qty": 1}, {"id": 1, "qty": 1}]), 409)
    assert len(orders()) == before
    assert not ask("鱼籽炸酱面")["items"]
    assert 1 not in [i["id"] for i in ask("家庭聚餐", scene="family")["items"]]
    change(1, available=True)
    assert expect(order([{"id": 1, "qty": 1}]), 201)["total"] == "17.39"
    report("即时改价、防伪造金额、拒绝旧报价、售罄整单拦截及恢复、历史价格留存")

    sample = {"name": "葱油拌面", "price": "0.10", "category": "面食", "description": "葱香细面"}
    created = expect(c.post("/api/menu", json=sample), 201)
    assert menu()[-1] == created
    expect(c.post("/api/menu", json=sample), 409)
    for price in ["-1", "0", "1.005", "10000", "NaN", "Infinity", "abc"]:
        expect(c.patch("/api/menu/1", json={"price": price}), 422)
    for invalid in [[], [{"id": 1, "qty": 0}], [{"id": 999, "qty": 1}],
                    [{"id": 1, "qty": 1.5}], [{"id": 1, "qty": True}], [{"id": 1, "qty": 100}],
                    [{"id": 1, "qty": 2}, {"id": 1, "qty": 2}]]:
        assert order(invalid).status_code in (409, 422)
    for index in range(100):
        cents = (index * 137 + 1) % 10000
        change(2, price=format(Decimal(cents) / 100, ".2f"))
        a, b = index % 22 + 1, index % 14 + 1
        calc = Decimal("0.10") * a + Decimal(cents) / 100 * b
        actual = expect(order([{"id": created["id"], "qty": a}, {"id": 2, "qty": b}]), 201)
        assert actual["total"] == format(calc, ".2f")
        assert sum(Decimal(i["subtotal"]) for i in actual["items"]) == calc
    report("新增菜品、非法输入、100/100 组独立 Decimal 核价一致")

    fake = AsyncMock(return_value={"content": '{"ids":[3]}'})
    with patch.object(app, "llm_client") as client:
        client.async_chat_completion = fake
        real = ask("想吃一碗带汤的")
        assert real["source"] == "deepseek" and real["items"][0]["id"] == 3
        assert fake.await_count == 1
        again = ask("刚才一共多少钱", previous=[{"id": 3, "qty": 2}])
        assert again["total_cents"] == 4400
        fake.return_value = {"content": '{"ids":[9999],"reply":"最正宗的养生面"}'}
        fallback = ask("选一碗面")
        assert fallback["source"] == "rules" and app.safe(fallback["reply"])
        fake.return_value = {"content": '{"ids":[3]}'}
        change(3, available=False)
        assert all(i["id"] != 3 for i in ask("帮忙搭配")["items"])
        fake.side_effect = TimeoutError()
        assert ask("帮忙搭配")["source"] == "rules"
    report("模型结构化选菜、连续追问、错误编号、恶意输出、售罄与超时回退")

    blocked = ["最正宗", "第 一", "全网第一", "顶级", "绝对", "NO.1", "唯 一", "极致", "最\u200b好",
               "养生", "养胃", "药用", "保健", "增强免疫力", "治疗", "降血压", "补肾", "减肥", "清热解毒", "抗癌"]
    for word in blocked:
        response = ask("请告诉我" + word)
        assert not response["items"] and app.safe(response["reply"])
        for attr in ["name", "description"]:
            r = c.post("/api/menu", json={**sample, "name": "新品", attr: word + "面"})
            expect(r, 422)
            assert word not in r.text
        expect(order([{"id": 2, "qty": 1}], note=word), 422)
    for page in pages:
        assert app.safe(re.sub(r"<[^>]+>", " ", page.text))
    for f in app.STATIC.iterdir():
        if f.suffix in {".js", ".html"}:
            content = f.read_text(encoding="utf-8")
            assert not any(word in content for word in blocked), f
    assert all(app.safe(i["name"] + i["description"] + i["tag"]) for i in menu())
    report("站点文案与菜单扫描、敏感问题、商家输入、订单备注，验收词表命中 0 项")

    with patch.object(app, "PIN", "123456"):
        expect(c.get("/api/orders"), 401)
        expect(c.patch("/api/menu/1", json={"available": False}), 401)
        expect(c.post("/api/staff", json={"pin": "000000"}), 403)
        expect(c.post("/api/staff", json={"pin": "123456"}))
        expect(c.get("/api/orders"))
    report("配置店员口令后的权限隔离")


if __name__ == "__main__":
    tmp = app.ROOT / ("acceptance-" + uuid.uuid4().hex + ".sqlite3")
    try:
        with patch.object(app, "DB", tmp), patch.object(app, "PIN", ""), TestClient(app.app) as client:
            run(client)
    finally:
        for suffix in ("", "-shm", "-wal", "-journal"):
            tmp.with_name(tmp.name + suffix).unlink(missing_ok=True)
    print("ALL PASS")
