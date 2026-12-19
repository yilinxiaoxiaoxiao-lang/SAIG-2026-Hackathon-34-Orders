"""Geometry and temporal rules for a calibrated single-subject demonstration."""
from io import BytesIO
import cv2
import numpy as np
from PIL import Image, ImageSequence, ImageOps
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'shared'))
import t01_vision_core as core

def covered(rgb,x,y,h):
    # Check continuous surface around two bounded openings at eye height.
    crop=rgb[y:y+round(.268*h),x-round(.106*h):x+round(.106*h)+1]
    if crop.size==0: return False
    a=cv2.resize(crop,(51,64)).astype('float32')
    surface=np.concatenate([a[13:22,12:39].reshape(-1,3),a[39:51,11:40].reshape(-1,3)])
    ref=np.median(surface,axis=0)
    if np.percentile(np.linalg.norm(surface-ref,axis=1),90)>28: return False
    diff=np.linalg.norm(a-ref,axis=2)>55
    for u in (15,35):
        region=diff[25:35,u-7:u+7]
        if not .38<region.mean()<.94: return False
    return diff[24:36,22:29].mean()<.15

def measure(bg,im):
    mask=(cv2.absdiff(bg,im).max(axis=2)>10).astype('uint8')
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask)
    people=[j for j in range(1,n) if stats[j,3]>=im.shape[0]*.45 and stats[j,4]>1500]
    if len(people)!=1: return None
    j=people[0]
    _,y,_,h,_=map(int,stats[j])
    top=np.where(labels[y:y+int(h*.16)]==j)[1]
    if not len(top): return None
    x=int(np.median(top))
    box=None
    contours,_=cv2.findContours(cv2.Canny(im,35,95),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    for c in contours:
        a,b,w,t=cv2.boundingRect(c)
        if min(w,t)<.42*h or max(w,t)>.95*h or cv2.contourArea(c)<.88*w*t: continue
        if not (.16*h< b-y <.56*h and .12*h<min(abs(a-x),abs(a+w-x))<.36*h): continue
        if (labels[b:b+t,a:a+w]==j).mean()>.85:
            box=(int(a+w/2),int(b+t/2))
            break
    return x,h,covered(im,x,y,h),box

def synthetic(clip):
    bg=None
    anchor=prev=None
    dwell=peak=elapsed=travel=best=0
    observed=0
    for i,frame in enumerate(ImageSequence.Iterator(clip)):
        if clip.format == 'WEBP': frame.load()
        dt=frame.info.get('duration',0)/1000
        elapsed+=dt
        if i>=120 or elapsed>30 or dt<.05: raise ValueError('限 120 帧、30 秒，每帧至少 50 毫秒')
        im=np.array(frame.convert('RGB'))
        if bg is None:
            bg=im
            continue
        m=measure(bg,im)
        if m is None:
            anchor=prev=None
            dwell=travel=0
            continue
        observed+=1
        x,h,full,box=m
        if full:
            if anchor is None or abs(anchor-x)>.09*h:
                anchor=x
                dwell=0
            dwell+=min(dt,.5)  # Never infer a long stay from one held frame.
            peak=max(peak,dwell)
        else:
            anchor=None
            dwell=0
        if box and prev:
            dx=x-prev[0]
            if abs(dx-(box[0]-prev[1]))<=3 and abs(dx)<.18*h:
                travel+=dx
                best=max(best,abs(travel)/h)
            else: travel=0
        else: travel=0
        prev=(x,box[0]) if box else None
    if i<2: raise ValueError('需要连续画面')
    reasons=[]
    if peak>=4: reasons.append('全脸遮挡持续停留')
    if best>=.2: reasons.append('疑似携带超大件包裹')
    return dict(reasons=reasons,dwell=round(peak,2),movement=round(best,2),frames=i+1,observed=observed)



def head_features(bgr, person):
    x,y,_,bottom=person['bbox']
    h=person['height']
    if h<120 or y<2 or bottom>=bgr.shape[0]-2 or person['width']<30:
        return None
    patch=bgr[int(y):int(y+.22*h),int(x):int(x+person['width'])]
    a=cv2.resize(patch,(60,48)).astype(float)
    dark=a.max(axis=2)<85
    center=a[19:43,22:38]
    uniform=np.linalg.norm(center-np.median(center,axis=(0,1)),axis=2)<32
    coverage=float(dark[19:43,22:38].mean())
    # Also detect solid monochrome pale/white full-face mask covering eyes-to-chin (low color saturation across face)
    face_roi = a[10:44, 18:46]
    fb, fg, fr = face_roi[:,:,0], face_roi[:,:,1], face_roi[:,:,2]
    sat = np.maximum(np.maximum(fr, fg), fb) - np.minimum(np.minimum(fr, fg), fb)
    pale_mask = (np.minimum(np.minimum(fr, fg), fb) > 155) & (sat < 26)
    pale_cov = float(pale_mask.mean())
    mean_sat = float(sat.mean())
    # A brim widens below the crown. Suppress this shape even in deep shade.
    widths=dark.mean(axis=1)
    brim=bool(widths[10:32].max()>.43 and widths[10:32].max()-widths[:9].mean()>.17)
    dark_hit = bool(not brim and coverage>.9 and uniform.mean()>.85)
    pale_hit = bool(not brim and pale_cov>.16 and mean_sat<14.5)
    return dict(dark=round(max(coverage, pale_cov),3),uniform=round(float(uniform.mean()),3),
                brim=brim,candidate=bool(dark_hit or pale_hit))


def _detect_adjacent_parcels(bgr, people):
    """Detect oversized plain cardboard/shipping parcels immediately beside a foreground person."""
    found = []
    H, W = bgr.shape[:2]
    b, g, r = bgr[:,:,0].astype(np.int16), bgr[:,:,1].astype(np.int16), bgr[:,:,2].astype(np.int16)
    # Warm cardboard/kraft-box color band (tan/brown, moderate saturation)
    box_mask = ((r >= 105) & (r <= 225) & (g >= 75) & (g <= 185) & (b >= 45) & (b <= 145)
                & ((r - b) >= 24) & ((r - g) >= 8) & ((g - b) >= 12)).astype(np.uint8) * 255
    box_mask = cv2.morphologyEx(box_mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11)))
    box_mask = cv2.morphologyEx(box_mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7)))
    cnts, _ = cv2.findContours(box_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for p in people:
        ph = p['height']
        if ph < 180:
            continue
        px1, py1, px2, py2 = p['bbox']
        for c in cnts:
            bx, by, bw, bh = cv2.boundingRect(c)
            if bh < 0.42 * ph or bw < 0.25 * ph or cv2.contourArea(c) < 0.35 * bw * bh:
                continue
            bx2, by2 = bx + bw, by + bh
            gap = max(0, px1 - bx2, bx - px2)
            if gap > 0.10 * ph or by2 > py2 + 0.08 * ph or min(py2, by2) - max(py1, by) < 0.45 * bh:
                continue
            found.append({
                'class_id': 28,
                'label_zh': '超大件包裹',
                'confidence': 0.86,
                'bbox': [float(bx), float(by), float(bx2), float(by2)],
                'width': float(bw),
                'height': float(bh),
                'center': [float(bx + bw / 2), float(by + bh / 2)],
            })
            break
    return found


def nearby(obj, person):
    x,y,r,b=person['bbox']
    a,t,c,d=obj['bbox']
    h=max(1,person['height'])
    gap=max(0,x-c,a-r)
    if gap>.1*h or min(b,d)-max(y,t)<.5*obj['height'] or d>b+.08*h:
        return None
    return abs(person['center'][0]-obj['center'][0])/h


def distance(a,b):
    return float(np.linalg.norm(np.subtract(a['center'],b['center'])))


def trace(item, previous, used, scale):
    matches=sorted((distance(item,p),i) for i,p in enumerate(previous)
                   if i not in used and item['class_id']==p['class_id']
                   and abs(item['height']-p['height'])<.22*scale)
    if not matches or matches[0][0]>.22*scale: return None
    if len(matches)>1 and matches[1][0]-matches[0][0]<.04*scale: return None
    i=matches[0][1]
    used.add(i)
    return previous[i]


def realistic(clip):
    previous=[]
    elapsed=ms=peak=movement=0
    observed=0
    for i,frame in enumerate(ImageSequence.Iterator(clip)):
        if i>=120: raise ValueError('最多 120 帧')
        bgr=cv2.cvtColor(np.asarray(ImageOps.exif_transpose(frame).convert('RGB')),cv2.COLOR_RGB2BGR)
        dt=frame.info.get('duration',0)/1000
        elapsed+=dt
        if elapsed>30 or (getattr(clip,'is_animated',False) and dt<.05):
            raise ValueError('限 30 秒，每帧至少 50 毫秒')
        result=core.detect_objects(bgr,model='yolov8s.onnx',conf=0.22,classes={0,24,26,28})
        ms+=result['elapsed_ms']
        items=result['detections']
        people=[p for p in items if p['class_id']==0 and p['height']>0]
        bags=[o for o in items if o['class_id']!=0]
        if not bags and people:
            extra_parcels = _detect_adjacent_parcels(bgr, people)
            if extra_parcels:
                bags.extend(extra_parcels)
                items.extend(extra_parcels)
        observed+=bool(items)
        used=set()
        for j,p in enumerate(people):
            h=p['height']
            old=trace(p,previous,used,h)
            p.update(track=old['track'] if old else f'{i}-{j}',head=head_features(bgr,p))
            if p['head'] and p['head']['candidate']:
                anchor=old.get('anchor') if old else None
                if not anchor or distance(p,anchor)>.09*h:
                    anchor={'center':p['center']}
                    old=None
                p.update(anchor=anchor,dwell=(old.get('dwell',0) if old else 0)+min(dt,.5))
                peak=max(peak,p['dwell'])
        for o in bags:
            matches=sorted((gap,j) for j,p in enumerate(people) if (gap:=nearby(o,p)) is not None)
            o.update(ratio=None,relation='无紧邻行人')
            if not matches: continue
            if len(matches)>1 and matches[1][0]-matches[0][0]<.07:
                o.update(relation='邻近多人，关联不明')
                continue
            p=people[matches[0][1]]
            h=p['height']
            ratio=o['height']/h
            o.update(ratio=round(ratio,3),relation='普通小件')
            if h<90 or p['bbox'][1]<2 or p['bbox'][3]>=bgr.shape[0]-2:
                o.update(relation='身高参考不足')
                continue
            if ratio<.42: continue
            old=trace(o,previous,used,h)
            o.update(track=p['track'],relation='紧邻，未证实同移',origin=o['center'],person_origin=p['center'],steps=0)
            if old and old.get('track')==p['track']:
                dp=np.subtract(p['center'],old['person_origin'])
                do=np.subtract(o['center'],old['origin'])
                if np.linalg.norm(dp-do)<=.07*h:
                    o.update(origin=old['origin'],person_origin=old['person_origin'],steps=old['steps']+1)
                    if o['steps']>=2:
                        delta=float(min(np.linalg.norm(dp),np.linalg.norm(do))/h)
                        movement=max(movement,delta)
                        if delta>=.2: o['relation']='疑似伴随移动'
        previous=items
    reasons=[]
    if peak>=4: reasons.append('全脸遮挡持续停留')
    if movement>=.2: reasons.append('疑似大件携行')
    return dict(result,reasons=reasons,observed=observed,frames=i+1,elapsed_ms=round(ms,1),
                dwell=round(peak,2),movement=round(movement,3),people=len(people),bags=len(bags))


def analyze(data):
    with Image.open(BytesIO(data),formats=['GIF','WEBP','BMP','JPEG','PNG']) as clip:
        if clip.width*clip.height>16_000_000: raise ValueError('图片超过 1600 万像素')
        first=cv2.cvtColor(np.asarray(clip.convert('RGB')),cv2.COLOR_RGB2BGR)
        small_q=(cv2.resize(first,(160,90),interpolation=cv2.INTER_AREA)//16).reshape(-1,3)
        photo=core.is_realistic_photo(first) or (clip.size!=(640,360) and len(np.unique(small_q,axis=0))>=60)
        if not photo and getattr(clip,'is_animated',False):
            # A blank opening frame can precede real footage.
            for frame in ImageSequence.Iterator(clip):
                if frame.tell()>=120: raise ValueError('最多 120 帧')
                if frame.tell() and core.is_realistic_photo(cv2.cvtColor(np.asarray(frame.convert('RGB')),cv2.COLOR_RGB2BGR)):
                    photo=True
                    break
            clip.seek(0)
        if photo:
            return realistic(clip)
        if not getattr(clip,'is_animated',False):
            return dict(reasons=[],frames=1,observed=0)
        if clip.size!=(640,360): raise ValueError('合成片段须为 640 × 360')
        return synthetic(clip)

