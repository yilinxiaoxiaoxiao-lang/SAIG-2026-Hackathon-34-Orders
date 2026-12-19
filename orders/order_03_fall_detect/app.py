"""Local pose analysis and fixed-camera sequence monitor."""
import sys
from email.parser import BytesParser
from email.policy import default
from io import BytesIO
from PIL import Image

import base64
import json
import math
import sqlite3
import time
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent
DB = ROOT / "reviews.sqlite3"
SESSIONS = {}


def decode(data):
    image = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR)
    if image is None or image.shape[:2] != (540, 960):
        raise ValueError("需要 960×540 图像")
    return image


class Detector:
    def __init__(self, threshold=10):
        if not 1 <= threshold <= 60:
            raise ValueError("阈值范围 1–60 秒")
        self.threshold = threshold
        self.bg = self.start = self.center = self.last = None
        self.fired = False

    def step(self, frame, stamp):
        begin = time.perf_counter()
        if not math.isfinite(stamp) or stamp < 0 or (self.last is not None and stamp <= self.last):
            raise ValueError("时间戳须递增")
        if self.last is not None and stamp-self.last > 1:
            self.start = self.center = None
            self.fired = False
        self.last = stamp
        small = cv.resize(frame, (480, 270), interpolation=cv.INTER_AREA)
        if self.bg is None:
            self.bg = small.copy()
        diff = cv.absdiff(small, self.bg)
        mask = cv.bitwise_not(cv.inRange(diff, (0,0,0), (38,38,38)))
        mask = cv.morphologyEx(mask, cv.MORPH_OPEN, np.ones((3,3),np.uint8))
        mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((5,5),np.uint8))
        contours = cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]
        box = None
        ratio = height = duration = 0
        low = alert = False
        if contours:
            obj = max(contours, key=cv.contourArea)
            m = cv.moments(obj)
            if 230 < m["m00"] < 24000:
                x,y,w,h = cv.boundingRect(obj)
                box = [2*x,2*y,2*w,2*h]
                ratio = w/h
                height = (y+h-m["m01"]/m["m00"])/max(w,h)
                low = ratio >= 1.65 and height < .31 and w >= 44
        if low:
            center = (x+w/2,y+h/2)
            if self.center is None or math.dist(center,self.center) > w*.45:
                self.start = stamp
                self.fired = False
            self.center = center
            duration = stamp-self.start
            if duration > self.threshold and not self.fired:
                alert = self.fired = True
        else:
            self.start = self.center = None
            self.fired = False
        return dict(box=box,ratio=round(ratio,2),height=round(height,3),
                    duration=round(duration,2),low=low,alert=alert,fired=self.fired,
                    ms=round((time.perf_counter()-begin)*1000,2))


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS events(
        id INTEGER PRIMARY KEY, created TEXT, camera TEXT, source TEXT,
        stamp REAL, duration REAL, threshold REAL, shot BLOB,
        decision TEXT, reviewer TEXT, note TEXT, reviewed TEXT)""")
    return db


def record(db, result, frame, session, stamp):
    x,y,w,h = result["box"]
    shot = frame.copy()
    cv.rectangle(shot,(x,y),(x+w,y+h),(26,164,255),3)
    data = cv.imencode(".jpg",shot)[1].tobytes()
    with db:
        return db.execute("INSERT INTO events(created,camera,source,stamp,duration,threshold,shot) VALUES(?,?,?,?,?,?,?)",
                          (now(),session["camera"],session["source"],stamp,result["duration"],
                           session["det"].threshold,data)).lastrowid


def review(db, data):
    name = str(data["reviewer"]).strip()
    decision = data["decision"]
    note = str(data.get("note","")).strip()
    if not 1 <= len(name) <= 40 or len(note)>300 or decision not in ("确认风险","排除风险"):
        raise ValueError("请检查复核信息")
    with db:
        if not db.execute("UPDATE events SET decision=?,reviewer=?,note=?,reviewed=? WHERE id=? AND reviewed IS NULL",
                          (decision,name,note,now(),int(data["id"]))).rowcount:
            raise ValueError("记录不存在或已复核")


def catalog():
    return json.loads((ROOT/"samples/index.json").read_text(encoding="utf8"))


def sample(key, i):
    return (ROOT/"samples"/key/f"{i}.jpg").read_bytes()


sys.path.insert(0, str(ROOT.parents[1] / "shared"))
import t01_vision_core as vision

PHOTOS = {"real_fall.png": "路口疑似倒地", "real_walk.png": "正常行走对照"}
VERIFY_DIR = ROOT / "verify_pack"
VERIFY_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
EDGES = [(0,1),(0,2),(1,3),(2,4),(3,5),(4,6),(5,6),(5,7),(7,9),
         (6,8),(8,10),(5,11),(6,12),(11,12),(11,13),(13,15),(12,14),(14,16)]


def photo_parts(content_type, raw):
    if content_type.startswith("multipart/form-data"):
        msg = BytesParser(policy=default).parsebytes(
            b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + raw)
        files, fields = [], {}
        for part in msg.iter_parts():
            if part.get_filename() is not None:
                files.append(part.get_payload(decode=True))
            else:
                # Browser FormData sends UTF-8 text fields without a MIME charset.
                fields[part.get_param("name", header="content-disposition")] = (
                    part.get_payload(decode=True).decode("utf-8"))
        return files, fields
    if content_type.startswith("application/json"):
        data = json.loads(raw)
        images = data["images"] if "images" in data else [data["image"]]
        return [base64.b64decode(i.split(",")[-1], validate=True) for i in images], data
    if content_type.startswith("image/") or content_type == "application/octet-stream":
        return [raw], {}
    raise ValueError("请上传图片")


def analyze_photo(raw):
    try:
        with Image.open(BytesIO(raw)) as image:
            w, h = image.size
            if w*h > 25000000 or max(w,h) > 500*min(w,h):
                raise ValueError("图片尺寸超限")
    except (OSError, Image.DecompressionBombError):
        raise ValueError("无法读取图片")
    frame = vision.decode_bgr(raw)
    r = vision.detect_poses(frame)
    r["ms"] = r["elapsed_ms"]
    r["low_posture_count"] = sum(p["low_posture"] for p in r["poses"])
    r["poses"].sort(key=lambda p: not p["low_posture"])
    unit = max(1, round(max(w,h)/800))
    for i, pose in reversed(list(enumerate(r["poses"], 1))):
        low = pose["low_posture"]
        color = (60,55,255) if low else (235,235,20)
        x,y,right,bottom = map(round, pose["bbox"])
        cv.rectangle(frame,(x,y),(right,bottom),color,unit*(3 if low else 1))
        points = [(round(a),round(b)) if c>=.25 else None for a,b,c in pose["keypoints"]]
        for a,b in EDGES:
            if points[a] and points[b]:
                cv.line(frame,points[a],points[b],color,unit*2,cv.LINE_AA)
        for point in filter(None,points):
            cv.circle(frame,point,unit*2,color,-1,cv.LINE_AA)
            cv.circle(frame,point,unit,(255,255,255),-1,cv.LINE_AA)
        label = f"{i:02d}"
        if low:
            label += f"  W/H {pose['aspect_wh']:.2f}"
        pos = max(y,17*unit)
        width = cv.getTextSize(label,cv.FONT_HERSHEY_SIMPLEX,.38*unit,unit)[0][0]
        left = max(0,min(x,w-width-6*unit))
        cv.rectangle(frame,(left,pos-17*unit),(left+width+6*unit,pos),color,-1)
        cv.putText(frame,label,(left+3*unit,pos-4*unit),cv.FONT_HERSHEY_SIMPLEX,
                   .38*unit,(255,255,255) if low else (40,25,5),unit,cv.LINE_AA)
    shot = cv.imencode(".jpg",frame,[cv.IMWRITE_JPEG_QUALITY,92])[1].tobytes()
    r["annotated_base64"] = base64.b64encode(shot).decode()
    return r


def photo_request(db, content_type, raw):
    files, fields = photo_parts(content_type, raw)
    if not 1 <= len(files) <= 8:
        raise ValueError("每次上传 1–8 张图片")
    save = str(fields.get("save","")).lower() in ("true","1")
    camera = fields.get("camera","").strip()
    if save and not 1 <= len(camera) <= 80:
        raise ValueError("请填写点位")
    results = [analyze_photo(file) for file in files]
    if save:
        with db:
            for r in results:
                risks = [p for p in r["poses"] if p["low_posture"]]
                if not risks:
                    continue
                p = risks[0]
                angle = "未知" if p["torso_angle_deg"] is None else f"{p['torso_angle_deg']}°"
                source = (f"单图 · {len(risks)} 个低姿态 · 01 倾角 {angle} · 宽高比 {p['aspect_wh']}"
                          f" · {r['ms']} ms")
                r["event"] = db.execute(
                    "INSERT INTO events(created,camera,source,shot) VALUES(?,?,?,?)",
                    (now(),camera,source,base64.b64decode(r["annotated_base64"]))).lastrowid
    return results[0] if len(results)==1 else dict(results=results)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self, obj, mime="application/json", status=200):
        body = obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        host = self.headers.get("Host","")
        import os as _os_m3
        _cloud_ok = _os_m3.environ.get("SAIG_BIND_ALL") == "1"
        if (not _cloud_ok and host not in ("localhost:8003","127.0.0.1:8003")) or (self.headers.get("Origin") and self.headers.get("Origin")!="http:"+"//"+host):
            return self.send({},status=403)
        p = self.path
        if self.command=="GET":
            if p=="/":
                return self.send((ROOT/"index.html").read_bytes(),"text/html; charset=utf-8")
            if p=="/api/health":
                return self.send(dict(status="ok",offline=True))
            if p == "/api/verify-pack" or p.startswith("/api/verify-pack/"):
                rows = json.loads((VERIFY_DIR / "manifest.json").read_text(encoding="utf-8"))
                if p == "/api/verify-pack":
                    return self.send([dict(row, url="/api/verify-pack/" + row["file"]) for row in rows])
                name = p.removeprefix("/api/verify-pack/")
                if name not in {row["file"] for row in rows} or Path(name).name != name:
                    return self.send({}, status=404)
                path = (VERIFY_DIR / name).resolve()
                mime = VERIFY_TYPES.get(path.suffix.lower())
                if not mime or path.parent != VERIFY_DIR or not path.is_file():
                    return self.send({}, status=404)
                return self.send(path.read_bytes(), mime)
            if p=="/api/real-samples":
                return self.send([dict(name=k,label=v,url="/api/real-samples/"+k) for k,v in PHOTOS.items()])
            name = p.removeprefix("/api/real-samples/")
            if name in PHOTOS:
                return self.send((ROOT/"real_samples"/name).read_bytes(),"image/png")
            if p=="/api/samples":
                return self.send(catalog())
            if p=="/api/events":
                rows=self.server.db.execute("SELECT id,created,camera,source,stamp,duration,threshold,decision,reviewer,note,reviewed FROM events ORDER BY id DESC")
                return self.send([dict(row) for row in rows])
            if p.startswith("/api/shot/"):
                row=self.server.db.execute("SELECT shot FROM events WHERE id=?",(int(p.split("/")[-1]),)).fetchone()
                if row:
                    return self.send(row[0],"image/jpeg")
        else:
            size=int(self.headers.get("Content-Length",0))
            if p=="/api/analyze-photo":
                if not 0<size<=32*1024*1024:
                    raise ValueError("照片请求上限 32 MiB")
                return self.send(photo_request(self.server.db,self.headers.get("Content-Type",""),self.rfile.read(size)))
            if not 0<size<=2000000 or self.headers.get("Content-Type")!="application/json":
                raise ValueError("请求格式无效")
            d=json.loads(self.rfile.read(size))
            if p=="/api/review":
                review(self.server.db,d)
                return self.send(dict(ok=True))
            if p=="/api/start":
                camera=d["camera"].strip()
                key=d["key"]
                if not 0<len(camera)<=80:
                    raise ValueError("请填写摄像头位置")
                source="本地视频"
                if key!="local":
                    item=next((s for s in catalog() if s["id"]==key),None)
                    if not item:
                        raise ValueError("未知样本")
                    source="合成 · "+item["label"]+" #"+str(item["variant"])
                sid=uuid.uuid4().hex
                if len(SESSIONS)>=16:
                    SESSIONS.pop(next(iter(SESSIONS)))
                SESSIONS[sid]=dict(det=Detector(float(d["threshold"])),camera=camera,key=key,source=source,i=0)
                return self.send(dict(sid=sid))
            if p=="/api/frame":
                s=SESSIONS[d["sid"]]
                i=s["i"]
                if s["key"]=="local":
                    stamp=float(d["stamp"])
                    raw=base64.b64decode(d["image"],validate=True)
                else:
                    stamp=i/4
                    raw=sample(s["key"],i)
                frame=decode(raw)
                r=s["det"].step(frame,stamp)
                s["i"]+=1
                if r["alert"]:
                    r["event"]=record(self.server.db,r,frame,s,stamp)
                return self.send(dict(**r,stamp=stamp,image=base64.b64encode(raw).decode()))
        self.send({},status=404)

    def do_GET(self):
        try:
            if self.path.startswith("/api/video/"):
                import sys as _vs
                _vr = str(Path(__file__).resolve().parent.parent.parent)
                if _vr not in _vs.path:
                    _vs.path.insert(0, _vr)
                from shared.t01_video_core import handle_video_http
                if handle_video_http(self, "fall", Path(__file__).resolve().parent / "data" / "video_jobs.db"):
                    return
            self.handle_request()
        except (KeyError,ValueError,TypeError,AttributeError,FileNotFoundError,cv.error) as e:
            self.send(dict(error=str(e)[:120]),status=400)
    do_POST=do_GET


if __name__=="__main__":
    import os as _os
    _host = "0.0.0.0" if _os.environ.get("SAIG_BIND_ALL") == "1" else "127.0.0.1"
    server=HTTPServer((_host,8003),Handler)
    server.db=connect()
    print("http:"+"//127.0.0.1:8003",flush=True)
    server.serve_forever()
