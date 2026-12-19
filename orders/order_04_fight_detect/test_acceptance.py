import random
from time import perf_counter
from fastapi.testclient import TestClient
from app import app, CASES, cv
from generate_fight_samples import scene

def test_acceptance():
    client = TestClient(app)
    assert client.get("/api/health").status_code==200
    assert "https://" not in client.get("/").text
    rng = random.Random(887)
    worst = 0
    results = {}
    for k in CASES:
        hits = 0
        for n in range(20):
            files = [("files",(f"{rng.getrandbits(64)}.jpg",cv.imencode(".jpg",im,[cv.IMWRITE_JPEG_QUALITY,rng.randint(74,96)])[1].tobytes(),"image/jpeg")) for im in scene(k,1000+n)]
            start = perf_counter()
            response = client.post("/api/analyze",files=files)
            assert response.status_code==200,response.text[:100]
            d = response.json()
            worst = max(worst,d["max_ms"],1000*(perf_counter()-start)/len(files))
            assert [t["index"] for t in d["timeline"]]==list(range(d["peak"]-5,d["peak"]+6))
            assert all(t["image"].startswith("/9j/") for t in d["timeline"])
            hits += int(d["alert"])
        results[k] = hits
        print(k,hits,"/ 20",flush=True)
    recall = (results["pair"]+results["group"])/40
    fpr = sum(results[k] for k in ("play","hug","dance","show"))/80
    print(f"synthetic recall={recall:.1%} FPR={fpr:.1%} worst frame/mean request={worst:.2f} ms")
    assert recall>=.9 and fpr<=.05 and worst<=1000
    assert client.post("/api/analyze",files=files[:10]).status_code==422
    assert client.post("/api/analyze",files=[("files",("bad.jpg",b"bad"))]*11).status_code==422
    for k in CASES:
        assert client.get("/api/demo/"+k).json()["alert"]==(k in ("pair","group"))
    print("PASS")

if __name__=="__main__":
    test_acceptance()
