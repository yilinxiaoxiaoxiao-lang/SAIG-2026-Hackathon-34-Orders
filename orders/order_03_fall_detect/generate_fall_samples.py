"""Generate fixed-camera sequences at 4 fps, with an empty calibration frame."""
from pathlib import Path
import cv2 as cv
import numpy as np
import json

ROOT = Path(__file__).resolve().parent / "samples"
LABELS = ["持续倒地", "坐下", "蹲下", "系鞋带", "拍照下蹲", "短暂倒地后起身"]
# Head, shoulder, hip, knee, foot, knee, foot, elbow, hand, elbow, hand
POSES = np.array([
    [(0,-155),(0,-127),(0,-75),(-7,-40),(-11,0),(10,-38),(15,0),(-12,-98),(-12,-76),(14,-100),(18,-78)],
    [(-80,-18),(-53,-20),(-4,-18),(34,-21),(75,-8),(30,-9),(69,-5),(-40,-9),(-15,-5),(-69,-6),(-98,-6)],
    [(-12,-119),(-15,-92),(-14,-47),(23,-43),(22,0),(13,-42),(5,0),(0,-67),(24,-52),(-4,-66),(16,-49)],
    [(15,-85),(3,-65),(-20,-31),(16,-40),(0,0),(24,-34),(17,0),(22,-45),(34,-24),(17,-39),(26,-23)],
    [(34,-49),(15,-45),(-26,-60),(6,-35),(15,0),(-27,-31),(-32,0),(32,-28),(21,-7),(16,-23),(11,-7)],
    [(14,-95),(2,-73),(-14,-33),(24,-45),(20,0),(-20,-8),(-51,0),(21,-55),(35,-87),(28,-60),(39,-88)]
],float)

def plaza():
    im=np.zeros((540,960,3),np.uint8)
    im[:]=(157,151,137)
    for y in range(0,220,35):
        cv.line(im,(0,y),(960,y),(134,128,119),2)
    for x in range(15,960,155):
        cv.rectangle(im,(x,15),(x+132,187),(66,61,47),-1)
        cv.rectangle(im,(x+5,20),(x+127,182),(96,87,66),-1)
        cv.line(im,(x+66,15),(x+66,184),(50,49,41),4)
        cv.line(im,(x,88),(x+132,88),(50,49,41),4)
    im[191:]=(178,174,165)
    for x in range(-1500,2500,156):
        cv.line(im[191:],(480,-111),(x,349),(150,148,141),1)
    for y in (207,231,264,308,369,448,538):
        cv.line(im,(0,y),(960,y),(151,149,145),2)
    for x in (98,842):
        rng=np.random.default_rng(x)
        for _ in range(280):
            dx,dy=rng.integers(-76,76),rng.integers(-38,38)
            cv.circle(im,(x+dx,189+dy),10,(52,int(rng.integers(65,117)),44),-1)
        cv.rectangle(im,(x-92,213),(x+92,274),(105,101,91),-1)
        cv.rectangle(im,(x-95,210),(x+95,221),(146,143,134),-1)
        for i in range(3):
            cv.rectangle(im,(x-55,315+10*i),(x+71,322+10*i),(56,86,117),-1)
        for i in (-48,55):
            cv.rectangle(im,(x+i,344),(x+i+7,375),(55,58,58),-1)
    return im

def generate():
    ROOT.mkdir(exist_ok=True)
    catalog=[]
    for kind,label in enumerate(LABELS):
        for j in range(6):
            key=f"{kind}-{j}"
            folder=ROOT/key
            folder.mkdir(exist_ok=True)
            bg=plaza()
            x,y=480+(-1)**j*j*33,400+(j%3-1)*42
            scale=[1.26,1,.85,1.38,.95,1.15][j]
            sign=(-1)**j
            if kind==1:
                cv.rectangle(bg,(x-49,y-round(43*scale)),(x+35,y),(102,114,123),-1)
            for i in range(65):
                im=bg.copy()
                if i:
                    t=np.clip((i-5)/4,0,1)
                    if kind==5:
                        t=min(t,np.clip((25-i)/4,0,1))
                    p=POSES[0]*(1-t)+POSES[1 if kind==5 else kind+1]*t
                    p[:,0]*=sign
                    p[0,1]+=np.sin(i/4)*2
                    p=np.rint(p*scale+[x,y]).astype(int)
                    shirt=[(111,66,31),(49,52,148),(71,82,42)][j%3]
                    for a,b,w,c in [(2,3,16,0),(3,4,13,0),(2,5,16,0),(5,6,13,0),(0,1,13,1),(1,2,37,1),(1,7,13,1),(7,8,10,1),(1,9,14,1),(9,10,11,1)]:
                        cv.line(im,p[a],p[b],shirt if c else (51,42,36),round(w*scale),cv.LINE_AA)
                    cv.circle(im,p[0],round(15*scale),(83,126,165),-1,cv.LINE_AA)
                    cv.ellipse(im,p[0],(round(16*scale),round(16*scale)),0,165,370,(35,33,32),-1)
                    if kind==4 and t==1:
                        cv.circle(im,p[10],9,(25,25,25),-1)
                (folder/f"{i}.jpg").write_bytes(cv.imencode(".jpg",im,[cv.IMWRITE_JPEG_QUALITY,89])[1].tobytes())
            catalog.append(dict(id=key,label=label,variant=j+1,frames=65,fps=4,fall_frame=9 if kind==0 else None))
    (ROOT/"index.json").write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding="utf8")
    print("PASS",len(catalog),"sequences",len(catalog)*65,"frames")

if __name__=="__main__":
    generate()


