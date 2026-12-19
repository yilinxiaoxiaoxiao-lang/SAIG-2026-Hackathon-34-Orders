"""Run against the live local service. Only a fresh demo session is modified."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx


def main():
    wav = Path(__file__).parent / "data/voice-demo.wav"
    expected = [("收入", "热干面", 8, "碗", 6400), ("支出", "葱花", 5, "斤", 1800)]
    scratch = wav.parents[1] / ".qa"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch) as tmp, httpx.Client(
        base_url="http://127.0.0.1:8018", timeout=90, trust_env=False
    ) as client:
        session = client.get("/api/session").raise_for_status().json()
        assert session["demo"]
        client.headers["X-Ledger-View"] = session["view"]
        for ext in ("wav", "webm", "ogg", "mp3", "m4a"):
            f = wav if ext == "wav" else Path(tmp) / ("test." + ext)
            if f != wav:
                subprocess.run(["ffmpeg", "-loglevel", "error", "-i", wav, f], check=True)
            r = client.post("/api/voice/transcribe", files={"file": (f.name, f.read_bytes())})
            print(ext, r.status_code, r.text, flush=True)
            result = r.raise_for_status().json()
            assert result["ok"] and result["engine"] == "faster-whisper-base"
            assert 6 < result["duration_sec"] < 7
            body = {"text": result["text"]}
            rows = client.post("/api/parse", json=body).raise_for_status().json()["entries"]
            assert [(x["kind"], x["item"], x["qty"], x["unit"], x["amount_cents"]) for x in rows] == expected, rows
            if ext == "wav":
                saved = client.post("/api/entries", json=dict(body, token=str(uuid4())))
                assert saved.raise_for_status().json()["saved"] == 2
        for name, code in [("bad.wav", 422), ("bad.txt", 415)]:
            assert client.post("/api/voice/transcribe", files={"file": (name, b"bad")}).status_code == code
    print("PASS 5 formats, two entries, demo save and invalid uploads")


if __name__ == "__main__":
    main()

