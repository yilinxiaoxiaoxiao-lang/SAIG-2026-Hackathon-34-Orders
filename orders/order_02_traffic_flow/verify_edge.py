import asyncio,time
from playwright.async_api import async_playwright
url='http://127.0.0.1:8002'
async def test(browser,w,h):
 p=await browser.new_page(viewport=dict(width=w,height=h))
 errors=[]; events=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
 p.on('request',lambda r:events.append(('start',time.monotonic())) if r.url.endswith('/analyze') else None)
 p.on('response',lambda r:events.append((r.headers.get('x-engine'),time.monotonic())) if r.url.endswith('/analyze') else None)
 await p.goto(url)
 await p.wait_for_selector('#play:enabled')
 async def check(i,n):
  await p.wait_for_function("""([i,n])=>document.querySelector('#source').textContent.startsWith(i)&&document.querySelector('#accuracy').textContent.includes('已验 '+n+'/10 · 视觉准确率 100%') && document.querySelector('#verdict').textContent==='✓ 判定一致'""",arg=[f'{i:02}',n])
  info=await p.evaluate("""()=>[document.documentElement.scrollWidth,strip.scrollWidth-strip.clientWidth,measured.textContent,document.querySelector('#msg').textContent,Array.from(document.querySelectorAll('#strip img')).every(x=>x.naturalWidth>0),document.querySelector('#strip [aria-current=true] b').textContent]""")
  print(w,i,info,errors,flush=True)
  assert info[0]<=w and info[1]==0 and info[3:6]==['',True,'✓']
  assert events[-1][0]=='YOLOv8s'
  pixels=await p.evaluate("""()=>{const d=view.getContext('2d').getImageData(0,0,view.width,view.height).data,c=[0,0,0];for(let j=0;j<d.length;j+=4){const v=d[j]*65536+d[j+1]*256+d[j+2];if(v===0xff4949)c[0]++;if(v===0xff982e)c[1]++;if(v===0x22d3ee)c[2]++}return c}""")
  if i==1: assert min(pixels)>0,pixels
  if i==3: assert pixels[2]>0,pixels
  if i in (1,3,10):
   await p.locator('#verify').evaluate("e=>e.scrollIntoView({block:'start'})")
   await p.screenshot(path=f'screenshots/verify-{w}-{i}.png')
 await p.click('#strip button:nth-child(1)');await check(1,1)
 await p.click('#strip button:nth-child(3)');await check(3,2)
 await p.click('#back');await check(2,3)
 await p.click('#play');await check(3,3)
 for i in range(4,11):
  await check(i,i)
  gap=events[-2][1]-events[-3][1]
  print(w,'gap',gap,flush=True)
  assert gap>=2.79
 await p.click('#play')
 count=len(events);await p.wait_for_timeout(3100)
 assert count==len(events) and not errors,errors
 await p.click('#forward');await check(1,10)
 await p.close()
async def main():
 async with async_playwright() as pw:
  b=await pw.chromium.launch(channel='msedge')
  results=await asyncio.gather(test(b,1440,900),test(b,390,844),return_exceptions=True)
  await b.close()
  for r in results:
   if r: raise r
asyncio.run(main())

