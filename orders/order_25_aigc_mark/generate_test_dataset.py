import json,random,io,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from metadata_io import write

ROOT = Path(__file__).parent/'sample_images'
SCENES = '落日山谷 雾中楼群 春日云海 金色散景 水墨远山 香氛展台 蓝调城市 雪岭晨光 珊瑚光影 月下群峰'.split()
PALETTES = ['654875 ffb37e','386477 eadabe','489ccb ffe9cb','182341 a46745',
            'a6bdb7 fffbee','955545 ffdfb3','162e54 64b5ca','7892be ffe7db',
            'b63553 ff9966','122634 6c9499']


def landscape(i):
    rng = random.Random(i)
    a,b = [np.array(list(bytes.fromhex(v))) for v in PALETTES[i].split()]
    t = np.linspace(0,1,600)[:,None,None]
    frame = (1-t)*a+t*b+np.random.default_rng(i).normal(0,1.6,(600,800,1))
    img = Image.fromarray(frame.clip(0,255).astype('uint8'))
    d = ImageDraw.Draw(img,'RGBA')
    d.ellipse((462,104,608,250),fill=(255,243,194,207))
    if i in (1,6):
        for layer in range(3):
            for x in range(0,800,53):
                y = rng.randint(150,380)+layer*83
                d.rectangle((x,y,x+49,600),(19,42,62,95+layer*55))
                for j in range(y+12,600,17):
                    d.line((x+8,j,x+41,j),(255,224,152,rng.randrange(110)),3)
    elif i in (2,3,8):
        for blur in (23,11,4):
            fog = Image.new('RGBA',img.size)
            brush = ImageDraw.Draw(fog)
            for _ in range(34):
                x,y,r = rng.randrange(800),rng.randrange(600),rng.randrange(14,95)
                h = r//3 if i==2 else r
                brush.ellipse((x-r,y-h,x+r,y+h),(255,241,205,rng.randrange(20,115)))
            img = Image.alpha_composite(img.convert('RGBA'),fog.filter(ImageFilter.GaussianBlur(blur))).convert('RGB')
    elif i==5:
        d.rectangle((145,445,655,600),'#cc9476')
        d.ellipse((145,391,655,506),'#ffdec2')
        d.rounded_rectangle((306,229,494,451),24,'#763329')
        d.rectangle((366,166,434,229),'#36292b')
        d.rectangle((322,290,478,391),'#ffedce')
        d.ellipse((379,319,421,361),'#b85938')
    else:
        for j in range(6):
            points = [(x,285+j*52+47*math.sin(x/86+j)+19*math.sin(x/27-j)+rng.randrange(8)) for x in range(0,805,4)]
            d.polygon(points+[(800,600),(0,600)],(21,43,56,38+j*30))
            d.line(points,(255,246,217,95),2)
    return img


def main():
    ROOT.mkdir(exist_ok=True)
    truth = []
    for i,scene in enumerate(SCENES):
        base = landscape(i)
        for marked in (True,False):
            img = base.copy()
            corner = None
            text = ''
            if marked:
                corner = ['bottom_right','bottom_left','top_left','top_right','bottom_center'][i%5]
                text = ['AI生成','AIGC · AI合成','本图由AI生成','AI Generated','AI创作',
                        'AI 合成作品','AI Generated','AI生成内容','AIGC','由AI生成'][i]
                font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',19+i%4*2)
                d = ImageDraw.Draw(img,'RGBA')
                w = int(font.getlength(text))+34
                x = 20 if 'left' in corner else (800-w)//2 if 'center' in corner else 780-w
                y = 19 if 'top' in corner else 537
                if i!=3:
                    d.rounded_rectangle((x,y,x+w,y+44),[22,13,3,5,10][i%5],
                                        [(8,19,31,182),(255,255,255,208),'#163d67','#b72c27','#0956ad'][i%5])
                d.text((x+w//2,y+21),text,'#13232b' if i%5==1 else 'white',font,anchor='mm',
                       stroke_width=int(i==3),stroke_fill='#313131')
            name = f'{"marked" if marked else "unmarked"}_{i+1:02}.'+('jpg' if i%2 else 'png')
            buf = io.BytesIO()
            img.save(buf,'JPEG' if i%2 else 'PNG',quality=94)
            data = buf.getvalue()
            implicit = marked or i in (0,5)
            if implicit:
                data = write(data,content_producer='墨以文化演示中心',produce_id='DEMO-'+name,
                             author='演示组',model_name='程序绘制样本',license_type='原创自制')[0]
            (ROOT/name).write_bytes(data)
            truth.append(dict(filename=name,has_explicit_mark=marked,expected_corner=corner,
                              has_implicit_mark=implicit,description=scene+' '+text))
    (ROOT/'ground_truth.json').write_text(json.dumps(truth,ensure_ascii=False,indent=2),encoding='utf8')
    print('Generated',len(truth))


if __name__=='__main__':
    main()
