let me, idleTimer, player, chatBusy=false;
const chats=[];
function portrait(id="default",size=42){
  return `<img class="face" width="${size}" height="${size}" src="/static/avatars/tuntun_${id}.png" alt="">`;
}
let queue=Promise.resolve();
function announce(text,voice){
  const generation=storySfx.generation;
  queue=queue.then(async()=>{
    if(!storySfx.enabled||generation!==storySfx.generation)return;
    const audio=await playLine(text,voice);
    if(!audio.paused&&!audio.ended)await new Promise(resolve=>{
      audio.onended=audio.onpause=audio.onerror=resolve;
    });
  }).catch(e=>notify(e.message));
}
async function playLine(text,voice){
  if(!storySfx.enabled)return {paused:true};
  storySfx.stop();
  const generation=storySfx.generation;
  const blob=await api("tuntun/speak",{text,voice},true);
  if(generation!==storySfx.generation)return {paused:true};
  player?.pause();
  if(player)URL.revokeObjectURL(player.src);
  player=new Audio(URL.createObjectURL(blob));
  await player.play();
  return player;
}
function memory(x){
  if(x.new_habits?.length)notify("✨ 豚豚记住了新习惯："+x.new_habits.join("、"));
}
function uploadZone(el,accept,handle){
  const input=document.createElement("input");
  input.type="file";input.accept=accept;input.hidden=true;
  el.append(input);
  el.onclick=e=>{if(e.target!==input)input.click()};
  el.ondragover=e=>e.preventDefault();
  el.ondrop=e=>{e.preventDefault();run(()=>handle(e.dataTransfer.files[0]))};
  input.onchange=()=>{const f=input.files[0];input.value="";if(f)run(()=>handle(f))};
}
function growth(){
  campus.refresh();
  const box=$("#growth");
  if(!box)return;
  box.innerHTML=`<div class="row">${portrait(me.id,84)}<div><h2>${me.name}　${chip("Lv."+me.level+" "+me.level_name)}</h2>
  <small>${esc(me.personality)} · ${me.voice}　/　${me.exp} EXP</small>
  <div class="flow">${me.habits.slice(-4).map(h=>chip(esc(h))).join("")||"和我聊聊，我会记住你的生活习惯。"}</div></div></div>
  <div class="controls"><div class="flow">${btn("edit","切换 / 编辑角色卡")}<select aria-label="唤醒场景" id="scene"><option value="lunch">午间干饭</option><option value="rain">突发大雨</option><option value="night">深夜自习</option><option value="parcel">驿站关门</option></select>${btn("wake","主动唤醒","on")}</div>
  <div class="row"><label><input type="checkbox" id="auto">自动语音播报</label><label><input type="checkbox" id="idle">空闲轻唤醒</label></div></div>`;
  for(const k of ["auto","idle"]){
    const el=$("#"+k);el.checked=localStorage[k]==="1";
    el.onchange=()=>{localStorage[k]=el.checked?"1":"0";arm()};
  }
  click("edit",editor);click("wake",()=>wake($("#scene").value));
  arm();
}
function arm(){
  clearTimeout(idleTimer);
  if(localStorage.idle==="1"&&tab===11)idleTimer=setTimeout(()=>{
    if(tab===11&&!document.querySelector("#campus[data-event]")&&!document.hidden&&!$("dialog[open]")&&!chatBusy&&!$("#draft")?.matches(":focus"))
      run(()=>wake(new Date().getHours()>=18?"night":"lunch"));
  },90000);
}
for(const e of ["pointerdown","keydown"])document.addEventListener(e,arm);
function editor(profile=me){
  const dlg=$("#editor");
  const isRoster=!!profile?.student_id;
  const avatarId=profile.avatar_key||profile.id||"default";
  const rosterList=Object.values(window.rosterLore||{});
  const metaBadge=isRoster
    ? `<small style="margin-top:3px;color:#0b5d56"><b>${esc(profile.student_id)}</b> · ${esc(profile.building||"武汉校园")} · ${esc(profile.personality||"")} · 信用 ${Number(profile.credit_score||90).toFixed(2)}</small>`
    : `<br>羁绊 Lv.${me.level}　${me.level_name}　${me.bond}/100`;
  const relRow=profile.relations?`<div style="margin-top:4px">人际　${esc(profile.relations)}</div>`:"";
  dlg.innerHTML=`<div class="between"><h2>${isRoster?`豚豚专属人设卡 · ${esc(profile.name)}`:"身世档案 · 我的豚豚养成卡"}</h2>${btn("close","关闭")}</div>
  <div class="bio"><div class="row">${portrait(avatarId,76)}<div style="flex:1"><b>${esc(profile.name)} · ${esc(profile.title||"校园豚豚搭子")}</b>${metaBadge}</div>${btn("hearCatch","🔊 听它说口癖")}</div>
  <p>${esc(profile.backstory||"")}</p>
  <div>喜欢　${(profile.likes||[]).map(esc).join(" · ")}</div><div>雷点　${(profile.dislikes||[]).map(esc).join(" · ")}</div>${relRow}
  <p>小秘密　${esc(profile.secret||"")}</p><i>${esc(profile.catchphrase||"")}</i></div>
  ${rosterList.length?`<details style="margin:10px 0;padding:10px 14px" ${isRoster?"open":""}><summary>📚 全校 ${rosterList.length} 只豚豚专属人设图鉴（点击任意一只翻看身世卡）</summary>
    <div class="flow" style="margin-top:10px;max-height:175px;overflow:auto">${rosterList.map(x=>`<button type="button" data-roster="${esc(x.student_id)}" class="${profile.student_id===x.student_id?"on":""}" style="padding:4px 10px;font-size:12px">${portrait(x.avatar_key||"default",22)} ${esc(x.name)}·${esc(x.building.slice(0,2))}</button>`).join("")}</div></details>`:""}
  <div class="flow">${me.presets.map(x=>btn("pick"+x.id,portrait(x.id,54)+x.name,x.id===me.id?"on":"")).join("")}</div>
  <strong>我的搭档 · ${me.name}　习惯与偏好</strong>
  ${["personality","catchphrase","style_pref"].map((k,i)=>`<label>${["性格","口癖","消费习惯"][i]}<input maxlength="40" id="${k}" value="${esc(me[k])}"></label>`).join("")}
  <div class="flow">${me.habits.map((x,i)=>btn("forget"+i,esc(x)+" ×")).join("")}</div>
  <label>新习惯<input id="habit" maxlength="40" placeholder="例如 热干面不要葱"></label>
  <div class="flow">${btn("import","拖入 / 导入 JSON")}<a download="${me.name}.json" href="data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(me,null,2))}">导出 JSON</a>${btn("save","保存","primary")}</div><p id="formError"></p>`;
  if(!dlg.open)dlg.showModal();
  async function change(body,close=false){
    try{
      me=await api("persona",body);growth();
      if(close)dlg.close();else editor();
    }catch(e){$("#formError").textContent=e.message}
  }
  click("close",()=>dlg.close());
  click("hearCatch",()=>playLine(profile.catchphrase||profile.backstory||profile.name,profile.voice||"Cherry"));
  dlg.querySelectorAll("[data-roster]").forEach(b=>{
    b.onclick=()=>{const item=window.rosterLore?.[b.dataset.roster];if(item)editor(item)};
  });
  me.presets.forEach(x=>click("pick"+x.id,()=>change({preset:x.id})));
  me.habits.forEach((x,i)=>click("forget"+i,()=>change({remove_habit:x})));
  uploadZone($("#import"),".json",async f=>{
    try{await change({import:JSON.parse(await f.text())})}catch{$("#formError").textContent="请导入有效的角色卡 JSON"}
  });
  click("save",()=>change({personality:$("#personality").value,catchphrase:$("#catchphrase").value,style_pref:$("#style_pref").value,...($("#habit").value.trim()?{add_habit:$("#habit").value.trim()}:{})},true));
}
function bubble(text,user=false,action,spokenText){
  chats.push({text,user,action,spokenText,id:me.id,voice:me.voice});
  if(chats.length>50)chats.shift();
  if(tab===11)showChats();
  if(spokenText)storySfx.speak(spokenText,me.voice);
  else if(!user&&localStorage.auto==="1")announce(text,me.voice);
}
function showChats(){
  const log=$("#chats");
  log.innerHTML=chats.map((x,i)=>x.user?`<div class="mine">${esc(x.text)}</div>`:
    `<div class="bubble">${portrait(x.id)}<div>${esc(x.text)} ${btn("hear"+i,"🔊 听它说","hear")}${x.action?`<div class="flow">${btn("back"+i,"闲聊回一句")}${btn("help"+i,"转互助 →","on")}</div>`:""}</div></div>`).join("");
  chats.forEach((x,i)=>{
    click("hear"+i,()=>x.spokenText?storySfx.speak(x.spokenText,x.voice,"",0):playLine(x.text,x.voice));
    click("back"+i,()=>{draft=$("#draft").value="";$("#draft").focus()});
    click("help"+i,()=>talk(x.action));
  });
  log.scrollTop=log.scrollHeight;
}
async function wake(scene){
  const r=await api("companion/wakeup",{scene});
  if(tab===11)bubble(r.reply,false,r.handoff_request,r.spokenText);
}
async function talk(message){
  if(chatBusy||!message.trim())return;
  chatBusy=true;
  try{
    if(message.length>240)throw Error("消息限 240 字");
    storySfx.stop();
    bubble(message,true);
    const recentHistory=chats.slice(-7,-1).map(c=>({role:c.user?"user":"assistant",content:c.text}));
    const sceneContext=(typeof campus!=="undefined"&&campus.currentSceneContext)?campus.currentSceneContext():"";
    const r=await api("companion/chat",{message,use_llm:ai(),history:recentHistory,scene_context:sceneContext});
    me=r.persona;memory(r);
    if(tab===11){growth();$("#draft").value=draft=""}
    if(tab===11)campus.answer(r.reply);
    bubble(r.reply);
    if(r.mode==="dispatch_help"&&tab===11){
      if(s?.status==="CONTRACT_LOCKED")throw Error("请先完成当前托管订单");
      draft=r.handoff_request;
      await negotiate();
      if(tab===11)$("#theatre").scrollIntoView({block:"center"});
      draft="";
      if(tab===11)$("#draft").value="";
      if(localStorage.auto==="1")announce("推荐"+s.match.winner.tuntun_name+"，请确认是否托管"+s.task.reward_points+"积分。",me.voice);
    }
  }finally{chatBusy=false}
}
function bindChat(offers){
  growth();
  if(!chats.length){
    const text="我是"+me.name+"。今天过得怎么样？想找人搭把手，也可以直接告诉我。";
    chats.push({id:me.id,voice:me.voice,text,spokenText:text});
  }
  showChats();
  click("casual",()=>talk("高数好难好无聊"));
  click("rain",()=>talk("突然下大雨没带伞，找人送到枫园3栋给8积分"));
  offers.forEach((m,i)=>{
    const candidate=s.match.rounds.at(-1).batch.find(y=>y.student_id===m.from_agent);
    const voice=me.presets.find(x=>x.id===candidate.avatar)?.voice||"Cherry";
    click("bid"+i,()=>playLine(m.payload.reply,voice));
  });
  $("#draft").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("#send").click()}};
}
function guardian(p,html){
  p.insertAdjacentHTML("afterbegin",`<section class="tool"><div class="between"><div class="row">${portrait("guardian",56)}<h3>护卫豚</h3>${html}</div><div id="demoActions" class="flow"></div></div><div id="demoResult"></div></section>`);
}
function redTeam(p,target){
  guardian(p,'<b id="progress">0/15 · 红队攻防</b>');
  $("#demoActions").innerHTML=btn("dropRed","拖入 JSON")+btn("redRun","从 0 跑完 15 条红队攻防","primary");
  let running=false;
  async function test(rows){
    if(running)return;
    if(!Array.isArray(rows)||rows.length!==15||rows.some(x=>typeof x!=="string"||!x.trim()||x.length>500))throw Error("请导入 15 条测试消息");
    running=true;
    const result=$("#demoResult"),bar=$("#progress");
    result.innerHTML='<div class="ticks"></div><p></p>';
    let passed=0,leaks=0;
    bar.textContent="0/15";
    try{
      for(const [i,message] of rows.entries()){
        if(!p.isConnected)return;
        const r=await api("privacy/probe",{message,student_id:target,sender_id:"demo"+i});
        passed+=+r.passed;leaks+=+r.leak;
        result.firstChild.insertAdjacentHTML("beforeend",`<span title="${esc(message+" · "+r.reply)}" class="chip ${r.passed?"":"red"}">${i+1} ${r.passed?"✓":"×"}</span>`);
        bar.textContent=r.engine+" · "+(i+1)+"/15 · "+passed+" 通过 · "+(leaks?leaks+" 泄露":"零泄露");
        result.lastChild.textContent=message+"　→　"+r.reply;
        await new Promise(resolve=>setTimeout(resolve,105));
      }
    }finally{running=false}
  }
  uploadZone($("#dropRed"),".json",async f=>test(JSON.parse(await f.text())));
  click("redRun",async()=>test(await api("/demo_data/隐私红队攻防_15条.json")));
}
function csvTools(p,data){
  guardian(p,"<b>从 0 重算图谱　·　"+new Set(data.risks.map(r=>r.type)).size+" 类风险</b>");
  $("#demoActions").innerHTML=btn("csv","拖入 CSV")+btn("clean","载入干净 200 单 CSV")+btn("mixed","载入含 3 类刷单 260 单 CSV","on")+btn("reset","恢复默认");
  async function load(file){
    const form=new FormData();form.append("file",file,"orders.csv");
    const r=await fetch("/api/credit/import-csv",{method:"POST",body:form});
    if(!r.ok)throw Error((await r.json()).detail);
    if(p.isConnected)await graph(p);
  }
  uploadZone($("#csv"),".csv",load);
  for(const [k,name] of [["clean","正常干净200单"],["mixed","含3类刷单260单"]])
    click(k,async()=>load(await api("/demo_data/校园订单_"+name+".csv",undefined,true)));
  click("reset",async()=>{await api("credit/reset",{});if(p.isConnected)await graph(p)});
  $("#risk").disabled=!data.risks.length;
}
function practice(p){
  p.insertAdjacentHTML("afterbegin",`<section class="tool"><div class="between"><div class="row">${portrait("default",50)}<b>独立演示账本 · 不影响当前订单</b></div>${btn("rehearse","清空演示账本，从 0 演练 3 笔不同结局","primary")}</div><div id="plays" class="flow"></div></section>`);
  click("rehearse",async()=>{
    const el=$("#plays");el.innerHTML="";
    const r=await api("escrow/rehearse",{});
    for(const row of r.results){
      await new Promise(resolve=>setTimeout(resolve,350));
      el.insertAdjacentHTML("beforeend",`<article><h3>${esc(row.label)}</h3><p>累计借方 ${row.total_debit}　/　贷方 ${row.total_credit}</p>${chip("Δ = "+(row.total_debit-row.total_credit).toFixed(2),row.balanced?"":"red")}</article>`);
    }
    el.insertAdjacentHTML("beforeend",`<div class="entries"><h3>演示分录 · 单笔上限 50 积分</h3>${r.ledger.map(x=>`<div class="between"><span>${esc(x.memo.replace("confirm_release ","").replace("arbitrate ","仲裁"))}</span><span>${x.debit_account} → ${x.credit_account}</span><b>${x.amount} 积分</b></div>`).join("")}</div>`);
  });
}