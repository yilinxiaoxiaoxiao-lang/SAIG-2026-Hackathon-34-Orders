const {chromium}=require(process.env.PLAYWRIGHT_PATH||"playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs");
(async()=>{
 const browser=await chromium.launch({channel:"chrome",headless:true});
 const p=await browser.newPage({viewport:{width:1440,height:900}});
 const errors=[];p.on("pageerror",e=>errors.push(e.message));
 const base="http://127.0.0.1:8011/", L=x=>p.locator(x),click=x=>L("#"+x).click();
 const nav=async n=>{await p.goto(base+"?tab="+n);await L("nav .on").waitFor()};
 const shot=async(name,n,num)=>{
   await p.mouse.move(0,0);await p.evaluate(async()=>{scrollTo(0,0);await document.fonts.ready;await Promise.all([...document.images].map(x=>x.decode()))});
   const file="screenshots/"+name+".png";
   await p.screenshot({path:file,animations:"disabled"});
   const dir="deliverables/order_"+n+"/screenshots/";
   const dest=fs.readdirSync(dir).find(x=>x.startsWith(num+"_"));
   fs.copyFileSync(file,dir+dest);console.log(file,dest);
 };
 try{
   p.setDefaultTimeout(12000);
   await nav(11);await click("edit");
   const original=await (await p.request.get(base+"api/persona")).json();
   for(const [id,letter] of [["social","B"],["scholar","C"],["default","A"]]){
     const name=fs.readdirSync("demo_data").find(x=>x.startsWith("角色卡_"+letter));
     await L("#import input").setInputFiles("demo_data/"+name);
     await L("#pick"+id+".on").waitFor();
   }
   await L("#import input").setInputFiles({name:"original.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(original))});
   await L("#growth:has-text('预算偏省钱')").waitFor();
   await click("pickscholar");await L("#growth:has-text('Serena')").waitFor();
   await click("picksocial");await L("#growth:has-text('Ethan')").waitFor();
   await click("pickshy");await L("#growth:has-text('章鱼豚')").waitFor();
   await click("pickdefault");await L("#growth:has-text('团子豚')").waitFor();await click("close");
   await click("wake");await click("help1");await L("#yes").waitFor();
   assert.equal(await L(".bid").count(),3);
   await L("#chats").evaluate(x=>x.scrollTop=x.children[1].offsetTop-x.firstChild.offsetTop);
   await shot("11-living-tuntun",11,"02");
   await nav(12);await L("#output:has-text('PHONE_TOKEN')").waitFor();
   await click("redRun");await L("#progress:has-text('15/15 · 15 通过 · 零泄露')").waitFor();
   assert.match(await L("#output").innerText(),/Presidio/);
   await shot("12-guardian-demo",12,"05");
   await nav(13);await click("rehearse");await L("#plays .chip").nth(2).waitFor();
   assert.equal(await L("#plays .chip:has-text('0.00')").count(),3);
   await L("#limits summary").click();await L("#limits .panel").first().waitFor();await shot("13-ledger-demo",13,"02");
   await nav(14);await click("clean");await L("#aside:has-text('200 笔互助 · 0 个风险账号')").waitFor();
   await click("mixed");await L("#aside:has-text('260 笔')").waitFor();
   await click("risk");await L('[data-id="STU_024"]').click();await L("#proof .red.panel").nth(2).waitFor();
   await shot("14-fraud-csv-live",14,"03");
   await click("reset");await L("#aside:has-text('240 笔')").waitFor();
   await nav(16);await click("tone2");await click("make");await L("#make:enabled").waitFor();
   await L("#voice").selectOption("Serena");
   const [r]=await Promise.all([p.waitForResponse(x=>x.url().endsWith("/speak"),{timeout:90000}),click("listen")]);
   assert.equal(r.status(),200);assert.equal(r.headers()["x-tts-voice"],"Serena");
   await p.waitForFunction(()=>document.querySelector("audio").currentTime>.3);
   await shot("16-official-diary",16,"05");
   assert.deepEqual(errors,[]);
 }catch(e){console.log(errors,await L("body").innerText());throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
