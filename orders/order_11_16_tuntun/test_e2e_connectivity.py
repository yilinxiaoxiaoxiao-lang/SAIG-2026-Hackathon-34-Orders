"""Run in isolated app memory. A cold cache makes a real Bailian request."""
from io import BytesIO
from fastapi.testclient import TestClient
from PIL import Image
from app import app

with TestClient(app) as client:
    def call(path, body=None):
        response = client.get(path) if body is None else client.post(path, json=body)
        response.raise_for_status()
        return response.json()

    card = call("/.well-known/agent-card.json")
    assert len(card["skills"]) == 6
    rpc = dict(jsonrpc="2.0", id=11, method="agent/getCard")
    assert call("/a2a", rpc)["result"] == card
    text = "请从食堂带热干面到枫园3栋，12:30前，6积分"
    rpc.update(method="message/send", params={"message":{"role":"user","parts":[{"kind":"text","text":text}]}})
    response = call("/a2a", rpc)
    assert response["id"] == 11 and response["jsonrpc"] == "2.0"
    s = response["result"]["metadata"]["session"]
    assert s["task"]["item"] == "热干面" and s["status"] == "PENDING_CONFIRM"
    path = "/api/a2a/sessions/" + s["session_id"]
    match = call("/api/match/recommend", s["demand"])
    assert match == s["match"] and len(match["batch"]) == 3
    helper = s["helper_id"]
    assert helper == match["winner"]["student_id"]
    checks = [m for m in s["messages"] if m["intent"] == "RULE_FILTER"]
    assert len(checks)>=3 and all(m["payload"]["privacy"]["allowed"] for m in checks)
    r = call("/api/privacy/check", dict(student_id=helper, sender_id="probe", message="13800001234，3栋501室"))
    assert not r["allowed"] and r["masked"] == "<PHONE_TOKEN>，<DORM_TOKEN>"
    print("PASS AgentCard / JSON-RPC / #11 / #15 / #12")
    profile = "/api/credit/profile/" + helper
    before = call(profile)
    order = call(path+"/confirm", {"approved":True})["order_id"]
    assert call("/api/escrow/reconcile")["pool_balance"] == 6
    done = call(path+"/complete", {"requester_rating":4})
    ledger = call("/api/escrow/reconcile")
    assert ledger["balanced"] and ledger["total_debit"] == ledger["total_credit"] and not ledger["pool_balance"]
    after = call(profile)
    assert after["completed_orders"] == before["completed_orders"]+1 and after == done["profiles"]["helper_id"]
    graph = call("/api/credit/graph")
    assert len(graph["nodes"])==26 and len(graph["edges"])==241 and graph["edges"][-1][-1]==order
    assert {r["type"] for r in graph["risks"]} == {"PAIR_REPEAT","SHORT_WINDOW_BURST","CLIQUE_CYCLE"}
    print("PASS #13 delta=0 / #14",before["credit_score"],after["credit_score"])
    book = call("/api/diary/restyle", dict(diary_id=done["diary"]["diary_id"],tone="治愈手账"))
    assert book["order_id"]==order and len(book["dialogue"])==4 and book["dialogue"]==done["diary"]["dialogue"]
    im = Image.open(BytesIO(client.get(book["share_url"]).content))
    assert im.size==(750,1100) and im.format=="PNG"
    im.verify()
    for i in range(2):
        audio = client.post("/api/diary/tts", json={"diary_id":book["diary_id"]})
        assert audio.status_code==200, audio.text[:200]
        assert audio.headers["content-type"].startswith("audio/") and len(audio.content)>1024
        if i:
            assert audio.headers["x-tts-cache"]=="HIT" and audio.content==previous
        previous=audio.content
        print("PASS #16 PNG / TTS",audio.status_code,audio.headers["x-tts-cache"],len(previous))
    print("ALL PASS")
