const signupKey='moyi_event_signup'
let filterMode=0, snapshot='', requestNo=0
function rosterPanel(){
 return heading('报名与签到',link('/signup/'+e.id,'打开独立报名页 ↗'))+
 `<div id="counts"></div>
 <div class="rosterLayout">
 <details open class="card fast"><summary>📝 活动报名</summary>
 <small>本页直填，提交秒进名单</small>
 <form id="fastForm">
 <label>姓名<input required name="name" maxlength="30" placeholder="主报名人姓名"></label>
 <label>手机号码<input required type="tel" name="phone" pattern="1[3-9][0-9]{9}" maxlength="11" placeholder="11 位手机号码"></label>
 <label>同行人数（不含本人）<input required type="number" name="companions" min="0" value="0"></label>
 <label>备注（选填）<textarea name="notes" maxlength="300" rows="2"></textarea></label>
 <label><input type="checkbox" required name="consent" autocomplete="off"> 已获本人授权，信息仅用于本场文化活动的签到核验与行前通知，活动结束后脱敏销毁。</label>
 <button class="primary" disabled>一键提交报名</button></form><p id="closed"></p></details>
 <section class="card directory">
 <div id="modes"></div>
 <div class="row lookup"><input type="search" aria-label="搜索名单" placeholder="搜索姓名、手机号或凭证号">
 <div class="actions">${link(base+'/export/registrations.csv','报名表 CSV',true)}${link(base+'/export/checkins.csv','签到表 CSV',true)}</div></div>
 <div id="people"></div><small>名单按报名单计数，签到按整组计入同行人员。CSV 已脱敏。</small>
 </section></div>`
}
function drawPeople(){
 const q=$('.lookup input').value.trim().replace(/^#/,'').toLowerCase()
 const html=rows.map((x,j)=>{
  if(filterMode && Boolean(x.checked_in)!==(filterMode===2))return ''
  if(![x.name,x.phone,x.id].some(v=>String(v).toLowerCase().includes(q)))return ''
  const done=x.checked_in
  return `<article class="person">
   <div><b>${esc(x.name)}</b> <small>凭证 #${x.id}</small>
   <div>${esc(x.phone)}　同行 ${x.companions} 人</div>${x.notes?'<small>'+esc(x.notes)+'</small>':''}</div>
   <div><span class="badge ${done?'green':''}">${done?'已签到':'待签到'}</span>
   <small>${esc(x.checked_in_at?.replace('T',' '))}</small>
   <div>${x.rating?x.rating+' 分 · '+esc(x.feedback):'暂无评分'}</div></div>
   <div class="actions">${button(done?'撤销签到':'✅ 核验签到','toggleArrival(this,'+x.id+')',done?'mini':'primary mini',e.contacts_purged)}
   ${button('反馈','edit('+j+')','mini',e.contacts_purged)}</div></article>`
 }).join('')
 $('#people').innerHTML=html||'<p>暂无符合条件的报名记录</p>'
}
function drawModes(){
 const done=rows.filter(x=>x.checked_in).length
 $('#modes').innerHTML=['📋 报名名单（全部 '+rows.length+'）','⏳ 待签到（'+(rows.length-done)+'）','✅ 签到名单（已到场 '+done+'）']
 .map((t,i)=>button(t,'switchMode('+i+')',filterMode===i?'primary':'')).join('')
 drawPeople()
}
function switchMode(i){filterMode=i;drawModes()}
function applyRoster(data){
 const signature=JSON.stringify(data)
 if(snapshot===signature)return
 snapshot=signature
 rows=data.registrations.reverse()
 e.remaining=data.remaining
 const n=e.capacity-e.remaining,arr=rows.reduce((a,x)=>a+x.checked_in*(1+x.companions),0)
 $('#counts').innerHTML=metrics({报名人数:n,已签到:arr,剩余名额:e.remaining,签到率:n?(100*arr/n).toFixed(1)+'%':'—'})
 $('.numbers span').innerHTML=(e.contacts_purged?'已归档':e.id===demo?'示例活动':e.remaining?'报名中':'已满额')+'　<b>'+n+' / '+e.capacity+'</b> 人'
 const f=$('#fastForm')
 f.hidden=e.contacts_purged||!e.remaining
 f.elements.companions.max=Math.min(100,Math.max(0,e.remaining-1))
 $('#closed').textContent=e.contacts_purged?'活动已归档':!e.remaining?'名额已满':''
 drawModes()
}
async function syncRoster(){
 if(tab!==3||!$('#fastForm')||$('#picker').value!==e.id)return
 const seq=++requestNo, rev=revision
 try{
  const data=await api(base+'/registrations')
  if(seq!==requestNo||rev!==revision||tab!==3)return
  if(data.contacts_purged!==e.contacts_purged){
   $('#feedback').close()
   return show(3)
  }
  applyRoster(data)
  $('#modes').removeAttribute('data-offline')
 }catch{
  if(seq===requestNo&&rev===revision&&$('#modes'))$('#modes').setAttribute('data-offline','同步失败，正在重试')
 }
}
function mountRoster(data){
 ++requestNo
 snapshot='';filterMode=0
 const f=$('#fastForm'), b=f.querySelector('button'),url=base
 $('.lookup input').oninput=drawPeople
 f.elements.consent.onchange=()=>b.disabled=!f.elements.consent.checked
 f.onsubmit=async ev=>{
  ev.preventDefault()
  if(b.disabled||$('#picker').value!==e.id)return
  b.disabled=true
  f.elements.consent.disabled=true
  try{
   const v=await api(url+'/registrations','POST',{...Object.fromEntries(new FormData(f)),purpose_authorized:f.elements.consent.checked})
   signalChange(v.event_id)
   if(!f.isConnected)return
   f.reset();$('.lookup input').value='';filterMode=0;snapshot=''
   await syncRoster()
   toast('报名成功 · 凭证 #'+v.id)
  }catch(err){toast(err.message)}
  finally{f.elements.consent.disabled=false;b.disabled=!f.elements.consent.checked}
 }
 applyRoster(data)
}
async function toggleArrival(b,id){
 const url=base
 b.disabled=true
 try{
  const result=await api(url+'/registrations/'+id+'/checkin','PATCH')
  signalChange(result.event_id)
  if(base!==url||tab!==3)return
  filterMode=result.checked_in?2:1;snapshot=''
  await syncRoster()
  toast(result.checked_in?'已签到，已切换至签到名单':'已撤销签到')
 }catch(err){toast(err.message)}
 finally{b.disabled=false}
}
let bus
function receiveChange(msg){if(msg?.id===e?.id)syncRoster()}
try{bus=new BroadcastChannel(signupKey);bus.onmessage=ev=>receiveChange(ev.data)}catch{}
function signalChange(id){
 const msg={id,time:Date.now()}
 bus?.postMessage(msg)
 try{localStorage.setItem(signupKey,JSON.stringify(msg))}catch{}
}
window.addEventListener('storage',ev=>{
 if(ev.key===signupKey&&ev.newValue)try{receiveChange(JSON.parse(ev.newValue))}catch{}
})
window.addEventListener('focus',syncRoster)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)syncRoster()})
setInterval(()=>{if(!document.hidden)syncRoster()},3000)
