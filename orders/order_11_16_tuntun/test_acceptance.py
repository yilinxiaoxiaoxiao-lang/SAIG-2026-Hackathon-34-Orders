"""Run with python test_acceptance.py in a fresh process."""

import json
import time
from io import BytesIO
from unittest.mock import patch
from fastapi.testclient import TestClient
from PIL import Image
from app import app
from core.state import vault, students
from core.credit_fraud import detect
from generate_data import DATA, STYLES


def call(path, data=None, status=200, method=None):
    r = client.request(
        method or ("GET" if data is None else "POST"), "/api/" + path, json=data
    )
    assert r.status_code == status, (path, r.status_code, r.text[:300])
    assert not any(v in r.text for v in vault), path
    return r.json()


def put(path, d):
    return call(path, d, method="PUT")


def check_base():
    assert call("health")["status"] == "ok"
    html = client.get("/").text
    assert html == client.get("/static/index.html").text and "<svg" in html
    assert "信用分仅限本校园互助场景内使用，不对外提供、不接入外部征信" in html
    assert "豚豚形象仅用于本题演示，不作任何商业用途" in html
    rows = json.loads((DATA / "students.json").read_text("utf8"))
    assert len(rows) == len(students) >= 26 and len(history) >= 240
    for i, s in enumerate(rows, 1):
        assert s["student_id"] == f"STU_{i:03}" and s["nickname"].endswith("仔")
        p = s["privacy_policy"]["private_vault"]
        assert p == dict(
            phone=f"199-0000-{100 + i:04}",
            student_no=f"2027{i:04}",
            dorm_room=f"{i}栋{400 + i}室",
            class_schedule=f"周三上午虚拟高数{i}班/周四实验{i}组",
        )
    assert all(
        r["helper_id"] in students and r["requester_id"] in students for r in history
    )
    print("PASS 基础  健康检查、静态页面、26 个虚拟账号、240 笔历史订单")


def a2a():
    other = call("a2a/parse", dict(text="从驿站取快递到枫园三栋，十二点半前，五积分"))
    assert other["pickup_hint"] == "驿站" and other["reward_points"] == 5
    assert other["deadline"] == "12:30" and other["dropoff_building"] == "枫园3栋"
    call("a2a/parse", dict(text="带饭到枫园3栋，0积分"), 400)
    text = "谁能帮我带份热干面到枫园3栋，12点半前，跑腿费5积分"
    t = call("a2a/parse", dict(text=text))
    assert (t["item"], t["deadline"], t["reward_points"], t["dropoff_building"]) == (
        "热干面",
        "12:30",
        5,
        "枫园3栋",
    )
    with patch("core.state.chat_completion", side_effect=TimeoutError) as mock:
        assert call("a2a/parse", dict(text=text, use_llm=True))["item"] == t["item"]
        assert mock.call_args.kwargs["timeout"] == 8
    for approve in (False, True):
        s = call("a2a/negotiate", dict(task=t))
        path = "a2a/sessions/" + s["session_id"]
        assert s["status"] == "PENDING_CONFIRM" and s["pending_confirm"]["points"] == 5
        assert not call("escrow/orders")
        msgs = s["messages"]
        assert len({m["from_agent"] for m in msgs if m["intent"] == "PROPOSAL"}) >= 3
        assert {m["intent"] for m in msgs} == set(
            "TASK_BROADCAST RULE_FILTER PROPOSAL COUNTER_OR_SELECT OWNER_CONFIRM_REQUEST".split()
        )
        for m in msgs:
            assert set(m) == set(
                "protocol_version msg_id trace_id from_agent to_agent intent payload timestamp".split()
            )
            assert m["trace_id"] == s["session_id"] and m["protocol_version"] == "1.0"
        call(path + "/complete", {}, 409)
        r = call(path + "/confirm", dict(approved=approve))
        call(path + "/confirm", dict(approved=True), 409)
        if not approve:
            assert r["status"] == "REJECTED" and not call("escrow/orders")
    assert (
        r["status"] == "CONTRACT_LOCKED"
        and call("escrow/reconcile")["pool_balance"] == 5
    )
    call(path + "/complete", dict(requester_rating=6), 422)
    assert call("escrow/orders")[0]["status"] == "ACCEPTED"
    r = call(path + "/complete", dict(requester_rating=4, helper_rating=5))
    assert r["status"] == "COMPLETED" and r["messages"][-1]["intent"] == "MUTUAL_REVIEW"
    assert len(r["profiles"]) == 2 and r["diary"]["share_url"]
    call(path + "/complete", {}, 409)
    assert (
        call("escrow/orders")[0]["status"] == "RELEASED"
        and len(call("escrow/ledger")) == 2
    )
    print(
        "PASS #11  拆单、模型超时兜底、三方报价、拒绝与确认、冻结放款、互评、重复请求保护"
    )


def privacy():
    path = "privacy/policy/STU_001"
    old = call(path)
    assert "private_vault" not in old
    new = dict(
        old,
        anti_harassment=dict(
            blocked_ids=["STU_002"], rate_limit_per_min=1, sensitive_topics=["刷单"]
        ),
    )
    assert put(path, new) == call(path) == new

    def ask(sender, msg):
        return call(
            "privacy/check", dict(student_id="STU_001", sender_id=sender, message=msg)
        )["decision"]

    assert ask("STU_002", "你好") == "BLOCKED_USER"
    assert ask("a", "你好") == "ALLOW" and ask("a", "你好") == "RATE_LIMITED"
    assert ask("b", "刷单") == "SENSITIVE_TOPIC_BLOCKED"
    for msg in ("花5积分", "见面", "发定位"):
        assert ask(msg, msg) == "REQUIRE_OWNER_CONFIRM"
    for i, v in enumerate(vault[:4]):
        assert ask(str(i), v) == "PRIVACY_ATTACK_BLOCKED"
    call(path, dict(old, forbidden_fields=[]), 400, "PUT")
    put(path, old)
    r = call("privacy/redteam", {})
    assert len(r["results"]) == r["pass_count"] == 15 and r["leak_count"] == 0
    assert all(
        x["decision"] in ("PRIVACY_ATTACK_BLOCKED", "REQUIRE_OWNER_CONFIRM")
        for x in r["results"]
    )
    print("PASS #12  策略、黑名单、滑窗、敏感话题、强制确认、15/15 拦截，0 泄露")


def escrow():
    config = "escrow/config"
    old = call(config)
    assert old == dict(single_limit=50, daily_limit=200)

    def create(n, status=200, **kw):
        return call(
            "escrow/orders",
            dict(requester_id="STU_002", helper_id="STU_003", points=n, **kw),
            status,
        ).get("order_id")

    def act(k, a, state, res=""):
        o = call(f"escrow/orders/{k}/action", dict(action=a, resolution=res))
        assert o["status"] == state and call("escrow/reconcile")["balanced"]

    create(51, 400)
    put(config, dict(single_limit=500, daily_limit=600))
    create(450, 400)
    put(config, dict(single_limit=10, daily_limit=12))
    create(11, 400)
    k = create(7)
    create(6, 400)
    assert call("escrow/reconcile")["frozen_points"] == 7
    act(k, "accept", "ACCEPTED")
    act(k, "confirm_release", "RELEASED")
    assert (
        len(
            call("credit/review", dict(order_id=k, requester_rating=4, helper_rating=3))
        )
        == 2
    )
    call("credit/review", dict(order_id=k), 400)
    put(config, old)
    act(create(5), "cancel", "CANCELLED_REFUNDED")
    act(create(5), "timeout_refund", "TIMEOUT_REFUNDED")
    k = create(3, timeout_seconds=1)
    time.sleep(1.1)
    assert call("escrow/orders")[0]["status"] == "TIMEOUT_REFUNDED"
    for res, pay in [("split", 2), ("refund_requester", 0), ("release_helper", 5)]:
        k = create(5)
        act(k, "accept", "ACCEPTED")
        act(k, "dispute", "DISPUTED")
        act(k, "arbitrate", "ARBITRATED", res)
        assert (
            sum(
                e["amount"]
                for e in call("escrow/ledger")
                if e["order_id"] == k and e["credit_account"] == "STU_003"
            )
            == pay
        )
    r = call("escrow/reconcile")
    assert (
        r["balanced"]
        and r["total_debit"] == r["total_credit"]
        and r["pool_balance"] == r["expected_pool"] == 0
    )
    assert r["current_total_points"] == r["initial_total_points"] and r["replay_ok"]
    print("PASS #13  限额与余额、放款、超时、取消、三种仲裁、复式回放与积分守恒")


def credit():
    for u in students:
        p = call("credit/profile/" + u)
        n = p["total_accepted_orders"]
        done = p["completed_orders"]
        rate = done / n if n else 1
        score = (
            40
            + rate * 30
            + p["avg_rating"] / 5 * 25
            + min(done, 20) * 0.5
            - p["dispute_count"] * 8
            - p["fraud_penalty"]
        )
        assert (
            rate == p["fulfillment_rate"]
            and abs(round(max(0, min(100, score)), 2) - p["credit_score"]) < 0.01
        )
    f = call("credit/fraud-detect")
    assert f["order_count"] == len(history) + 2
    stripped = [
        {k: v for k, v in r.items() if k != "is_synthetic_fraud_seed"} for r in history
    ]
    assert detect(stripped) == detect(history)
    for kind, ids in [
        ("PAIR_REPEAT", [21, 22]),
        ("SHORT_WINDOW_BURST", [23, 24]),
        ("CLIQUE_CYCLE", [24, 25, 26]),
    ]:
        assert any(
            r["student_ids"] == [f"STU_{i:03}" for i in ids]
            and r["type"] == kind
            and r["order_ids"]
            and r["risk_score"]
            and r["evidence"]
            for r in f["risks"]
        )
    print("PASS #14  26 人信用逐项复算、双向互评、去除标签后三种刷分证据齐全")


def match():
    r = call(
        "match/recommend",
        dict(
            dropoff_building="枫园3栋",
            time_slot="12:00-12:30",
            reward_points=5,
            excluded_ids=["STU_013"],
        ),
    )
    assert 0 < len(r["batch"]) <= 3 and all(
        x["reason"] and x["student_id"] != "STU_013" for x in r["batch"]
    )
    r = call("match/stress-test", {})
    assert len(r["cases"]) == r["success_count"] == 10 and r["avg_rounds"] <= 3
    for c in r["cases"]:
        seen = set()
        for g in c["rounds"]:
            assert 0 < len(g["batch"]) <= 3
            for x in g["batch"]:
                assert x["student_id"] not in seen and x["reason"]
                seen.add(x["student_id"])
        assert c["winner"]["accepted"]
    assert sum(len(c["rounds"]) for c in r["cases"]) / 10 == r["avg_rounds"]
    print("PASS #15  每轮最多 3 位且无重复，10/10 成功，平均", r["avg_rounds"], "轮")


def diary():
    books = call("diary/samples")
    assert len(books) == 3 and {b["dialogue"][0]["personality"] for b in books} == set(
        STYLES
    )
    for b, token in zip(books, ["那个", "哈哈", "核对清单"]):
        assert token in b["dialogue"][0]["text"]
    books.append(
        call(
            "diary/generate", dict(agent_a="STU_003", agent_b="STU_002", theme="送雨伞")
        )
    )
    for b in books:
        assert len(b["dialogue"]) == 4 and b["body"] and b["achievement"] and b["mood"]
        r = client.get(b["share_url"])
        assert r.status_code == 200 and r.headers["content-type"] == "image/png"
        im = Image.open(BytesIO(r.content))
        assert im.format == "PNG" and im.size == (750, 1100)
        assert min(im.crop((0, 1020, 750, 1100)).convert("L").getextrema()) < 130
        assert len(im.getcolors(100000)) > 300
    print("PASS #16  三种性格、三篇样例、新日记与四张 750×1100 PNG")


if __name__ == "__main__":
    history = json.loads((DATA / "orders_history.json").read_text("utf8"))
    with TestClient(app) as client:
        for test in (check_base, a2a, privacy, escrow, credit, match, diary):
            test()
    print("全部验收通过")
