"""Editable, self-contained architectural elevations in SVG coordinates."""
import random
from html import escape

THEMES={
 'bagong_house':('巴公房子','BAGONG HOUSE · 1910','三角街角双翼立面 清水红砖与灰白隅石线脚 铜绿穹顶塔楼 对称拱窗与连续廊柱阳台'),
 'lihuangpi_road':('黎黄陂路','LIHUANGPI ROAD','红砖与米黄洋楼 巴洛克山花与券柱外廊 拱形木百叶窗 法桐林荫 青石板路'),
 'hankou_wharf':('汉口江滩老码头','HANKOU WHARF','江汉关式钟楼远景 欧式货栈 石砌驳岸与系缆桩 长江水波 复古江轮')}
STYLES={
 'woodblock_redbrick':('红砖版画风',['#F5EFE4','#231915','#A63A2B','#3D6B59','#DAA064']),
 'republic_goldfoil':('民国烫金插画风',['#162636','#D9B46A','#8F2D22','#224654','#F2D89B']),
 'watercolor_sketch':('水彩手绘风',['#FAF6EE','#493F39','#C65D47','#5B8A7E','#E8C688'])}

def draw(theme,title,style,extra):
    n=list(STYLES).index(style)
    gold,wet=n==1,n==2
    bg,k,r,g,y=STYLES[style][1]
    stone=y if gold else bg
    glass=bg if gold else k
    wall='#213447' if gold else r
    rng=random.Random(22+n)
    rand=rng.uniform
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" viewBox="0 0 1200 800" stroke-linejoin="round" stroke-linecap="round">']
    add=out.append
    def path(d,f='none',s=k,w=2,a=1):
        add(f'<path d="{d}" fill="{f}" stroke="{s}" stroke-width="{w}" opacity="{a}"/>')
    def box(x,b,u,h,f,s=k,w=2):
        path(f'M{x} {b}h{u}v{h}h{-u}Z',f,s,w)
    def oval(x,b,u,h,f,s='none',w=1,a=1):
        add(f'<ellipse cx="{x}" cy="{b}" rx="{u}" ry="{h}" fill="{f}" stroke="{s}" stroke-width="{w}" opacity="{a}"/>')
    def label(x,b,t,size,c=k,anchor='start',font='SimSun',spacing=2):
        add(f'<text x="{x}" y="{b}" text-anchor="{anchor}" font-family="{font}, Microsoft YaHei, sans-serif" font-size="{size}" letter-spacing="{spacing}" fill="{c}">{escape(t)}</text>')
    def group(t):
        add(f'<g transform="{t}">')
    def end(): add('</g>')
    box(0,0,1200,800,bg,'none')
    if wet:
        for i in range(165):
            oval(rand(60,1140),rand(180,660),rand(16,118),rand(8,67),rng.choice([g,y,r]),a=.036)
    sx=830 if theme!='hankou_wharf' else 670
    if gold:
        for i in range(60):
            group(f'rotate({i*6} {sx} 295)')
            path(f'M{sx} 152v-88',s=y,w=.9,a=.6)
            end()
    oval(sx,295,132,132,r if not wet else y,k if gold else 'none',3)
    for i in range(33):
        x=rand(80,1100)
        b=rand(256,450)
        path(f'M{x} {b}h{rand(15,85)}',s=stone if sx-115<x<sx+100 else g,w=rand(1,3),a=.65)
    for x,b,z in [(718,164,1),(770,135,.65),(985,223,.85),(1037,188,.56),(680,205,.55)]:
        group(f'translate({x} {b}) scale({z})')
        path('M-18 -6Q-5 -6 0 1Q8 -10 21 -9Q6 -6 0 6Z',k,k,1)
        end()
    def tree(x,b,z):
        group(f'translate({x} {b}) scale({z})')
        path('M-11 0L-4 -132L-54 -210L-6 -156L7 -260L11 -161L68 -222L12 -134L13 0Z',k)
        for i in range(62):
            u,v=rand(-86,86),rand(-60,55)
            if u*u+v*v*1.6<8400:
                oval(u,v-237,rand(15,42),rand(15,38),rng.choice([g,g,g,y if wet else glass]),a=.52 if wet else .95)
                path(f'M{u} {v-220}l10 -7m-4 10l12 -8',s=stone,w=1)
        end()
    for x in (118,1095):tree(x,603,1.01)
    def bricks(u,h):
        step=12 if not gold else 20
        d=''
        for i in range(step,h,step):
            d+=f'M0 {i}h{u}'
            for j in range(9 if i//step%2 else 23,u,30):
                d+=f'M{j} {i}v-{step}'
        path(d,s=stone,w=.95,a=.4 if not wet else .23)
    def window(x,b,shutter=False):
        group(f'translate({x} {b})')
        path('M-19 60V18A19 19 0 0 1 19 18V60Z',glass,stone,5)
        path('M-18 18H18M0 0V59M-18 39H18M-14 6L0 18L14 6',s=stone,w=1.7)
        if shutter:
            for t in [-30,21]:
                box(t,20,10,39,g,k,1)
                for j in range(24,59,5):path(f'M{t} {j}h10',s=stone,w=.9)
        box(-24,60,48,5,stone,k,1)
        box(-4,-5,8,10,stone,k,1)
        end()
    def facade(u,rows,cols,fill,shutter=False,balcony=False):
        h=rows*99
        box(0,0,u,h,fill)
        bricks(u,h)
        for side in [0,u-13]:
            for j in range(0,h-10,16):box(side,j,13,13,stone,k,1)
        for i in range(rows):
            b=i*99
            box(-4,b,u+8,6,stone,k,1.5)
            for j in range(cols):
                x=(j+.5)*u/cols
                window(x,b+21,shutter)
                if balcony or (shutter and i==rows-1):
                    left=j*u/cols
                    path(f'M{left} {b+93}v-42q{u/cols/2} -76 {u/cols} 0v42',s=stone,w=6)
                    box(left-5,b+44,10,7,stone,k,1)
            if balcony and i<rows-1:
                box(-5,b+73,u+10,5,stone,k,1)
                for j in range(0,u,9):path(f'M{j} {b+78}v18',s=stone,w=2.5)
            box(-6,b+94,u+12,6,stone)
        box(-10,-9,u+20,10,stone)
        end()
    def dome(x,b):
        group(f'translate({x} {b})')
        path('M-80 0Q-80 -73 -14 -100L0 -132L14 -100Q80 -73 80 0Z',g,k,4)
        for j in range(-60,61,15):
            path(f'M{j} 0Q{j} -70 0 -105',s=stone,w=1.8)
        path('M0 -114V-153',w=3)
        oval(0,-132,5,6,stone,k,2)
        box(-87,-6,174,10,stone)
        end()
    if theme=='bagong_house':
        for left in (True,False):
            group('translate(508 324) scale(-1 1) skewY(9)' if left else 'translate(692 324) skewY(9)')
            path('M0 -8L16 -55H394L436 -8Z',g)
            for j in range(30,409,74):
                path(f'M{j} -8v-28l18 -14l18 14v28Z',wall)
                box(j+11,-32,14,20,glass,stone)
            group('translate(0 0)')
            facade(434,3,6,wall,balcony=left)
            end()
        box(526,249,148,70,wall)
        for j in range(545,670,28):
            box(j-6,264,12,34,glass,stone)
        dome(600,247)
        group('translate(504 320)')
        facade(192,3,3,wall,balcony=True)
        path('M487 312L600 282L713 312Z',wall,stone,5)
        oval(600,303,8,8,stone)
        for i in range(15):
            path(f'M{85+i*25} {700-i*3}l{118-i*4} -11',w=1.3,a=.6)
    elif theme=='lihuangpi_road':
        for i in range(12):
            path(f'M{480-i*34} {570+i**2}H{720+i*34}',s=g,w=2)
            path(f'M600 545L{20+i*108} 714',w=1)
        for x,b,z,c in [(388,389,.62,r),(645,357,.8,wall),(1140,302,1.27,wall),(420,330,1.1,y)]:
            group(f'translate({x} {b}) scale({-z if x in [420,1140] else z} {z}) skewY(5)')
            path('M0 -4Q45 -9 55 -53Q55 -75 83 -58Q127 -127 177 -58Q205 -75 205 -53Q215 -8 260 -4Z',c,k,4)
            path('M18 -8Q66 -19 68 -48L90 -47Q130 -109 170 -47L192 -48Q194 -19 242 -8',s=stone,w=5)
            oval(130,-37,17,20,g,stone,5)
            group('translate(0 0)')
            facade(260,3,3,c,True)
            end()
        tree(175,680,1.25)
        tree(1008,692,1.14)
    else:
        box(0,524,1200,170,g,'none')
        for i in range(154):
            path(f'M{rand(0,1170)} {rand(532,688)}q14 -5 28 0t28 0',s=stone,w=rand(1,3))
        group('translate(256 358) scale(.65)')
        facade(370,2,5,stone,balcony=True)
        box(326,244,100,118,wall)
        box(319,243,114,12,stone)
        path('M314 242L357 185H395L438 242Z',g)
        path('M376 186V140',w=4)
        oval(376,298,34,34,stone,k,4)
        path('M376 273V298L392 308',s=glass,w=4)
        for j in range(3):
            x=492+j*174
            path(f'M{x} 409l87 -54l87 54Z',wall)
            group(f'translate({x} 410)')
            facade(174,1,2,wall)
        box(52,502,1060,37,glass)
        for j in range(60,1100,53):box(j,506,50,24,stone,k,1)
        path('M510 582H1047L990 640H568Z',glass,stone,4)
        for i in range(2):
            box(596+i*46,536-i*44,350-i*92,43,stone)
            for j in range(10-i*3):box(610+46*i+j*33,545-i*44,18,20,glass)
        for x in (710,806):
            box(x,432,34,58,r)
            box(x-4,429,42,12,glass)
        path('M622 536V420L949 536M900 534V450',w=3)
        path('M60 625L543 695H60Z',wall)
        for x in (110,240):
            box(x,594+x*.15,40,65,glass)
            oval(x+20,594+x*.15,34,12,glass,stone,3)
    if '路灯' in extra:
        path('M805 650V407M781 414H829L819 455H791ZM780 414L805 389L830 414Z',y,k,5)
    if '飞鸟' in extra:path('M928 112q15 0 22 10q7 -12 26 -12',w=4)
    if '树' in extra:tree(1010,663,1.1)
    if n==0:
        for j in range(48):path(f'M74 {310+j*6}l105 -48',w=1,a=.42)
    box(0,707,1200,93,bg,'none')
    if not wet:
        for t in ([30,39,47] if gold else [32,39]):
            box(t,t,1200-2*t,800-2*t,'none',k,3 if t==30 else 1.6)
        if gold:
            for x,b,m,q in [(47,47,1,1),(1153,47,-1,1),(47,753,1,-1),(1153,753,-1,-1)]:
                group(f'translate({x} {b}) scale({m} {q})')
                path('M0 49H18V18H49V0M27 27H43V43H27Z',s=y,w=3)
                end()
    label(106,108,'武 汉   /   江 岸     +     H A N K O U',20,g if not gold else y,font='Microsoft YaHei')
    label(81,193,title,min(79,(300 if theme=='hankou_wharf' else 420)//len(title)-2),k,font='STKaiti' if wet else 'SimSun')
    label(89,235,THEMES[theme][1],18,k,font='Microsoft YaHei')
    box(1041,86,61,105,r,stone,2)
    for j,t in enumerate('墨以'):label(1072,130+43*j,t,36,bg if not gold else y,'middle','STKaiti')
    path('M83 705H1117',s=k,w=2)
    label(108,740,f'江岸街景录   /   NO. 0{n+1}',21,font='Microsoft YaHei')
    label(1090,740,f'AI 生成 · 墨以文化原创   /   MOYI 0{n+1}',24,k,'end','Microsoft YaHei',0)
    add('</svg>')
    return ''.join(out)

