import asyncio,time
from playwright.async_api import async_playwright
url='http://127.0.0.1:8004'
async def check(browser,w,h):
 p=await browser.new_page(viewport=dict(width=w,height=h))
 errors=[]; starts=[]; ends=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
 p.on('request',lambda r:starts.append(time.monotonic()) if r.url.endswith('/analyze-photo') else None)
 p.on('response',lambda r:ends.append(time.monotonic()) if r.url.endswith('/analyze-photo') else None)
 await p.goto(url)
 await p.wait_for_selector('#scene:visible')
 await p.wait_for_selector('#thumbs button:nth-child(10)')
 async def wait(i):
  await p.wait_for_function("i=>selected===i && !pendingVerify && document.querySelector('#match').dataset.match==='true' && document.querySelector('#scene').naturalWidth>0",arg=i,timeout=12000)
  assert await p.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll('#verify,#thumbs button,#panel,.screen')].every(el=>el.getBoundingClientRect().right<=innerWidth && el.scrollWidth<=el.clientWidth+1) && scene.src===current.overlay.src && current.contacts.length>0===(!comparison.hidden) && (!current.contacts.length || after.getContext('2d').getImageData(0,0,426,300).data.some(x=>x))""")
  print(w,i+1,await p.inner_text('#score'),await p.inner_text('#actual'),flush=True)
 for i in [0,2]:
  await p.locator('#thumbs button').nth(i).click()
  await wait(i)
  assert await p.evaluate('current.result.alert')==(i==0)
  await p.screenshot(path=f'screenshots/verify-{w}-{i+1}.png',full_page=True)
 await p.click('#autoVerify')
 await wait(3)
 await wait(4)
 delay=starts[-1]-ends[-2]
 assert delay>=2.78,delay
 await p.click('#autoVerify')
 n=len(starts)
 await asyncio.sleep(3)
 assert n==len(starts)
 await p.click('#prevVerify')
 await wait(3)
 await p.click('#nextVerify')
 await wait(4)
 for i in [1,5,6,7,8,9]:
  await p.locator('#thumbs button').nth(i).click()
  await wait(i)
 assert '10/10 · 视觉准确率 100%' in await p.inner_text('#score')
 await p.screenshot(path=f'screenshots/verify-{w}-complete.png',full_page=True)
 print(w,delay,errors,flush=True)
 assert not errors
async def main():
 async with async_playwright() as pw:
  browser=await pw.chromium.launch(channel='msedge')
  await asyncio.gather(check(browser,1440,900),check(browser,390,844))
  await browser.close()
asyncio.run(main())
