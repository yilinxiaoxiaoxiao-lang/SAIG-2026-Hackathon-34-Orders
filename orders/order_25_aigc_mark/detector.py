import base64
import forensics_engine
import cv2
import numpy as np
import metadata_io as metadata

STATUS = ['未标识-高风险','待补显式标识','待补隐式标识','完全合规']


def candidates(g):
    # Compare strokes to their neighbourhood in both polarities.
    blur = cv2.GaussianBlur(g,(0,0),4)
    for light in (True,False):
        delta = cv2.subtract(g,blur) if light else cv2.subtract(blur,g)
        mask = (delta>34).astype('uint8')
        stats = cv2.connectedComponentsWithStats(mask)[2][1:]
        chars = [(int(x),int(y),int(w),int(h)) for x,y,w,h,a in stats
                 if 8<=h<=42 and 1<=w<=1.65*h and a>=10 and .09<a/(w*h)<=1]
        for x,y,w,h in chars:
            line = sorted(c for c in chars if abs(c[1]+c[3]/2-y-h/2)<h*.32
                          and .52*h<=c[3]<=1.65*h and c[0]>=x)
            end = x
            group = []
            for c in line:
                if c[0]-end>1.25*h:
                    break
                group.append(c)
                end=max(end,c[0]+c[2])
            if len(group)<3 or end-x<1.65*h:
                continue
            t=min(c[1] for c in group)
            b=max(c[1]+c[3] for c in group)
            patch=g[t:b,x:end]
            ink=mask[t:b,x:end].astype(bool)
            density=ink.mean()
            if not .08<density<.63:
                continue
            contrast=abs(float(patch[ink].mean()-patch[~ink].mean()))
            if contrast<55:
                continue
            band=g[max(0,t-6):t,x:end]
            badge=float(band.size>0 and band.std()<16 and abs(band.mean()-patch[ink].mean())>55)
            scores=dict(strokes=min(1,len(group)/6),contrast=min(1,contrast/145),
                        badge=badge,density=round(float(density),3))
            score=.3+.32*scores['strokes']+.27*scores['contrast']+.1*badge
            yield score,(x,t,end-x,b-t),scores


def visual(im):
    scale=min(800/im.width,800/im.height)
    rgb=np.asarray(im.convert('RGB'))
    small=cv2.resize(rgb,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    g=cv2.cvtColor(small,cv2.COLOR_RGB2GRAY)
    H,W=g.shape
    best=(0,None,{},'none')
    for name,left,top in [('top_left',0,0),('top_right',.68,0),('bottom_left',0,.85),
                          ('bottom_right',.68,.85),('bottom_center',.34,.85)]:
        X,Y=int(W*left),int(H*top)
        for s,(x,y,w,h),features in candidates(g[Y:Y+round(.15*H),X:X+round(.32*W)]):
            if s>best[0]:
                best=s,(max(0,X+x-5),max(0,Y+y-5),w+10,h+10),features,name
    score,box,features,name=best
    found=score>=.61
    bbox=None
    if found:
        x,y,w,h=box
        w,h=min(W-x,w),min(H-y,h)
        bbox=[round(v/scale) for v in (x,y,w,h)]
        cv2.rectangle(small,(x,y),(x+w-1,y+h-1),(30,255,95),3)
    preview=cv2.resize(small,None,fx=.6,fy=.6)
    jpg=cv2.imencode('.jpg',cv2.cvtColor(preview,cv2.COLOR_RGB2BGR))[1]
    return dict(explicit_mark_detected=found,confidence=round(score,3),
                detected_corner=name if found else 'none',bbox=bbox,feature_scores=features,
                annotated_preview='data:image/jpeg;base64,'+base64.b64encode(jpg).decode())


def detect(data,filename):
    result=visual(metadata.open_image(data))
    info=metadata.read(data)
    implicit=info['has_implicit_mark']
    return dict(**result,forensics=forensics_engine.analyze(data),filename=filename,implicit_mark_detected=implicit,
                implicit_metadata=info['parsed_metadata'],
                compliance_status=STATUS[2*result['explicit_mark_detected']+implicit])
