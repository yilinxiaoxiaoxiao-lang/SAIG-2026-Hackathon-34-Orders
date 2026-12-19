from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parents[1]/'.qa/deps'))
from playwright.sync_api import sync_playwright
sample=root/'demo_inputs/Midjourney_模拟指纹.webp'
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page(viewport={'width':1480,'height':1020},device_scale_factor=1)
    page.set_default_timeout(15000)
    page.on('pageerror',lambda error:print('JS error',error))
    page.goto('http://127.0.0.1:8025/')
    page.uncheck('#auto')
    page.set_input_files('#files',sample)
    page.wait_for_selector('.verdict')
    print(page.inner_text('.verdict'))
    assert 'Midjourney' in page.inner_text('.verdict')
    def shot(i):
        page.wait_for_timeout(1650)
        page.screenshot(path=root/f'screenshots/25-foolproof-tab{i}.png')
    shot(1)
    page.locator('nav button').nth(1).click()
    page.set_input_files('#original',sample)
    page.wait_for_selector('#readout h3')
    assert not page.locator('#writer details').evaluate('(el)=>el.open')
    assert page.input_value('[name=content_producer]')=='墨以文化创作中心'
    shot(2)
    with page.expect_download() as dl:
        page.click('button[form=writer]')
    assert dl.value.suggested_filename.endswith('.png')
    print(page.inner_text('#proof'))
    page.click('#verify')
    page.get_by_text('核验通过',exact=False).wait_for()
    print(page.inner_text('#proof'))
    for i in [1,2,0]:
        b=page.locator('#templates button').nth(i)
        b.click()
        assert page.input_value('#writer [name=model_name]')==b.get_attribute('data-model')
    page.click('#backAudit')
    page.set_input_files('#files',[dict(name=f'{i}.webp',mimeType='image/webp',buffer=sample.read_bytes()) for i in range(5)])
    page.wait_for_function("document.querySelector('#total').textContent==='5 / 5'",timeout=90000)
    page.click('#compare')
    assert page.locator('.verdict').count()==5
    print('5 WebP files PASS')
    browser.close()
