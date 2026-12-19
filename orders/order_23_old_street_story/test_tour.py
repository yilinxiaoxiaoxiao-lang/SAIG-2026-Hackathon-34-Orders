"""Regression checks for the interactive route, without paid services."""
from fastapi.testclient import TestClient
import app
from test_acceptance import NEGATIVE, MORE

with TestClient(app.app) as client:
    def ask(bid, q, history):
        r = client.post("/api/chat", json=dict(building_id=bid, question=q, history=history, use_llm=False))
        r.raise_for_status()
        return r.json()

    for b in client.get("/api/buildings").json()["buildings"]:
        bid = b["id"]
        for lang in ("zh", "en"):
            start = b["facts"]["guide"][lang]
            options = b["opener_options" if lang == "zh" else "opener_options_en"]
            assert len(set(options)) == 3
            for label, key in app.tour_options(bid, lang).items():
                data = ask(bid, label, [])
                assert data["passages"][0]["key"] == key
                assert data["lang"] == lang and not data["refused"]
                if lang == "zh":
                    assert 8 <= len(label) <= 18
            history = [dict(role="assistant", content=start)]
            for i in range(3):
                q = options[0]
                data = ask(bid, q, history)
                assert data["answer"].endswith(("？", "?"))
                assert bool(data["next_stop"]) == (i == 2)
                assert len(set(data["followups"])) == 3 and q not in data["followups"]
                options = data["followups"]
                history.extend([dict(role="user", content=q), dict(role="assistant", content=data["answer"])])
    for q, lang in NEGATIVE + MORE:
        d = ask("bagong", q, history)
        assert d["refused"] and d["answer"] == app.REJECT[lang]
    first = ask("bagong", "两个都是", [])
    second = ask("bagong", "继续讲", [dict(role="assistant", content=first["answer"])])
    assert second["passages"][0]["key"] == "style"
    print("PASS 10 stops x 2 languages, all chips, 3 rounds, short replies and 15 refusals")
