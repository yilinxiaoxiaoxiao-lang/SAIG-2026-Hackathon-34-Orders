"""Isolated API regression checks. No network or paid calls."""

from pathlib import Path
from unittest.mock import patch
import json
from fastapi.testclient import TestClient
from PIL import Image
import app
import content
import poster_engine


def sample_image(prompt, **options):
    assert options["model"] == "wan2.7-image"
    Image.new("RGB", (900, 1500), "#383322").save(options["out_path"])
    return {"ok": True}


def test_studio():
    with (
        poster_engine.staging(dir=app.ROOT) as tmp,
        patch.object(app, "DB", Path(tmp) / "sample.db"),
        patch.object(app, "POSTERS", Path(tmp) / "images"),
        patch.object(
            content,
            "tavily_search",
            return_value={
                "results": [
                    {
                        "url": "https://example.org/",
                        "title": "街区",
                        "snippet": "历史建筑",
                    }
                ]
            },
        ),
        patch.object(content, "chat_completion") as model,
        patch.object(
            poster_engine, "generate_image_bailian", side_effect=sample_image
        ) as image,
        TestClient(app.app) as client,
    ):
        base = "/api/events/" + app.DEMO
        old = client.get(base).json()
        for channel in ("wechat_mp", "xiaohongshu", "moments"):
            value = (
                ["第一条邀约", "绝对值得一看"]
                if channel == "moments"
                else "全网最低的版画课"
            )
            model.return_value = {
                "content": json.dumps({"text": value}),
                "model": "test",
            }
            result = client.post(base + "/ai-copy", json={"channel": channel})
            assert (
                result.status_code == 200
                and result.json()["compliance_report"]["replaced_words"]
            )
            assert "1390000" not in str(model.call_args) and "林知夏" not in str(
                model.call_args
            )
        saved = client.get(base).json()
        assert not content.BLOCK.search(str(saved["copywriting"]))
        assert saved["recap"] == old["recap"] and len(saved["copy_meta"]) == 3
        model.return_value = {"content": "{}"}
        assert (
            client.post(base + "/ai-copy", json={"channel": "moments"}).status_code
            == 502
        )
        assert client.get(base).json() == saved
        assert (
            client.post(base + "/ai-poster", json={"style": "未知"}).status_code == 422
        )
        r = client.post(
            base + "/ai-poster",
            json={"style": "宣纸水彩手作风", "custom_prompt": "青石小巷"},
        )
        assert r.is_success and "青石小巷" in image.call_args.args[0]
        png = client.get(r.json()["url"]).content
        assert (
            client.get(base + "/thumbnail.jpg").headers["content-type"] == "image/jpeg"
        )
        image.side_effect = None
        image.return_value = {"ok": False, "error": "overdue-payment"}
        assert client.post(base + "/ai-poster", json={}).status_code == 502
        assert client.get(base + "/poster.png").content == png
        data = {
            k: old[k]
            for k in (
                "theme",
                "event_time",
                "location",
                "capacity",
                "budget",
                "audience",
            )
        }
        new = client.post("/api/events", json=dict(data, ai_studio=True)).json()
        assert new["poster_warning"] and new["source"] == "本地模板"
        assert (
            client.get("/api/events/" + new["id"] + "/registrations").json()[
                "registrations"
            ]
            == []
        )
        assert client.get(base).json()["copywriting"] == saved["copywriting"]
        print("PASS · 三渠道、极限词、隐私、海报合成与失败保护、活动隔离")


if __name__ == "__main__":
    test_studio()
