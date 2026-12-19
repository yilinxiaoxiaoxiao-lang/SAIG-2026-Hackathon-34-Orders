from playwright.sync_api import sync_playwright
from pathlib import Path
import json,time
base='http://127.0.0.1:8007'
pack=json.loads(Path('verify_pack/manifest.json').read_text('utf8'))
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 for w,h in [(1440,900),(390,844)]:
  page=b.new_page(viewport=dict(width=w,height=h))
  errors=[]; posts=[]; ends=[]; starts=[]
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
  def request(r):
   if r.url.endswith('/api/search'):posts.append(r.post_data_buffer)
   if r.resource_type=='fetch' and '/verify-pack/' in r.url:starts.append(time.monotonic())
  page.on('request',request)
  page.on('requestfinished',lambda r:ends.append(time.monotonic()) if r.url.endswith('/api/search') else None)
  page.add_init_script('''const orig=window.fetch; window.fetch=async (url,opts)=>{if(url==='/api/search'){const bytes=await opts.body.arrayBuffer();window.digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))).join(",")}return orig(url,opts)}''')
  page.goto(base)
  assert page.request.get(base+'/api/verify-pack/manifest.json').status==404
  def check(n):
   page.wait_for_function("""n=>document.querySelectorAll('#strip button')[n].getAttribute('aria-current')==='true' && document.querySelector('#verdict').innerText.includes('判定一致')""",arg=n,timeout=7000)
   import hashlib; assert page.evaluate('window.digest')==','.join(map(str,hashlib.sha256(Path('verify_pack',pack[n]['file']).read_bytes()).digest()))
   k=page.locator('.card').count()
   assert k==page.locator('.node').count() and (k>=2)==pack[n]['expected']
   assert page.eval_on_selector('#target','img=>img.src.startsWith("blob:") && img.naturalWidth>0')
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth && ['verify','strip','comparison'].every(id=>{let el=document.getElementById(id);return el.scrollWidth<=el.clientWidth})")
   print(w,n+1,page.inner_text('#actual'),page.inner_text('#accuracy'),flush=True)
  for n in [0,2]:
   page.locator('#strip button').nth(n).click()
   check(n)
   page.screenshot(path=f'screenshots/verify-{w}-{n+1}.png',full_page=True)
  page.click('#auto')
  for n in [3,4,5,6,7,8,9,0,1]:check(n)
  page.click('#auto')
  count=len(posts)
  page.wait_for_timeout(3050)
  delays=[a-b for a,b in zip(starts[3:],ends[2:])]
  print(w,delays,errors,flush=True)
  assert min(delays)>2.74 and len(posts)==count and not errors and '10/10 · 视觉准确率 100%' in page.inner_text('#accuracy')
  page.click('#prev');check(0)
  page.click('#next');check(1)
  page.screenshot(path=f'screenshots/verify-{w}-complete.png',full_page=True)
  page.close()
 b.close()
