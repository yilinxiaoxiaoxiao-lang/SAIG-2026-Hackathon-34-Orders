"""Typesetting the supplied photographs on a 1000-unit design grid."""
from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps
from content import BRAND, AI, PRICES

ROOT = Path(__file__).resolve().parent
SOURCES = {"hero": "hero_noodle.jpg", "set": "set_meal.jpg", "shop": "storefront.jpg"}
FONT_DIR = Path(os.environ.get("TXJ_FONTS", Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))
FACES = {"ink": "STXINGKA.TTF", "serif": "NotoSerifSC-VF.ttf", "sans": "NotoSansSC-VF.ttf",
         "roman": "georgia.ttf", "italic": "georgiai.ttf", "bold": "georgiab.ttf", "kai": "simkai.ttf"}
A2 = (4961, 7016)
SOCIAL = (1440, 1920)
PAPER, CREAM, RED, DARK, GOLD = "#fff4d8", "#fffbeb", "#9a3412", "#402415", "#efcb87"
WINE, CARMINE, TAN = "#782815", "#b9331c", "#b78649"


@lru_cache(maxsize=96)
def face(style, size, weight=500):
    path = FONT_DIR / FACES[style]
    if not path.is_file():
        raise RuntimeError(f"缺少排版字体 {path}，请查看 ONE_PAGER.md")
    font = ImageFont.truetype(str(path), size)
    if style in ("serif", "sans"):
        font.set_variation_by_axes([weight])
    return font


@lru_cache(maxsize=3)
def photo(key):
    with Image.open(ROOT / "assets" / SOURCES[key]) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


class Sheet:
    def __init__(self, size, bg=PAPER):
        self.img = Image.new("RGB", size, bg)
        self.d = ImageDraw.Draw(self.img)
        self.s = size[0] / 1000
        self.h = size[1] / self.s
        self.words = []

    def u(self, num):
        return round(num * self.s)

    def coords(self, *args):
        return tuple(map(self.u, args))

    def line(self, points, color, width=1):
        self.d.line([self.coords(*point) for point in points], color, max(1, self.u(width)), joint="curve")

    def box(self, left, top, right, bottom, color, r=0, edge=None, width=1):
        self.d.rounded_rectangle(self.coords(left, top, right, bottom), self.u(r), color, edge, max(1, self.u(width)))

    def oval(self, x, y, radius, color=None, edge=None, width=1):
        self.d.ellipse(self.coords(x-radius, y-radius, x+radius, y+radius), color, edge, max(1, self.u(width)))

    def text(self, x, y, txt, size, color, font="serif", weight=600, align="center",
             space=0, fit=0, stroke=0):
        """Center the visible ink, including mixed CJK/Latin text, on the requested line."""
        self.words.append(txt)
        px, gap = self.u(size), self.u(space)
        def measure(px, gap):
            f = face(font, px, weight)
            lengths = [f.getlength(ch) for ch in txt]
            return f, lengths, sum(lengths) + gap * (len(txt)-1)
        f, lengths, length = measure(px, gap)
        if fit and length > self.u(fit):
            ratio = self.u(fit) / length
            f, lengths, length = measure(int(px * ratio), round(gap * ratio))
        x0 = self.u(x) - length * {"left": 0, "center": .5, "right": 1}[align]
        _, top, _, bottom = f.getbbox(txt)
        y0 = self.u(y) - (bottom + top) / 2
        for ch, width in zip(txt, lengths):
            self.d.text((round(x0), round(y0)), ch, fill=color, font=f, stroke_width=self.u(stroke), stroke_fill=color)
            x0 += width + gap

    def picture(self, key, rect, focus=(.5, .5), shape="", radius=0):
        left, top, right, bottom = self.coords(*rect)
        w, h = right-left, bottom-top
        im = ImageOps.fit(photo(key), (w, h), method=Image.Resampling.LANCZOS, centering=focus)
        mask = None
        if shape:
            mask = Image.new("L", (w, h), 0)
            draw = ImageDraw.Draw(mask)
            if shape == "circle":
                draw.ellipse((0, 0, w-1, h-1), fill=255)
            elif shape == "arch":
                draw.ellipse((0, 0, w-1, w-1), fill=255)
                draw.rectangle((0, w//2, w, h), fill=255)
            else:
                draw.rounded_rectangle((0, 0, w-1, h-1), self.u(radius), fill=255)
        self.img.paste(im, (left, top), mask)

    def shade(self, start, end, alpha1, alpha2, color="#190c06"):
        y1, y2 = self.u(start), self.u(end)
        strip = Image.new("L", (1, y2-y1))
        strip.putdata([round(alpha1+(alpha2-alpha1)*i/(y2-y1)) for i in range(y2-y1)])
        self.img.paste(color, (0, y1, self.img.width, y2), strip.resize((self.img.width, y2-y1)))

    def texture(self, alpha=22):
        # A light stipple for paper and red ink. Repeat a deterministic seamless grain tile.
        import random
        rng = random.Random(715)
        tile = Image.frombytes("L", (384, 384), bytes(rng.randrange(alpha) for _ in range(384**2)))
        for x in range(0, self.img.width, 384):
            for y in range(0, self.img.height, 384):
                self.img.paste("#63331d", (x, y, x+384, y+384), tile)

    def seal(self, x, y, letters, size=37, color=CARMINE, ink=CREAM):
        unit = size*1.13
        w, h = size*1.38, unit*len(letters)+size*.32
        self.box(x-w/2, y-h/2, x+w/2, y+h/2, color, size*.12)
        self.box(x-w/2+3, y-h/2+3, x+w/2-3, y+h/2-3, None, size*.1, ink, .9)
        for i, letter in enumerate(letters):
            self.text(x, y+unit*(i-(len(letters)-1)/2), letter, size, ink, "kai", stroke=.65)

    def masthead(self, y, color, text=BRAND, scale=1):
        self.text(500, y, text, 42*scale, color, "serif", 700, space=10*scale)
        for sign in (-1, 1):
            x = 500 + sign * (len(text)*26 + 28)*scale
            self.line([(x,y), (x+sign*92*scale,y)], color, 1.4)
            self.d.polygon([self.coords(x+dx*scale, y+dy*scale) for dx,dy in [(-6,0),(0,-5),(6,0),(0,5)]], color)

    def frame(self, col, inset=28):
        e = inset
        self.box(e, e, 1000-e, self.h-e, None, edge=col, width=2.2)
        self.box(e+7, e+7, 993-e, self.h-e-7, None, edge=col, width=.85)
        for x, sx in ((e, 1), (1000-e, -1)):
            for y, sy in ((e, 1), (self.h-e, -1)):
                self.line([(x+sx*i, y+sy*j) for i,j in
                           [(0,48),(24,48),(24,24),(48,24),(48,0)]], col, 2)

    def waves(self, base, col, height=44, count=15):
        for i in range(count):
            self.line([(x, base+i*7 + height*sin(x*.0076+i*.048)+height*.38*cos(x*.014-i*.055))
                       for x in range(0,1002,4)], col, 1.1)

    def cloud(self, x, y, scale, col, flip=1):
        """A ruyi cloud drawn as looping concentric ink strokes."""
        segments = [(0,0),(30,0),(56,-3),(65,-15),(55,-28),(43,-24),(44,-13),(56,-15)]
        for delta in [0,6]:
            self.line([(x+scale*flip*a, y+scale*(b+delta)) for a,b in segments], col, 1.6)
        for dy in [0,6]:
            dots = [(0, -43+dy), (50, -43+dy)]
            for cx,cy,r in [(74,-43,24),(122,-43,24),(161,-43,15)]:
                dots.extend((cx+r*cos(t*pi/32), cy-r*sin(t*pi/32)+dy) for t in range(32,-1,-1))
            dots += [(199,-43+dy),(216,-33+dy),(210,-24+dy),(85,-24+dy),(85,-7+dy),(177,-7+dy)]
            self.line([(x+scale*flip*a,y+scale*b) for a,b in dots], col, 1.8)

    def price_stamp(self, x, y, price, size=107):
        self.oval(x,y,size, CARMINE)
        self.oval(x,y,size-6, edge=GOLD, width=2)
        self.oval(x,y,size-11, edge=GOLD, width=.85)
        self.text(x,y-42,"门 店 价",21,PAPER,"sans",600)
        self.text(x,y+13,"¥"+price,81,CREAM,"bold",fit=size*1.58)

    def label(self):
        # Fixed pixel-identical disclosure area for all pages of each format.
        x, y = 936, self.h-64
        self.box(x-249,y-48,x,y,"#392317",6)
        self.text(x-124.5,y-24,AI,24,CREAM,"sans",500,fit=223)
        return self.coords(x-249,y-48,x,y)


def print_page(kind, s, size=A2):
    c = Sheet(size, {"noodle": DARK, "meal": "#a22b16", "menu": "#fff5df"}[kind])
    if kind == "noodle":
        c.picture("hero", (0,0,1000,c.h))
        c.shade(0,515,134,0)
        c.shade(1020,c.h,0,180)
        c.masthead(101, GOLD)
        c.text(500, 269, s["noodle_title"], 178, CREAM, "ink", space=-4, fit=906, stroke=1.1)
        c.text(500, 417, s["noodle_line"], 40, GOLD, "serif", 600, space=6, fit=828)
        c.price_stamp(174,1193,s["noodle"],112)
        c.text(324,1229, "招牌拌面", 39, PAPER, "serif", 600, "left", 8)
        c.text(326,1288, "TAO XIAN JU    /    WUHAN", 17, GOLD, "roman", align="left", space=2.2)
    elif kind == "meal":
        c.texture(14)
        c.waves(1265, "#bb452c", 32, 23)
        c.frame("#ecb76a", 25)
        c.masthead(112, GOLD)
        c.cloud(34,515,.94,"#d78855")
        c.cloud(966,515,.94,"#d78855",-1)
        c.text(500,253,s["meal_title"],133,CREAM,"serif",850,space=7,fit=835)
        c.text(500,387,s["meal_line"],36,PAPER,"sans",500,space=3.2,fit=795)
        # Arched screen around the set, preserving all three components.
        c.d.arc(c.coords(83,441,917,1275),180,360,fill=GOLD,width=c.u(2.5))
        c.line([(83,858),(83,1123),(917,1123),(917,858)],GOLD,2.5)
        c.picture("set",(93,451,907,1113),(.54,.5),"arch")
        c.text(123,1210,"¥"+s["meal"],94,CREAM,"bold",align="left",fit=297)
        c.text(869,1183,"鱼籽炸酱面",43,PAPER,"serif",700,"right",4)
        c.text(870,1248,"腌萝卜  +  酸梅汤",30,GOLD,"sans",500,"right",3)
        c.text(84,1326,"TAO XIAN JU    /    SET MEAL",19,GOLD,"roman",align="left",space=2.5)
    else:
        c.texture(12)
        c.frame(RED,23)
        c.masthead(109,RED)
        c.text(480,246,"堂食菜单",120,RED,"serif",850,space=10)
        c.seal(806,245,"武汉",35)
        c.text(500,358,"T A O   X I A N   J U     /     M E N U",21,RED,"roman",space=1)
        c.line([(87,414),(913,414)],RED,2.5)
        for i, (key,pic,sub) in enumerate([("noodle","hero","鱼籽 · 炸酱 · 黄瓜丝"),("meal","set","鱼籽炸酱面 · 腌萝卜 · 酸梅汤")]):
            y = 558+i*270
            c.oval(209,y,113,edge=TAN,width=1.8)
            c.picture(pic,(102,y-107,316,y+107),(.5,.84) if i==0 else (.67,.5),"circle")
            c.text(366,y-35,PRICES[key],51,DARK,"serif",800,"left",2,304)
            c.text(909,y-35,"¥"+s[key],59,RED,"bold",align="right",fit=210)
            c.text(368,y+48,sub,29,"#744321","sans",450,"left",1,530)
            c.line([(89,y+135),(911,y+135)],TAN,1.4)
        for i, (key,unit) in enumerate([("pickle","碟"),("drink","杯")]):
            y = 1056+i*119
            c.text(111,y,PRICES[key],45,DARK,"serif",750,"left",3)
            c.text(296,y,"/  "+unit,28,RED,"sans",450,"left")
            for x in range(400,690,14):
                c.oval(x,y+8,1.4,TAN)
            c.text(896,y,"¥"+s[key],48,RED,"bold",align="right",fit=188)
        c.line([(87,1259),(913,1259)],RED,2)
        c.text(88,1324,"价格单位  /  人民币（元）",25,RED,"sans",500,"left",1)
    c.label()
    return c


def social_page(i, row, inside=False):
    c = Sheet(SOCIAL, ["#882916",PAPER,"#532916","#fcf1da","#9b2f18",PAPER][i-1])
    a,b,pic = row["cover_title"], row["subtitle"], row["photo"]
    if inside:
        bg = RED if i in (1,4,6) else PAPER
        fg, minor = (CREAM,GOLD) if bg == RED else (DARK, RED)
        c.box(0,0,1000,c.h,bg)
        image_key = ["hero","set","hero","hero","set","set"][i-1]
        c.picture(image_key,(0,0,1000,613),(.5, .69 if image_key=="hero" else .38))
        c.box(0,608,1000,616,TAN)
        c.text(70,700,f"0{i}  /  陶 仙 居",32,minor,"serif",650,"left",2)
        c.text(69,820,row["heading"],78,fg,"serif",800,"left",1,862)
        c.line([(73,912),(927,912)],minor,1.8)
        for j, line in enumerate(row["lines"],1):
            y = 902+j*86
            c.text(72,y,str(j).zfill(2),33,minor,"italic",align="left")
            c.text(151,y,line,38,fg,"sans",500,"left",1,779)
        c.text(73,1246,"TAO XIAN JU   /   WUHAN",19,minor,"roman",align="left",space=2)
    elif i in (1,3):
        c.picture(pic,(0,0,1000,c.h))
        c.shade(0,677,188,0)
        if i==1:
            c.masthead(92,GOLD)
            c.text(500,242,a,149,CREAM,"ink",stroke=1)
            c.box(272,365,728,449,CARMINE,4)
            c.text(500,405,b,51,CREAM,"serif",750,space=9)
        else:
            c.shade(691,c.h,0,183)
            c.text(68,118,"武汉  /  陶仙居",34,CREAM,"serif",700,"left",5)
            c.text(60,908,a,145,CREAM,"ink",align="left")
            c.text(60,1080,b,145,CREAM,"ink",align="left")
            c.seal(711,1078,"江城",41)
    elif i in (2,4):
        c.texture(10)
        c.masthead(96,RED)
        if i==2:
            c.text(500,260,a,166,RED,"serif",850,space=13)
            c.text(500,427,b,48,DARK,"serif",630,space=16)
            c.picture(pic,(65,532,935,1185),shape="round",radius=38)
        else:
            c.frame(RED)
            c.text(500,254,a,140,RED,"ink",stroke=1)
            c.text(500,403,b,45,DARK,"serif",710,space=6)
            c.oval(500,828,362,edge=RED,width=3)
            c.picture(pic,(148,476,852,1180),(.5,.79),"circle")
        c.text(66,1246,"TAO XIAN JU   /   0"+str(i),21,RED,"roman",align="left",space=2)
    elif i==5:
        c.texture(15)
        c.waves(998,"#b85433",60,37)
        c.masthead(100,PAPER)
        c.text(500,255,a,148,CREAM,"serif",850,space=6)
        c.text(500,412,b,48,GOLD,"serif",600,space=7)
        c.picture("set",(70,520,930,1179),shape="round",radius=160)
        c.text(70,1246,"TAO XIAN JU   /   05",21,CREAM,"roman",align="left",space=2)
    else:
        c.picture(pic,(0,0,1000,716),(.5,.42))
        c.box(65,631,292,721,RED)
        c.text(178,674,BRAND,43,CREAM,"serif",710,space=8)
        c.text(58,858,a,139,RED,"serif",850,"left",5,880)
        c.text(66,1056,b,106,DARK,"ink",align="left")
        c.line([(68,1168),(932,1168)],RED,2)
        c.text(68,1246,"TAO XIAN JU   /   06",21,RED,"roman",align="left",space=2)
    c.label()
    return c
