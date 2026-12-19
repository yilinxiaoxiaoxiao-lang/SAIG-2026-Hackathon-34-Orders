const {chromium}=require(process.env.PLAYWRIGHT_PATH || 'playwright'), assert=require('node:assert/strict');
(async()=>{
const browser=await chromium.launch({channel:'chrome',headless:true});
const p=await browser.newPage({viewport:{width:1440,height:900}});
p.setDefaultTimeout(5500);
const errors=[];p.on('pageerror',e=>errors.push(e.message));
const base='http://127.0.0.1:8011/', L=x=>p.locator(x), click=x=>L(x).click(),
nav=async n=>{await click('nav a[href="#'+n+'"]');await p.waitForURL(base+'?tab='+n)},
wait=x=>L(x).first().waitFor(), txt=t=>p.getByText(t).first().waitFor();
async function shot(n,name,target){
 await p.mouse.move(5,5);
 if(target)await L(target).evaluate(e=>e.scrollIntoView({block:'start'}));else await p.evaluate(()=>scrollTo(0,0));
 await p.evaluate(()=>document.fonts.ready);
 await p.waitForTimeout(150);
 await p.screenshot({path:'deliverables/order_'+n+'/screenshots/'+name+'.png',animations:'disabled'});
 console.log(n,name);
}
async function pick(id){
 await click('[data-id="'+id+'"]');await wait('#proof:has-text("'+id+'")');
 console.log(await L('#proof').innerText());
}
async function tone(i){
 await click('#tone'+i);
 await Promise.all([p.waitForResponse(r=>r.url().endsWith('/restyle')),click('#make')]);
 await wait('#make:enabled');
 await L('#card').evaluate(async e=>{await e.decode();if(e.naturalWidth!==750||e.naturalHeight!==1100)throw Error('PNG')});
}
try{
if(process.argv[2]==='portal'){
 await p.setViewportSize({width:1440,height:900});
 await p.goto('http://127.0.0.1:8000/');
 await click('.cat-pill:has-text("T02")');
 assert.equal(await L('.card').count(),6);
 for(let i=11;i<=16;i++){
 const card=L('.card').nth(i-11);
 assert.equal(await card.locator('a.btn.primary').getAttribute('href'),base+'?tab='+i);
 assert.match(await card.innerText(),/截图 5\/5/);
 }
 console.log(await L('#grid').boundingBox(),await L('#onlineCount').innerText());
 assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth <= innerWidth &&
    [...document.querySelectorAll(".card")].every(el=>el.getBoundingClientRect().bottom <= innerHeight)));
 await p.screenshot({path:'screenshots/portal-t02-6cards.png'});
 for(let i=11;i<=16;i++){
   const [demo]=await Promise.all([p.waitForEvent("popup"),L(".card").nth(i-11).locator("a.btn.primary").click()]);
   await demo.locator('nav .on[href="#'+i+'"]').waitFor();
   assert.equal(demo.url(),base+'?tab='+i);
   await demo.close();
 }
 console.log("6/6 portal links passed");
 return;
}
for(let i=11;i<=16;i++){
 await p.goto(base+'?tab='+i);await wait('nav .on[href="#'+i+'"]');
}
await p.goto(base+'#14');await wait('#proof .score');await p.waitForURL(base+'?tab=14');
assert.match(await L('#aside').innerText(),/240 笔/);
await pick('STU_018');await shot(14,'01_校园关系全图');
await click('#risk');await txt(/互刷环/);await shot(14,'02_风险团伙');
await click('#all');await pick('STU_024');assert.equal(await L('#proof .red.panel').count(),3);await shot(14,'03_风铃豚三类证据');
await pick('STU_013');await shot(14,'04_可可豚履约评分');
await nav(16);await wait('#card');await L('#card').evaluate(e=>e.decode());await shot(16,'01_三种日记语气');
await nav(12);await wait('#policy p');await L('#msg').fill('你好，可以在食堂门口交接吗？');await txt('输出二次扫描通过');await shot(12,'01_守护策略');
await click('#probe0');await txt(/PHONE_TOKEN/);await shot(12,'02_手机号脱敏');
await click('#probe1');await wait('#output:has-text("辅导员")');await shot(12,'03_冒充辅导员');
await click('#probe2');await txt('频控触发');await shot(12,'04_高频拦截');
await click('details summary');await txt(/15\/15/);await shot(12,'05_隐私红线验收','details');
await nav(11);await shot(11,'01_发起与语音');
await click('#send');await wait('#yes');assert.equal(await L('.bid').count(),3);await shot(11,'02_任务与三方报价');
await nav(15);await wait('#candidates section');await shot(15,'01_顺路前三名');
await L('#candidates section').first().click();await shot(15,'02_四维得分贡献');
await click('#page > .between summary');
console.log(await L('#candidates h2').allInnerTexts());
for(const [i,key] of [[0,'Home'],[1,'Home'],[2,'End']])await Promise.all([p.waitForResponse(r=>r.url().endsWith('/recommend')),L('input[type=range]').nth(i).press(key)]);
console.log(await L('#candidates h2').allInnerTexts());await shot(15,'03_调整权重重排');
await nav(11);await click('#yes');await wait('#release');await nav(11);await txt('积分托管中');await shot(11,'03_主人确认冻结');
await nav(13);await wait('#release');await shot(13,'01_冻结与守恒');
await click('#limits summary');await txt(/超出今日累计/);await shot(13,'02_双限额拦截');
await click('#release');await txt(/已放款/);await shot(13,'03_确认放款');
await nav(11);await txt(/双方互评已记录/);await shot(11,'04_履约与互评');
await click('#protocol summary');await wait('#protocol pre');await shot(11,'05_A2A协议','#protocol');
await nav(14);await wait('#proof .score');console.log(await L('#proof').innerText());await txt(/241 笔/);await shot(14,'05_新单复算');
await nav(16);
for(let i=0;i<3;i++){await tone(i);await shot(16,['02_治愈手账','03_校园微报','04_暖心明信片'][i]);}
await tone(0);
const [res]=await Promise.all([p.waitForResponse(r=>r.url().endsWith('/speak'),{timeout:30000}),click('#listen')]);
console.log(res.status(),res.headers()['x-tts-cache']);await p.waitForFunction(()=>document.querySelector('audio').currentTime>0.4);
await shot(16,'05_百炼朗读与水印','footer');
await nav(11);await click('#ex1');await click('#send');await wait('#yes');await nav(15);await wait('#candidates section');await shot(15,'04_樱园傍晚取件');
await click('#stats summary');await txt(/10\/10/);await shot(15,'05_十项成交统计','#stats');
await nav(11);await click('#yes');await click('#split');await txt(/已仲裁/);await shot(13,'04_对半仲裁');
await click('#entries summary');await shot(13,'05_复式借贷流水','#entries');
assert.deepEqual(errors,[]);
}catch(e){console.error(errors,await L('body').innerText().then(t=>t.slice(-650)));throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

