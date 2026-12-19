"""Offline regression checks for the unified workbench. No external requests."""
import io
from unittest.mock import patch
from PIL import Image, ImageDraw, PngImagePlugin
from fastapi.testclient import TestClient
from app import app, ROOT, web_audit
from forensics_engine import analyze, CLASSES


def fixture(kind):
    image = Image.new("RGB", (420, 300), "white")
    buf = io.BytesIO()
    if kind == 1:
        exif = Image.Exif()
        exif[271], exif[272] = "Canon", "Test"
        image.save(buf, "JPEG", exif=exif)
    else:
        info = PngImagePlugin.PngInfo()
        if kind == 0:
            info.add_text("workflow", "ComfyUI")
        else:
            draw = ImageDraw.Draw(image)
            for x in range(10, 400, 40):
                draw.rectangle((x, 30, x+28, 250), outline="black", width=2)
            info.add(b"caBX", b"test")
        image.save(buf, "PNG", pnginfo=info)
    return buf.getvalue()


def test_sources():
    for i, label in enumerate(CLASSES):
        result = analyze(fixture(i))
        assert result["predicted_class"] == label, result
        assert sum(result["scores"].values()) == 100
        assert 3 <= len(result["evidences"]) <= 5
        assert result["c2pa_detected"] == (i == 2)


def test_routes():
    with TestClient(app) as client:
        file = ("work.png", fixture(0))
        for path in ("detect/single", "detect/batch", "similarity/check"):
            batch = path.endswith("batch")
            data = client.post("/api/"+path, files={"files" if batch else "file": file}).raise_for_status().json()
            assert (data["results"][0] if batch else data)["forensics"] == analyze(file[1])


def test_lens():
    raw = (ROOT/"market_corpus/mkt_10_wiki_ai_opera.jpg").read_bytes()
    candidates = [dict(thumb_url=f"https://example.org/{i}", title="fixture") for i in range(2)]
    with (patch.object(web_audit, "get_serpapi_key", return_value="test"),
          patch.object(web_audit, "serpapi_google_lens_search", return_value=dict(ok=True, images=candidates)),
          patch.object(web_audit, "chat_completion", return_value={"content": "test"}),
          patch.object(web_audit.httpx.Client, "get") as fetch):
        fetch.return_value.status_code = 200
        fetch.return_value.content = raw
        match = web_audit.run_codex_web_audit(raw, "work.jpg")
        assert match["copyright_risk"] == "高风险" and match["live_match_visual_points"] > 0
        fetch.return_value.status_code = 404
        missing = web_audit.run_codex_web_audit(raw, "work.jpg")
        assert "未知" in missing["copyright_risk"]


if __name__ == "__main__":
    test_sources()
    test_routes()
    test_lens()
    print("Sources, API consistency, simulated Lens + real ORB PASS")
