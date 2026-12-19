import sys,io,zipfile,requests,pymupdf
from PIL import Image
sys.path.insert(0,'../../.qa/deps')
from playwright.sync_api import sync_playwright

host='http://127.0.0.1:'
key='01_summit_hall'
url=host+'8026/api/plans/'+key
r=requests.get(url+'/proposal.pdf')
doc=pymupdf.open(stream=r.content,filetype='pdf')
print(r.status_code,r.headers['content-type'],len(r.content),len(doc),flush=True)
assert r.status_code==200 and r.headers['content-type']=='application/pdf' and len(doc)==5 and len(r.content)>51200
for p,phrase in zip(doc,['送审方案书','实景档案','空间布局','含税报价','三方签字']):
    assert phrase in p.get_text() and not set('�□').intersection(p.get_text())
    assert all(g[1]!=0 for span in p.get_texttrace() for g in span['chars'])
z=zipfile.ZipFile(io.BytesIO(requests.get(url+'/download/package.zip').content))
assert z.read('proposal.pdf')==r.content
sheet=requests.get(url+'/download/print_spec.xlsx').content
assert sheet==z.read('print_spec.xlsx')
rows=requests.get(url+'/handoff/print-spec').json()['rows']
parsed=requests.post(host+'8029/api/parse-spec-sheet',files={'file':('print_spec.xlsx',sheet)}).json()
print('XLSX',str(parsed)[:250],flush=True)
assert parsed['count']==len(rows)
for origin,ok in [('https://evil.example:8027',False),(host+'8027',True)]:
    assert ('access-control-allow-origin' in requests.get(url+'/handoff/quote',headers={'Origin':origin}).headers)==ok
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    ctx=browser.new_context(viewport={'width':1720,'height':1120})
    page=ctx.new_page()
    errors=[]
    ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(12000)
    page.goto(host+'8026/')
    page.wait_for_timeout(1100)
    print(errors,page.locator('#online').inner_text(),flush=True)
    page.wait_for_selector('#pins span')
    assert page.locator('#flow26 > *').count()==5
    def shot(pg,name):
        pg.screenshot(path='screenshots/'+name+'.png')
        im=Image.open('screenshots/'+name+'.png')
        im.thumbnail((930,630))
        im.save('data/'+name+'.png')
    shot(page,'26-deliverable-flow')
    page.click('#lock26')
    assert page.locator('#move').is_disabled()
    for button,port in [('print26','8029'),('quote26','8027')]:
        with page.expect_popup() as popup:
            page.click('#'+button)
        pg=popup.value
        pg.set_default_timeout(12000)
        pg.wait_for_selector('#from26Status')
        pg.wait_for_timeout(1350)
        print(pg.url,pg.locator('#from26Status').inner_text(),errors,flush=True)
        assert pg.url==host+port+'/?from26='+key
        assert '已从 #26' in pg.locator('#from26Status').inner_text()
        if port=='8029':
            assert pg.locator('#batchTableBody tr').count()==len(rows)
            for i,row in enumerate(rows):
                fields=pg.locator('#batchTableBody tr').nth(i).locator('input')
                assert [fields.nth(j).input_value() for j in range(1,5)]==[str(row[k]) for k in ('material_id','name','width_mm','height_mm')]
            shot(pg,'26-to-29-handoff')
        else:
            print(pg.locator('body').inner_text()[:470],flush=True)
            assert '72,745.26' in pg.locator('body').inner_text()
            shot(pg,'26-to-27-handoff')
        pg.close()
    page.click('#lock26')
    assert not page.locator('#move').is_disabled()
    page.click('#move')
    page.get_by_text('俯视排布',exact=True).click()
    page.wait_for_timeout(450)
    pin=page.locator('#pins span').nth(4).bounding_box()
    x,y=pin['x']+pin['width']/2,pin['y']+pin['height']/2
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+5,y,steps=8)
    page.mouse.up()
    page.wait_for_timeout(250)
    assert page.is_enabled('#sync'),page.inner_text('#check')
    with page.expect_response(lambda r:r.url.endswith('/layout')) as res:
        page.click('#sync')
    saved=res.value.json()['plan']
    assert saved['version']==2
    page.wait_for_function("document.querySelector('#delta26').textContent.includes('P05')")
    page.click('#lock26')
    page.reload()
    page.click('#restore26')
    page.wait_for_function("document.querySelector('#version26').textContent.includes('V2')")
    assert page.is_disabled('#move')
    assert saved['plan_id'] in page.locator('#pdf26').get_attribute('href')
    pdf=pymupdf.open(stream=requests.get(host+'8026'+page.locator('#pdf26').get_attribute('href')).content,filetype='pdf')
    assert 'V2' in pdf[0].get_text()
    page.click('#lock26')
    page.click('#back26')
    assert 'V1' in page.inner_text('#version26') and key in page.locator('#pdf26').get_attribute('href')
    print('PASS drag, version delta, lock, refresh, restore, V2 PDF and rollback')
    assert not errors,errors
    browser.close()

