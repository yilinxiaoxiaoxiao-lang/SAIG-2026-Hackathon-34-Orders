"""Shared metric geometry with paired raster and vector drawing primitives."""
import math, random
from pathlib import Path
from functools import lru_cache
from html import escape
from PIL import Image, ImageDraw, ImageFont, ImageColor, PngImagePlugin, ImageFilter

WM="示意 · 仅供参考，非现场实景"
FONT=next(str(f) for f in [Path("C:/Windows/Fonts")/s for s in ["msyh.ttc","msyhbd.ttc","simhei.ttf","simsun.ttc"]]+[Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")] if f.exists())
@lru_cache(None)
def font(size):
    return ImageFont.truetype(FONT,int(size))
INK="#133837"
CREAM="#fff9ea"
palette=["#164d50","#af603e","#627c55","#446c87","#ba7144","#28786c","#387664","#a45943","#677853","#42637a"]

def floor(p,out):
    b=p["brief"]
    L,W=b["length_m"],b["width_m"]
    s=max(82,min(165,2000/L,1700/W))
    s=min(s,3400/max(L,W))
    X,Y=145,210
    R,B=X+s*L,Y+s*W
    size=(int(R+145),int(B+235))
    im=Image.new("RGB",size,"#fafaf6")
    draw=ImageDraw.Draw(im)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{size[0]}" height="{size[1]}" viewBox="0 0 {size[0]} {size[1]}"><rect width="100%" height="100%" fill="#fafaf6"/>']
    def line(x,y,u,v,c=INK,t=3):
        draw.line((x,y,u,v),c,t)
        svg.append(f'<path d="M{x} {y} L{u} {v}" stroke="{c}" stroke-width="{t}"/>')
    def rect(x,y,w,h,c):
        draw.rectangle((x,y,x+w,y+h),c)
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')
    def label(x,y,txt,n=24,c=INK,limit=None):
        if limit:
            n=max(8,min(n,int(n*limit/max(1,font(n).getlength(txt)))))
        draw.text((x,y),txt,c,font(n),anchor="mm")
        svg.append(f'<text x="{x}" y="{y}" font-family="Microsoft YaHei,sans-serif" text-anchor="middle" dominant-baseline="central" font-size="{n}" fill="{c}">{escape(txt)}</text>')
    label((X+R)/2,52,b["event_name"],40,limit=L*s)
    label((X+R)/2,116,f"{L:.1f}m × {W:.1f}m     /     1 m 网格     /     北 ↑",27)
    rect(X,Y,L*s,W*s,"#ffffff")
    for i in range(int(L)+1):
        line(X+i*s,Y,X+i*s,B,"#cbdad5",2)
    for i in range(int(W)+1):
        line(X,Y+i*s,R,Y+i*s,"#cbdad5",2)
    for a in [(X,Y,R,Y),(X,B,R,B),(X,Y,X,B),(R,Y,R,B)]:
        line(*a,t=7)
    for i,r in enumerate(p["points"]):
        x,y,w,h=X+r["x"]*s,Y+r["y"]*s,r["width"]*s,r["depth"]*s
        rect(x,y,w,h,palette[i])
        n=int(min(30,h/4.7))
        for j,txt in enumerate([r["point_id"],r["name"],f"{r['width']:g}×{r['depth']:g} m"]):
            label(x+w/2,y+h/2+(j-1)*n*1.35,txt,n,CREAM,w*.94)
    midx,midy=(X+R)/2,(Y+B)/2
    ends={"南":(midx,B),"北":(midx,Y),"东":(R,midy),"西":(X,midy)}
    x,y=ends[b["entrance"]]
    dx,dy=(midx-x)/math.dist((x,y),(midx,midy)),(midy-y)/math.dist((x,y),(midx,midy))
    dist=2*math.dist((x,y),(midx,midy))
    red="#cd512c"
    for i in range(0,int(dist)-20,36):
        line(x+i*dx,y+i*dy,x+(i+21)*dx,y+(i+21)*dy,red,6)
    for k in [-1,1]:
        line(x+dist*dx,y+dist*dy,x+(dist-26)*dx+k*dy*16,y+(dist-26)*dy+k*dx*16,red,6)
    label(x-70*dx,y-35*dy,"主入口",26,red)
    label(2*midx-x+70*dx,2*midy-y+35*dy,"应急出口",24,red)
    rect(midx-54,midy-22,108,44,"#ffffff")
    label(midx,midy,f"{p['aisle']['width_m']:g} m",24,red)
    for i in range(4):
        rect(X+i*s,B+116,s,14,INK if i%2==0 else "#92b5ac")
    for i in [0,2,4]:
        label(X+i*s,B+157,str(i)+" m",22)
    label((X+R)/2,B+204,WM+"  ·  出入口以现场复核为准",21)
    im.save(out/"floorplan.png",compress_level=2)
    (out/"floorplan.svg").write_text("\n".join(svg)+"</svg>",encoding="utf8")

def scene(p):
    objects=[]
    wood,brass,green,white,steel="#b06a41","#edb86d","#177161","#fff1d1","#293b44"
    market=p["market"]
    rates={row["item_code"]:row for row in p["price_catalog"]["items"]}
    if not market:
        white,wood,brass="#f2f8ff","#8297ae","#6ce6f5"
    if "金" in p["brief"]["theme"]:
        brass="#edb86d"
    for i,r in enumerate(p["points"]):
        x,y,w,d=[r[k] for k in ("x","y","width","depth")]
        rot=r["rotation"]
        if rot%180:
            w,d=d,w
        def add(u,v,z,a,b,h,col):
            if rot in (180,270):
                u,v=w-u-a,d-v-b
            if rot%180:
                u,v,a,b=v,u,b,a
            scale=min(1,(p["brief"]["height_m"]-.2)/3.6)
            objects.append([r["point_id"],*[round(t,4) for t in (x+u,y+v,z*scale,a,b,h*scale)],col])
        accent=green if market else "#164589"
        add(0,0,0,w,d,.065,"#cfac82" if market else "#c1d3df")
        if i==0:
            stage=rates["H01"]["height"]
            add(0,0,0,w,d,stage,steel)
            add(0,d-.08,max(0,stage-.09),w,.08,.06,brass)
            add(.05*w,.08,stage,w*.9,.1,rates["H02"]["height"],"#113e4b")
            for j in range(24):
                add(w*(.055+j*.037),.2,.38,w*.032,.025,.48+.34*math.sin(j*.41),brass if j%4 else "#ef7450")
            for u in (.02,.96):
                add(u*w,.04,0,.08,.1,3.3,steel)
            add(0,.04,3.28,w,.13,.12,steel)
            for j in range(6):
                add((j+.4)*w/6,.08,3.03,.17,.24,.2,"#ffda87")
            add(0,.18,3.08,w,.05,.04,steel)
            for j in range(12):
                add(j*w/12,.18,3.12,.035,.04,.26,brass)
            for j in range(2):
                add(.18*w,d-(j+1)*.19,stage,w*.64,.18,.08*(j+1),wood)
        elif i==2 and not market:
            rows=max(1,int(d/.78))
            cols=max(1,int(w/.58))
            for j in range(min(rows*cols,p["brief"]["attendees"])):
                u=(j%cols+.5)*w/cols
                v=(j//cols+.5)*d/rows
                a=min(.46,w/cols*.85,d/rows*.85)
                add(u-a/2,v-a/2,.41,a,a,.06,accent)
                add(u-a/2,v+a/2-.055,.46,a,.055,.39,accent)
                for side in (-1,1):
                    add(u+side*a*.4-.02,v-a*.4,0,.04,.8*a,.41,steel)
        elif i in (2,8):
            count=rates["H05" if i==2 else "H11"]["quantity"]
            for j in range(count):
                u=w*(j+.5)/count
                a=min(w/count*.65,.7)
                add(u-.045,d*.46,0,.09,.09,.78,steel)
                add(u-a/2,d*.33,.78,a,d*.34,.08,white)
                for v in (.12,.76):
                    add(u-a*.27,d*v,0,a*.54,d*.13,.46,wood)
                    add(u-a*.27,d*v,.46,a*.54,.055,.31,accent)
        elif i in (1,9):
            add(.05*w,.08,0,.9*w,.1,rates["H04" if i==1 else "H12"]["height"],accent)
            for j in range(4):
                add(.13*w,.19,1.56-.22*j,(.7-.12*j)*w,.03,.06,white)
            add(.03*w,.04,0,.94*w,.33,.17,brass)
        else:
            if i in (5,6):
                for u in (.05,w-.12):
                    for v in (.05,d-.12):
                        add(u,v,0,.065,.065,2.45,wood)
                for j in range(9):
                    add(j*w/9,0,2.38,w/9,d,.16,white if j%2 else accent)
                    add(j*w/9,d-.05,2.18,w/9,.05,.21,white if j%2 else accent)
            add(w*.08,.42*d,0,w*.84,d*.44,1,wood)
            add(w*.06,.4*d,1,w*.88,d*.49,.09,white)
            for j in range(7):
                add((.12+j*.115)*w,.86*d,.1,.031,.03,.8,brass)
            for j in range(4):
                add((.14+j*.16)*w,.55*d,1.1,.13,.16,.16+j*.05,green if j%2 else brass)
    return objects

def overlay(size):
    layer=Image.new("RGBA",size)
    d=ImageDraw.Draw(layer)
    w,h=size
    n=int(w*.019)
    d.rectangle((0,0,w,n*2),(12,38,41,240))
    d.text((w/2,n),WM,"white",font(n),anchor="mm")
    left=w-font(n).getlength(WM)-n*2
    d.rounded_rectangle((left,h-n*2.6,w-n*.4,h-n*.4),n*.3,(12,38,41,238))
    d.text(((left+w-n*.4)/2,h-1.55*n),WM,"white",font(n),anchor="mm")
    d.rectangle((0,n*2,w,n*2+4),"#d52e39")
    return layer

