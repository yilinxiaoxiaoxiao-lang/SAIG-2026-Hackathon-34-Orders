"""Deterministic offline scene renderer. Labels are never sent to the detector."""
import math
import random
from pathlib import Path
import cv2 as cv
import numpy as np

CASES = dict(pair="双人冲突", group="多人冲突", play="朋友打闹", hug="拥抱", dance="跳舞", show="街头表演")
ROOT = Path(__file__).resolve().parent / "samples"


def scene(kind, seed):
    rng = random.Random(seed)
    cx, ground = rng.randint(245, 390), rng.randint(277, 323)
    scale, phase = rng.uniform(.77, 1.12), rng.uniform(0, 6)
    beat = rng.uniform(.29, .48)
    middle = rng.randint(10, 14)
    bg = np.full((360,640,3), rng.randint(44,78), np.uint8)
    bg[:,:,0] += 21
    bg[:,:,1] += 10
    for x in range(0,640,80):
        cv.rectangle(bg,(x,15),(x+74,106),(78,62,47),-1)
        cv.line(bg,(x,144),(2*x-320,360),(96,79,65),1)
    for y in (144,174,220,281,354):
        cv.line(bg,(0,y),(639,y),(98,83,65),2)
    colors = [(226,183,105),(99,163,244),(155,217,124)]
    rng.shuffle(colors)
    for i in range(25):
        im = bg.copy()
        t = i-middle
        for j in range(3 if kind=="group" else 2):
            d = 1 if j==0 else -1
            a = beat*t + phase
            gap, lean, reach, lift, bounce = 65,0,30,40,0
            if kind in ("pair","group"):
                hit = {-6:1,-5:.5,-2:.7,0:1,1:.25,3:1,6:.85}.get(t,0)
                gap = 60 - 17*hit
                lean = (22 if j==0 else -9)*hit
                reach, lift = 22+54*hit, 47-69*hit
                bounce = 12*hit*j
            elif kind=="hug":
                h = (1+math.tanh((t+5)/3))/2
                gap,reach,lift = 75-54*h, 28+32*h, 47-45*h
            elif kind=="play":
                h = (1+math.sin(a+j*.35))/2
                gap,reach,lift,lean = 62-9*h, 31+31*h, 36-52*h, 5*h
            elif kind=="dance":
                gap,reach,lift,bounce = 81+d*17*math.sin(a), 50, 63*math.sin(a), 9*math.cos(a)
            else:
                gap,reach,lift,lean = 98, 68*math.cos(1.65*a), 68*math.sin(1.65*a), 14*math.cos(a)
            if j==2:
                gap,lean,reach,lift = 139-17*hit, 26*hit, 30+40*hit, 37-60*hit
            def pt(x,y):
                return (round(cx+d*(x-gap)*scale),round(ground+y*scale))
            hip, shoulder = pt(0,-77+bounce),pt(lean,-139+bounce)
            def limb(p,q,w,c):
                cv.line(im,p,q,c,round(w*scale),cv.LINE_AA)
            for side in (-1,1):
                knee = pt(side*16+lean*.4,-40+bounce*.5)
                limb(hip,knee,17,(157,139,129))
                limb(knee,pt(side*29,0),14,(157,139,129))
            limb(hip,shoulder,38,colors[j])
            cv.circle(im,pt(lean,-175+bounce),round(17*scale),(169,200,228),-1,cv.LINE_AA)
            for x,y in ((-28-lean*.5,54),(reach,lift)):
                elbow = pt(lean+x*.48,-139+bounce+y*.5+14)
                hand = pt(lean+x,-139+bounce+y)
                limb(shoulder,elbow,14,colors[j])
                limb(elbow,hand,12,colors[j])
                cv.circle(im,hand,round(7*scale),(169,200,228),-1)
        yield im


def generate():
    for k in CASES:
        folder = ROOT/k
        folder.mkdir(parents=True, exist_ok=True)
        for i, im in enumerate(scene(k,42)):
            (folder/f"{i:03}.jpg").write_bytes(cv.imencode(".jpg",im)[1].tobytes())


if __name__=="__main__":
    generate()
    print("6 sequences x 25 JPEG @ 10 fps", ROOT)
