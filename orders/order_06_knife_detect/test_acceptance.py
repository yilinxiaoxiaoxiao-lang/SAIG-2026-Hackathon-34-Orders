"""End-to-end in-process acceptance, no live server or external network needed."""
import json
import socket
import tempfile
import time
from base64 import b64decode
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np
from fastapi.testclient import TestClient

import app


def overlap(a,b):
    x,y,w,h = a
    u,v,s,t = b
    area = max(0,min(x+w,u+s)-max(x,u))*max(0,min(y+h,v+t)-max(y,v))
    return area/(w*h+s*t-area)


def check(client):
    root = app.ROOT/"sample_images"
    labels = json.loads((root/"ground_truth.json").read_text(encoding="utf8"))
    assert len(labels)==20 and sum(row["positive"] for row in labels.values())==10
    assert {p.name for p in root.glob("*.jpg")}==set(labels)
    assert client.get("/api/health").status_code==200
    page = client.get("/")
    assert page.status_code==200 and "default-src 'self'" in page.headers["content-security-policy"]
    assert "https://" not in page.text and "http://" not in page.text
    assert client.post("/api/detect",files={"file":("bad.jpg",b"bad")}).status_code==400
    tp = fp = 0
    times = []
    ids = []
    for i,(name,label) in enumerate(labels.items(),1):
        raw=(root/name).read_bytes()
        assert client.get(f"/samples/{i}").content==raw
        start=time.perf_counter()
        response=client.post("/api/detect",files={"file":("image.jpg",raw,"image/jpeg")})
        assert response.status_code==200
        payload=response.json()
        times.append(time.perf_counter()-start)
        assert set(payload)=={"hint","width","height","elapsed_ms"}
        hint=payload["hint"]
        if hint:
            assert set(hint)=={"id","bbox","features","confidence","zoom","crop"}
            assert 0<hint["confidence"]<=1
            assert hint["crop"].startswith("data:image/jpeg;base64,")
            crop=cv.imdecode(np.frombuffer(b64decode(hint["crop"].split(",")[1]),np.uint8),1)
            x,y,w,h=hint["bbox"]
            assert crop.shape[0]>=2*h and crop.shape[1]>=2*w and hint["zoom"]>=2
            ids.append(hint["id"])
            if label["positive"]:
                assert overlap(hint["bbox"],label["bbox"])>=.5, name
                tp+=1
            else:
                fp+=1
        print(f"{name} {label['kind']:10} hint={bool(hint)!s:5} {times[-1]*1000:6.1f} ms")
    print(f"Recall {tp/10:.0%} | FPR {fp/10:.0%} | max {max(times)*1000:.1f} ms")
    assert tp>=9 and fp==0 and max(times)<=1
    with app.closing(app.connect()) as db:
        assert db.execute("SELECT count(*) FROM reviews WHERE status='pending'").fetchone()[0]==len(ids)
        assert [r[1] for r in db.execute("PRAGMA table_info(reviews)")]==["id","status","updated"]
        for key,action in zip(ids,["confirmed","false_positive"]):
            path=f"/api/review/{key}"
            assert client.post(path,json={"action":"auto"}).status_code==422
            assert client.post(path,json={"action":action}).json()=={"status":action}
            assert client.post(path,json={"action":action}).status_code==409
            assert db.execute("SELECT status FROM reviews WHERE id=?",(key,)).fetchone()==(action,)
    print("PASS: localization, confidence, magnification, timing, offline checks and manual review")


def test_acceptance():
    # Windows asyncio creates a loopback socket pair while starting TestClient.
    with tempfile.NamedTemporaryFile(dir=app.ROOT, delete_on_close=False) as temp, \
            patch.object(app,"DB",Path(temp.name)), TestClient(app.app) as client, \
            patch.object(socket.socket,"connect",side_effect=AssertionError("outbound socket")):
        temp.close()
        check(client)


if __name__=="__main__":
    test_acceptance()
