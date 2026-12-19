import sys
sys.path.insert(0,"../../.qa/deps")
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge",headless=True)
    page=browser.new_page(viewport={"width":1540,"height":1000})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("http://127.0.0.1:8026/")
    page.wait_for_selector("#presets button")
    assert page.locator("#tabs button").count()==5
    for b in page.locator("#presets button").all():
        b.click()
        print(page.locator("#title").inner_text(),page.locator("#total").inner_text())
        for i,tab in enumerate(page.locator("#tabs button").all()):
            tab.click()
            if i!=0:
                page.wait_for_function("document.querySelector('#preview').naturalWidth>0")
                assert page.locator('#preview').is_visible()
            else:assert page.locator("canvas").is_visible()
    page.locator("#tabs button").first.click()
    page.screenshot(path="screenshots/venue_B_workbench.png")
    page.locator("#presets button").first.click()
    page.wait_for_load_state("networkidle")
    page.screenshot(path="screenshots/venue_A_workbench.png")
    print(errors)
    assert not errors
    browser.close()
