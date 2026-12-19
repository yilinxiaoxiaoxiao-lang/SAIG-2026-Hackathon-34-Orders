"""Procedural fixed-camera clips. No photos, network, or identity data."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent / 'samples'
CASES = {
    'hood':'全脸头套 · 停留', 'parcel':'超大包裹 · 携行', 'shield':'全脸面具 · 停留',
    'robe':'汉服', 'costume':'cosplay', 'hat':'帽子', 'medical':'普通口罩',
    'both':'帽子与普通口罩', 'walk':'全脸遮挡 · 经过', 'small':'随身小件',
    'static':'地面静置大件', 'short':'短暂停留'
}

def hall():
    im = Image.new('RGB',(640,360),'#688497')
    d = ImageDraw.Draw(im)
    for y in range(360):
        k = int(32*y/360)
        d.line((0,y,639,y),fill=(77+k,105+k,122+k) if y<222 else (102+k,126+k,141+k))
    for x in range(-30,670,90):
        d.rectangle((x,54,x+84,214),'#344f65')
        d.rectangle((x+4,58,x+80,208),'#89acbf')
        d.polygon([(x+4,58),(x+72,58),(x+4,173)],'#94b5c6')
        d.rectangle((x+4,159,x+80,164),'#52768c')
        d.rectangle((x+4,190,x+80,208),'#567385')
    for x in range(-800,1500,125):
        d.line((320+(x-320)*.28,222,x,360),'#6a8596',1)
    for y in [229,248,281,335]:
        d.line((0,y,640,y),'#708b9d')
    d.rectangle((0,0,640,48),'#293f53')
    for x in range(20,640,140):
        d.rounded_rectangle((x,17,x+87,21),2,'#daeff5')
    for x in (35,539):
        d.rectangle((x,41,x+49,235),'#536d81')
        d.rectangle((x,41,x+34,232),'#7895a8')
        d.rectangle((x,196,x+49,235),'#364e60')
    d.rectangle((63,68,174,102),'#18415a')
    d.text((76,76),'EXIT   02   >',fill='white',font_size=16)
    for x in (1,602):
        d.rounded_rectangle((x,244,x+35,290),4,'#294758')
        for i in range(5):
            d.ellipse((x-9+i*7,212-abs(2-i)*6,x+8+i*7,251),'#38615f')
    return im

def frames(kind, offset=0):
    bg = hall()
    for i in range(29):
        im=bg.copy()
        d=ImageDraw.Draw(im)
        if not i:
            yield im
            continue
        x=230+offset+min(i,6)*12
        if kind in ('walk','parcel','small'): x=120+offset+i*9
        if kind=='short' and i>14:
            yield im
            continue
        skin='#e8b694'
        coat={'robe':'#b44950','costume':'#603b95'}.get(kind,'#214363')
        for s in (-1,1):
            foot=x+s*(17+(i%4)*3 if kind in ('walk','parcel','small') or i<6 else 17)
            d.line((x+s*15,212,foot,302),'#203047',23)
            d.rounded_rectangle((foot-12,296,foot+16,308),5,'#111f31')
        d.rounded_rectangle((x-36,134,x+36,231),17,coat)
        if kind=='robe':
            d.polygon([(x-32,164),(x+32,164),(x+65,289),(x-65,289)],coat)
            d.line((x-24,137,x+20,185,x+35,210),'#ffe4ba',6)
        if kind=='costume':
            d.polygon([(x-32,133),(x-76,254),(x+50,254),(x+32,133)],coat)
            d.polygon([(x,141),(x+15,165),(x,184),(x-15,165)],'#ffbf58')
        for s in (-1,1):
            end=(x+s*47,213+i%3)
            if s==1 and kind in ('parcel','small'): end=(x+65,178)
            d.line((x+s*28,150,*end),coat,19)
            a,b=end
            d.ellipse((a-8,b-8,a+8,b+8),skin)
        face={'hood':'#182232','walk':'#182232','short':'#182232','shield':'#dfebef'}.get(kind,skin)
        d.ellipse((x-25,70,x+25,133),face)
        if face==skin:
            d.chord((x-25,69,x+25,131),180,360,'#302833' if kind!='costume' else '#df6998')
            d.rectangle((x-21,94,x+21,103),skin)
            d.line((x-6,117,x+6,117),'#783e3a',2)
        for s in (-1,1):
            a=x+s*10
            if face!=skin: d.ellipse((a-6,96,a+6,103),skin if kind!='shield' else '#263448')
            d.ellipse((a-2,98,a+2,101),'#102033')
        if kind in ('hat','both'):
            d.pieslice((x-29,65,x+29,110),180,360,'#233249')
            d.rectangle((x-32,86,x+36,91),'#233249')
        if kind in ('medical','both'):
            d.rounded_rectangle((x-21,106,x+21,126),5,'#d1f3fb')
            d.line((x-16,115,x+16,115),'#83b7c7',2)
        if kind in ('parcel','small','static'):
            a,b,w,h=(x+56,142,135,128) if kind=='parcel' else (x+56,157,51,49)
            if kind=='static': a,b,w,h=394,180,135,128
            d.rectangle((a,b,a+w,b+h),'#c08b54','#492e24',4)
            d.rectangle((a+w//2-7,b+4,a+w//2+7,b+h-4),'#efc785')
            d.rectangle((a+9,b+10,a+30,b+24),'#fff0cd')
        yield im

def generate():
    ROOT.mkdir(exist_ok=True)
    for name in CASES:
        first,*rest=frames(name)
        first.save(ROOT/(name+'.gif'),save_all=True,append_images=rest,duration=250,loop=0,optimize=False)

if __name__=='__main__':
    generate()
    print(len(CASES),'clips')

