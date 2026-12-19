"""Run with python test_heritage.py. No map credentials or external calls required."""
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from app import app


def verify(client):
    def rpc(method, **params):
        payload = dict(jsonrpc="2.0", id=23, method=method, params=params)
        response = client.post("/mcp", json=payload).json()
        assert response["jsonrpc"] == "2.0" and response["id"] == 23
        return response

    def call(name, **args):
        return rpc("tools/call", name="amap_"+name, arguments=args)["result"]["structuredContent"]

    assert "tools" in rpc("initialize")["result"]["capabilities"]
    assert len(rpc("tools/list")["result"]["tools"]) == 3
    assert rpc("bad")["error"]["code"] == -32601
    assert rpc("tools/call", name="amap_nearby_buildings", arguments={"lng": 200, "lat": 0})["error"]["code"] == -32602
    data = call("heritage_map")
    ids = data["route"]
    assert len(set(ids)) == 10 and len(data["legs"]) == 9
    count = 0
    for b in data["buildings"]:
        assert len(b["photos"]) >= 2
        for photo in b["photos"]:
            response = client.get(photo["url"])
            assert response.status_code == 200 and photo["source_label"] and photo["source_url"]
            with Image.open(BytesIO(response.content)) as image:
                image.load()
                assert min(image.size) >= 400 and image.format == "JPEG"
            count += 1
        nearby = call("nearby_buildings", building_id=b["id"])["buildings"]
        assert len(nearby) == 3 and all(n["id"] != b["id"] for n in nearby)
        assert call("nearby_buildings", lng=b["lng"], lat=b["lat"])["buildings"][0]["id"] == b["id"]
        for end in ids:
            walk = call("walking_route", from_id=b["id"], to_id=end)
            assert walk["estimated"] and walk["distance_m"] >= walk["straight_m"]
            assert (walk["minutes"] == 0) == (end == b["id"])
            if end != b["id"]:
                assert walk["streets"] and len(walk["polyline"]) >= 2
    with patch("heritage.api_key", return_value="mock"), patch("heritage.httpx.get") as get:
        get.return_value.json.return_value = {"route": {"paths": [
            {"distance": "144", "duration": "95", "steps": [{"road": "鄱阳街"}]}]}}
        result = call("walking_route", from_id="bagong", to_id="august")
        assert result["source"] == "amap" and result["minutes"] == 2
        get.return_value.json.return_value = {"status": "0"}
        assert call("walking_route", from_id="bagong", to_id="august")["estimated"]
    print(f"PASS 100 routes, nearby queries, {count} photos, MCP errors and mocked Amap success/fallback")


if __name__ == "__main__":
    with TestClient(app) as client, patch("heritage.api_key", return_value=""):
        verify(client)
