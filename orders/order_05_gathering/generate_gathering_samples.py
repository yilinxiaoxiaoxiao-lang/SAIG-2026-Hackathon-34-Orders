"""Deterministic offline plaza footage, one frame per second."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'local_cv'))
import cv2 as cv
import numpy as np

W,H=960,540
SCENES=('rush','stay','queue','normal')

def plaza():
    rng=np.random.default_rng(5)
    a=np.zeros((H,W,3),np.uint8)
    for y in range(0,H,45):
        for x in range(-45,W,90):
            i=x+45*((y//45)%2)
            cv.rectangle(a,(i,y),(i+89,y+44),tuple(map(int,np.array([112,98,81])+rng.integers(-5,6))),-1)
    for y in (68,458):
        cv.line(a,(0,y),(W,y),(148,134,116),6)
        cv.line(a,(0,y+9),(W,y+9),(148,134,116),2)
    for x in (35,920):
        for y in (48,483):
            cv.rectangle(a,(x-85,y-55),(x+85,y+55),(58,48,36),-1)
            for _ in range(130):
                p=(x+int(rng.integers(-70,70)),y+int(rng.integers(-40,40)))
                cv.circle(a,p,13,(52,int(rng.integers(65,107)),33),-1)
    for x in (205,420,635):
        for y in (23,492):
            cv.rectangle(a,(x+6,y+6),(x+114,y+33),(64,57,43),-1)
            for j in range(4):
                cv.rectangle(a,(x,y+j*7),(x+108,y+j*7+5),(72,107,134),-1)
    for x in (62,890):
        for y in range(166,410,48):
            cv.arrowedLine(a,(x,y+15),(x,y-12),(161,147,126),3,tipLength=.4)
    return a

BG=plaza()
def frame(scene,t):
    a=BG.copy()
    people=[(90+(t*13+i*243)%765,(125,380,425)[i]) for i in range(3)]
    n={'rush':min(12,max(0,(t-3)*3)) if t<20 else 0,
       'stay':min(10,6+t//4),'queue':12 if t>=4 else 0,'normal':0}[scene]
    for i in range(n):
        people.append(((665 if scene=='queue' else 365)+i%4*48+int(5*np.sin(t+i)),
                       202+i//4*52+int(4*np.cos(t+i))))
    for i,(x,y) in enumerate(people):
        cv.ellipse(a,(x+12,y+10),(20,8),30,0,360,(63,55,46),-1)
        cv.ellipse(a,(x,y),(14,9),i*31,0,360,[(198,163,79),(96,143,202),(179,182,175),(110,85,68)][i%4],-1)
        cv.circle(a,(x,y),7,(23,20,15),-1)
        cv.circle(a,(x-2,y-2),3,(39,35,28),-1)
    return a

if __name__=='__main__':
    out=ROOT/'samples'
    out.mkdir(exist_ok=True)
    for name in SCENES:
        writer=cv.VideoWriter(str(out/(name+'.avi')),cv.VideoWriter_fourcc(*'MJPG'),1,(W,H))
        assert writer.isOpened()
        for t in range(60):
            writer.write(frame(name,t))
        writer.release()
        print(name,'60s')

