"""Run with python test_acceptance.py after generating the fixture set."""
import ast
import json
import re
import socket
from time import perf_counter
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

import app


def audit():
    html = (app.BASE/"static/index.html").read_text(encoding="utf8")
    assert "仅外观特征比对 · 零人脸识别 · 仅供人工复核" in html
    assert not re.search(r'https?://|(?:src|href)=[^a-z0-9]{1}//|sendBeacon|WebSocket',html,re.I)
    assert all(url.startswith("/api/") for url in re.findall(r"""fetch\(['"]([^'"]+)""",html))
    for file in ["app.py","generate_trace_dataset.py"]:
        source = (app.BASE/file).read_text(encoding="utf8")
        assert not re.search(r"face|dlib|cascade|\.dnn|\.onnx|\.pt\b|https?://|imwrite",source,re.I)
        for node in ast.walk(ast.parse(source)):
            if isinstance(node,(ast.Import,ast.ImportFrom)):
                modules = [node.module] if isinstance(node,ast.ImportFrom) else [a.name for a in node.names]
                assert all(m.split(".")[0] in {"pathlib","random","json","PIL","io","time","fastapi","numpy","cv2","uvicorn"} for m in modules)
    print("PASS static audit: local imports, no external URLs or known facial APIs, banner present")


def main():
    audit()
    truth=json.loads((app.DATA/"truth.json").read_text(encoding="utf8"))
    assert len(truth)==3
    meta={r["file"]:r for r,_ in app.INDEX}
    assert len(meta)==24 and len(list(app.DATA.glob("*.jpg")))==27
    for cam in range(1,5):
        assert sum(r["cam"]==f"CAM-0{cam}" for r in meta.values())==6
    with TestClient(app.app) as client, patch.object(socket.socket,"connect",side_effect=AssertionError("network attempt")):
        assert client.get("/api/health").json()==dict(status="ok",captures=24,cameras=4)
        home=client.get("/")
        assert home.status_code==200 and "connect-src 'self'" in home.headers["content-security-policy"]
        assert client.get("/images/truth.json").status_code==404
        elapsed=[]
        for i,files in enumerate(truth):
            raw=(app.DATA/app.QUERIES[i]).read_bytes()
            assert all(raw!=(app.DATA/f).read_bytes() for f in meta)
            assert len(files)==4 and len(set(files))==4
            for mode in ["demo","upload"]:
                start=perf_counter()
                response=client.get(f"/api/demo/{i}") if mode=="demo" else client.post("/api/search",content=raw)
                seconds=perf_counter()-start
                elapsed.append(seconds)
                assert seconds<=1 and response.status_code==200
                data=response.json()
                matches=data["matches"]
                hits=len(set(files)&{r["file"] for r in matches})
                assert hits/4>=.90 and hits/len(matches)>=.90
                assert [r["time"] for r in matches]==sorted(meta[f]["time"] for f in files)
                assert [r["cam"] for r in matches]==[f"CAM-0{x}" for x in range(1,5)]
                assert all(r["dwell"]>0 and len(r["regions"])==4 and client.get("/images/"+r["file"]).status_code==200 for r in matches)
                assert all(data["palette"])
                print(f"PASS {mode} {i+1}: {hits}/4, recall={hits/4:.0%}, precision={hits/len(matches):.0%}, {1000*seconds:.2f} ms")
        assert client.post("/api/search",content=b"bad").status_code==400
        assert client.post("/api/search",content=b"x"*(app.LIMIT+1)).status_code==413
        png=cv2.imencode(".png",np.zeros((320,400,3),np.uint8))[1].tobytes()
        assert client.post("/api/search",content=png).json()["matches"]==[]
        print(f"PASS health, order, invalid/oversize/blank inputs, network guard. Max {max(elapsed)*1000:.2f} ms")


if __name__=="__main__":
    main()
