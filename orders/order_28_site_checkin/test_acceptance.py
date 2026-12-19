"""Run with python test_acceptance.py. No writes to the live project archive."""
import csv
from io import BytesIO, StringIO
import math
import os
import sys
from types import SimpleNamespace
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

import app
from generate_samples import CHECKPOINTS, DEMO_MISMATCH_SAMPLES, SAMPLE_DIR
from vision import compare


def passed(name):
    print(f"PASS  {name}", flush=True)


def check_api(c):
    response = c.get("/api/health")
    assert response.status_code == 200 and response.json()["status"] == "ok"
    home = c.get("/")
    assert home.status_code == 200 and app.NOTICE in home.text
    assert 'capture="environment"' in home.text and 'type="file"' in home.text
    assert [home.text.count(f'data-step="{i}"') for i in (1, 2, 3)] == [1, 1, 1]
    js, css = (c.get(f"/static/site.{ext}").text for ext in ("js", "css"))
    assert "position:sticky" in css and "top:0" in css
    assert all(token in css for token in ("#f97316", "#10b981", "#ef4444"))
    assert "navigator.clipboard.writeText" in js and "execCommand" in js
    assert all(t not in home.text+js+css for t in ("https://", "http://"))
    assert all(c.get("/static/"+name).status_code == 200 for name in ("bird.svg", "venue.svg"))
    passed("health, local assets, fixed privacy notice and three-step capture UI")

    def board():
        r = c.get("/api/progress")
        assert r.status_code == 200, r.text
        return r.json()

    def upload(pid, content, name="IMG_0001.jpg", mime="image/png"):
        r = c.post("/api/checkin", data={"point_id": pid}, files={"photo": (name, content, mime)})
        assert r.status_code == 200, r.text
        return r.json()

    d = board()
    assert [p["id"] for p in d["points"]] == [f"P{i:02d}" for i in range(1,11)]
    assert d["summary"] == dict(completed=0, missing=10, mismatch=0, completion_rate=0, total=10)
    for p in d["points"]:
        assert p["status"] == "missing" and not p["thumbnail"] and len(p["must_check"]) == 3
        for field in ("reference", "ok_sample", "bad_sample"):
            pic = c.get(p[field])
            assert pic.status_code == 200 and Image.open(BytesIO(pic.content)).size == (1600, 1080)
    demo = c.get("/api/progress?project=demo").json()
    assert demo["summary"] == dict(completed=6, missing=2, mismatch=2, completion_rate=60, total=10)
    assert c.get(demo["points"][0]["photo"].replace("demo", "site")).status_code == 404
    passed("30 HD images, 10 missing checkpoints and isolated showcase")

    # 1. Pick one id. 2. Choose a sample. 3. Single POST, no mandatory extra fields.
    first = c.post("/api/checkin", data=dict(point_id="P01", sample="ok")).json()
    second = c.post("/api/checkin", data=dict(point_id="P02", sample="bad")).json()
    assert first["status"]=="completed" and second["status"]=="mismatch"
    assert "LED" in second["difference"] and second["suggestion"]
    assert board()["summary"] == dict(completed=1, missing=8, mismatch=1, completion_rate=10, total=10)
    assert c.get(first["photo"]).headers["content-type"] == "image/jpeg"
    assert Image.open(BytesIO(c.get(first["thumbnail"]).content)).width <= 400
    assert "no-store" in c.get(first["photo"]).headers["cache-control"]
    passed("one submission per photo, latest status, preview and thumbnail")

    html = c.get("/api/export/html")
    assert html.status_code == 200 and ".html" in html.headers["content-disposition"]
    assert html.text.count("data:image/jpeg;base64,")==2 and "http://" not in html.text
    report_csv = c.get("/api/export/csv")
    assert report_csv.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(StringIO(report_csv.content.decode("utf-8-sig"))))
    assert len(rows)==10 and rows[0]["状态"]=="已完成" and rows[2]["状态"]=="未打卡"
    assert rows[1]["整改建议"] == second["suggestion"] and rows[1]["状态"]=="明显不符"
    report = c.get("/api/report").json()["text"]
    assert "data:image" not in report and "/api/photos" not in report
    for text in (html.text, report_csv.content.decode("utf-8-sig"), report):
        for key in ("10%", "P02", "P10", second["suggestion"], app.NOTICE, "正式验收"):
            assert key in text, key
    passed("self-contained HTML, UTF-8 CSV, text-only WeChat report and privacy notice")

    errors = {b["checkpoint_id"]: b["filename"] for b in DEMO_MISMATCH_SAMPLES}
    words = ["主色", "缺失", "签到背景墙", "偏斜", "遮挡", "主色", "偏斜", "偏移", "遮挡", "通道"]
    for cp, word in zip(CHECKPOINTS, words):
        # Deliberately give the uploaded file the opposite name.
        pid = cp["id"]
        bad = upload(pid, (SAMPLE_DIR / errors[pid]).read_bytes(), cp["ok_file"])
        assert bad["status"] == "mismatch" and word in bad["difference"] and bad["suggestion"], bad
        assert not bad["manager_tip"]
        ok = upload(pid, (SAMPLE_DIR / cp["ok_file"]).read_bytes(), errors[pid])
        assert ok["status"]=="completed" and not ok["suggestion"], ok
        for item in (ok, bad):
            assert item["source"]=="现场上传"
            for metric in ("hist_corr", "delta_e", "edge_ratio", "ssim", "edge_match", "tilt_deg"):
                assert math.isfinite(item["metrics"][metric])
    assert board()["summary"]["completion_rate"]==100
    assert c.get("/api/progress?project=demo").json()["version"]==demo["version"]
    past=c.get("/api/history?point_id=P02&limit=2").json()
    assert past["has_more"] and [item["status"] for item in past["items"]]==["completed","mismatch"]
    prev=c.get(f"/api/history?point_id=P02&before={past['items'][-1]['record_id']}").json()["items"]
    assert len(prev)==1 and prev[0]["record_id"]==second["record_id"]
    assert c.get(second["photo"]).status_code==200
    passed("10 renamed compliant + 10 renamed mismatch uploads, remediation, resubmission and archive")

    version = board()["version"]
    for form in ({"point_id":"P01"}, {"point_id":"P01","sample":"fake"},
                 {"point_id":"../P03","sample":"ok"}):
        assert c.post("/api/checkin",data=form).status_code in (404,422)
    for content, code in [(b"not an image",422), (b"a"*(app.LIMIT+1),413)]:
        assert c.post("/api/checkin",data={"point_id":"P01"},files={"photo":("ok.png",content,"image/png")}).status_code==code
    assert c.post("/api/checkin", data={"point_id":"P01","sample":"ok"},
                  files={"photo":("file.png",b"bad")}).status_code==422
    assert board()["version"] == version
    passed("unknown id, malformed, conflicting, empty and oversized submissions leave data intact")


def matrix():
    correct = 0
    for cp in CHECKPOINTS:
        buf = BytesIO()
        with Image.open(SAMPLE_DIR / cp["ok_file"]) as image:
            image.resize((640,432)).save(buf,format="JPEG",quality=68)
        with Image.open(buf) as jpeg:
            for other in CHECKPOINTS:
                result = compare(other, jpeg)
                assert (cp == other) == (result["status"]=="completed"), (cp["id"], other["id"], result)
                correct += 1
    assert correct == 100
    passed("100 JPEG comparisons, 10 matches and 90 wrong-checkpoint rejections")


def text_fallback():
    calls = []

    def simulated_gateway(messages, **options):
        calls.append(messages)
        raise TimeoutError

    assessment = {"status":"mismatch", "suggestion":"移除遮挡后复拍。", "photo":"PRIVATE"}
    module = SimpleNamespace(chat_completion=simulated_gateway)
    with patch.dict(os.environ, {"SITE_LLM":"1"}), patch.dict(sys.modules, {"shared.llm_client":module}):
        assert app.manager_tip(assessment) == ""
        assert len(calls)==1 and "PRIVATE" not in str(calls)
        assert calls[0][-1]["content"] == assessment["suggestion"]
        assert assessment["status"]=="mismatch"
    passed("simulated model timeout, no photo sent and local assessment preserved")


def test_acceptance():
    # A fresh filename avoids Windows' temporary directory ACL inheritance issues.
    temp = Path(__file__).resolve().parent / f".acceptance-{uuid4().hex}.sqlite3"
    try:
        with patch.object(app, "DB", temp), patch.dict(os.environ, {"SITE_LLM":"0"}):
            with TestClient(app.app) as c:
                check_api(c)
            with TestClient(app.app) as c:
                assert c.get("/api/progress").json()["summary"]["completed"]==10
                assert len(c.get("/api/history?project=demo").json()["items"])==8
            passed("database reopened, history persisted, demo did not duplicate")
            matrix()
            text_fallback()
    finally:
        for suffix in ("", "-wal", "-shm", "-journal"):
            Path(str(temp)+suffix).unlink(missing_ok=True)
    print("ALL PASS")


if __name__ == "__main__":
    test_acceptance()
