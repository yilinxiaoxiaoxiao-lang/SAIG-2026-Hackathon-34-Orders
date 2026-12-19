"""Live 8011 demo acceptance. Campaign choices update the demo persona."""
from playwright.sync_api import sync_playwright
import json
from pathlib import Path
from PIL import Image
acts=json.loads(Path('data/story_campaign.json').read_text('utf8'))['acts']
assert len(acts)==5 and all(len(a['beats'])==6 for a in acts)
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',args=['--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1440,'height':900})
 p.set_default_timeout(8500)
 errors=[]
 p.on('pageerror',lambda e: (errors.append(str(e)),print(e,flush=True)))
 p.on('response',lambda r: print(r.status,r.url) if r.status>=400 else None)
 assert p.goto('http://127.0.0.1:8011/').status==200
 p.wait_for_selector('#campus[data-loaded=true]')
 def shot(name):
    p.evaluate("scrollTo(0,0)")
    p.mouse.move(0,0)
    p.wait_for_timeout(1650)
    file='screenshots/11-'+name+'.png'
    p.screenshot(path=file,timeout=20000)
    im=Image.open(file)
    assert im.size==(1440,900)
    im.thumbnail((900,563));im.save('.runtime/'+name+'.png')
    print(name,flush=True)
 def scene(i):
    a=acts[i]
    p.click('#pin-'+a['id'])
    for j,beat in enumerate(a['beats']):
        if i==3 and j==3:shot('scene-classroom-trio')
        if j:p.click('#choices button:first-child')
        assert p.locator('#cast img').count()==len(beat['cast'])
        assert p.locator('#cast .speaking').inner_text()==beat['speaker_name']
    assert a['scene_bg'] in p.locator('#set').evaluate('e=>getComputedStyle(e).backgroundImage')
    print(a['id'],'6 beats PASS',flush=True)
 def back():
    p.click('#returnCampus')
    p.wait_for_selector('#world canvas')
 assert p.locator('.resident:visible').count()==p.locator('.pin:visible').count()==5
 p.click('#pin-privacy')
 back()
 shot('3d-campus-game')
 scene(0)
 shot("scene-canteen-cast")
 p.click('#choices button:first-child')
 p.wait_for_selector('.partner')
 assert p.locator('.partner strong').all_inner_texts()==['97.70','92.70','91.75']
 assert p.locator('.partner').nth(2).is_disabled()
 shot('scene-canteen-cards')
 with p.expect_response('**/a2a') as response:p.locator('.partner').nth(1).click()
 session=response.value.json()['result']['metadata']['session']
 assert session['helper_id']=='STU_019' and session['status']=='PENDING_CONFIRM'
 p.wait_for_selector('#yes')
 p.wait_for_selector('#cast .speaking.center')
 back()
 scene(1)
 p.click('#choices button:first-child')
 p.wait_for_selector('.partner')
 assert p.locator('.partner:enabled').count()==3
 back()
 scene(2)
 back()
 scene(3)
 shot('scene-classroom-cast')
 p.click('#choices button:first-child')
 p.wait_for_selector('#evidence b')
 assert p.locator('.caseBody svg circle').count()==26
 shot('scene-classroom-case')
 for el in p.locator('[data-student]').all():
    el.click()
    p.wait_for_function('name=>document.querySelector("#evidence").innerText.includes(name)',arg=el.locator('b').inner_text())
 p.click('#choices button:first-child')
 p.wait_for_selector('#mixed')
 for uid,face in [('024','suspect_bell'),('021','chestnut'),('026','soda'),('003','geek')]:
    p.click('[data-id=STU_'+uid+'] circle:nth-child(2)')
    p.wait_for_selector('#proof img[src$="_'+face+'.png"]')
 p.click('nav a[href="#11"]')
 scene(4)
 back()
 canvas=p.locator('#world canvas')
 before=canvas.get_attribute('data-position')
 p.keyboard.down('a');p.keyboard.down('w')
 p.wait_for_selector('#campus[data-event=privacy]')
 p.keyboard.up('a');p.keyboard.up('w')
 back()
 p.wait_for_timeout(800)
 assert not p.locator('#campus').get_attribute('data-event')
 assert before!=canvas.get_attribute('data-position')
 assert not errors,errors
 print('ALL PASS',flush=True)
 b.close()
