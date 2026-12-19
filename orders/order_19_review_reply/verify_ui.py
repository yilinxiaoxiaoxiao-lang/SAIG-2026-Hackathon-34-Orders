from pathlib import Path
import sys
sys.path.insert(0,str(Path('../../.qa/deps').resolve()))
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome', headless=True, args=[
        '--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
        '--use-file-for-fake-audio-capture='+str(Path('../../.qa/voice-test.wav').resolve())])
    page=browser.new_page(viewport=dict(width=1540,height=1020))
    page.on('pageerror', lambda e: print(e))
    page.on('console',lambda m: print(m.text) if m.type=='error' else None)
    page.goto('http://127.0.0.1:8019/')
    old=page.input_value('#draft')
    assert page.evaluate('SpeechRecognition.name==="LocalRecognition" && window.__saigProgressInstalled')
    page.fill('#idea','下雨天骑手慢我们出餐很快的，帮我委婉跟他说抱歉，以后面和酱分装，下次送份面窝')
    with page.expect_response('**/1/refine',timeout=55000) as resp:
        page.click('#refine')
    result=resp.value.json()
    print(result,flush=True)
    page.wait_for_selector('#undo',timeout=4000)
    assert page.input_value('#draft')==result['draft']!=old
    page.wait_for_timeout(3700)
    if result['source']=='deepseek_1214':
        page.screenshot(path='screenshots/19-tactful-voice.png',full_page=True)
    page.click('#undo')
    assert old==page.input_value('#draft')
    for w in (1280,1120,960,390,320):
        page.set_viewport_size(dict(width=w,height=850))
        if w==390:page.click('.row[data-id="1"]')
        print(w,page.evaluate('''() => [...document.querySelectorAll('.workbench, .composer, .assistant, .action-group, .voice-actions, body')].map(el=>el.scrollWidth-el.clientWidth)'''),flush=True)
    page.set_viewport_size(dict(width=1440,height=960))
    page.click('#voice')
    page.get_by_text('录音中',exact=False).wait_for(timeout=5000)
    page.wait_for_timeout(4200)
    with page.expect_response('**/api/media/stt',timeout=65000) as stt:
        page.click('#voice')
    print(stt.value.status,stt.value.text()[:150])
    page.wait_for_function('document.querySelector("#idea").value.length>0',timeout=4000)
    print('voice:',page.input_value('#idea'))
    browser.close()
