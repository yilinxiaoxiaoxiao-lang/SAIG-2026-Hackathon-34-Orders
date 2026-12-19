"""Standalone offline acceptance suite. The application never imports this module."""
import ast
import base64
import json
import re
import socket
import time
from contextlib import contextmanager
from uuid import uuid4
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import numpy as np
from PIL import Image

import app as service
from analytics_local import forecast, flow
from generate_crowd_samples import Painter, pedestrian

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "sample_images"


def ok(response, status=200):
    assert response.status_code == status, (response.status_code, response.text[:400])
    return response.json()


def observation(result):
    return dict(**result["selection"], width=result["width"], height=result["height"],
                frames=result["previous_points"]+[result["points"]])


def scan():
    banned = {"requests", "urllib", "urllib3", "httpx", "aiohttp", "http", "socket",
              "openai", "anthropic", "boto3", "subprocess", "webbrowser", "ftplib",
              "insightface", "face_recognition", "deepface", "dlib", "mediapipe", "generate_crowd_samples"}
    sources = []
    for name in ("app.py", "vision.py", "analytics_local.py", "generate_crowd_samples.py"):
        source = (ROOT/name).read_text(encoding="utf-8-sig")
        sources.append(source)
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                modules = [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
                assert not {m.split(".")[0] for m in modules if m} & banned, (name, modules)
        if name != "generate_crowd_samples.py":
            assert "ground_truth" not in source
    for path in (ROOT/"static").iterdir():
        if path.suffix in {".html", ".css", ".js", ".svg"}:
            text = path.read_text(encoding="utf-8-sig").replace('xmlns="http://www.w3.org/2000/svg"', "")
            sources.append(text)
            assert not re.search(r"(?:src|href)\s*=\s*['\"]//|@import|WebSocket|sendBeacon|XMLHttpRequest", text, re.I)
            for dest in re.findall(r"\bfetch\s*\(\s*([^,\n]+)", text):
                assert dest.startswith("'/api/'"), dest
    assert not re.search(r"https?://|wss?://|FaceDetector|FaceRecognizer|CascadeClassifier|"
                         r"face[_-]?(?:recognition|identification|embedding)|VideoCapture|readNetFrom",
                         "\n".join(sources), re.I)
    print("PASS static scan: local assets and APIs, no remote clients, biometric models or video capture")


def validate_heatmap(result):
    raw = base64.b64decode(result["heatmap_png"], validate=True)
    assert raw.startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(BytesIO(raw)) as img:
        assert img.mode == "RGBA" and img.format == "PNG"
        alpha = np.array(img)[:, :, 3]
        if not result["count"]:
            assert alpha.max() == 0
            return
        assert alpha.max() > 100 and alpha.min() == 0 and np.any((alpha > 1) & (alpha < 100))
        assert np.mean([alpha[y//4, x//4] for x, y in result["points"]]) > alpha.mean()


def check_samples(client):
    truth = json.loads((SAMPLES/"ground_truth.json").read_text(encoding="utf-8"))
    samples = ok(client.get("/api/samples"))["samples"]
    assert len(samples) == len(truth) == 6
    assert [v["count"] for v in list(truth.values())[:4]] == [18, 45, 82, 135]
    times, errors, levels = [], [], set()
    for sample in samples:
        key = sample["id"]
        label = truth[key+".jpg"]
        raw = (SAMPLES/(key+".jpg")).read_bytes()
        assert label["count"] == len(label["points"]) == len(set(map(tuple, label["points"])))
        assert client.get(f"/api/samples/{key}/image").content == raw
        # Go through the real multipart decoder, never pass a scene ID or expected count.
        start = time.perf_counter()
        result = ok(client.post("/api/analyze", files={"file": ("anonymous.jpg", raw, "image/jpeg")}))
        ms = (time.perf_counter()-start)*1000
        times.append(ms)
        actual, expected = result["count"], label["count"]
        error = abs(actual-expected)/expected
        errors.append(error)
        assert actual == len(result["points"]) == result["zones"][0]["count"]
        assert error <= .10 and ms <= 1000 and result["elapsed_ms"] <= 1000, (key, actual, error, ms)
        points = np.array(result["points"])
        located = sum(np.min(np.linalg.norm(points-p, axis=1)) <= 6 for p in label["points"])
        assert located >= expected*.9, "Count is correct but too many positions are wrong"
        validate_heatmap(result)
        assert result["zones"][0]["trend"]["baseline"] and not result["flow"]["available"]
        assert result["flow"]["entered"] is None and result["unit"] == "人/万像素"
        demo = ok(client.post("/api/analyze", data={"scene": key}))
        assert demo["points"] == result["points"] and demo["manual_review"]
        assert demo["elapsed_ms"] < 1000
        assert len(demo["zones"]) == len(label["regions"])
        for row, count in zip(demo["zones"], label["regions"]):
            assert abs(row["count"]-count)/count <= .10
            levels.add(row["level"])
            trend = row["trend"]
            assert not trend["baseline"] and [p["minute"] for p in trend["future"]] == [2, 4, 6, 8, 10]
            assert trend["observed"][-1]["count"] == row["count"]
            assert all(p["count"] >= 0 for p in trend["future"])
        if key == "gate":
            assert len(demo["previous_points"][0]) == label["previous_count"]
            assert (demo["flow"]["entered"], demo["flow"]["exited"]) == (label["entered"], label["exited"])
            assert len(demo["flow"]["last_crossings"]) == label["entered"] + label["exited"]
            assert 0 < demo["zones"][0]["trend"]["eta"] <= 10
            gate = demo
        print(f"PASS {key:7} truth={expected:3d} detected={actual:3d} error={error:5.2%} "
              f"located={located:3d} upload={ms:6.1f}ms core={result['elapsed_ms']:6.1f}ms "
              f"demo={demo['elapsed_ms']:6.1f}ms")
    assert levels == {0, 1, 2, 3}
    print(f"PASS 6/6 | MAPE={np.mean(errors):.2%} | max_error={max(errors):.2%} | "
          f"mean_upload={np.mean(times):.1f}ms | slowest_upload={max(times):.1f}ms | PNG KDE")
    return gate


def check_logic(client, gate):
    obs = observation(gate)
    d = gate["zones"][0]["density"]
    for expected, thresholds in enumerate(([2, 3, 4], [.2, 2, 3], [.2, .4, 2], [.2, .4, .6])):
        res = ok(client.post("/api/evaluate", json={**obs, "thresholds": thresholds}))
        assert res["zones"][0]["level"] == expected
        assert res["zones"][0]["density"] == d
    assert client.post("/api/evaluate", json={**obs, "thresholds": [.5, .5, .4]}).status_code == 422
    reversed_line = ok(client.post("/api/evaluate", json={**obs, "line": obs["line"][::-1]}))
    assert reversed_line["flow"]["entered"] == 3 and reversed_line["flow"]["exited"] == 6
    assert flow(obs["frames"], [(584, 0), (584, 180)], 1280, 720)["entered"] == 0
    crop = [[0, 0], [550, 0], [550, 719], [0, 719]]
    half = ok(client.post("/api/evaluate", json={**obs, "regions": [crop], "history": []}))
    assert 0 < half["zones"][0]["count"] == sum(x <= 550 for x, _ in gate["points"]) < gate["count"]
    bow = [[10, 20], [120, 70], [30, 70], [85, 23]]
    assert client.post("/api/evaluate", json={**obs, "regions": [bow]}).status_code == 422
    assert forecast([4, 8, 12], 2, 20)["eta"] == 4
    assert forecast([60, 42, 24], 2, 31)["future"][-1]["count"] == 0
    assert forecast([5], 2, 13)["eta"] is None
    assert [p["count"] for p in forecast([5], 2, 13)["future"]] == [5]*5
    print("PASS dynamic thresholds 0/1/2/3, ROI edit, bidirectional finite crossings 6/3, forecast and ETA")


def check_new_images(client):
    # Different resolution, spacing, background, seeds and format from the six cases.
    im = Image.new("RGB", (720, 460), "#c9c5be")
    def post(img):
        buf = BytesIO()
        img.resize((360, 230), Image.Resampling.LANCZOS).save(buf, "PNG")
        return ok(client.post("/api/analyze", files={"file": ("packed.jpg", buf.getvalue(), "image/png")}))
    blank = post(im)
    validate_heatmap(blank)
    assert blank["count"] == 0
    painter = Painter(im)
    for i in range(18):
        pedestrian(painter, 25+i%6*54, 27+i//6*70, 9083+i)
    added = post(im)
    assert 17 <= added["count"] <= 19
    assert client.post("/api/analyze", files={"file": ("bad.jpg", b"not an image")}).status_code == 422
    assert client.post("/api/analyze", data={"scene": "../ground_truth"}).status_code == 404
    print("PASS unseen drawing and blank image with identical filenames, invalid uploads rejected")


def check_review(client, gate):
    assert ok(client.get("/api/reviews"))["total"] == 0
    z = gate["zones"][0]
    data = dict(scene="gate", zone="A", count=z["count"], area=z["area"], unit=gate["unit"],
                thresholds=gate["selection"]["thresholds"], decision="需继续观察", action="已记录待复查")
    saved = ok(client.post("/api/reviews", json=data), 201)
    assert saved["label"] == z["label"]
    log = ok(client.get("/api/reviews"))
    assert log["total"] == 1 and log["items"][0] == saved
    assert "points" not in saved and "preview_jpeg" not in saved
    assert client.post("/api/reviews", json={**data, "decision": "invalid"}).status_code == 422
    print("PASS explicit manual review, local SQLite readback, no retained image or points")


@contextmanager
def isolated_log():
    # Keep the project directory's inherited ACL on Windows, never open the real log.
    db = ROOT / f".acceptance-{uuid4().hex}.sqlite3"
    with patch.object(service, "DATABASE", db):
        try:
            yield
        finally:
            db.unlink(missing_ok=True)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so that assertions are enabled")
    scan()
    # Windows asyncio creates its local wake-up socket pair during client startup.
    with isolated_log(), TestClient(service.app) as client, \
            patch.object(socket.socket, "connect", side_effect=AssertionError("External socket attempted")):
        assert ok(client.get("/api/health"))["offline"] is True
        page = client.get("/")
        assert page.status_code == 200 and "connect-src 'self'" in page.headers["content-security-policy"]
        assert "AI 客流风险提示 · 仅供值班人员人工复核 · 本地离线运行 · 无人脸识别" in page.text
        assert client.get("/sample_images/ground_truth.json").status_code == 404
        assert client.get("/docs").status_code == 404
        gate = check_samples(client)
        check_logic(client, gate)
        check_new_images(client)
        check_review(client, gate)
    print("ALL PASS")


if __name__ == "__main__":
    main()
