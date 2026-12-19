from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.qa/deps'))
from playwright.sync_api import sync_playwright
from app import RAW,FILES

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page(base_url='http://127.0.0.1:8010',viewport={'width':1440,'height':900})
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(10000)
    page.goto('http://127.0.0.1:8010/')
    page.wait_for_selector('#verify')
    def get(url):
        return page.request.get('/api/'+url).json()
    before=get('alerts')
    logs=get('audit-logs')
    nodes=get('nodes/live')
    print('Online',nodes['online'])
    assert nodes['online']==9
    seen=set()
    for a in before['items']:
        if a['category'] in seen:continue
        seen.add(a['category'])
        r=page.request.post(f"/api/alerts/{a['id']}/reverify")
        d=r.json()
        print(a['id'],r.status,d['code'],d['summary'],d.get('ms'))
        assert r.status==200 and d['online']
    assert len(seen)==9
    def capture(name):
        page.mouse.move(0,0)
        page.evaluate('Promise.all(Array.from(document.images,im=>im.decode()))')
        page.screenshot(path='screenshots/10-noc-'+name+'.png',animations='disabled')
    capture('map')
    page.get_by_text('九路 AI 矩阵').click()
    capture('matrix')
    page.get_by_text('街区战术地图').click()
    page.get_by_text('高清原图').click()
    page.locator('figure').click()
    page.locator('dialog img').evaluate('im=>im.decode()')
    assert page.locator('dialog img').evaluate('im=>im.naturalWidth')>640
    page.locator('dialog .compare button').last.click()
    page.locator('#close').click()
    page.locator('#detail .compare button').last.click()
    page.get_by_text('⚡ 调用 #01 专项引擎实测复算').click()
    page.locator('#result').get_by_text('检出 71 人',exact=False).first.wait_for()
    capture('reverify-after')
    page.locator('#result button').click()
    page.locator('#phrases button').first.click()
    assert '71 人' in page.locator('textarea').input_value() and '巡逻' in page.locator('textarea').input_value()
    page.click('#quick')
    page.set_input_files('#file',RAW/FILES[1])
    page.click('#run')
    page.get_by_text('完成 6 / 6 路',exact=False).wait_for()
    for i in range(3):
        page.locator('#presets button').nth(i).click()
        page.get_by_text('完成 6 / 6 路',exact=False).wait_for()
        assert page.locator('#readings section').count()==6
        assert page.locator('#drop img').evaluate('im=>im.naturalWidth')>640
        if i==1:
            capture('quick-inspect')
    print(page.locator('#readings').inner_text())
    for event in ('drop','paste'):
        page.evaluate('''kind=>{
          const dt=new DataTransfer()
          dt.items.add(document.querySelector('#file').files[0])
          const area=document.querySelector('#drop')
          const e=kind==='drop'?new DragEvent(kind,{dataTransfer:dt,bubbles:true}):new ClipboardEvent(kind,{clipboardData:dt,bubbles:true})
          area.dispatchEvent(e)
        }''',event)
        assert not page.locator('#run').is_disabled()
        assert page.locator('#readings').inner_text()==''
        page.click('#run')
        page.locator('#readings section').nth(5).wait_for()
        print(event,page.locator('#progress').inner_text())
        assert '完成 6 / 6 路' in page.locator('#progress').inner_text(),page.locator('#readings').inner_text()
    assert before==get('alerts') and logs==get('audit-logs')
    page.click('#close')
    if '--drills' in sys.argv:
        for letter, codes in zip('ABC',(('01','03','07'),('02','06'),('08','09','07'))):
            page.get_by_role('button',name='演练 '+letter,exact=True).click()
            page.locator('#steps').get_by_text('演练 '+letter,exact=False).wait_for()
            steps=page.locator('#steps button')
            assert [x[:3] for x in steps.all_text_contents()]==['#'+c for c in codes]
            assert page.locator('#route polyline').last.evaluate('p=>p.points.length')==len(codes)
            for n in range(len(codes)):
                steps.nth(n).click()
                page.locator(f'figure img[src$="drill_{letter}{n+1}.png"]').wait_for()
                page.locator('figure img').evaluate('im=>im.decode()')
                if letter=='A' and n==0:
                    capture('drill-a')
            print('Drill',letter,codes)
    page.set_viewport_size({'width':390,'height':844})
    page.reload()
    page.locator('#online').get_by_text('9/9').wait_for()
    assert page.evaluate('document.documentElement.scrollWidth<=390')
    assert page.locator('.toolbar button').evaluate_all('''buttons=>buttons.every(b=>{
        const r=document.createRange()
        r.selectNodeContents(b)
        return r.getBoundingClientRect().height<22 && b.scrollWidth<=b.clientWidth
    })''')
    assert len(set(page.locator('.toolbar>button').evaluate_all('bs=>bs.map(b=>b.offsetTop)')))==1
    page.screenshot(path='screenshots/10-mobile-390.png',animations='disabled')
    print('390px PASS, pageerror',errors)
    assert not errors
    browser.close()

