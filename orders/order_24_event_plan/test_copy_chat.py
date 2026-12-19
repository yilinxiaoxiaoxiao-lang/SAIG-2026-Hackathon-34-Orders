"""Offline checks for channel edits, undo and invalid model replies."""
import json
from pathlib import Path
from poster_engine import staging
from unittest.mock import patch

from fastapi.testclient import TestClient
import app
import content


def test_copy_chat():
    with (
        staging(dir=app.ROOT) as tmp,
        patch.object(app, "DB", Path(tmp) / "chat.db"),
        patch.object(app, "POSTERS", Path(tmp) / "images"),
        patch.object(content, "chat_completion") as model,
        TestClient(app.app) as client,
    ):
        url = "/api/events/" + app.DEMO
        original = client.get(url).json()["copywriting"]
        summary = "保留活动时间和地点，改用轻松的开场邀请新手参加。"
        for channel, key in [("wechat_mp", "wechat"), ("moments", "moments"),
                             ("xiaohongshu", "xiaohongshu")]:
            history = []
            for intro in ("全网最低的手作体验", "周末来体验版画手作"):
                raw = [intro, "一起看看街角的红砖"] if key == "moments" else intro
                model.return_value = dict(model="mock", content=json.dumps(
                    dict(text=raw, summary=summary)))
                body = dict(channel=channel, instruction="只改开头", chat_history=history)
                result = client.post(url + "/ai-copy", json=body).json()
                sent = json.loads(model.call_args.args[0][1]["content"])
                assert sent["chat_history"] == history
                assert sent["current_text"] == result["previous_text"]
                assert result["assistant_reply"] == summary
                assert not content.BLOCK.search(str(result["text"]))
                if not history:
                    first = result["text"]
                    assert "全网最低" in result["compliance_report"]["replaced_words"]
                else:
                    assert result["previous_text"] == ("\n\n".join(first) if isinstance(first, list) else first)
                prior = result["text"]
                history.extend([dict(role="user", content="只改开头"),
                                dict(role="assistant", content=summary)])
            model.return_value = dict(model="mock", content="{}")
            assert client.post(url + "/ai-copy", json=body).status_code == 502
            assert client.get(url).json()["copywriting"][key] == prior
            shown = "\n\n".join(prior) if isinstance(prior, list) else prior
            undo = dict(channel=channel, current_text=shown)
            assert client.post(url + "/ai-copy/undo", json=undo).json()["text"] == first
            assert client.post(url + "/ai-copy/undo", json=undo).status_code == 409
            original[key] = first
            assert client.get(url).json()["copywriting"] == original


if __name__ == "__main__":
    test_copy_chat()
    print("PASS · 三渠道连续改稿、过滤、异常保护和单步撤销")

