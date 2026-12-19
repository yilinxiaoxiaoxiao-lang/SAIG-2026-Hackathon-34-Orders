import sys,io
sys.path.insert(0,"../../.qa/deps")
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge",headless=True)
    page=browser.new_page(viewport={"width":1600,"height":1100})
    page.set_default_timeout(10000)
    errors=[]
    page.on("pageerror",lambda e: (print(e),errors.append(str(e))))
    page.goto("http://127.0.0.1:8026/")
    cv=page.locator('#cv')
    page.wait_for_selector('#pins span')
    assert cv.is_visible() and '3D' in page.locator('#tabs .on').inner_text()
    def shot():
        page.wait_for_timeout(400)
        return Image.open(io.BytesIO(cv.screenshot())).convert('RGB')
    def drag(x,y,dx,dy):
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+dx,y+dy,steps=8)
        page.mouse.up()
        page.wait_for_timeout(350)
    b=cv.bounding_box()
    before=shot()
    drag(b['x']+b['width']/2,b['y']+b['height']/2,100,24)
    diff=ImageChops.difference(before,shot()).convert('L')
    changed=sum(diff.histogram()[12:])
    print('changed',changed)
    assert changed>10000
    page.get_by_text('重置视角',exact=True).click()
    page.wait_for_timeout(450)
    page.screenshot(path='screenshots/26-3d-drag-preview.png')
    for btn in page.locator('#presets button').all():
        btn.click()
        assert cv.is_visible()
        for tab in page.locator('#tabs button').all()[1:]:
            tab.click()
            page.wait_for_function("document.querySelector('#preview').naturalWidth>0")
            assert page.locator('#preview').is_visible()
    page.locator('#presets button').first.click()
    page.click('#move')
    page.get_by_text('俯视排布',exact=True).click()
    page.wait_for_timeout(400)
    pin=page.locator('#pins span').nth(4).bounding_box()
    x,y=pin['x']+pin['width']/2,pin['y']+pin['height']/2
    drag(x,y,110,0)
    print(page.inner_text('#check'))
    assert page.is_disabled('#sync') and '通道' in page.inner_text('#check')
    page.click('#undo')
    page.wait_for_timeout(300)
    drag(x,y,6,0)
    print(page.inner_text('#coords'),page.inner_text('#check'))
    assert page.is_enabled('#sync')
    with page.expect_response(lambda r:r.url.endswith('/layout')) as res:
        page.click('#sync')
    obj=res.value.json()
    print(res.value.status,obj.get('job'),obj.get('detail'))
    assert obj['plan']['points'][4]['x']>4.57 and obj['job']['status']=='running'
    print(obj['plan']['plan_id'])
    assert not errors
    browser.close()
