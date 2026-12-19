// Keep a detached snapshot: dragging mutates the live point objects.
const revisions26=[]
let locked26=false
function renderDelivery(p,reset){
 if(reset)revisions26.length=0
 if(revisions26.at(-1)?.plan_id!==p.plan_id)revisions26.push(structuredClone(p))
 if(!reset) localStorage.setItem(stackKey26(),JSON.stringify(revisions26.map(r=>r.plan_id)))
 $('restore26').hidden=!reset||saved26().length<2
 $('history26Panel').hidden=$('restore26').hidden
 $('history26List').replaceChildren(...revisions26.map(r=>{
  const el=document.createElement('div'),b=r.brief
  el.textContent='V'+r.version+'  ·  '+b.theme+'  /  '+b.attendees+' 人  /  预算 '+fmt(b.budget)+'  /  含税 '+fmt(r.quotation.grand_total)
  return el
 }))
 const id=p.plan_id,root='/api/plans/'+id,host='http://'+location.hostname
 $('flowPdf').href=$('pdf26').href=root+'/proposal.pdf'
 $('sheet26').href=root+'/download/print_spec.xlsx'
 $('quote26').href=host+':8027/?from26='+id
 $('print26').href=host+':8029/?from26='+id
 $('visit26').href=host+':8028/'
 const width=p.aisle.width_m
 $('aisle26').textContent=width+' m ≥ 2.4 m · PASS'
 if(width<2.4)$('aisle26').textContent=width+' m · 需调整'
 const options=revisions26.slice(0,-1).map((r,i)=>new Option('V'+r.version+(i?' 历史':' 基线')+' → V'+p.version,i)).reverse()
 $('base26').replaceChildren(...(options.length?options:[new Option('V'+p.version+' 基线',0)]))
 $('base26').disabled=options.length<2
 compare26()
 setLock26(localStorage.getItem('final26:'+id)==='yes')
}
function compare26(){
 const cur=revisions26.at(-1),base=revisions26[+$('base26').value]
 const old=base.brief,b=cur.brief
 const diff=Math.round((cur.quotation.grand_total-base.quotation.grand_total)*100)/100
 const pair=(a,b)=>a===b?a:a+' → '+b
 const signature=(p,id)=>JSON.stringify([p.points.find(r=>r.point_id===id),p.quotation.lines.filter(r=>r.point_id===id)])
 const changed=cur.points.filter(r=>signature(base,r.point_id)!==signature(cur,r.point_id)).map(r=>r.point_id)
 const values=['含税 Δ '+(diff<0?'−':diff>0?'+':'')+fmt(Math.abs(diff)),pair(old.attendees,b.attendees)+' 人','预算 '+pair(fmt(old.budget),fmt(b.budget)),'通道 '+pair(base.aisle.width_m,cur.aisle.width_m)+' m','用电 '+pair(base.power_kw,cur.power_kw)+' kW',changed.length?'调整 '+changed.join('、'):'点位无变化']
 if(old.theme!==b.theme)values.push(pair(old.theme,b.theme))
 $('delta26').title=values.join(' · ')
 $('delta26').replaceChildren(...values.map((s,i)=>{const el=document.createElement(i?'span':'b');el.textContent=s;return el}))
}
function setLock26(on){
 locked26=on
 if(on)setMode(false)
 $('lock26').textContent=on?'✓ 已锁定 · 解锁':'🔒 定稿锁定'
 $('version26').textContent='V'+plan.version+(on?' · 送审定稿':revisions26.length===1?' · 基线方案':' · 对比上版')
 $('back26').disabled=on||revisions26.length<2
 $('move').disabled=on
 $('edit').disabled=on
 const step1Aside=document.querySelector('#step1 aside');if(step1Aside)step1Aside.inert=on
 $('agentForm').closest('section').inert=on
}
function ready26(){
 if(history26.length||uploading||surveyDirty26){
  notice('请先同步拖拽、生成新方案或撤销未保存的修改')
  return false
 }
 return true
}
let surveyDirty26=false
$('brief').addEventListener('input',()=>surveyDirty26=true)
$('base26').onchange=compare26
$('lock26').onclick=()=>{
 if(!locked26&&!ready26())return
 localStorage.setItem('final26:'+plan.plan_id,locked26?'no':'yes')
 setLock26(!locked26)
 notice(locked26?'当前版本已锁定，解锁后可继续修改':'已解锁')
}
$('back26').onclick=()=>{
 if(locked26||revisions26.length<2||!ready26())return
 revisions26.pop()
 const previous=structuredClone(revisions26.at(-1))
 imported=previous.brief.preset_id===previous.plan_id?null:previous.price_catalog
 $('agentLog').replaceChildren()
 show(previous)
 notice('已回退至 V'+plan.version)
}
for(const id of ['flowPdf','pdf26','sheet26','quote26','print26','zip']){
 $(id).addEventListener('click',e=>{if(!ready26())e.preventDefault()})
}
$('toSite').onclick=()=>document.querySelector('aside').scrollIntoView({block:'center'})
$('to3d').onclick=()=>{view(0);$('stage').scrollIntoView({block:'center'})}
function focus26(id){
 const el=$(id)
 el.scrollIntoView({block:'nearest'})
 el.classList.add('focus26')
 setTimeout(()=>el.classList.remove('focus26'),1400)
}
$('toPK').onclick=()=>{$('history26Panel').hidden=!$('history26Panel').hidden;focus26('pk26')}
$('toSend').onclick=()=>{focus26('send26');$('pdf26').focus({preventScroll:true})}

function stackKey26(){return 'versions26:'+revisions26[0].plan_id}
function saved26(){
 try{
  const ids=JSON.parse(localStorage.getItem(stackKey26())||'[]')
  return Array.isArray(ids)&&ids[0]===revisions26[0].plan_id&&ids.slice(1).every(id=>/^[a-f0-9]{32}$/.test(id))?ids:[]
 }catch{return []}
}
$('restore26').onclick=async()=>{
 if(!ready26()||busy)return
 const ids=saved26()
 if(ids.length<2)return
 busy=true
 document.querySelector('main').inert=true
 try{
  const versions=await Promise.all(ids.slice(1).map(id=>api('plans/'+id+'/download/plan.json')))
  revisions26.push(...versions)
  const latest=structuredClone(versions.at(-1))
  imported=latest.price_catalog
  show(latest)
  notice('已恢复至 V'+latest.version)
 }catch{notice('历史方案文件不可用，当前方案已保留')}
 finally{busy=false;document.querySelector('main').inert=false}
}
