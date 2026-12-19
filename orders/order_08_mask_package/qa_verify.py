import app, io, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
class Quiet(app.Handler):
    def log_message(self,*args): pass
    def do_POST(self):
        if self.path=='/api/analyze':
            data=self.rfile.read(int(self.headers['Content-Length']))
            received.append((self.headers.get('X-Local'),data))
            self.rfile=io.BytesIO(data)
        super().do_POST()

received=[]

def check(page,base,w,live):
    received.clear()
    errors=[]; posts=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
    page.on('request',lambda r:posts.append(r) if r.url.endswith('/api/analyze') else None)
    page.goto(base)
    page.wait_for_selector('#cards button:nth-child(10)')
    for selector in ['#auto','#cards button','#next','#prev']:
        page.locator(selector).first.click()
        assert '未开启时段' in page.inner_text('#notice') and not posts
    def capture(state):
        overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth')
        assert overflow==0,overflow
        page.screenshot(path=f'screenshots/verify_{w}_{state}.png',full_page=True)
        assert not errors,errors
        print(w,state,page.inner_text('#score'), 'overflow',overflow,'errors',errors,flush=True)
    if live:
        capture('off')
        return
    page.click('#demo')
    expect(page.locator("#score")).to_contain_text("已验")
    page.click('#auto')
    expect(page.locator("#cards i:not(:empty)")).to_have_count(10,timeout=120000)
    page.click('#auto')
    capture('on')
    assert '100%' in page.inner_text('#score')
    items=page.request.get(base+'/api/verify-pack').json()
    for item in items:
        assert ('1',(app.PACK/item['file']).read_bytes()) in received,item['file']
    page.click('#next')
    expect(page.locator("#notice")).to_contain_text("符合预期")
    assert '10/10' in page.inner_text('#score')
    page.click('#toggle')
    expect(page.locator("#score")).to_have_text("待授权时段")
    assert not app.settings()['enabled'] and not errors
    print('verified bytes, duplicate count, shutdown',w,flush=True)

with tempfile.TemporaryDirectory() as tmp,sync_playwright() as p,app.ThreadingHTTPServer(('127.0.0.1',0),Quiet) as server:
    app.CONFIG=Path(tmp)/'settings.json'
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser=p.chromium.launch(channel='msedge',headless=True)
    live='http://127.0.0.1:8008'
    req=browser.new_context().request
    for item in req.get(live+'/api/verify-pack').json():
        r=req.get(live+item['url'])
        assert r.body()==(app.PACK/item['file']).read_bytes() and r.headers['content-type']==app.MEDIA[Path(item['file']).suffix]
    for path in ['manifest.json','bad.gif','..%2Fsettings.json','real_luggage.png']:
        assert req.get(live+'/api/verify-pack/'+path).status==404
    for active in (False,True):
        for w,h in [(1440,900),(390,844)]:
            page=browser.new_page(viewport=dict(width=w,height=h))
            check(page,'http://127.0.0.1:'+str(server.server_port) if active else live,w,not active)
            page.close()
    browser.close()
    server.shutdown()

