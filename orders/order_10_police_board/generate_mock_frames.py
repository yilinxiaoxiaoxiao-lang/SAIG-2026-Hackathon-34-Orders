from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

ROOT = Path(__file__).resolve().parent
FRAMES = ROOT / "static/frames"
TYPES = """crowd_surge 大客流拥堵提示
vehicle_intrusion 车辆穿行步行区提示
fall_down 晕倒/跌倒倒地提示
physical_conflict 肢体冲突异常提示
abnormal_gathering 异常聚集滞留提示
prop_blade 疑似道具/刀具携带提示
cross_camera_track 跨镜目标轨迹关联提示
special_attire_mask 特殊装束与遮面提示
text_image_search 一句话查图检索提示"""
CATEGORIES = [dict(id=k, name=v, code=f"#{i:02}") for i,(k,v) in
              enumerate(map(str.split,TYPES.splitlines()),1)]
CAMERAS = [dict(id=f"CAM-{i:02}",name=n,x=x,y=y) for i,(n,x,y) in enumerate(zip(
    "巴公房子红砖广场东侧 黎黄陂路步行街中段 鄱阳街与黎黄陂路口 洞庭街历史风貌区入口 街头博物馆北广场 兰陵路商业街交汇口 胜利街南侧出入口 巴公房子西侧转角 黎黄陂路咖啡街区南段".split(),
    [34,49,72,17,61,84,25,13,58],[32,50,41,69,19,68,86,39,81]),1)]
SCENES = [
"入口人群密度上升，请查看通道余量|沿街队列向路心延伸，请核实通行宽度|两股客流交汇，请查看分流情况",
"电动自行车进入步行区域，请核实是否推行|电动自行车横穿人流，请查看间距|电动自行车靠近路口，请核实行驶方向",
"蓝衣轮廓倒地，请查看是否需要帮助|路侧出现倒地轮廓，请排除短时休息|蓝衣目标由站立转为倒地，请核实现场情况",
"两个轮廓手臂交叠，请排除互动拍照|两人快速靠近，请核实是否为表演|两人伸臂相向，请结合前后画面复核",
"多人围成小圈，请核实是否为讲解活动|人群在转角滞留，请查看通道余量|小组停留在街边，请排除排队等候",
"手边出现长条反光物，请排除摄影支架|银色长条物局部遮挡，请核实是否为道具|手持狭长物，请排除折叠伞",
"红色外套、黄色背包与 CAM-09 片段相似，仅供跨镜关联参考|红色外套、黄色背包沿街移动，供 CAM-02 片段对照",
"宽檐帽遮挡头部，请排除遮阳场景|披风与宽檐帽同时出现，请排除街拍活动",
"检索命中红色外套与黄色背包，请核对点位|检索命中红色外套与黄色背包，请核对时段"]
LOC = [1,2,3,4,5,6,2,8,9,5,7,9,8,1,4,9,6,2,3,6,7,1,4,5]

def samples():
    for i,loc in enumerate(LOC):
        j, k = divmod(i,9)
        cat, cam = CATEGORIES[k], CAMERAS[loc-1]
        desc = SCENES[k].split('|')[j]
        yield dict(id=i+1,category=cat['id'],title=cat['name'],camera_id=cam['id'],
                   camera_name=cam['name'],description=desc,tags=desc.split('，')[0],
                   level=['high','medium','high','high','medium','medium','low','low','low'][k],
                   confidence=79+(i*7+13)%19,time=f"{18-i//3:02}:{52-i%3*19:02}:{(17*i+8)%60:02}",
                   frame_url=f"/static/frames/frame_{i+1:02}.png")

@lru_cache(None)
def font(size):
    for name in ('msyh.ttc','simhei.ttf','simsun.ttc'):
        try:
            return ImageFont.truetype('C:/Windows/Fonts/'+name,size)
        except OSError:
            pass
    return ImageFont.load_default()

DRILLS = {
    'drill_crowd_fall': [
        (1, 2, '大客流拥堵', '节假日步行街客流密度升高，请核对通道余量。'),
        (3, 3, '疑似跌倒', '路口出现蓝衣倒地轮廓，请核实是否需要救助。'),
        (7, 5, '跨镜通道核查', '请对照相邻画面，核查北广场救助通道是否畅通。')],
    'drill_vehicle_prop': [
        (2, 1, '车辆穿行步行区', '红砖广场出现电动自行车，请核实是否推行。'),
        (6, 8, '疑似手持长条道具', '转角处出现长条物，请结合街拍现场核实是否为摄影支架。')],
    'drill_nonbio_trace': [
        (8, 9, '遗留行李提示', '咖啡街区路边出现黄色行李，请人工核查是否遗留。'),
        (9, 2, '一句话以文搜图线索', '查找蓝色外套与黄色背包，请复核相似片段。'),
        (7, 3, '跨镜蓝衣轨迹', '请按蓝色外套、黄色背包对照相邻路口，仅供线索参考。')]
}

def scenario(key):
    letter = 'ABC'[list(DRILLS).index(key)]
    templates = list(samples())
    for step, (node, camera, title, desc) in enumerate(DRILLS[key], 1):
        cam = CAMERAS[camera-1]
        yield dict(templates[node-1], camera_id=cam['id'], camera_name=cam['name'],
                   title=title, description=desc, time='演练 '+letter,
                   tags=f'演练场景 {letter} · {step} {title}', frame_url=f'/static/frames/drill_{letter}{step}.png')


RAW = ROOT / 'static/scenes_raw'
FILES = [f"{i:02}_{cat['id']}.png" for i,cat in enumerate(CATEGORIES,1)] + [
    '10_left_luggage.png', '11_blue_coat_yellow_bag.png']
SPECIAL = {'drill_C1': 9, 'drill_C2': 10, 'drill_C3': 10}
COLORS = dict(high='#ff5a54', medium='#ffc65a', low='#3be5dc')
# Target bounds in the unzoomed 640 x 360 view, in FILES order.
BOXES = [
    (142,77,355,238), (305,118,362,213), (279,174,368,230),
    (279,130,372,217), (243,128,380,265), (260,119,332,245),
    (228,134,290,256), (265,131,339,249), (284,165,349,281),
    (288,132,353,225), (302,173,357,273),
]


def compose(index, variant):
    zoom, cx, cy, mirror, warmth = [
        (1, .5, .5, False, 0), (1.08, .33, .62, True, -9),
        (1.12, .78, .32, False, 7), (1.05, .7, .7, True, 4),
        (1.09, .23, .6, False, -6)
    ][variant]
    w,h = round(640*zoom),round(360*zoom)
    dx,dy = round((w-640)*cx),round((h-360)*cy)
    with Image.open(RAW/FILES[index]) as source:
        im = ImageOps.fit(source.convert('RGB'), (w,h), Image.Resampling.LANCZOS)
    im = im.crop((dx,dy,dx+640,dy+360))
    l,t,r,b = BOXES[index]
    l,r = [round(x*w/640)-dx for x in (l,r)]
    t,b = [round(y*h/360)-dy for y in (t,b)]
    if mirror:
        im = ImageOps.mirror(im)
        l,r = 640-r,640-l
    if warmth:
        red,green,blue = im.split()
        im = Image.merge('RGB',(red.point(lambda v:v+warmth),green,blue.point(lambda v:v-warmth)))
    if index in (1,3,5,6,7,8,10):
        head = (l,t,r,t+(b-t)//4)
        im.paste(im.crop(head).filter(ImageFilter.GaussianBlur(1.4)), head)
    pen = ImageDraw.Draw(im,'RGBA')
    for y in range(variant%3,360,3):
        pen.line((0,y,639,y),(1,16,34,10))
    return im, (l,t,r,b), mirror


def draw(a,path):
    i = a['id']-1
    key = path.stem
    index = SPECIAL.get(key,i%9)
    variant = (4 if key=='drill_C3' else 3) if key.startswith('drill_') else i//9
    im, (l,t,r,b), mirror = compose(index,variant)
    d = ImageDraw.Draw(im,'RGBA')
    color = COLORS[a['level']]
    if index in (6,8) or key=='drill_C3':
        sign = -1 if mirror else 1
        x,y = (l if mirror else r)+sign*6, min(297,b-8)
        for j in range(0,133,14):
            d.line((x+sign*j,y+j*.14,x+sign*(j+8),y+(j+8)*.14),'#68fff1',2)
        d.line((x+sign*10,y-4,x,y,x+sign*8,y+7),'#68fff1',3)
    d.rectangle((l,t,r,b),fill=color+'0c',outline=color+'b0')
    for x,sx in ((l,1),(r,-1)):
        for y,sy in ((t,1),(b,-1)):
            pts = (x+sx*15,y,x,y,x,y+sy*15)
            d.line(pts,(1,12,25,145),5)
            d.line(pts,color,3)
    d.rounded_rectangle((l,t-24,l+76,t-2),3,'#061420',color)
    d.text((l+38,t-13),f"AI {a['confidence']}%",color,font(15),anchor='mm')
    d.rectangle((0,0,639,34),(3,16,34,210))
    d.ellipse((10,14,17,21),'#ff5a54')
    d.text((24,17),f"REC  {a['camera_id']}  {a['camera_name']}",'white',font(14),anchor='lm')
    d.text((398,17),a['title'],'#ebf6ff',font(15),anchor='mm')
    d.text((628,17),a['time'],'white',font(16),anchor='rm')
    d.rectangle((0,320,639,359),(3,16,34,216))
    d.text((320,339),'模拟实景演示 · 非真实监控画面 · 无人脸识别','#eef6ff',font(18),anchor='mm')
    im.save(path)


def ensure_frames(force=False):
    FRAMES.mkdir(parents=True,exist_ok=True)
    records = list(samples()) + [a for key in DRILLS for a in scenario(key)]
    for a in records:
        path = ROOT/a['frame_url'][1:]
        if force or not path.exists():
            draw(a,path)
    return len(records)


if __name__=='__main__':
    print(ensure_frames(True), 'PNG OK')
