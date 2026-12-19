"""可复现合成样本。运行时无需下载模型或素材。"""
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageColor, ImageFilter, ImageEnhance
import json, random

from gallery_config import ROOT, PALETTE, SITES
# 时间、点位、上衣、裤子、携带物或车辆
ROWS = """15:24 1 红 黑 黑双肩包
09:12 1 白 灰 蓝电动车
16:36 3 黄 蓝 红行李箱
08:42 2 蓝 黑 黄雨伞
18:18 4 绿 白 白手提袋
11:05 3 黑 灰 黄自行车
14:10 2 紫 黑 白双肩包
19:20 1 橙 蓝 黑电动车
12:26 4 白 蓝 蓝行李箱
17:45 3 粉 白 蓝雨伞
07:15 2 红 灰 黑双肩包
13:25 4 红 蓝 白双肩包
16:20 1 红 白 蓝双肩包
15:40 3 蓝 黑 黑双肩包
17:30 2 白 黑 蓝电动车
10:46 1 灰 蓝 红电动车
08:10 4 黄 灰 绿行李箱
14:35 2 红 黑 黑行李箱
20:42 3 绿 白 黄雨伞
11:45 4 蓝 黑 红雨伞
09:05 3 绿 蓝 黑手提袋
17:05 2 黑 灰 白手提袋
13:18 1 白 黑 黄自行车
06:55 3 黑 蓝 蓝自行车
18:02 1 紫 灰 黄双肩包
10:30 2 粉 白 白双肩包
15:10 4 橙 黑 蓝电动车
21:12 2 灰 黑 黑电动车
12:05 3 黑 白 蓝行李箱
16:48 4 白 黑 黄行李箱
08:08 1 粉 蓝 白雨伞
19:55 4 黄 黑 蓝雨伞"""
QUESTIONS = [
 ('下午3点后穿红外套、背黑色双肩包的人',1),('骑蓝色电动车经过黎黄陂路',2),
 ('拉红色行李箱的游客',3),('早上在江汉路打黄伞的蓝衣行人',4),
 ('傍晚八公房子附近穿绿衣提白色购物袋',5),('上午10点到12点在江滩骑黄色单车',6),
 ('2号摄像头紫色上衣背白色书包',7),('晚上七点以后黎黄陂路骑黑色电瓶车',8),
 ('中午白上衣蓝裤子拖蓝色拉杆箱',9),('17:00至18:00江滩撑蓝伞穿粉色外套',10)]

# Six 512 px cells. Source masks use red for jackets, blue for trousers
# and green for belongings. Rectangles are measured in sheet coordinates.
PLATES = Path(__file__).resolve().parent / 'plates'
CELLS = {
    '双肩包': ((201,124,220,183),(270,276,301,371),(246,138,303,202)),
    '行李箱': ((686,117,746,211),(726,262,749,346),(807,350,874,443)),
    '手提袋': ((1202,149,1272,223),(1252,270,1277,359),(1298,344,1360,420)),
    '雨伞': ((202,673,267,769),(235,813,264,891),(266,544,370,586)),
    '电动车': ((700,614,754,701),(728,748,760,815),(791,882,806,913)),
    '自行车': ((1165,628,1226,706),(1195,745,1268,765),(1176,897,1202,906)),
}

def subject(kind, colors):
    cell = list(CELLS).index(kind)
    x,y = cell%3*512,cell//3*512
    with Image.open(PLATES/'subjects.png') as sheet:
        sprite = sheet.crop((x,y,x+512,y+512))
    shades = [ImageColor.getrgb(PALETTE[c]) for c in colors]
    pixels = sprite.load()
    for v in range(512):
        for u in range(512):
            r,g,b,a = pixels[u,v]
            if a < 64:
                pixels[u,v] = (0,0,0,0)
                continue
            if r>2.5*g and r>1.5*b:
                index,light = 0,r-198
            elif b>1.45*g and b>1.6*r:
                index,light = 1,b-133
            elif g>1.22*r and g>1.25*b:
                index,light = 2,g-155
            else:
                continue
            # Preserve fabric highlights and folds within each color class.
            delta = int(light*.30)
            pixels[u,v] = (*[max(0,min(255,c+delta)) for c in shades[index]],a)
    return sprite,x,y

def draw(i, site, t, top, pants, item):
    rng = random.Random(i)
    hour = int(t[:2])
    with Image.open(PLATES/'sites.png') as sheet:
        x,y = (site-1)%2*836,(site-1)//2*470
        margin = rng.randrange(8,72)
        bg = sheet.crop((x+margin,y+margin//2,x+836-margin,y+470-margin//2))
    # Alternative elevated views from the local #10 simulated street set.
    elevated = {25:('avenue',550),8:('alley',407),7:('alley',423),
                28:('avenue',550),12:('brick',786),32:('brick',795)}
    if i in elevated:
        with Image.open(PLATES/(elevated[i][0]+'.png')) as frame:
            bg = frame.convert('RGB')
    bg = bg.resize((1280,720), Image.Resampling.LANCZOS)
    if hour>=19:
        bg = Image.blend(bg, Image.new('RGB',bg.size,'#041739'), .46)
    elif hour<16:
        bg = ImageEnhance.Brightness(bg).enhance(1.14)
        if site in (3,4):
            bg = ImageEnhance.Color(bg).enhance(.72)
    # Elliptical falloff, built at low resolution for fast offline regeneration.
    mask = Image.new('L',(160,90))
    mask.putdata([min(130,int(34*((x/80-1)**2+(y/45-1)**2)**2))
                  for y in range(90) for x in range(160)])
    bg.paste('#030c1a',(0,0,*bg.size),mask.resize(bg.size))
    kind = item[1:]
    colors = top,pants,item[0]
    figure,sx,sy = subject(kind,colors)
    size = rng.randrange(318,416)
    left = rng.randint(448,820)-size//2
    bottom = rng.randint(574,663)
    if i in elevated:
        size = 268
        left = elevated[i][1]-size//2
        bottom = 655
    figure = figure.resize((size,size),Image.Resampling.LANCZOS)
    shadow = Image.new('L',bg.size)
    cast = figure.getchannel('A').resize((size,size//4)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    shadow.paste(cast,(left,bottom-30))
    shadow = shadow.filter(ImageFilter.GaussianBlur(9)).point(lambda a:int(a*.46))
    bg.paste('#131526',(0,0,*bg.size),shadow)
    bg.paste(figure,(left,bottom-size),figure)
    regions = {}
    for key,c,rect in zip(('上衣','裤子',kind),colors,CELLS[kind]):
        a,b,w,h = rect
        box = [left+round((a-sx)*size/512),bottom-size+round((b-sy)*size/512),
               left+round((w-sx)*size/512),bottom-size+round((h-sy)*size/512)]
        # Keep only pixels fully inside the target after 2:1 downsampling.
        x0,y0,x1,y1 = box
        regions[key] = dict(box=[(x0+1)//2,(y0+1)//2,x1//2,y1//2],color=c)
    d = ImageDraw.Draw(bg,'RGBA')
    font_path = next((p for p in (Path('C:/Windows/Fonts/msyhbd.ttc'),
                     Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')) if p.exists()),None)
    font = ImageFont.truetype(str(font_path),26) if font_path else ImageFont.load_default(26)
    d.rounded_rectangle((26,26,204,74),7,fill=(4,12,24,186))
    d.ellipse((44,43,58,57),fill='#ff625e')
    d.text((73,31),f'CAM  0{site}',font=font,fill='white')
    d.rectangle((0,665,1280,720),fill=(4,12,24,172))
    d.text((28,673),f'2026-10-16   {t}:00',font=font,fill='white')
    d.text((1250,673),f'{SITES[site-1]}    /    合成示意   {i:02}',anchor='ra',font=font,fill='white')
    frame = bg.resize((640,360),Image.Resampling.LANCZOS)
    # Round RGB channels by at most 1 level, or 2 for the busiest scenes.
    for step in (2,3,4):
        lut = [min(255,round(v/step)*step) for v in range(256)]
        buf = BytesIO()
        frame.point(lut*3).save(buf,'PNG',optimize=True)
        if buf.tell() <= 400_000:
            break
    (ROOT/f'{i:02}.png').write_bytes(buf.getvalue())
    return regions

if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    data=[]
    for i,row in enumerate(ROWS.splitlines(),1):
        t,s,u,p,item=row.split()
        data.append(dict(id=i,time=t,camera=int(s),location=SITES[int(s)-1],regions=draw(i,int(s),t,u,p,item)))
    for name,obj in [('index',data),('questions',[dict(query=q,expected=i) for q,i in QUESTIONS])]:
        (ROOT/f'{name}.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')
    print('PASS',len(data),'images',len(QUESTIONS),'queries')

