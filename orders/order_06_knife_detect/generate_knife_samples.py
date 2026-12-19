"""Build reproducible synthetic test scenes. Only the test runner reads labels."""
import json
from pathlib import Path

import cv2 as cv
import numpy as np

OUT = Path(__file__).parent / "sample_images"


def scene(i, kind):
    rng = np.random.default_rng(601 + i)
    h, w = 540, 960
    y, x = np.indices((h, w))
    frame = np.zeros((h, w, 3), np.uint8)
    # Defocused station concourse, with independently varied lights and paving.
    frame[:] = (65, 48, 37)
    for u in range(-80, 980, 125):
        v = int(rng.integers(30, 110))
        cv.rectangle(frame, (u, 0), (u+104, 345), (v+27, v+9, v-6), -1)
        cv.rectangle(frame, (u, 95), (u+104, 109), (48, 37, 27), -1)
        cv.rectangle(frame, (u, 300), (u+104, 315), (92, 82, 70), -1)
    for k in range(36):
        u, v = rng.integers([0, 0], [960, 270])
        cv.circle(frame, (int(u), int(v)), int(rng.integers(3, 16)),
                  [(180, 142, 77), (116, 193, 240), (200, 191, 172)][k % 3], -1)
    frame[345:] = (104, 93, 81)
    for u in range(-1800, 2800, 390):
        cv.line(frame, (480, 295), (u, 540), (66, 56, 51), 4)
    for v in (350, 375, 424, 510):
        cv.line(frame, (0, v), (960, v), (69, 63, 55), 4)
    frame = cv.GaussianBlur(frame, (0, 0), 7)
    angle = [24, 8, 42, 61, -15, 32, 4, 47, 19, 72][i//2]
    a = np.deg2rad(angle)
    length = int(rng.integers(315, 420)) if angle < 45 else 310
    cx, cy = 515-length*np.cos(a)/2, 250+length*np.sin(a)/2

    def point(u, v):
        return round(cx+u*np.cos(a)+v*np.sin(a)), round(cy-u*np.sin(a)+v*np.cos(a))

    def poly(points, color, dst=frame):
        cv.fillPoly(dst, [np.array([point(*p) for p in points])], color, cv.LINE_AA)

    def line(p, q, color, width):
        cv.line(frame, point(*p), point(*q), color, width, cv.LINE_AA)

    line((-183, 0), (15, 0), (24, 19, 18), 43)
    for u in range(-178, -8, 11):
        line((u, -18), (u+5, 18), (56, 48, 42), 3)
    box = None
    L = length
    if kind == "prop":
        b = int(rng.integers(18, 34))
        mask = np.zeros((h, w), np.uint8)
        tip = int(rng.integers(-b, b))
        poly([(0,-b), (.74*L,-b+3), (L,tip), (.84*L,b*.71),
              (.61*L,b), (0,b)], 255, mask)
        box = cv.boundingRect(mask)
        transverse = ((x-cx)*np.sin(a)+(y-cy)*np.cos(a))/b
        shine = 168+29*transverse+77*np.exp(-((transverse+.38)/.19)**2)
        shine += 35*np.exp(-((transverse-.79)/.09)**2)+9*np.sin(x/37+i)
        metal = np.stack([shine+13, shine+4, shine], -1).clip(0,255)
        frame[mask>127] = metal[mask>127]
        line((-6,-b-13), (-6,b+13), (34, 30, 26), 15)
        line((-9,-b-10), (-9,b+9), (113, 102, 95), 3)
    elif kind == "umbrella":
        line((0,0), (L+29,0), (177,167,160), 9)
        for j in range(5):
            v = -45+18*j
            poly([(0,v), (0,v+19), (L, (v+18)*.2), (L,v*.2)],
                 (122+j*13, 60+j*8, 35+j*6))
        line((103,-37), (103,37), (57,38,23), 19)
    elif kind == "stick":
        for j in range(3):
            line((L*j/3,0), (L*(j+1)/3,0), (190,183,174), 22-4*j)
            line((L*j/3,-5), (L*(j+1)/3,-5), (252,249,242), 4)
        line((L,-61), (L,61), (26,25,23), 26)
        for v in (-60,60):
            line((L,v), (L+30,v), (29,26,26), 16)
    elif kind == "bread":
        line((-130,0), (L-25,0), (49,132,205), 85)
        line((-125,-21), (L-25,-21), (86,166,226), 28)
        for u in range(12,L-35,64):
            line((u,-23), (u+27,19), (135,204,244), 13)
    else:
        for j in range(12):
            poly([(-105,0), (L-abs(j-6)*3, (j-6)*13),
                  (L-abs(j-5)*3, (j-5)*13)], (60,80,170) if j%2 else (88,144,220))
            line((-105,0), (L-20,(j-6)*13), (42,70,114), 3)
    # Sleeve and gloved grip. Some blades are exposed without a hand.
    if i//2 not in (2, 7):
        line((-470,155), (-150,39), (31,24,19), 159)
        line((-460,114), (-160,6), (64,48,32), 67)
        line((-156,-17), (-62,28), (42,34,28), 89)
        for u in (-138,-111,-84,-57):
            line((u,-27), (u+8,24), (24,20,18), 29)
            line((u,-27), (u+8,20), (64,55,47), 23)
            line((u-5,-24), (u-2,-6), (89,78,69), 4)
        line((-117,40), (-38,9), (39,33,28), 35)
    if i//2 % 3 == 1:
        frame = cv.flip(frame, 1)
        if box:
            u,v,bw,bh = box
            box = (w-u-bw,v,bw,bh)
    noise = rng.normal(0, 3, (h,w,1))
    return np.clip(frame.astype(float)*rng.uniform(.91,1.03)+noise,0,255).astype('uint8'), box


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    labels = {}
    for i in range(20):
        kind = ("umbrella","stick","bread","fan")[i//2 % 4] if i%2 else "prop"
        img, box = scene(i, kind)
        name = f"scene_{i+1:02}.jpg"
        (OUT/name).write_bytes(cv.imencode(".jpg", img, [cv.IMWRITE_JPEG_QUALITY,92])[1].tobytes())
        labels[name] = dict(positive=kind=="prop", kind=kind, bbox=box)
    (OUT/"ground_truth.json").write_text(json.dumps(labels, indent=2), encoding="utf8")
    print("Generated 20 synthetic scenes (10 + 10)")
