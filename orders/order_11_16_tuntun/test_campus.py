from playwright.sync_api import sync_playwright
from PIL import Image
import os
import socket
from threading import Thread
from contextlib import contextmanager
from time import sleep

@contextmanager
def campus_server():
 if os.getenv('CAMPUS_SCREEN_ONLY'):
    yield 'http://127.0.0.1:8011/'
    return
 os.environ['TUNTUN_EPHEMERAL']='1'
 import uvicorn
 from app import app
 from core import companion
 companion.current.update(completed_acts=[],campaign_lore=[],bond=0,habits=[])
 with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    server=uvicorn.Server(uvicorn.Config(app,log_level='warning'))
    thread=Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started: break
            sleep(.05)
        assert server.started
        yield f'http://127.0.0.1:{sock.getsockname()[1]}/'
    finally:
        server.should_exit=True
        thread.join(5)

with campus_server() as base, sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',args=['--enable-unsafe-swiftshader'])
 p=b.new_page(viewport=dict(width=1440,height=900))
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.on('console',lambda m: errors.append(m.text) if m.type=='error' else None)
 p.goto(base)
 def snap(file):
    p.wait_for_timeout(3200)
    p.screenshot(path=file+'.png',timeout=15000)
    im=Image.open(file+'.png')
    assert im.size==(1440,900)
    print(errors,p.locator('#campus').get_attribute('data-loaded'),p.locator('#line').inner_text(),flush=True)

 p.set_default_timeout(12000)
 p.wait_for_selector('#campus[data-loaded=true]')
 canvas=p.locator('#world canvas')
 def click(selector): p.locator(selector).click()
 def wait_text(selector,value):
    p.wait_for_function("([s,t])=>document.querySelector(s)?.innerText.includes(t)",arg=[selector,value])
 def pin(key):
    click('#pin-'+key)
    assert p.locator('#campus').get_attribute('data-event')==key
 def branch(i): click('#choices button:nth-child('+str(i)+')')
 def persona(): return p.request.get(base+'api/persona').json()
 def bond(): return persona()['bond']
 def speaker(key,name,voice):
    assert name in p.locator('#who strong').inner_text()
    assert p.locator('#who img').get_attribute('src')=='/static/avatars/tuntun_'+key+'.png'
    assert p.locator('#listenLine').get_attribute('title').endswith(voice)
 assert p.locator('#steps button').count()==p.locator('.pin:visible').count()==5
 pin('breakfast')
 speaker('default','团子豚','Cherry')
 click('#line')
 speaker('social','月牙豚','Ethan')
 snap('screenshots/11-3d-campus-game')
 if os.getenv('CAMPUS_SCREEN_ONLY'):
    assert not errors,errors
    b.close()
    raise SystemExit
 branch(1)
 speaker('default','团子豚','Cherry')
 assert p.locator('#choices button').count()==3
 assert all(t.startswith('◇') for t in p.locator('#choices button').all_inner_texts())
 old=bond()
 branch(2)
 wait_text('#line','小虎牙')
 assert bond()==min(100,old+6) and 'breakfast' not in persona()['completed_acts']
 click('#step-breakfast')
 branch(1);branch(1)
 for key,points,hint in [('breakfast',6,'东湖栈道'),('rain',8,'林荫道')]:
    if key=='rain':
        branch(1);speaker('shy','章鱼豚','Cherry');branch(1)
    with p.expect_response('**/a2a') as rpc: branch(1)
    assert rpc.value.json()['result']['metadata']['session']['task']['reward_points']==points
    wait_text('#hint',hint)
    wait_text('#theatre','等待你确认')
    assert p.locator('#pin-'+key+' i').inner_text()=='✓'
    branch(2)
 print('Multi-beat / lore / dispatch / next_hint PASS',flush=True)
 before=canvas.get_attribute('data-position')
 pixels=canvas.screenshot()
 p.keyboard.down('w');p.wait_for_timeout(680);p.keyboard.up('w')
 assert before!=canvas.get_attribute('data-position') and pixels!=canvas.screenshot()
 print('WASD',before,canvas.get_attribute('data-position'),flush=True)
 p.reload();p.wait_for_selector('#campus[data-loaded=true]')
 for key,target,selector in [('privacy',12,'#redRun'),('fraud',14,'#mixed'),('epilogue',16,'#card')]:
    pin(key)
    if key=='privacy': speaker('guardian','护卫豚','Serena')
    branch(1)
    if key!='epilogue': branch(1)
    branch(1)
    p.wait_for_selector(selector)
    assert p.url.endswith('?tab='+str(target))
    wait_text('.campaignNote', '前往下一幕' if target!=16 else '返回校园')
    click('#buddy');p.wait_for_selector('#editor[open]');click('#close')
    click('nav a[href="#11"]')
 wait_text('#count','5/5')
 assert len(persona()['completed_acts'])==5
 assert bond()==63
 assert all(a['unlock_habit'] in persona()['habits'] for a in p.request.get(base+'api/campaign').json()['acts'])
 print('Modules and progress PASS',flush=True)
 old=bond()
 p.fill('#ask','你从哪来的？');click('#say');wait_text('#line','江汉关')
 assert bond()==min(100,old+1)
 print('bond',old,bond(),flush=True)
 click('#to2');assert not canvas.is_visible()
 assert p.locator('.pin.done:visible').count()==5
 pin('privacy');speaker('guardian','护卫豚','Serena')
 click('#buddy');wait_text('#editor','小秘密')
 snap('screenshots/11-2d-story-lore')
 click('#close');click('#to3');assert canvas.is_visible()
 p.reload();p.wait_for_selector('#campus[data-loaded=true]')
 box=canvas.bounding_box()
 x,y=box['x']+box['width']*.5,box['y']+box['height']*.52
 start=canvas.get_attribute('data-position')
 p.mouse.click(x,y);p.wait_for_timeout(650)
 assert canvas.get_attribute('data-position')!=start
 p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+80,y+20,steps=6);p.mouse.up()
 p.mouse.wheel(0,100)
 p.add_init_script("""const native=HTMLCanvasElement.prototype.getContext;
 HTMLCanvasElement.prototype.getContext=function(t,...args){return t.startsWith("webgl")?null:native.call(this,t,...args)}""")
 p.reload();p.wait_for_selector('#to2.active')
 assert not canvas.is_visible()
 print('Ground navigation / WebGL fallback PASS')
 assert not errors,errors
 print('ALL PASS')
