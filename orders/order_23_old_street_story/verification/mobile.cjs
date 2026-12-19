const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
 const p=await browser.newPage({viewport:{width:1280,height:860},hasTouch:true});
 const base='http://127.0.0.1:8023';
 p.setDefaultTimeout(9000);
 p.on('pageerror',e=>console.error(e));
 const width=async()=>{const w=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);console.log(p.url(),w);assert(w[0]<=w[1])};
 await p.goto(base+'/mobile');
 await p.waitForSelector('#quick button');
 await p.waitForFunction(()=>document.querySelector('#featured').naturalWidth>0);
 await p.screenshot({path:'screenshots/23-mobile-frame.png'});
 await p.click('#expand');await p.click('#collapse');
 await p.setViewportSize({width:390,height:844});
 await width();
 await p.screenshot({path:'screenshots/23-mobile-390.png'});
 await p.tap('#strip button:nth-child(2)');await p.tap('#enlarge');await p.tap('#light button');
 await p.tap('#catalog');assert.equal(await p.locator('.station').count(),10);await p.tap('.station:nth-child(3)');
 await p.tap('[data-view=art]');await p.tap('[data-view=map]');
 await p.waitForSelector('.pin');
 await p.waitForFunction(()=>document.querySelector('.tiles').style.opacity==='1',null,{timeout:12000}).catch(()=>console.log('Tile fallback',p.url()));
 console.log(await p.innerText('#mapNote'));
 await p.screenshot({path:'.qa/mobile-map.png'});
 for(const pin of await p.locator('.pin').all()){
  await pin.tap();assert.equal(await pin.getAttribute('aria-current'),'true');
 }
 await p.tap('.pin[data-id=bagong]');await width();
 const text=await p.innerText('#quick');
 await p.tap('#quick button:first-child');
 await p.waitForSelector('.response:nth-of-type(2)',{timeout:30000});
 assert.notEqual(await p.innerText('#quick'),text);
 console.log(await p.locator('.response').last().innerText());
 await p.locator('.cite').last().tap();await p.waitForSelector('#sources[open]');await p.tap('#close');
 await p.tap('[data-view=photo]');
 const voice=p.waitForResponse(r=>r.url().endsWith('/api/tts'),{timeout:25000});
 await p.tap('#play');const audio=await voice;console.log('TTS',audio.status(),audio.headers()['x-tts-engine']);
 await p.waitForSelector('.voicePause:visible');await p.tap('.voicePause');await p.tap('#play');
 await p.tap('[data-lang=en]');await width();
 await p.tap('#speed');assert.equal(await p.innerText('#speed'),'1.25×');
 await p.goto(base);await p.waitForSelector('#quick button');await width();
 await p.screenshot({path:'.qa/mobile-home.png'});
 console.log('PASS');
 }finally{await browser.close()}
})()
