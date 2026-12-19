const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
 const p=await browser.newPage({viewport:{width:1440,height:960}});
 p.on('pageerror',e=>console.log(e.message));p.on('console',m=>{if(m.type()==='error')console.log(m.text())})
 await p.goto('http://127.0.0.1:8024/',{waitUntil:'networkidle'});
 await p.screenshot({path:'evidence/desk.png'});
 for(const t of ['多渠道文案','活动海报','报名与签到','自动提醒','一页复盘','策划案总览']){
 await p.getByRole('button',{name:t,exact:true}).click({timeout:2000});await p.waitForTimeout(170);console.log(t,(await p.locator('#view').innerText()).slice(0,36))}
 await p.setViewportSize({width:390,height:844});await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:'evidence/mobile.png'});console.log(await p.evaluate(()=>document.documentElement.scrollWidth))
 if(await p.evaluate(()=>document.documentElement.scrollWidth)>390)throw Error("mobile overflow")
 const demo='/api/events/demo-lihuangpi-printmaking'
 const sample=await (await p.request.get('http://127.0.0.1:8024'+demo)).json()
 await p.route('**/api/events',route=>route.fulfill({json:[sample,{id:'fixture',theme:'测试切换'}]}))
 await p.route('**/api/events/fixture',route=>route.fulfill({json:{...sample,id:'fixture',theme:'测试切换',recap:null}}))
 await p.route('**/api/events/fixture/*',route=>route.continue({url:route.request().url().replace('/fixture/', '/demo-lihuangpi-printmaking/')}))
 await p.reload({waitUntil:'networkidle'})
 await p.getByRole('button',{name:'一页复盘',exact:true}).click()
 await p.locator('#shelf button').last().click()
 await p.getByText('等待生成',{exact:true}).waitFor({timeout:3000})
 await p.locator('#shelf button').first().click()
 await p.getByText('活动回顾',{exact:true}).waitFor({timeout:3000})
 console.log('gallery switch PASS')
 }finally{await browser.close()}
})()
