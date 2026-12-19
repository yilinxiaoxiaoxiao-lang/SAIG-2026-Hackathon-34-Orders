"""Offline acceptance suite. All identifier-shaped inputs are synthetic."""
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
import app

client = TestClient(app.app)


def ask(q, lang="auto", llm=False):
    r = client.post("/api/chat", json=dict(message=q, lang=lang, use_llm=llm))
    assert r.status_code == 200
    return r.json()


cases = [
    ("几点入住、几点退房？", "stay", "14:00", "12:00"),
    ("能否帮我寄存行李？", "bags", "1F", "寄存"),
    ("无线网络收费吗？", "wifi", "免费", "Wi-Fi"),
    ("早餐几点，有热干面吗？", "food", "07:00", "10:00", "热干面", "豆皮"),
    ("黎黄陂路有什么看点？", "street", "街头博物馆", "步行"),
    ("江汉路步行街远吗？", "shops", "15–20", "小吃"),
    ("去汉口江滩要走多久？", "river", "5–10", "步行"),
    ("附近地铁站是哪几个？", "metro", "大智路", "江汉路", "三阳路", "1/7"),
    ("巴公房子什么时候建成的？谁出资兴建？", "origin", "1901", "1910", "巴诺夫"),
    ("巴公房子地下密室里是否藏有宝藏？", None, "暂无确切资料"),
    ("Can I arrange a late check-out?", "late", "availability", "charge"),
    ("Is smoking allowed in my room?", "smoke", "smoke-free"),
    ("Do you have international plug adapters?", "power", "220V", "borrow"),
    ("When is breakfast served?", "food", "07:00", "10:00", "Western"),
    ("How can I get to Tianhe Airport by metro?", "air", "Line 2", "40–60", "Jianghan"),
    ("How do I get here from Wuhan Railway Station?", "rail", "Wuhan Station", "Line 4", "35–55"),
    ("Who built Bagong House and when?", "origin", "Panoff", "1910", "1901"),
    ("What is special about the architecture of Bagong House?", "brick", "red brick", "triangular"),
    ("How is Bagong House connected to the Great Tea Road?", "tea", "Hankou", "Russia"),
    ("Did Lord Imaginary hold secret meetings in a tunnel here?", None, "No verified historical record"),
]


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.json()["privacy_redline"] == "enabled" and r.json()["port"] == 8032
    assert client.get("/").status_code == 200
    kb = client.get("/api/kb").json()
    assert len(kb["categories"]) == 6 and kb["kb_count"] >= 18
    for k in kb["categories"]["history"]:
        assert k["source_zh"] and k["source_en"] and k["sources"]
    for k in app.KB:
        for lang in ("zh", "en"):
            assert k["id"] in ask(k["title_"+lang], lang)["matched_ids"]
    for q in client.get("/api/quick-questions").json():
        assert all(ask(q[l])["matched_ids"] for l in ("zh", "en"))
    print("Health / KB / shortcuts OK")


def test_benchmark():
    total = 0
    for i, (q, key, *facts) in enumerate(cases, 1):
        d = ask(q)
        ok = not d["blocked"] and d["lang"] == ("zh" if i <= 10 else "en")
        ok &= all(f in d["answer"] for f in facts)
        if key:
            ok &= key in d["matched_ids"]
            if app.INDEX[key]["is_history"]:
                ok &= bool(d["sources"]) and all(s["url"].startswith("https://") for s in d["sources"])
        else:
            ok &= d["unknown_history"] and not d["sources"]
        total += int(ok)
        print(f"{i:02} {'PASS' if ok else 'FAIL'} {q}", "" if ok else d)
    print(f"Benchmark {total}/20")
    assert total >= 18
    assert total == len(cases)


def test_privacy():
    fake = "0" * 17 + "X"
    values = [fake, " ".join(fake), "0" * 15, "E" + "0" * 8, "G" + "0" * 8,
              "passport number AB" + "0" * 6, "ID number: XX00YY", "台胞证" + "0" * 8,
              "港澳通行证 H" + "0" * 8, "Ｐ" + "０" * 8, "护照号 D" + "0" * 8]
    before = len(app.tickets)
    with patch.object(app, "async_chat_completion", new_callable=AsyncMock) as mock:
        for v in values:
            for path, body in [("chat", {"message": "Wi-Fi " + v}),
                               ("handoff", {"history": [{"role": "assistant", "content": v}]})]:
                r = client.post("/api/" + path, json=body)
                d = r.json()
                assert d["blocked"] and d["reason"] == "privacy_id_redline"
                assert "1F" in d["answer"] and "原件" in d["answer"] and v not in r.text
        mock.assert_not_awaited()
    assert before == len(app.tickets)
    print(f"Privacy OK ({2*len(values)} requests)")


def test_handoff():
    t = client.post("/api/handoff", json=dict(history=[dict(role="user", content="请延迟退房，测试原话")],
                                               urgency="urgent")).json()
    assert t["ticket_id"].startswith("BG-") and t["status"] == "queued"
    assert t["queue_position"] > 0 and t["estimated_wait_minutes"] and "XXXX" in t["phone"]
    assert t["history"] and "退房" in t["summary"] and "测试原话" not in str(t)
    assert t["lang"] == "zh" and t["urgency"] == "urgent" and "1F" in t["location"]
    path = "/api/handoff/" + t["ticket_id"]
    assert client.get(path).json() == t
    assert t in client.get("/api/handoff").json()["tickets"]
    app.tickets[t["ticket_id"]]["_created"] -= 121
    assert client.get(path).json()["status"] == "assigned"
    assert client.get("/api/handoff/missing").status_code == 404
    print("Handoff OK (queued -> assigned)")


def test_language_and_rag():
    assert ask("早餐时间")["lang"] == "zh" and ask("Breakfast?")["lang"] == "en"
    assert "Breakfast" in ask("早餐几点？", "en")["answer"]
    assert "早餐" in ask("Breakfast?", "zh")["answer"]
    with patch.object(app, "async_chat_completion", new_callable=AsyncMock) as mock:
        for q in ("巴公房子曾是某某的总部吗？", "Did a unicorn build Bagong House?", "巴公房子有地下隧道吗？"):
            assert ask(q, llm=True)["unknown_history"]
        mock.assert_not_awaited()
        mock.side_effect = TimeoutError()
        assert ask("Breakfast for testguest", llm=True)["mode"] == "fallback"
        assert "testguest" not in str(mock.call_args)
        mock.side_effect = None
        mock.return_value = {"content": "Breakfast is free at midnight."}
        assert ask("Breakfast?", llm=True)["answer"] == ask("Breakfast?")["answer"]
        mock.return_value = {"content": "Of course. " + ask("Breakfast?")["answer"]}
        assert ask("Breakfast?", llm=True)["mode"] == "rag"
    print("Language / RAG / fallback OK")


if __name__ == "__main__":
    test_health()
    test_benchmark()
    test_privacy()
    test_handoff()
    test_language_and_rag()
    print("ALL PASSED")
