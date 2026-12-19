import base64, io, sys
sys.path.insert(0,"../../.qa/deps")
from playwright.sync_api import sync_playwright
from PIL import Image,ImageChops

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge",headless=True)
    p=browser.new_page(viewport=dict(width=1440,height=900))
    errors=[]
    p.on("pageerror",lambda e:(print(e,flush=True),errors.append(str(e))))
    p.set_default_timeout(12000)
    p.goto("http://127.0.0.1:8026/")
    p.wait_for_selector("#pins span")
    cv=p.locator("#cv")
    print(cv.bounding_box(),flush=True)
    assert cv.bounding_box()['y'] <= 426
    assert p.locator('#delivery26').bounding_box()['height']<=54
    assert p.evaluate("['delivery26','layers','views','tabs'].every(id=>$(id).scrollWidth<=$(id).clientWidth)")
    p.screenshot(path="screenshots/26-benchmark-ui.png")
    def pixels():
        data=p.evaluate("""async()=>{
          await new Promise(requestAnimationFrame)
          await new Promise(requestAnimationFrame)
          return cv.toDataURL().split(',')[1]
        }""")
        return Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB')
    for layer in ['Fire','Power','Scale','Flow']:
        btn=p.locator('#layer'+layer)
        before=pixels()
        btn.click()
        hist=ImageChops.difference(before,pixels()).convert('L').histogram()
        count=sum(hist[10:])
        print(layer,count,flush=True)
        assert count>180
        btn.click()
    p.click('#tour')
    p.wait_for_function("tour26 && camera.isPerspectiveCamera && Math.abs(camera.position.y-1.65)<.001")
    a=p.evaluate('camera.position.toArray()')
    p.wait_for_timeout(1000)
    print('walk',a,p.evaluate('camera.position.toArray()'),flush=True)
    assert p.evaluate('camera.position.y===1.65 && !!tour26 && camera.position.z<'+str(a[2]))
    p.click('#tour')
    p.click('#tour')
    p.mouse.move(640,550)
    p.mouse.down()
    p.mouse.move(670,560)
    p.mouse.up()
    assert p.evaluate('!tour26')
    p.click('#openBrief')
    for i,n,cost in [(1,180,65000),(2,220,58000)]:
        p.click('#demo'+str(i))
        p.click('#parse26')
        try:
            p.wait_for_function('plan.brief.attendees==='+str(n),timeout=20000)
        finally:
            print(p.locator('#toast').text_content(),p.locator('#metrics').inner_text(),p.locator('#total').inner_text(),flush=True)
        assert int(p.input_value('[name=budget]'))==cost
        assert int(p.input_value('[name=attendees]'))==n
        assert p.evaluate('plan.market')==(i==2)
    p.click('#back26')
    assert p.evaluate('plan.version===2 && plan.brief.attendees===180')
    p.click('[id="02_plaza_market"]')
    pixels()
    assert p.evaluate('plan.aisle.width_m<2.4 && layers26.layerFire.userData.bad.visible')
    print('Narrow aisle warning',p.locator('#metrics').inner_text())
    assert not errors
    print("PASS")
    browser.close()
