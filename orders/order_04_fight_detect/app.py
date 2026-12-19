import base64
import json
import re
import time
from io import BytesIO
from PIL import Image
import cv2 as cv
import numpy as np
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse, HTMLResponse
from generate_fight_samples import ROOT, CASES, generate

app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
from photo import router
app.include_router(router)
cv.setNumThreads(1)

PACK = ROOT.parent / "verify_pack"


@app.get("/api/verify-pack")
def verify_pack():
    items = json.loads((PACK / "manifest.json").read_text(encoding="utf-8-sig"))
    return [dict(item, url="/api/verify-pack/" + item["file"]) for item in items]


@app.get("/api/verify-pack/{name}")
def verify_image(name: str):
    if not re.fullmatch(r"[0-9]{2}_(pos|neg)\.jpg", name) or not any(
        item["file"] == name for item in verify_pack()
    ):
        raise HTTPException(404)
    path = PACK / name
    if not path.is_file() or path.resolve().parent != PACK.resolve():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg")


def features(gray, prev):
    # Estimate foreground against a scan-line background. Restrict candidate
    # bodies to moving regions so stationary architecture rarely forms a pair.
    delta = cv.absdiff(gray,prev)
    change = (delta > 28).astype(np.uint8)
    bg = np.median(gray[:,::8],axis=1).astype(np.int16)
    fg = (abs(gray-bg[:,None])>38).astype(np.uint8)
    moving = cv.dilate(change,np.ones((31,31),np.uint8))
    mask = fg*moving
    density = np.convolve(mask.sum(axis=0),np.ones(9)/9,"same")
    peaks = []
    for _ in range(8):
        x = int(density.argmax())
        if density[x]<22:
            break
        ys = np.flatnonzero(mask[:,x])
        height = int(ys[-1]-ys[0]+1)
        r = max(19,int(height*.32))
        density[max(0,x-r):x+r+1] = 0
        if height>=32:
            peaks.append((x,int(ys[0]),height))
    best = (0.,0.,0.,0.,None)
    for (x,y,h),(u,v,k) in zip(sorted(peaks),sorted(peaks)[1:]):
        size = max(h,k)
        if u-x>1.25*size or abs(y-v)>.48*size or min(h,k)<.43*size:
            continue
        top = min(y,v)
        bottom = min(180,max(y+h,v+k))
        left,right = max(0,x-size//3),min(320,u+size//3)
        energy = float(change[top:bottom,left:right].sum())/size**2
        # Horizontal occupancy between torso peaks, allowing small gaps.
        band = fg[top+size//8:top+int(.65*size),x:u]
        contact = float(band.mean(axis=1).max())
        # Direction of the strongest moving limb edge relative to horizontal.
        def angle(frame):
            roi = frame[top:top+int(.7*size),x:u]
            dx = cv.Sobel(roi,cv.CV_32F,1,0)
            dy = cv.Sobel(roi,cv.CV_32F,0,1)
            return np.degrees(np.arctan2(np.abs(dx).sum(), np.abs(dy).sum()))
        swing = float(abs(angle(gray)-angle(prev)))
        score = energy*contact*(1+min(swing,30)/45)
        if score>best[0]:
            best = score,energy,contact,swing,[left,top,right,bottom]
    return best


def analyze(frames, fps=10):
    start = time.perf_counter()
    data,photos,times = [],[],[]
    prev = None
    for raw in frames:
        tick = time.perf_counter()
        if not raw:
            raise HTTPException(422,"请使用有效的 JPEG、PNG、WebP 或 BMP 图片")
        try:
            if raw.startswith((b"BM", b"RIFF")):
                with Image.open(BytesIO(raw), formats=["WEBP", "BMP"]) as src:
                    if src.width * src.height > 16_000_000:
                        raise ValueError
                    img = cv.cvtColor(np.asarray(src.convert("RGB")), cv.COLOR_RGB2BGR)
            elif raw.startswith((b"\xff\xd8", b"\x89PNG")):
                img = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
            else:
                img = None
        except (cv.error, OSError, ValueError, Image.DecompressionBombError):
            img = None
        if img is None:
            raise HTTPException(422,"图片无法解码")
        img = cv.resize(img,(640,360),interpolation=cv.INTER_AREA)
        gray = cv.cvtColor(cv.resize(img,(320,180)),cv.COLOR_BGR2GRAY)
        data.append(features(gray,prev if prev is not None else gray))
        prev = gray
        photos.append(cv.imencode(".jpg",img,[cv.IMWRITE_JPEG_QUALITY,86])[1].tobytes())
        times.append((time.perf_counter()-tick)*1000)
    if len(data)<11:
        raise HTTPException(422,"请按时间顺序提供至少 11 帧")
    peak = max(range(5,len(data)-5),key=lambda i:data[i][0])
    score,energy,contact,swing,box = data[peak]
    bursts = [i for i,row in enumerate(data) if row[0]>=.38 and row[2]>=.68]
    alert = score>=.38 and contact>=.68 and any(3<=abs(i-peak)<=10 for i in bursts)
    return dict(alert=alert,notice="AI 风险提示 · 仅供人工复核",peak=peak,count=len(data),
                score=round(score,3),energy=round(energy,3),contact=round(contact,3),
                swing=round(swing,1),box=box,fps=fps,
                timeline=[dict(index=i,image=base64.b64encode(photos[i]).decode()) for i in range(peak-5,peak+6)],
                max_ms=round(max(times),2),total_ms=round((time.perf_counter()-start)*1000,2))


@app.get("/api/health")
def health():
    return dict(status="ok",offline=True,port=8004)


@app.get("/api/demo/{kind}")
def demo(kind:str):
    if kind not in CASES:
        raise HTTPException(404)
    if not (ROOT/kind/"024.jpg").exists():
        generate()
    return analyze((ROOT/kind/f"{i:03}.jpg").read_bytes() for i in range(25))


@app.post("/api/analyze")
def upload(files:list[UploadFile]=File(...),fps:float=10):
    if not 11<=len(files)<=120 or not 1<=fps<=120 or sum(f.size or 0 for f in files)>80000000:
        raise HTTPException(422,"需要 11–120 张顺序图片，合计不超过 80 MB，帧率 1–120")
    return analyze((f.file.read() for f in files),fps)


@app.get("/")
def home():
    return HTMLResponse((ROOT.parent/"index.html").read_text(encoding="utf-8-sig"),
        headers={"Content-Security-Policy":"default-src 'none'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; form-action 'none'; base-uri 'none'"})


if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8004)

# --- Universal T01 Offline Video Dynamic Tracking Module ---
import sys as _vid_sys
from pathlib import Path as _VidPath
_vid_root = str(_VidPath(__file__).resolve().parent.parent.parent)
if _vid_root not in _vid_sys.path:
    _vid_sys.path.insert(0, _vid_root)
from shared.t01_video_core import mount_video_routes as _mount_video_routes
_mount_video_routes(app, "fight", _VidPath(__file__).resolve().parent / "data" / "video_jobs.db")
