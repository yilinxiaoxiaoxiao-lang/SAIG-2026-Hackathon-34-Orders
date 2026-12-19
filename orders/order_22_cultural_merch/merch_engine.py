"""Offline production and provenance for the Jiang'an collection."""
import csv, io, json, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, PngImagePlugin
import resvg_py
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from architecture import THEMES, STYLES, draw

ROOT=Path(__file__).resolve().parent
PRODUCTS={}
for pid,name,w,h in [('postcard','明信片',148,100),('tote_bag','帆布袋',240,280),('fridge_magnet','冰箱贴',70,50)]:
    PRODUCTS[pid]=dict(id=pid,name=name,trim_mm=[w,h],bleed_mm=3,total_mm=[w+6,h+6],
                       pixels=[round((v+6)*300/25.4) for v in (w,h)],dpi=300)
COLUMNS='资产编号 资产名称 所属主题 美学风格 素材类别 来源类型 生成或获取方式 授权依据与合规说明 AI显式与元数据标识状态 历史建筑原貌核对说明 文件路径'.split()
DISC='AI 生成 / 程序化原创图案（无第三方版权素材）'
FONTDIR=Path(os.getenv('WINDIR','C:/Windows'))/'Fonts'
FONTS=[FONTDIR/f for f in ['msyh.ttc','simhei.ttf','simsun.ttc','STSONG.TTF','STKAITI.TTF'] if (FONTDIR/f).exists()]
if not FONTS:
    FONTS=list(Path('/usr/share/fonts').rglob('NotoSansCJK-Regular.ttc'))
if not FONTS:raise RuntimeError('请安装微软雅黑或 Noto Sans CJK SC')

def font(size):
    return ImageFont.truetype(str(FONTS[0]),size)
def texture(im,style):
    a=np.asarray(im).astype('int16')
    rng=np.random.default_rng(22)
    noise=rng.normal(0,3 if style!='watercolor_sketch' else 5,a.shape[:2]).astype('int16')
    if style=='watercolor_sketch':
        for step in (18,75,180):
            grain=Image.fromarray(rng.integers(0,16,(im.height//step,im.width//step),dtype='uint8'))
            noise+=np.asarray(grain.resize(im.size,Image.Resampling.BICUBIC)).astype('int16')-8
        a=(a*.86+34).astype('int16')
    a+=noise[:,:,None]
    return Image.fromarray(a.clip(0,255).astype('uint8'))

def save(im,file,meta):
    info=PngImagePlugin.PngInfo()
    for key,value in meta.items():info.add_itxt(key,value)
    im.save(file,dpi=(300,300),pnginfo=info,compress_level=2)

def marks(w,h):
    for x,i in [(3,-1),(w-3,1)]:
        for y,j in [(3,-1),(h-3,1)]:
            yield x+i*.6,y,x+i*2.8,y
            yield x,y+j*.6,x,y+j*2.8

def proof(folder,stem,spec,art,style,title,meta,region_cn='汉  口    /    江  岸',region_en='W U H A N     /     30°  N'):
    W,H=spec['total_mm']
    w,h=spec['pixels']
    bg,k,r,g,y=STYLES[style][1]
    im=Image.new('RGB',(w,h),bg)
    d=ImageDraw.Draw(im)
    tw,th=[round(t*300/25.4) for t in spec['trim_mm']]
    ah=round(tw*2/3)
    im.paste(art.resize((tw,ah),Image.Resampling.LANCZOS),((w-tw)//2,(h-ah)//2))
    if H>W:
        d.text((w/2,h*.118),region_cn,font=font(min(100,1900//max(1,len(region_cn)))),fill=k,anchor='mm')
        d.text((w/2,h*.169),'M O Y I     •     S T R E E T   A R C H I V E',font=font(44),fill=k,anchor='mm')
        d.text((w/2,h*.855),title,font=font(min(132,2400//max(1,len(title)))),fill=k,anchor='mm')
        d.text((w/2,h*.91),region_en,font=font(48),fill=k,anchor='mm')
        for j in (0.061,.954):d.line((135,h*j,w-135,h*j),fill=k,width=5)
    clean=im.crop(((w-tw)//2,(h-th)//2,(w-tw)//2+tw,(h-th)//2+th))
    # Continue the trim edge through the full bleed.
    margin=(w-tw)//2
    im.paste(im.crop((margin,0,margin+1,h)).resize((margin,h)),(0,0))
    im.paste(im.crop((margin+tw-1,0,margin+tw,h)).resize((w-margin-tw,h)),(margin+tw,0))
    d.text((w/2,18),f"{spec['name']}   {W-6} × {H-6} mm   /   300 DPI   /   四边出血 3mm   /   RGB 转 CMYK 请打样   /   AI 生成",fill=k,font=font(14 if W<100 else 18),anchor='mm')
    c=Canvas(str(folder/(stem+'.pdf')),pagesize=(W*mm,H*mm),trimBox=(3*mm,3*mm,(W-3)*mm,(H-3)*mm),bleedBox=(0,0,W*mm,H*mm))
    c.setTitle(title+' · '+meta['Style']+' · '+spec['name'])
    c.setAuthor('墨以文化 / MOYI 22')
    c.setSubject(DISC)
    c.setKeywords('AI生成, 原创无版权风险, 3mm出血, 300DPI')
    buf=io.BytesIO()
    im.save(buf,"JPEG",quality=97,subsampling=0)
    c.drawImage(ImageReader(buf),0,0,W*mm,H*mm)
    c.setStrokeColor(k)
    c.setLineWidth(.13*mm)
    for x,b,u,v in marks(W,H):
        c.line(x*mm,b*mm,u*mm,v*mm)
        d.line((x*w/W,b*h/H,u*w/W,v*h/H),fill=k,width=2)
    c.showPage()
    c.save()
    save(im,folder/(stem+'.png'),meta)
    return clean

def mockup(clean,pid):
    tote=pid=='tote_bag'
    magnet=pid=='fridge_magnet'
    size=(550,614) if tote else (620,443) if magnet else (840,568)
    w,h=size
    obj=Image.new('RGBA',(1150,960))
    d=ImageDraw.Draw(obj)
    x,b=(1150-w)//2,280 if tote else (960-h)//2
    if tote:
        for width,color in [(56,'#ad9778'),(48,'#e7d9bf'),(38,'#efe3cf')]:
            d.arc((x+118,53,x+w-118,548),180,360,fill=color,width=width)
    for j in range(24 if magnet else 8,-1,-1):
        d.rounded_rectangle((x+j//3,b+j,x+w+j//3,b+h+j),radius=28 if magnet else 7,fill='#e8dece' if not j else '#928375')
    u,v=(388,453) if tote else (w,h)
    patch=clean.resize((u,v),Image.Resampling.LANCZOS)
    mask=Image.new('L',(u,v),0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,u-1,v-1),radius=27 if magnet else 3,fill=255)
    obj.paste(patch,(x+(w-u)//2,b+(h-v)//2),mask)
    if tote:
        d.rounded_rectangle((x+10,b+10,x+w-10,b+h-10),8,outline='#bbaa90',width=2)
        d.line((x,b+40,x+w,b+40),fill='#bbaa90',width=2)
        for i in range(x+2,x+w-1,4):d.line((i,b+2,i,b+h-2),fill=(*obj.getpixel((i,b+3))[:3],255),width=1) if i<x+73 or i>x+w-73 else None
    if magnet:
        glaze=Image.new('RGBA',obj.size)
        ImageDraw.Draw(glaze).polygon([(x+40,b),(x+230,b),(x+420,b+h),(x+330,b+h)],fill=(255,255,255,40))
        obj=Image.alpha_composite(obj,glaze)
    obj=obj.rotate(-5 if tote else 8,Image.Resampling.BICUBIC)
    scene=Image.new('RGB',obj.size,'#d8cbb6' if tote else '#b5c6bd' if magnet else '#dfc1a3')
    scene.paste('#675743',(19,29,1169,989),obj.getchannel('A').filter(ImageFilter.GaussianBlur(25)))
    scene.paste(obj,mask=obj.getchannel('A'))
    ImageDraw.Draw(scene).text((1090,905),'AI 生成  /  MOYI 22',fill='#302722',font=font(21),anchor='rs')
    return scene

def ledger(folder,rows):
    with (folder/'asset_provenance.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows([COLUMNS,*rows])
    wb=Workbook()
    ws=wb.active
    ws.title='素材来源'
    for i,row in enumerate([COLUMNS,*rows],1):
        ws.append(row)
        ws.row_dimensions[i].height=33 if i==1 else 86
        for cell in ws[i]:
            cell.font=Font(name='Microsoft YaHei',size=10,bold=i==1,color='FFFFFF' if i==1 else '162636')
            cell.fill=PatternFill('solid',fgColor='923725' if i==1 else 'F5EFE4' if i%2 else 'FFFFFF')
            cell.alignment=Alignment(vertical='center',wrap_text=True)
    for col,width in zip('ABCDEFGHIJK',[14,28,22,20,24,16,34,36,26,48,48]):ws.column_dimensions[col].width=width
    ws.freeze_panes='C2'
    ws.auto_filter.ref=ws.dimensions
    wb.save(folder/'asset_provenance.xlsx')

def generate(folder,job,theme_id='bagong_house',custom_theme_name='',custom_landmarks='',use_external_ai=False,custom_style='',reroll=False):
    folder.mkdir(parents=True,exist_ok=True)
    base,_,items=THEMES[theme_id]
    title=custom_theme_name.strip() or base
    extra=custom_landmarks.strip()
    cstyle=custom_style.strip()
    is_custom = bool(cstyle) or bool(reroll) or (bool(custom_theme_name.strip()) and custom_theme_name.strip() not in {v[0] for v in THEMES.values()})
    display_title = f"{title}·{cstyle}" if cstyle else title
    custom_intel = None
    region_cn = '汉  口    /    江  岸'
    region_en = 'W U H A N     /     30°  N'
    if is_custom:
        from custom_scenic_engine import fetch_scenic_intel, generate_master_vector_base, render_custom_artwork
        custom_intel = fetch_scenic_intel(title, f"{extra} {cstyle}".strip())
        region_cn = custom_intel['region_cn']
        region_en = custom_intel['region_en']
        notes = dict(
            template=f"{display_title}（Tavily 全网实时抓取 + DeepSeek 1214 建筑核对）",
            features=custom_intel['features'],
            supplement=f"{extra} {('风格：'+cstyle) if cstyle else ''}".strip(),
            drawn=[x for x in ('路灯','树','飞鸟') if x in extra],
            web_sources=custom_intel.get('web_sources', []),
            conclusion=custom_intel['summary'],
        )
        check = '、'.join(custom_intel['features']) + '。' + custom_intel['summary']
    else:
        notes=dict(template=base,features=items.split(),supplement=extra,
                   drawn=[x for x in ('路灯','树','飞鸟') if x in extra],
                   conclusion='按任务书保留构件，零魔改戏说。非测绘复原。'+('自定义内容待人工复核。' if extra or title!=base else ''))
        check=items+'。'+notes['conclusion']
    url=f'/api/files/{job}/'
    result=dict(job_id=job,theme_id=theme_id,theme=display_title,architecture_fidelity_notes=notes,styles=[],products=PRODUCTS,
                engine='MOYI 22 · Tavily 全网抓取 + DeepSeek 1214 + 百炼自定义画风' if is_custom else 'MOYI 22 · 离线程序化绘图',
                external_ai=dict(requested=use_external_ai or is_custom,configured=True,used=is_custom),
                pack_url='/api/download-pack/'+job,blender_url='/api/blender-script',manifest_url=url+'manifest.json',
                provenance={t:f'/api/provenance/export?format={t}&job_id={job}' for t in ['csv','xlsx']})
    rows=[]
    def add(name,cat,method,file,source='自有原创',status='不适用',basis='自绘几何与算法生成，无外部图像'):
        rows.append([f'MY{len(rows)+1:03}',name,title,sty,cat,source,method,basis,status,check,file])
    sty='全系列'
    add('街景构件清单','建筑历史参考','Tavily全网检索+DeepSeek1214提取' if is_custom else '从任务书提取构件并自行整理','manifest.json',basis='仅记录事实及自编构件清单')
    add('标题及底栏排版','字体资源','系统字体调用 '+', '.join(p.name for p in FONTS),'系统字体目录',basis='自有排版，字库归原权利人，不分发字体，商用前复核授权')
    add('摄影棚模型','3D 样机几何','米制建模与三点布光','blender_merch_mockup.py')
    if is_custom and custom_intel is not None:
        from concurrent.futures import ThreadPoolExecutor
        master_base_bytes = generate_master_vector_base(
            title,
            custom_intel.get('features') or [],
            f"{extra} {('艺术风格偏向：'+cstyle) if cstyle else ''} {('采用全新视角与构图变化' if reroll else '')}".strip(),
            ref_photos=custom_intel.get('ref_photos') or [],
            spot_type=custom_intel.get('spot_type', 'landmark'),
        )
        def _gen_one(item):
            sid, (sty_name, pal) = item
            style_hint = f"{cstyle}融合{sty_name}" if cstyle else custom_intel['style_prompts'].get(sid, f'{title} {sty_name} 文创插画')
            return sid, render_custom_artwork(
                title, region_cn, sid, f"{cstyle} · {sty_name}" if cstyle else sty_name, pal,
                style_hint,
                custom_intel.get('ref_photos') or [],
                font,
                try_live_ai=True,
                master_base_bytes=master_base_bytes,
                custom_style=cstyle,
            )
        with ThreadPoolExecutor(max_workers=3) as ex:
            custom_arts = dict(ex.map(_gen_one, list(STYLES.items())))
    else:
        custom_arts = {}

    for sid,(sty,palette) in STYLES.items():
        if is_custom and custom_intel is not None:
            svg=draw(theme_id,title,sid,extra)
            (folder/(sid+'.svg')).write_text(svg,encoding='utf8')
            art, src_mode = custom_arts[sid]
            art=texture(art,sid)
            meta=dict(Software='MOYI 22',AI_Generated='true',AI_Disclosure=DISC,Theme=title,Style=sty,Source_Mode=src_mode,Architecture_Check=check)
            save(art,folder/(sid+'.png'),meta)
            record=dict(id=sid,name=sty,palette=palette,png=url+sid+'.png',svg=url+sid+'.svg',architecture_fidelity_notes=notes,metadata=meta,prints=[])
            result['styles'].append(record)
            add(sty+'笔触','纸张肌理与AI重绘',src_mode,sid+'.png')
            add(sty+'原稿','定制文创图案',src_mode,sid+'.png',status='显式 AI 生成')
            add(sty+'主图','定制文创图案',src_mode,sid+'.png','AI生成','AI 生成 · 显式及元数据')
        else:
            svg=draw(theme_id,title,sid,extra)
            (folder/(sid+'.svg')).write_text(svg,encoding='utf8')
            art=Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=svg,width=3000,height=2000,font_files=[str(p) for p in FONTS]))).convert('RGB')
            art=texture(art,sid)
            meta=dict(Software='MOYI 22',AI_Generated='true',AI_Disclosure=DISC,Theme=title,Style=sty,Architecture_Check=check)
            save(art,folder/(sid+'.png'),meta)
            record=dict(id=sid,name=sty,palette=palette,png=url+sid+'.png',svg=url+sid+'.svg',architecture_fidelity_notes=notes,metadata=meta,prints=[])
            result['styles'].append(record)
            add(sty+'笔触','纸张肌理与程序化笔刷','固定种子纹理与矢量线条',sid+'.svg')
            add(sty+'原稿','原创图案','手工参数化立面 SVG',sid+'.svg',status='显式 AI 生成')
            add(sty+'主图','原创图案','SVG 渲染与纸纹合成',sid+'.png','AI生成','AI 生成 · 显式及元数据')
        for pid,spec in PRODUCTS.items():
            stem=sid+'_'+pid
            clean=proof(folder,stem,spec,art,sid,title,meta,region_cn=region_cn,region_en=region_en)
            save(mockup(clean,pid),folder/(stem+'_mockup.png'),meta)
            record['prints'].append(dict(product_id=pid,png=url+stem+'.png',pdf=url+stem+'.pdf',mockup=url+stem+'_mockup.png',**spec))
            for ext in ['.png','.pdf','_mockup.png']:
                mock=ext.startswith('_')
                add(spec['name']+('样机' if mock else '印刷稿'+ext),'3D 样机几何' if mock else '原创图案',
                    '2.5D 材质合成' if mock else '300 DPI / 3mm 出血',stem+ext,'AI生成','AI 生成 · 显式及元数据')
    ledger(folder,rows)
    result.update(columns=COLUMNS,assets=rows,summary=dict(styles=3,prints=9,mockups=9,assets=len(rows),files={p.name:p.stat().st_size for p in folder.iterdir() if p.suffix in ['.png','.pdf','.svg','.xlsx','.csv']}))
    (folder/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    return result

