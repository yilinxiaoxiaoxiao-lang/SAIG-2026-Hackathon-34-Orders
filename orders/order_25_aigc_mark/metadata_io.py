import io, json, uuid
from datetime import datetime, timezone
import piexif
from piexif.helper import UserComment
from PIL import Image, PngImagePlugin

FIELDS = dict(content_producer='ContentProducer', produce_id='ProduceID', label='Label',
              content_propagator='ContentPropagator', propagate_id='PropagateID',
              reserved_code1='ReservedCode1', reserved_code2='ReservedCode2',
              author='Author', model_name='Model', license_type='LicenseType')


def open_image(data):
    im = Image.open(io.BytesIO(data))
    if im.width * im.height > 24000000 or getattr(im,'is_animated',False):
        raise ValueError('仅支持静态图片，最多 2400 万像素')
    im.load()
    return im


def fields(im):
    if im.format == 'PNG':
        raw = {k:str(im.info[k]) for k in ('AIGC','AIGC_META','Description') if k in im.info}
    else:
        raw = {}
    if im.info.get('xmp'):
        raw['XMP'] = im.info['xmp'].decode('utf8','replace')
    try:
        ex = piexif.load(im.info['exif']) if im.info.get('exif') else {'0th':{},'Exif':{}}
    except Exception:
        return raw  # Keep decoded pixels usable even with broken EXIF.
    comment = ex['Exif'].get(piexif.ExifIFD.UserComment)
    if comment:
        try:
            raw['UserComment'] = UserComment.load(comment)
        except (ValueError, UnicodeError):
            raw['UserComment'] = comment.removeprefix(b'UNICODE\0').decode('utf8','replace')
    for key in ('ImageDescription','Software'):
        val = ex['0th'].get(getattr(piexif.ImageIFD,key))
        if val:
            raw[key] = val.decode('utf8','replace')
    return raw


def records(raw):
    for key,value in raw.items():
        try:
            obj = json.loads(value)
        except ValueError:
            continue
        if isinstance(obj,dict):
            if 'Label' in obj:
                obj = {'AIGC':obj}
            if isinstance(obj.get('AIGC'),dict) and obj['AIGC'].get('Label') is not None:
                yield obj


def read(data):
    im = open_image(data)
    raw = fields(im)
    obj = next(records(raw),None)
    return dict(format=im.format,raw_fields=raw,has_implicit_mark=bool(obj),parsed_metadata=obj)


def write(data, **values):
    im = open_image(data)
    raw = fields(im)
    values.setdefault('label','1')
    if values['label'] not in ('1','2','3'):
        raise ValueError('标识值应为 1、2 或 3')
    if not values.get('produce_id'):
        values['produce_id'] = 'MYWH-'+uuid.uuid4().hex[:16]
    mark,meta = {},{'Standard':'人工智能生成合成内容标识办法(2025年9月施行)',
                    'Timestamp':datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
    for key,name in FIELDS.items():
        (meta if key in ('author','model_name','license_type') else mark)[name] = values.get(key,'')
    meta['AIGC'] = mark
    previous = next(records(raw),None)
    if previous:
        meta['PreviousAIGC'] = previous['AIGC']
        meta['PreviousMetadata'] = previous
    for k,v in raw.items():
        try:
            if previous and json.loads(v)==previous:
                continue
        except ValueError:
            pass
        meta.setdefault('PreviousFields',{})[k] = v
    plain = json.dumps(meta,ensure_ascii=False)
    ascii_json = json.dumps(meta)
    out = io.BytesIO()
    if im.format != 'JPEG':
        if im.mode not in ('1','L','LA','P','RGB','RGBA','I;16','I'):
            im = im.convert('RGBA')
        info = PngImagePlugin.PngInfo()
        for k,v in getattr(im,'text',{}).items():
            if k not in ('AIGC','AIGC_META'):
                info.add_itxt(k,v)
        if im.format != 'PNG' and im.info.get('xmp'):
            info.add_itxt('XML:com.adobe.xmp', im.info['xmp'].decode('utf8','replace'))
        info.add_itxt('AIGC',plain)
        info.add_text('AIGC_META',ascii_json)
        im.save(out,'PNG',pnginfo=info,exif=im.info.get('exif',b''))
    else:
        ex = piexif.load(data)
        ex['Exif'][piexif.ExifIFD.UserComment] = UserComment.dump(plain,encoding='unicode')
        ex['0th'][piexif.ImageIFD.ImageDescription] = ascii_json.encode()
        ex['0th'][piexif.ImageIFD.Software] = b'AIGC-Mark-Tool/1.0'
        piexif.insert(piexif.dump(ex),data,out)
    result = out.getvalue()
    if read(result)['parsed_metadata'] != meta:
        raise ValueError('核验失败')
    return result,mark['ProduceID'],'JPEG' if im.format=='JPEG' else 'PNG'
