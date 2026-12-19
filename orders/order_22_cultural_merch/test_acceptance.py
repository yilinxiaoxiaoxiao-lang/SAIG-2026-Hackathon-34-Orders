"""Run from a normal Python interpreter. Any failed check returns a nonzero exit code."""
import csv,io,json,py_compile,sys,traceback,zipfile
from xml.etree import ElementTree
from fastapi.testclient import TestClient
from PIL import Image
from openpyxl import load_workbook
from pypdf import PdfReader
from app import app,ROOT,directory

EXPECTED={'postcard':((1819,1252),(154,106)),'tote_bag':((2906,3378),(246,286)),'fridge_magnet':((898,661),(76,56))}
HEADERS='资产编号 资产名称 所属主题 美学风格 素材类别 来源类型 生成或获取方式 授权依据与合规说明 AI显式与元数据标识状态 历史建筑原貌核对说明 文件路径'.split()
def check(ok,why):
    if not ok:raise AssertionError(why)

def png(path,size):
    with Image.open(path) as im:
        check(im.size==size,path)
        info=im.info
        check(all(info.get(key) for key in ['Software','Theme','Style','Architecture_Check']),path)
        check(info['AI_Generated']=='true' and 'AI 生成' in info['AI_Disclosure'],path)
        check(all(abs(v-300)<.05 for v in info['dpi']),path)
        im.verify()

def pdf(path,physical,pixels):
    reader=PdfReader(io.BytesIO(path.read_bytes()))
    check(len(reader.pages)==1,path)
    page=reader.pages[0]
    for rect,offset in [(page.mediabox,0),(page.bleedbox,0),(page.trimbox,6)]:
        check(all(abs(float(x)*25.4/72-y+offset)<.2 for x,y in zip((rect.width,rect.height),physical)),path)
    check('AI' in reader.metadata.subject and '3mm出血' in reader.metadata['/Keywords'] and reader.metadata.author and reader.metadata.title,path)
    check(page.get_contents().get_data().count(b' l S')==8,path)
    images=[o.get_object() for o in page['/Resources']['/XObject'].values()]
    check(any((o['/Width'],o['/Height'])==pixels for o in images),path)

def validate(job):
    root=directory(job)
    obj=json.loads((root/'manifest.json').read_text('utf8'))
    check({s['id'] for s in obj['styles']}=={'woodblock_redbrick','republic_goldfoil','watercolor_sketch'},'styles')
    check(len(obj['styles'])==3 and len(obj['summary']['files'])==35,'file count')
    for file,size in obj['summary']['files'].items():check((root/file).stat().st_size==size>0,file)
    for s in obj['styles']:
        sid=s['id']
        png(root/(sid+'.png'),(3000,2000))
        svg=ElementTree.parse(root/(sid+'.svg'))
        check('AI 生成' in ''.join(svg.getroot().itertext()) and s['architecture_fidelity_notes']['features'],sid)
        check(len(s['prints'])==3 and {p['id'] for p in s['prints']}==set(EXPECTED),sid)
        for prod in s['prints']:
            pid=prod['id']
            px,physical=EXPECTED[pid]
            stem=sid+'_'+pid
            png(root/(stem+'.png'),px)
            png(root/(stem+'_mockup.png'),(1150,960))
            pdf(root/(stem+'.pdf'),physical,px)
        print('PASS',job,sid,'master + SVG + 3 PNG/PDF proofs + 3 mockups')
    with (root/'asset_provenance.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.reader(f))
    book=load_workbook(root/'asset_provenance.xlsx',read_only=True)
    try:check([list(r) for r in book.active.values]==rows,'XLSX consistency')
    finally:book.close()
    check(rows[0]==HEADERS and rows[1:]==obj['assets'] and len(rows)==40,'schema')
    check(len(set(r[0] for r in rows))==len(rows),'duplicate IDs')
    check(all(all(r) and r[5] in {'AI生成','自有原创','公有领域'} and '零魔改戏说' in r[9] for r in rows[1:]),'provenance')
    check({x for x in obj['summary']['files'] if x.endswith(('.png','.pdf','.svg'))}<={r[-1] for r in rows},'coverage')
    print('PASS CSV / XLSX / manifest, 39 records')

def script():
    path=ROOT/'blender_merch_mockup.py'
    py_compile.compile(str(path),doraise=True)
    src=path.read_text('utf8')
    for term in ['0.148','0.100','0.34','0.38','0.24','0.28','0.070','0.050','0.004','ShaderNodeTexImage','Principled BSDF','UV','CYCLES','BEZIER',*EXPECTED]:
        check(term in src,term)
def api():
    with TestClient(app) as client:
        def get(url):
            r=client.get(url)
            check(r.status_code==200 and r.content,url)
            return r
        check(get('/api/health').json()==dict(status='ok',service='order_22_cultural_merch',port=8022,version='1.0.0'),'health')
        check('江岸街景录' in get('/').text,'homepage')
        catalog=get('/api/themes').json()
        check(all(len(catalog[k])==3 for k in ['themes','styles','products']),'catalog')
        sample=get('/api/sample').json()
        check(sample['theme_id']=='bagong_house','sample')
        get('/api/blender-script')
        for fmt in ['csv','xlsx']:get('/api/provenance/export?format='+fmt)
        check(client.get('/api/files/sample/%2e%2e%2fapp.py').status_code==404,'path limit')
        check(client.post('/api/generate',json={'theme_id':'unknown'}).status_code==422,'validation')
        r=client.post('/api/generate',json=dict(theme_id='lihuangpi_road',custom_theme_name='黎黄陂路',custom_landmarks=['路灯','飞鸟']))
        check(r.status_code==200,r.text[:100])
        obj=r.json()
        check(obj['theme_id']=='lihuangpi_road' and len(obj['architecture_fidelity_notes']['drawn'])==2,'new job')
        validate(obj['job_id'])
        for s in obj['styles']:
            for key in ['png','svg']:get(s[key])
            for p in s['prints']:
                for key in ['png','pdf','mockup']:get(p[key])
        for url in obj['provenance'].values():get(url)
        with zipfile.ZipFile(io.BytesIO(get(obj['pack_url']).content)) as z:
            check(set(z.namelist())==set(obj['summary']['files'])|{'manifest.json','blender_merch_mockup.py'} and z.testzip() is None,'ZIP')
def docs():
    for file,terms in [('ONE_PAGER.md',['300','部署','合规','商用']),('DEMO_SCRIPT_5MIN.md',['00:00','05:00','Q&A','出血'])]:
        text=(ROOT/file).read_text('utf8')
        check(len(text)>650 and all(t in text for t in terms),file)
if __name__=='__main__':
    failed=0
    for name,fn in [('sample',lambda:validate('sample')),('Blender syntax and structure',script),('TestClient and second theme',api),('documents',docs)]:
        try:
            fn()
            print('PASS',name)
        except Exception:
            failed+=1
            print('FAIL',name)
            traceback.print_exc()
    print('Failed groups:',failed)
    sys.exit(int(bool(failed)))

