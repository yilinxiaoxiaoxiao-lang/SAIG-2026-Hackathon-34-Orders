"""Local pedestrian graph and stateless MCP tools for the ten Hankou stops."""
import json
import math
import os
from heapq import heappush, heappop
from pathlib import Path
from urllib.parse import urlencode

import httpx
from fastapi import Request, Response

ROOT = Path(__file__).resolve().parent
ORDER = "salt central august bagong huiluo yuantai soong xintai pinghe customs".split()
# Street junctions, GCJ-02. Edges are a schematic walk, not live turn instructions.
JUNCTIONS = {
    "li": (114.297885, 30.587003), "po": (114.299237, 30.586028),
    "dong": (114.300551, 30.586924), "lan": (114.299821, 30.585599),
    "qing": (114.29997, 30.58077), "bei": (114.29612, 30.58378),
}
STREETS = [
    ("中山大道", "salt"), ("北京路", "salt bei"), ("胜利街", "bei li central"),
    ("黎黄陂路", "li huiluo dong yuantai soong"), ("鄱阳街", "po august huiluo"),
    ("鄱阳街", "august bagong"), ("洞庭街", "lan bagong dong"),
    ("兰陵路", "po lan xintai"), ("沿江大道", "soong xintai qing customs"),
    ("青岛路", "bei pinghe qing"),
]


def distance(a, b):
    x, y, u, v = map(math.radians, (*a, *b))
    h = math.sin((y-v)/2)**2 + math.cos(y)*math.cos(v)*math.sin((x-u)/2)**2
    return 12742000 * math.asin(min(1, math.sqrt(h)))


def api_key():
    key = os.getenv("AMAP_MAPS_API_KEY", "").strip()
    if key:
        return key
    for path in (ROOT / ".env", ROOT.parents[1] / ".env"):
        if path.exists():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                k, _, value = line.partition("=")
                if k.strip() == "AMAP_MAPS_API_KEY" and value.strip():
                    return value.strip().strip("'\x22")
    return ""


def online_walk(key, start, end):
    try:
        data = httpx.get("https://restapi.amap.com/v3/direction/walking",
                         params=dict(key=key, origin=start, destination=end), timeout=4).json()
        path = data["route"]["paths"][0]
        roads = list(dict.fromkeys(s["road"] for s in path["steps"] if s.get("road")))
        return dict(distance_m=int(path["distance"]), minutes=math.ceil(int(path["duration"])/60),
                    streets=roads, source="amap", estimated=False,
                    polyline=[list(map(float, p.split(","))) for s in path["steps"]
                              for p in s.get("polyline", "").split(";") if p])
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None


def tool(name, desc, properties, required=()):
    return dict(name=name, description=desc, inputSchema=dict(
        type="object", properties=properties, required=list(required), additionalProperties=False))


def install(app, sites):
    coords = {k: (b["lng"], b["lat"]) for k, b in sites.items()} | JUNCTIONS
    graph = {k: [] for k in coords}
    for street, line in STREETS:
        nodes = line.split()
        for a, b in zip(nodes, nodes[1:]):
            for i, j in ((a, b), (b, a)):
                graph[i].append((j, street, distance(coords[i], coords[j])))

    def position(i):
        return ",".join(map(str, coords[i]))

    def local_walk(start, end):
        queue = [(0, [start], [])]
        seen = set()
        while queue:
            length, path, roads = heappop(queue)
            node = path[-1]
            if node == end:
                return dict(distance_m=round(length), minutes=math.ceil(length/75),
                            streets=list(dict.fromkeys(roads)), source="local", estimated=True,
                            polyline=[coords[i] for i in path])
            if node in seen:
                continue
            seen.add(node)
            for nxt, road, meters in graph[node]:
                if nxt not in seen:
                    heappush(queue, (length+meters, path+[nxt], roads+[road]))

    def route(a, b, key=""):
        params = dict(mode="walk", coordinate="gaode")
        for field, i in (("from", a), ("to", b)):
            params[field] = position(i)+","+sites[i]["zh"]
        walk = (key and a != b and online_walk(key, position(a), position(b))) or local_walk(a, b)
        return dict(from_id=a, to_id=b, straight_m=round(distance(coords[a], coords[b])),
                    navigation_url="https://uri.amap.com/navigation?"+urlencode(params, safe=","),
                    **walk)

    for i, b in sites.items():
        b["amap_url"] = "https://uri.amap.com/marker?"+urlencode(
            dict(position=position(i), name=b["zh"]), safe=",")
    legs = [route(a, b) for a, b in zip(ORDER, ORDER[1:])]
    for index, i in enumerate(ORDER):
        sites[i]["walk"] = legs[index] if index < len(legs) else route(i, ORDER[-2])

    def summary(i):
        return {k: sites[i][k] for k in ("id", "zh", "en", "lng", "lat", "amap_url", "photos")}

    ident = dict(type="string", enum=list(sites))
    tools = [
        tool("amap_heritage_map", "汉口十站 GCJ-02 坐标、照片、标点和推荐步行线路", {}),
        tool("amap_walking_route", "两站间步行路线。无高德服务时按本地街道节点估算",
             dict(from_id=ident, to_id=ident), ("from_id", "to_id")),
        tool("amap_nearby_buildings", "传入建筑 ID 或 GCJ-02 经纬度，返回最近三站与照片",
             dict(building_id=ident, lng=dict(type="number", minimum=-180, maximum=180),
                  lat=dict(type="number", minimum=-90, maximum=90))),
    ]
    tools[2]["inputSchema"]["oneOf"] = [{"required": ["building_id"]}, {"required": ["lng", "lat"]}]

    def call(name, args):
        if name == tools[0]["name"] and not args:
            return dict(crs="GCJ-02", buildings=[summary(i) for i in sites], route=ORDER, legs=legs)
        if name == tools[1]["name"] and set(args) == {"from_id", "to_id"}:
            a, b = args["from_id"], args["to_id"]
            if a in sites and b in sites:
                return route(a, b, api_key())
        if name == tools[2]["name"]:
            bid = args.get("building_id")
            if set(args) == {"building_id"} and bid in sites:
                center = coords[bid]
            elif set(args) == {"lng", "lat"} and all(
                    type(args[k]) in (int, float) and abs(args[k]) <= limit
                    for k, limit in (("lng", 180), ("lat", 90))):
                center = args["lng"], args["lat"]
            else:
                raise ValueError
            near = sorted((distance(center, coords[i]), i) for i in sites if i != bid)
            return dict(buildings=[dict(summary(i), distance_m=round(d)) for d, i in near[:3]])
        raise ValueError

    @app.post("/mcp")
    async def mcp(request: Request):
        import asyncio
        rid = None

        def error(code, message):
            return dict(jsonrpc="2.0", id=rid, error=dict(code=code, message=message))

        try:
            msg = await request.json()
        except ValueError:
            return error(-32700, "Parse error")
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            return error(-32600, "Invalid Request")
        if "id" not in msg:
            return Response(status_code=202)
        rid, method, params = msg["id"], msg["method"], msg.get("params", {})
        if not isinstance(params, dict):
            return error(-32602, "Invalid params")
        if method == "initialize":
            version = params.get("protocolVersion")
            result = dict(protocolVersion=version if version in ("2024-11-05","2025-03-26","2025-06-18","2025-11-25") else "2025-06-18",
                          capabilities={"tools": {}}, serverInfo=dict(name="hankou-heritage", version="1.0"))
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = dict(tools=tools)
        elif method == "tools/call":
            args = params.get("arguments", {})
            if not isinstance(args, dict):
                return error(-32602, "Invalid arguments")
            try:
                body = await asyncio.to_thread(call, params.get("name"), args)
            except (TypeError, ValueError):
                return error(-32602, "Unknown tool or invalid building ID / coordinates")
            result = dict(content=[dict(type="text", text=json.dumps(body, ensure_ascii=False))],
                          structuredContent=body, isError=False)
        else:
            return error(-32601, "Method not found")
        return dict(jsonrpc="2.0", id=rid, result=result)
