"""Integration check using the independent #10 source image."""
from pathlib import Path
from time import perf_counter

from fastapi.testclient import TestClient

from app import app
from test_acceptance import validate_heatmap


def test_real_demo():
    orders = Path(__file__).resolve().parent.parent
    raw = (orders / "order_10_police_board/static/scenes_raw/01_crowd_surge.png").read_bytes()
    with TestClient(app) as client:
        key = client.get("/api/real-demos").json()["demos"][0]["key"]
        assert client.get(f"/api/real-demos/{key}/image").content == raw
        assert client.get("/api/real-demos/missing/image").status_code == 404
        for _ in range(3):
            start = perf_counter()
            response = client.post("/api/analyze", files={"file": ("scene.png", raw, "image/png")})
            ms = (perf_counter() - start) * 1000
            response.raise_for_status()
            data = response.json()
            print(data["engine"], data["width"], data["height"], data["count"],
                  data["inference_ms"], data["elapsed_ms"], round(ms, 2))
            validate_heatmap(data)
            assert data["engine"] == "YOLO11n ONNX" and data["tiled"]
            assert data["count"] == len(data["boxes"]) == len(data["points"]) >= 35
            assert data["elapsed_ms"] <= 1000


if __name__ == "__main__":
    test_real_demo()
