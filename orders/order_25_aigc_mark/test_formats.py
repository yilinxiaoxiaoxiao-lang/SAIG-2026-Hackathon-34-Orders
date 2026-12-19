"""Regression tests for static formats, attribution and zero-field downloads."""
from io import BytesIO
from PIL import Image, PngImagePlugin
from fastapi.testclient import TestClient
from app import app, ROOT
from forensics_engine import analyze


def fixture(fmt):
    image = Image.open(ROOT/'market_corpus/mkt_10_wiki_ai_opera.jpg').convert('RGBA')
    image.thumbnail((900, 650))
    image.putalpha(235)
    output = BytesIO()
    if fmt == 'WEBP':
        exif = Image.Exif()
        exif[305] = 'Midjourney'
        image.save(output, fmt, exif=exif, quality=90)
    elif fmt == 'PNG':
        info = PngImagePlugin.PngInfo()
        info.add_text('parameters', 'Steps: 20, Sampler: Euler, Model: dream-test')
        image.save(output, fmt, pnginfo=info)
    else:
        image.convert('RGB').save(output, fmt)
    return output.getvalue()


def check(client):
    for fmt in ('WEBP', 'PNG', 'BMP', 'JPEG'):
        raw = fixture(fmt)
        files = {'file': ('OIP (1).'+fmt.lower(), raw)}
        for route in ('detect/single', 'similarity/check', 'metadata/read', 'metadata/write'):
            response = client.post('/api/'+route, files=files)
            print(fmt, route, response.status_code)
            assert response.status_code == 200, response.text[:200]
            if route.startswith(('detect','similarity')):
                result = response.json()['forensics']
                model = result['model_attribution']
                assert model['reasons'] and model['method']
                if fmt in ('WEBP','PNG'):
                    assert result['predicted_class']=='AIGC 生成图'
                    assert ('Midjourney' if fmt=='WEBP' else 'dream-test') in model['suspected_model']
                    assert model['confidence'] >= 95
        output = Image.open(BytesIO(response.content))
        assert output.format == ('JPEG' if fmt=='JPEG' else 'PNG')
        assert output.convert('RGBA').tobytes()==Image.open(BytesIO(raw)).convert('RGBA').tobytes()
        mark = client.post('/api/metadata/read', files={'file':('result',response.content)}).json()
        assert mark['parsed_metadata']['AIGC']['ContentProducer']=='墨以文化创作中心'
    print('Formats, attribution and pixel roundtrip PASS')


if __name__=='__main__':
    import sys
    if '--live' in sys.argv:
        import httpx
        with httpx.Client(base_url='http://127.0.0.1:8025', trust_env=False, timeout=60) as client:
            check(client)
    else:
        with TestClient(app) as client:
            check(client)
