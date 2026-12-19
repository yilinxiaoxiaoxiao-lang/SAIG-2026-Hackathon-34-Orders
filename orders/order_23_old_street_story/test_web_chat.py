"""Web verification regressions. No external requests."""
import json
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import app
from test_acceptance import NEGATIVE, MORE

QUESTION = "怎麼這樣,是在隔壁的漢江嗎?"


def run():
    with TestClient(app.app) as client, patch.object(app.web_search_client, "tavily_search") as search, patch.object(
            app.llm_client, "async_chat_completion", new_callable=AsyncMock) as model:
        def ask(q, online=True):
            response = client.post("/api/chat", json=dict(building_id="pinghe", question=q, use_llm=online))
            response.raise_for_status()
            return response.json()

        for q, lang in NEGATIVE + MORE:
            assert ask(q)["answer"] == app.REJECT[lang], q
        assert ask(QUESTION, False)["refused"]
        assert ask("附近有外星人嗎？")["refused"]
        model.assert_not_awaited()
        model.return_value = {"content": "{}"}
        assert not ask("平和打包廠以前是做什麼的？")["refused"]
        search.assert_not_called()
        search.return_value = dict(ok=False, results=[])
        assert ask(QUESTION)["refused"]
        search.assert_called_once_with(query="武汉 汉口平和打包厂旧址 怎么这样,是在隔壁的汉江吗?", max_results=3)
        row = dict(title="江滩", snippet="汉口江滩在长江边。", url="https://example.org/river")
        search.return_value = dict(ok=True, results=[dict(row, url="javascript:void(0)"), row])
        reply = dict(verified=True, refs=["W1"], answer="汉口江滩在长江边。",
                     followups=["想看看老厂房吗？", "厂房是什么风格？", "这里以前装什么？"])
        model.return_value = dict(content=json.dumps(reply, ensure_ascii=False))
        data = ask(QUESTION)
        assert data["mode"] == "tavily+deepseek" and data["answer"].endswith(reply["followups"][0])
        assert [s["url"] for s in data["sources"]] == [row["url"]]
        for invalid in [dict(refs=["W9"]), dict(verified=False), dict(followups=[])]:
            model.return_value = dict(content=json.dumps(reply | invalid, ensure_ascii=False))
            assert ask(QUESTION)["refused"]
        print("PASS online guards, local priority, simplified query, evidence links and invalid replies")


if __name__ == "__main__":
    run()
