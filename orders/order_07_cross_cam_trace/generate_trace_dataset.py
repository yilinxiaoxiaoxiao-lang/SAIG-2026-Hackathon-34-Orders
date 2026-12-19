"""Draw synthetic rear-view pictograms against four different streets."""
import json
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance

ROOT = Path(__file__).resolve().parent / "sample_captures"
PLACES = ["巴公房子广场", "黎黄陂路中段", "鄱阳街口", "汉口江滩入口"]
CASES = ["走失红衣背黄包儿童示意", "遗落蓝色行李箱", "白色折叠电动车"]


def draw(kind, view):
    im = Image.new("RGB", (400, 320), "#aecad6")
    d = ImageDraw.Draw(im)
    def box(x,y,w,h,color,r=0):
        d.rounded_rectangle((x,y,x+w,y+h),r,color)
    def line(points,color,w=4):
        d.line(points,color,w,joint="curve")
    dark, steel = "#192e41", "#688398"
    box(0,147,400,180,"#94a6b0")
    for y in [165,193,236,298]:
        line([(0,y),(400,y)],"#8196a1",2)
    for x in range(-240,650,94):
        line([(200+(x-200)*.34,148),(x,320)],"#8196a1",2)
    for x in range(-40,420,94):
        y = 14 + (x*7+view*19)%44
        if view != 3:
            box(x,y,90,153-y,["#ab7768","#b59c82","#7e919d","#638faa","#819797"][view])
            for j in range(3):
                for k in range(2):
                    box(x+9+j*26,y+12+k*43,17,32,"#435b69",6)
                    box(x+8+j*26,y+41+k*43,19,4,"#e0cfbe")
            box(x-2,y,94,6,"#ead9c4")
        else:
            box(x,104,95,52,"#6295ae")
            box(x,120,5,50,steel)
            box(x,122,95,4,steel)
    for x in [35+view*8,354-view*6]:
        box(x,67,9,110,"#554d46")
        for a,b in [(0,46),(-22,76),(20,70)]:
            d.ellipse((x+a-32,b-31,x+a+32,b+31),"#417665" if a else "#57917a")
        box(x-38,158,84,26,"#687c80",5)
    box(0,185,400,9,"#ccd4d4")
    d.ellipse((93,260,307,282),"#738895")
    layer=Image.new("RGBA",im.size)
    d=ImageDraw.Draw(layer)
    if kind in (0,3):
        coat,bag = ("#e23935","#ffbe28") if kind==0 else ("#cc3836","#55d6c2")
        for x in (163,204):
            box(x,183,33,79,dark,11)
            box(x-3,253,39,17,"#eff6fa",7)
            box(x-3,264,39,6,dark,2)
        box(140,96,120,96,coat,28)
        box(158,100,84,104,coat,17)
        for x in (155,243):
            line([(x,134),(x,189)],"#ae2c2a",4)
        box(164,31,72,76,dark,34)
        box(157,76,86,37,"#b6292c",17)
        box(164,104,72,86,"#9d522b",17)
        box(166,105,68,81,bag,15)
        box(172,144,56,34,"#e58c1d" if kind==0 else "#239b9b",9)
        box(191,119,18,10,"#fff3d6",4)
        line([(178,151),(222,151)],dark,3)
    elif kind in (1,4):
        base,light=("#1761cd","#418bfb") if kind==1 else ("#9a4020","#ec8531")
        for x in (158,228):
            box(x,244,14,26,dark,7)
        line([(178,112),(178,48),(222,48),(222,112)],steel,7)
        box(170,42,60,13,dark,5)
        box(133,96,134,157,dark,19)
        box(137,98,121,150,base,16)
        for x in range(150,250,20):
            box(x,112,8,119,light,4)
        box(208,126,36,20,"#eff8f8",4)
        box(214,131,23,5,dark)
    else:
        body="#f8faf8" if kind==2 else "#a9d333"
        for x in (102,298):
            for r,c in [(44,dark),(33,"#8597a1"),(24,"#445463"),(9,body)]:
                d.ellipse((x-r,226-r,x+r,226+r),c)
        line([(102,226),(190,226),(148,135)],dark,14)
        line([(107,218),(155,164),(197,206),(265,146),(298,226)],body,19)
        line([(274,166),(242,70),(261,70)],dark,11)
        box(215,60,65,13,dark,6)
        box(118,120,68,18,dark,9)
        box(160,183,57,39,body,10)
        box(176,192,24,21,steel,4)
        box(246,98,32,21,body,7)
    im.paste(layer,[(0,0),(-6,3),(7,-3),(-3,-2),(3,1)][view],layer)
    return ImageEnhance.Brightness(im).enhance([1,.91,1.04,.96,.99][view])


def main():
    ROOT.mkdir(exist_ok=True)
    rng=random.Random(71)
    rows,truth=[],[[],[],[]]
    for i,name in enumerate(CASES):
        draw(i,4).save(ROOT/f"query{i}.jpg",quality=95)
    for cam,place in enumerate(PLACES):
        kinds=list(range(6))
        rng.shuffle(kinds)
        for n,k in enumerate(kinds):
            file=f"frame{6*cam+n+1:02}.jpg"
            draw(k,cam).save(ROOT/file,quality=91)
            minute=[0,5,9,16][cam]+k*2
            rows.append(dict(file=file,cam=f"CAM-{cam+1:02}",place=place,
                             time=f"{9+k:02}:{minute:02}:{rng.randrange(60):02}",
                             dwell=rng.randint(12,85)))
            if k<3:
                truth[k].append(file)
    rng.shuffle(rows)
    for file,data in [("captures",rows),("truth",truth)]:
        (ROOT/f"{file}.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    print("Generated 24 captures + 3 independent queries")


if __name__=="__main__":
    main()
