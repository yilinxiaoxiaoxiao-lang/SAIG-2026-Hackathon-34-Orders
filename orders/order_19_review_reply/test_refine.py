"""Offline regression checks for the non-persistent refinement API."""
import json
import os
from contextlib import ExitStack
from secrets import token_hex
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import app
from test_acceptance import PRIVACY, UNSAFE


def main():
    model = AsyncMock()
    tmp = app.DATA / f"refine-{token_hex(10)}.sqlite3"
    with ExitStack() as stack:
        for suffix in ("", "-wal", "-shm"):
            stack.callback(tmp.with_name(tmp.name + suffix).unlink, missing_ok=True)
        stack.enter_context(patch.object(app, "DB", tmp))
        stack.enter_context(patch.dict(os.environ, REVIEW_OFFLINE="0"))
        stack.enter_context(patch.object(app.llm_client, "async_chat_completion", model))
        stack.enter_context(patch.object(app.logger, "warning"))
        client = stack.enter_context(TestClient(app.app))
        route = "/api/reviews/1/refine"
        first = client.get("/api/reviews").json()["items"][0]
        body = dict(current_draft=first["draft"], instruction="帮我委婉道歉", history=[])
        assert client.post(route, json=dict(body, revision=2)).status_code == 409
        for text in PRIVACY + UNSAFE:
            assert client.post(route, json=dict(body, instruction=text)).status_code == 422
        model.assert_not_called()
        model.side_effect = TimeoutError
        fallback = client.post(route, json=body).json()
        assert fallback["source"] == "local" and not app.violation(fallback["draft"])
        model.side_effect = None
        good = dict(reply="让您久等，鱼籽炸酱面还坨成一团，实在抱歉。我们会核对出餐时间，把面和酱分开装。",
                    summary="先为久等和面条结团道歉，再说明门店准备如何改进分装。")
        for key in good:
            for text in PRIVACY + UNSAFE:
                model.return_value = {"content": json.dumps({**good, key: good[key] + text})}
                assert client.post(route, json=body).json()["source"] == "local"
        model.return_value = {"content": json.dumps(good)}
        res = client.post(route, json=body).json()
        assert res["source"] == "deepseek_1214" and res["draft"] == good["reply"]
        assert res["compliance"]["passed"] and res["previous_draft"] == first["draft"]
        assert client.get("/api/reviews").json()["items"][0] == first
        imported = client.post("/api/import", json=[{"text": "面坨了", "昵称": "霜柠团子"}]).json()
        item = client.get("/api/reviews", params={"pack_id": imported["pack_id"]}).json()["items"][0]
        url = f"/api/reviews/{item['id']}/refine"
        assert client.post(url, json=dict(body, history=[{"instruction": "霜柠团子"}])).status_code == 422
        print("PASS  改稿输入、正文与摘要合规，超时回退、版本冲突、历史隐私、草稿不落库")


if __name__ == "__main__":
    main()

