"""Deterministic paired overhead illustrations. Coordinates in pixels, colors BGR."""
import json
from pathlib import Path
import cv2 as cv
import numpy as np

OUT = Path(__file__).parent / 'sample_images'
ZONE = [[240,245],[760,245],[760,465],[240,465]]
COLORS = [(74,85,224),(223,138,42),(69,178,239),(156,174,29),(174,80,190),(108,188,62)]


def scene(seed, negative=False):
    rng = np.random.default_rng(seed)
    rand = rng.integers
    frame = np.full((600,1000,3), (75,70,65), np.uint8)
    rect = lambda x,y,w,h,c: cv.rectangle(frame,(x,y),(x+w,y+h),c,-1)
    for y in (112,536):
        for x in range(0,1000,90):
            rect(x,y,48,3,(171,170,165))
    for x in (140,795):
        for y in range(8,600,22):
            rect(x,y,78,11,(187,184,179))
    rect(0,235,999,240,(160,154,148))
    for y in range(240,475,30):
        for x in range(-30+(y//30%2)*30,1000,60):
            rect(x,y,58,28,(147,143,138))
    for y in (235,470):
        rect(0,y,999,4,(218,216,207))
        for x in range(15,990,60):
            if not 125<x<220 and not 780<x<880:
                cv.circle(frame,(x,y+2),5,(58,57,53),-1)
    for x in (38,960):
        for y in (282,412):
            rect(x-27,y-26,54,52,(98,96,90))
            for _ in range(36):
                cv.circle(frame,(x+int(rand(-17,18)),y+int(rand(-15,16))),10,(67,int(rand(74,90)),66),-1)
    before = frame.copy()
    labels = []

    def put(kind,x,y,dx=0):
        x,y = int(x+rand(-6,7)),int(y+rand(-5,6))
        scale = float(rng.uniform(.84,1.15))
        a,b = [(53,25),(29,11),(11,14)][kind]
        w,h = round(a*scale),round(b*scale)
        color = COLORS[int(rand(len(COLORS)))]
        labels.append(dict(kind=['motor','bike','person'][kind],box=[x-w,y-h,x+w+1,y+h+1],
                           restricted=kind!=2 and 240<=x<=760 and 245<=y<=465,dx=dx))
        for im,cx in ((before,x-dx),(frame,x)):
            def block(l,t,r,d,c):
                cv.rectangle(im,(cx+round(l*scale),y+round(t*scale)),(cx+round(r*scale),y+round(d*scale)),c,-1)
            def oval(i,j,u,v,c):
                cv.ellipse(im,(cx+round(i*scale),y+round(j*scale)),(round(u*scale),round(v*scale)),0,0,360,c,-1,cv.LINE_AA)
            dark = (49,44,39)
            block(-a+5,-b+5,a+4,b+4,(59,56,54))
            if kind==0:
                block(-53,-21,53,21,color)
                block(-48,-25,48,25,color)
                for i in (-34,21):
                    block(i,-19,i+12,19,dark)
                    block(i+1,-17,i+3,17,(108,93,81))
                for j in (-18,12):
                    block(48,j,52,j+6,(214,238,248))
                    block(-51,j,-48,j+6,(47,46,220))
                block(-17,-19,15,-17,tuple(min(255,n+35) for n in color))
            elif kind==1:
                block(-31,-3,31,3,dark)
                block(-27,-3,27,3,color)
                block(15,-10,18,10,color)
                oval(-3,0,13,11,color)
                oval(2,0,6,6,(247,241,228))
            else:
                oval(0,0,10,14,color)
                oval(1,-1,6,6,dark)
                oval(2,-2,4,4,(83,75,66))
    for x,y in [(104,60),(420,60),(825,165),(310,534),(680,534)][:3+seed%3]:
        put(0,x,y)
    put(1,615,166,10)
    if seed%2:
        put(1,901,532,15)
    put(1,120 if negative or seed%4==0 else 495,350,50 if seed%3 else 12)
    if seed%3==1:
        put(0,863 if negative else 340,308)
    for x,y in [(556,314),(565,388),(626,350),(198,420),(712,274),(804,400),(285,398),(427,280)][:5+seed%4]:
        put(2,x,y)
    for im in (frame,before):
        im[:] = np.clip(im.astype(float)*(.86+.035*(seed%8))+rng.normal(0,2,im.shape),0,255)
    return frame,before,labels


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    (OUT/'previous').mkdir(exist_ok=True)
    truth = {}
    for seed in range(1,11):
        curr,prev,labels = scene(seed)
        name = f'{seed:02}.jpg'
        for path,im in ((OUT/name,curr),(OUT/'previous'/name,prev)):
            path.write_bytes(cv.imencode('.jpg',im,[cv.IMWRITE_JPEG_QUALITY,94])[1].tobytes())
        truth[name]=labels
    (OUT/'ground_truth.json').write_text(json.dumps(dict(zone=ZONE,interval_s=.5,meters_per_pixel=.05,frames=truth),indent=2))
    print('Generated 10 scenes with paired frames and ground truth')
