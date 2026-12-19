const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const base=process.env.CARE_URL;
assert.match(base,/^http:\/\/127\.0\.0\.1:\d+$/);
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
   const errors=[];
   async function page(mobile=false){
     const p=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1512,height:1260}});
     p.setDefaultTimeout(6000);
     p.on('pageerror',e=>{console.error(e);errors.push(e.message)});
     return p;
   }
   const k=await page(),p=await page(),api=k.request;
   const get=async path=>(await api.get(base+'/api/'+path)).json();
   assert.deepEqual(await get('queue'),{waiting_orders:0,est_minutes:2});
   for(const data of [{table_no:'07号桌',request:'最高'},{table_no:'<07>',request:'要温水'}])
     assert.equal((await api.post(base+'/api/service-call',{data})).status(),422);
   await k.addInitScript(()=>localStorage.setItem('txj.kitchenAudio','off'));
   await k.goto(base+'/kitchen');
   await p.goto(base+'/?table=07');
   await p.uncheck('#autoVoice');
   await p.waitForSelector('[data-dish]');
   await p.getByText(/前面还有 0 单/).waitFor();
   for(const i of [0,1,2,3,4])await p.click('[data-pref="'+i+'"]');
   for(const text of ['含鱼籽','含芝麻酱','微辣','含少量米酒酒精'])await p.locator('.careWarn').filter({hasText:text}).first().waitFor();
   await p.click('[data-pref="3"]');
   async function pick(page,mobile){
     await page.locator(mobile?'.dish-card':'article.dish').filter({hasText:'芝麻热干面'}).locator('.chooseSpec').click();
     assert.deepEqual(await page.locator('.chips [aria-pressed=true]').allTextContents(),['免辣','不要葱花','不要香菜']);
     for(const label of ['少麻酱','卤蛋'])await page.locator('.chips button').filter({hasText:label}).click();
     await page.fill('#itemNote','蛋切半');
     await page.click('#pick');
   }
   await pick(p,false);
   await p.click('[data-mode="打包"]');
   assert(await p.isChecked('[data-pack]'));
   await p.fill('.cartNote','另放筷子');
   assert.equal(await p.locator('[data-drink]').count(),1);
   assert(!/酒/.test(await p.innerText('.carePair')));
   await p.click('[data-pref="4"]');
   assert.equal(await p.locator('[data-drink]').count(),2);
   await p.evaluate(()=>window.scrollTo(0,0));
   await p.waitForTimeout(450);
   await p.screenshot({path:'screenshots/17-care-details.png'});
   await p.click('[data-drink="9"]');
   assert.equal(await p.locator('.carePair').count(),0);
   const response=p.waitForResponse(base+'/api/orders');
   await p.click('[data-submit]');
   const order=await (await response).json();
   assert.equal(order.note,'另放筷子,打包面酱分装');
   assert.equal(order.total_cents,1550);
   await k.getByText(/打包面酱分装/).waitFor();
   await p.click('#panel [data-call="2"]');
   await p.getByText(/已通知店员/).waitFor();
   await k.getByText(/07号桌 需要：醋和蒜水/).waitFor();
   const calls=(await get('service-calls')).calls;
   assert.equal(calls[0].request,'要醋与蒜水');
   await k.setViewportSize({width:1440,height:900});
   await k.locator('#toast').waitFor({state:'hidden'});
   await k.screenshot({path:'screenshots/17-kitchen-call.png'});
   await k.click('[data-done]');
   await k.locator('.callRow').waitFor({state:'detached'});
   assert.deepEqual((await get('service-calls')).calls,[]);
   await p.reload();
   await p.waitForSelector('[data-dish]');
   await p.click('[data-repeat]');
   assert.equal(await p.inputValue('.cartNote'),'另放筷子');
   assert.equal(await p.locator('.cartItem').count(),2);
   assert.match(await p.innerText('.cartItem'),/少麻酱.*免辣.*卤蛋.*蛋切半/);
   assert.equal(await p.getAttribute('[data-pref="0"]','aria-pressed'),'true');
   await k.click('[data-progress]');
   await k.waitForSelector('.ticket.accepted');
   assert.equal((await get('queue')).waiting_orders,1);
   console.log('PASS desktop, kitchen, service calls, packing and repeat');
   for(const offline of [true,false]){
     const m=await page(true);
     if(offline)await m.context().setOffline(true);
     await m.goto(offline?require('node:url').pathToFileURL(require('node:path').resolve('mobile_order.html')).href:base+'/mobile?table=07');
     for(const i of [0,1,4])await m.click('[data-pref="'+i+'"]');
     await pick(m,true);
     await m.click('#checkoutBtn');
     await m.click('.mode-btn:last-child');
     assert(await m.isChecked('[data-pack]'));
     assert.equal(await m.locator('[data-drink]').count(),1);
     await m.uncheck('[data-pack]');
     await m.fill('#noteInput','带筷子');
     await m.click('[data-drink]');
     assert(!await m.isChecked('[data-pack]'));
     await m.click('#sheetBody .cart-submit');
     await m.waitForSelector('.receipt-code');
     assert(!/打包面酱分装/.test(await m.innerText('#sheetBody')));
     await m.click('[data-call="0"]');
     await m.getByText(offline?/未通知店员/:/已通知店员/).waitFor();
     await m.reload();
     await m.click('[data-repeat]');
     await m.click('#checkoutBtn');
     assert.equal(await m.inputValue('#noteInput'),'带筷子');
     assert.match(await m.innerText('#sheetBody'),/蛋切半/);
     assert(!await m.isChecked('[data-pack]'));
     await m.close();
     console.log('PASS mobile offline='+offline);
   }
   assert.deepEqual(await get('queue'),{waiting_orders:2,est_minutes:4});
   await p.getByText(/前面还有 2 单 · 预计约 4 分钟出餐/).waitFor({timeout:10500});
   await k.click('[data-progress="'+order.id+'"]');
   await k.waitForSelector('.ticket.ready');
   assert.equal((await get('queue')).waiting_orders,1);
   assert.deepEqual(errors,[]);
   console.log('Care ALL PASS');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

