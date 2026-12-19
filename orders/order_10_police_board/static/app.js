const $=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)]
const safe=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const colors={high:'#ef4444',medium:'#f59e0b',low:'#06b6d4',pending:'#ffc469',confirmed:'#70abff',false_positive:'#b2bfd1',resolved:'#40dca5'}
const levels={high:'高',medium:'中',low:'低'}
let meta,items=[],current,version=0,selection=0,scale=1,timer
const modal=$('dialog'), content=$('#content')

function toast(t){
 const box=$('#toast')
 ;(modal.open?modal:document.body).append(box)
 box.textContent=t
 clearTimeout(timer)
 timer=setTimeout(()=>box.textContent='',2800)
}
async function api(url,body){
 const res=await fetch('/api/'+url,body instanceof FormData?{method:'POST',body}:body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 if(!res.ok){
 const error=await res.json().catch(()=>({}))
 throw Error(typeof error.detail==='string'?error.detail:'请检查输入内容 · '+res.status)
 }
 return res.headers.get('content-type').includes('json')?res.json():res.text()
}
window.onunhandledrejection=e=>toast(e.reason.message)
function tab(i,scroll=false){
 all('article').forEach((a,j)=>a.classList.toggle('show',i===j))
 all('nav button').forEach((b,j)=>b.classList.toggle('active',i===j))
 if(scroll&&matchMedia('(max-width:1050px)').matches)window.scrollTo({top:$('nav').offsetTop-$('#notice').offsetHeight,behavior:'smooth'})
}
all('nav button').forEach((b,i)=>b.onclick=()=>tab(i,true))
tab(0)
function badge(a){
 return '<em style="--c:'+colors[a.status]+'">'+meta.statuses[a.status]+'</em>'
}
let nodes=[], batch=[], chain=[], matrix=false
const keys=['drill_crowd_fall','drill_vehicle_prop','drill_nonbio_trace']
const titles=['大客流与跌倒救助','车辆误入与街拍道具','遗留行李与衣着寻踪']
const code=a=>meta.categories.find(c=>c.id===a.category).code
const pos=c=>[c.x*7,c.y*5.4]
const camera=a=>meta.cameras.find(c=>c.id===a.camera_id)
function render(){
 $('#count').textContent=items.length+' 条'
 $('#list').innerHTML=items.map(a=>`<button data-id="${a.id}" class="card ${current===a.id?'selected':''}" style="--risk:${colors[a.level]}">
 <div class="line"><b>${code(a)}</b><strong>${a.title.replace(/提示$/,'')}</strong>${badge(a)}</div>
 <div class="line">${a.camera_name}<time>${a.created_at.slice(11)}</time></div>
 <small>${a.tags.startsWith('演练场景')?a.tags.slice(0,10):a.camera_id}　·　${levels[a.level]}风险</small></button>`).join('')||'<p>暂无匹配提示，请调整筛选条件。</p>'
 all('.card').forEach(b=>b.onclick=()=>select(+b.dataset.id,true))
 const focus=items.find(a=>a.id===current)
 const points=chain.map(a=>pos(camera(a)).join(',')).join(' ')
 $('#route').innerHTML=points?`<polyline points="${points}" fill="none" stroke="#033842" stroke-width="10"/><polyline points="${points}" fill="none" stroke="#5cf9ff" stroke-width="4" stroke-dasharray="10 7"/>`:''
 $('#pins').innerHTML=meta.cameras.map(c=>{
 const group=items.filter(a=>a.camera_id===c.id)
 const open=group.filter(a=>a.status==='pending')
 const color=open.some(a=>a.level==='high')?'#ff5965':open.some(a=>a.level==='medium')?'#ffb432':group.length?'#22d3ee':'#8196ac'
 const index=chain.findIndex(a=>a.camera_id===c.id)
 return `<g transform="translate(${pos(c)})" style="color:${color}" class="pin" tabindex="0" role="button" aria-label="${c.name}">
 <title>${c.name} · ${open.length} 条待复核</title>
 ${focus?.camera_id===c.id?'<circle r="37" fill="#22d3ee19" stroke="#72faff" stroke-width="2" stroke-dasharray="18 5"/>':''}
 <circle class="pulse" r="26" fill="currentColor"/><circle r="19" fill="#0b1d30" stroke="currentColor" stroke-width="2"/><use href="#camera"/>
 <rect x="-42" y="25" width="84" height="24" rx="4" fill="#061525" stroke="#36566e"/>
 <text y="42" text-anchor="middle" fill="white" font-size="14">CAM-${c.id.slice(-2)} · ${open.length}</text>
 ${index<0?'':`<circle cx="18" cy="-18" r="11" fill="#6cfaff"/><text x="18" y="-13" text-anchor="middle" font-weight="bold">${index+1}</text>`}</g>`
 }).join('')
 all('.pin').forEach((p,i)=>{
 p.onclick=()=>{
 const id=meta.cameras[i].id
 const a=items.find(a=>a.camera_id===id&&chain.includes(a))||items.find(a=>a.camera_id===id&&a.status==='pending')||items.find(a=>a.camera_id===id)
 if(!a)return toast('该点位在当前筛选下无提示')
 jump(a)
 }
 p.onkeydown=e=>{if(e.key==='Enter'||e.key===' ')p.onclick()}
 })
 const w=700/scale,h=540/scale
 const [x,y]=focus?pos(camera(focus)):[350,270]
 $('#map svg').setAttribute('viewBox',[Math.max(0,Math.min(700-w,x-w/2)),Math.max(0,Math.min(540-h,y-h/2)),w,h].join(' '))
 const letter=chain[0]?.tags[5]
 $('#steps').innerHTML=chain.length?`<div>演练 ${letter}　${titles['ABC'.indexOf(letter)]}</div><div class="line">${chain.map(a=>`<button data-id="${a.id}" class="${a.id===current?'active':''}">${code(a)} ${a.title}</button>`).join(' → ')}</div>`:
 '<div>街区联动态势</div><small>巴公房子 / 黎黄陂路　·　选择点位查看提示，数字为筛选后的待复核数</small>'
 all('#steps button').forEach(b=>b.onclick=()=>jump(batch.find(a=>a.id===+b.dataset.id)))
 renderMatrix()
}
function jump(a){
 if(!items.includes(a)){clearFilters();current=a.id;load().then(()=>tab(2,true));return}
 select(a.id,true)
 $('.selected')?.scrollIntoView({block:'nearest'})
}
function renderMatrix(){
 if(!matrix)return
 $('#matrix').innerHTML=meta.categories.map((c,i)=>{
 const n=nodes[i],group=batch.filter(a=>a.category===c.id)
 const a=group.find(a=>a.id===current)||group.find(a=>chain.includes(a))||group.find(a=>a.status==='pending')||group[0]
 const url=new URL('/',location.href)
 url.hostname=location.hostname
 url.port=8001+i
 return `<section class="feed ${n?.alert_count?'alert':''} ${a.id===current?'chosen':''}" style="--risk:${colors[group.find(a=>a.status==='pending')?.level]||'#45627c'}">
 <button data-id="${a.id}"><strong>${c.code} ${n?.name||c.name}</strong>
 <img src="${a.frame_url}" alt="${a.camera_name}"><span class="${n?.online?'up':''}">● ${!n?'探测中':n.online?'在线 '+Math.round(n.latency_ms)+'ms':'离线'}</span><em>${n?.alert_count??'–'} 待复核</em></button>
 <a target="_blank" rel="noopener noreferrer" href="${url.href}">↗ 打开专项引擎 (:${url.port})</a></section>`
 }).join('')
 all('.feed button').forEach(b=>b.onclick=()=>jump(batch.find(a=>a.id===+b.dataset.id)))
}
let probeToken=0
async function refresh(){
 const t=++probeToken
 try{
 const r=await api('nodes/live')
 if(t!==probeToken)return
 nodes=r.nodes
 $('#online').textContent=r.online+'/9'
 renderMatrix()
 }catch{
 if(t!==probeToken)return
 nodes=[];$('#online').textContent='未知';renderMatrix()
 }
}
all('#modes button').forEach((b,i)=>b.onclick=()=>{
 matrix=!!i
 all('#modes button').forEach(x=>x.classList.toggle('active',x===b))
 $('#map').hidden=matrix;$('#matrix').hidden=!matrix
 renderMatrix()
})
function clearFilters(){all('#filters select,#q').forEach(e=>e.value='')}
async function changeBatch(i){
 if(i<0&&!confirm('归档当前批次及其流水，恢复 24 条初始提示？'))return
 const buttons=all('#drills button,#reset')
 buttons.forEach(b=>b.disabled=true)
 try{
 const r=await api(i<0?'demo/reset':'drill/run',i<0?{}:{drill_id:keys[i]})
 clearFilters();current=r.items?.[0].id;scale=1
 await load();$('#list').scrollTop=0;tab(1,true)
 }finally{buttons.forEach(b=>b.disabled=false)}
}
all('#drills button').forEach((b,i)=>b.onclick=()=>changeBatch(i))
$('#reset').onclick=()=>changeBatch(-1)

all('#zoom button').forEach((b,i)=>b.onclick=()=>{scale=i===2?1:Math.max(1,Math.min(3,scale+(i?-0.5:0.5)));render()})
function timeline(logs){
 return logs.map(l=>`<div class="log">#${l.alert_id}　${safe(l.operator_id)}　<time>${l.created_at.slice(0,19)}</time><br>${meta.statuses[l.from_status]} → ${meta.statuses[l.to_status]}<br>${safe(l.note||'无备注')}</div>`).join('')||'<small>暂无复核记录，人工提交后写入流水</small>'
}
async function select(id,mobile=false){
 const token=++selection
 current=id
 render()
 const panel=$('#detail')
 $('#number').textContent=id?'事件 #'+id:''
 panel.textContent=id?'正在读取…':'请选择提示'
 if(!id)return
 if(mobile)tab(2,true)
 const a=await api('alerts/'+id)
 if(token!==selection)return
 panel.innerHTML=`
 <figure tabindex="0" role="button" aria-label="放大查看"><img alt="复核画面" src="${a.frame_url}"><figcaption>⤢ 放大</figcaption></figure>
 <div class="compare"><button>高清原图</button><button class="active">AI 标注框</button></div>
 <div class="line"><b>${code(a)}　${a.title}</b>${badge(a)}</div>
 <p>${a.camera_id}　${a.camera_name}</p>
 <time>${a.created_at}　·　${a.confidence==null?"现场快检":"模拟置信度 "+a.confidence+"%"}</time><p>${a.description}</p>
 <button id="verify">⚡ 调用 ${code(a)} 专项引擎实测复算</button>
 <div id="result" aria-live="polite"></div>
 <label>值班员编号 <input id="operator" aria-label="值班员编号" maxlength="17"></label>
 <textarea maxlength="400" rows="2" placeholder="处置备注 · 仅记录现场情况" aria-label="处置备注"></textarea>
 <div id="phrases"><button>派巡逻跟进</button><button>正常通行</button><button>疏导完毕</button></div>
 <div class="actions"><button class="confirm">确认风险</button><button class="false_positive">标注误报</button><button class="resolve">已处置闭环</button></div>
 <h3>审计流水 · ${a.audit_logs.length}</h3>${timeline(a.audit_logs)}`
 const operator=$('#operator')
 operator.value=localStorage.getItem('duty')||'JA-0108'
 operator.oninput=()=>localStorage.setItem('duty',operator.value)
 $('textarea').value=a.note
 panel.scrollTop=0
 const views=[a.original_url,a.frame_url]
 let view=1
 function compare(root){
 const buttons=[...root.querySelectorAll('.compare button')]
 buttons.forEach((b,i)=>b.onclick=()=>{
 view=i
 root.querySelector('img').src=views[i]
 buttons.forEach((x,j)=>x.classList.toggle('active',j===i))
 })
 buttons[view].click()
 }
 compare(panel)
 $('figure').onclick=()=>{
 content.innerHTML=$('.compare').outerHTML+'<img alt="放大复核画面">'
 modal.classList.add('large')
 compare(content)
 modal.showModal()
 }
 const note=panel.querySelector('textarea')
 function appendNote(t){
 const next=[note.value.trim(),t].filter(Boolean).join('。')
 if(next.length>400)return toast('备注超过 400 字，请先精简')
 note.value=next
 note.focus()
 }
 const phrases=['现场核查属实，已派巡逻跟进','确认为游客街拍/正常通行（误报）','已到场疏导恢复通行']
 all('#phrases button').forEach((b,i)=>{b.title=phrases[i];b.onclick=()=>appendNote(b.title)})
 const verify=$('#verify'),result=$('#result')
 verify.onclick=async()=>{
 verify.disabled=true
 result.textContent='正在调用本机引擎…'
 try{
 const r=await api('alerts/'+id+'/reverify',{})
 if(token!==selection)return
 result.innerHTML=reading(r)+(r.online?'<button>↘ 填入处置备注</button>':'')+'<small>'+r.notice+'</small>'
 if(r.online)result.querySelector('button').onclick=()=>appendNote(r.code+' '+r.engine+' 辅助复算 · '+r.summary+' · '+r.ms+'ms')
 }catch(e){result.textContent=e.message}finally{verify.disabled=false}
 }
 $('figure').onkeydown=e=>{if(e.key==='Enter')$('figure').click()}
 const buttons=all('.actions button')
 buttons.forEach(b=>b.onclick=async()=>{
 buttons.forEach(x=>x.disabled=true)
 try{
 const updated=await api('alerts/'+id+'/review',{operator_id:operator.value.trim(),action:b.className,note:$('textarea').value.trim()})
 toast('已写入复核流水 · '+meta.statuses[updated.status])
 await load()
 }finally{buttons.forEach(x=>x.disabled=false)}
 })
}
const priority=a=>a.tags.startsWith('演练场景')||a.tags==='现场快检'
async function load(){
 const token=++version
 const params=new URLSearchParams(all('#filters select,#q').map(e=>[e.id,e.value]))
 const [data,full]=await Promise.all([api('alerts?'+params),[...params.values()].some(Boolean)?api('alerts'):null])
 if(token!==version)return
 batch=(full||data).items.sort((a,b)=>{const da=priority(a),db=priority(b);return da&&db?b.id-a.id:Number(db)-Number(da)})
 const ids=new Set(data.items.map(a=>a.id))
 items=batch.filter(a=>ids.has(a.id))
 const first=batch.find(a=>a.tags.startsWith('演练场景'))
 chain=first?batch.filter(a=>a.id<=first.id&&a.id>first.id-Number(first.tags[9])).reverse():[]
 const k=data.kpi
 $('#metrics').innerHTML=`<div><strong id="online">${nodes.length?nodes.filter(n=>n.online).length+'/9':'–/9'}</strong> 引擎在线</div><div><strong>${k.pending}</strong> 待复核</div><div><strong>${k.resolved+k.false_positive}</strong> 已闭环</div><div><strong>${k.closure_rate}%</strong> 闭环率</div>`
 refresh()

 await select(items.some(a=>a.id===current)?current:items[0]?.id)
}
function filter(){tab(0);$('#list').scrollTop=0;load()}
$('#filters').oninput=filter
$('#clear').onclick=()=>{all('#filters select,#q').forEach(e=>e.value='');filter()}

$('#close').onclick=()=>modal.close()
$('#logs').onclick=()=>{
 content.innerHTML='<h2>全量复核流水</h2><div class="line"><input id="who" placeholder="操作人编号"><select id="action"><option value="">全部动作</option><option value="confirm">确认</option><option value="false_positive">误报</option><option value="resolve">已处置</option></select></div><div id="history"></div>'
 modal.showModal()
 let serial=0
 async function update(){
 const t=++serial,el=$('#history')
 const data=await api('audit-logs?'+new URLSearchParams({operator_id:$('#who').value.trim(),action:$('#action').value}))
 if(t===serial)el.innerHTML=timeline(data)
 }
 $('#who').oninput=$('#action').onchange=update
 update()
}
function reportBoard(data){
 const states={pending:'待复核',confirmed:'已确认',false_positive:'标注误报',resolved:'已处置闭环'}
 const metrics={total:'提示总数',...states,closure_rate:'闭环率'}
 const categories=Object.entries(data.categories)
 const max=Math.max(1,...Object.values(data.categories))
 const bar=value=>`<span class="track"><i style="width:${Math.min(100,Math.max(0,value))}%"></i></span>`
 return `<div class="report-kpis">${Object.entries(metrics).map(([key,label])=>
  `<div style="--tone:${colors[key]||'var(--cyan)'}">${label}<strong>${safe(data.kpi[key])}${key==='closure_rate'?'%':''}</strong></div>`).join('')}</div>
 <div class="report-grid">
  <div class="report-panel distribution"><h3>九类专项提示分布</h3>
   ${categories.map(([name,n])=>`<div class="category-row"><span>${safe(name)}</span>${bar(n/max*100)}<b>${safe(n)}</b></div>`).join('')}
  </div>
  <div class="report-panel"><h3>复核状态分布</h3>
   ${Object.entries(states).map(([key,label])=>`<div class="status-row" style="--tone:${colors[key]}"><span>${label}</span><b>${safe(data.kpi[key])}</b>${bar(data.percent[key])}<small>${safe(data.percent[key])}%</small></div>`).join('')}
  </div>
  <div class="report-panel"><h3>高发点位 Top 5</h3>
   ${Object.entries(data.top5).map(([name,n],i)=>`<div class="rank-row"><span>#${i+1}</span>${safe(name)}<b>${safe(n)}</b></div>`).join('')}
  </div>
 </div>
 <div class="report-panel"><h3>本班次人工复核留痕</h3>
  ${data.audit_logs.length?data.audit_logs.map(a=>`<div class="audit-row"><time>${safe(a.created_at.slice(0,19))}</time><b>${safe(a.operator_id)}</b><span>${safe(meta.statuses[a.from_status])} → ${safe(meta.statuses[a.to_status])}</span><span>${safe(a.note||'无备注')}</span></div>`).join(''):'<small>当前班次暂无人工复核记录 · 提交复核后将自动计入闭环与日报</small>'}
 </div>`
}
$('#report').onclick=async()=>{
 const [data,md]=await Promise.all([api('report/daily?format=json'),api('report/daily?format=markdown')])
 if(modal.open)return
 modal.classList.add('report')
 content.innerHTML=`<h2>${safe(data.date)} 江岸区街区值班交班日报</h2>
 <div class="report-notice">${safe(data.notice)}</div>
 <div class="report-tools"><button id="copy">复制 Markdown</button>
 ${['json','markdown','html','txt'].map(f=>'<a href="/api/report/daily?format='+f+'&download=1">导出 .'+(f==='markdown'?'md':f)+'</a>').join('')}
 <div class="report-switch"><button aria-pressed="true">可视化看板</button><button aria-pressed="false">Markdown 原文</button></div></div>
 <div id="report-board">${reportBoard(data)}</div><pre hidden></pre>`
 const source=content.querySelector('pre'),board=$('#report-board')
 source.textContent=md
 const [visual,raw]=all('.report-switch button')
 function switchView(showRaw){
  source.hidden=!showRaw
  board.hidden=showRaw
  visual.setAttribute('aria-pressed',String(!showRaw))
  raw.setAttribute('aria-pressed',String(showRaw))
 }
 visual.onclick=()=>switchView(false)
 raw.onclick=()=>switchView(true)
 modal.showModal()
 $('#copy').onclick=async()=>{
 try{await navigator.clipboard.writeText(md)}catch{
 const box=document.createElement('textarea')
 content.append(box);box.value=md;box.select()
 const ok=document.execCommand('copy');box.remove()
 if(!ok)return toast('请手动选择日报内容复制')
 }
 toast('已复制 Markdown')
 }
}
async function init(){
 meta=await api('meta')
 for(const c of meta.categories)$('#category').add(new Option(c.code+' '+c.name,c.id))
 for(const c of meta.cameras)$('#camera_id').add(new Option(c.id+' '+c.name,c.id))
 for(const [k,v] of Object.entries(meta.statuses))$('#status').add(new Option(v,k))
 for(let i=0;i<24;i++){
 const x=i%6*32+5,y=Math.floor(i/6)*34+5
 const park=i===9||i===18
 $('#blocks').insertAdjacentHTML('beforeend',`<path d="M${x} ${y}h${26-i%4}v${25-i%3}h-10v-8h-6v8H${x}Z" fill="${park?'#164041':['#1b3851','#19354e','#223f59','#173149'][i%4]}" stroke="${park?'#225452':'#2a4a65'}"/>`)
 }
 const tick=()=>$('#clock').textContent=new Date().toLocaleTimeString('zh-CN',{hour12:false})
 tick();setInterval(tick,1000)
 setInterval(refresh,8000)
 await load()
}
init()




$('#portal').href='//'+location.hostname+':8000/'
function reading(r){
 return '<div class="reading"><div><strong>'+safe(r.engine)+' · :'+r.port+'</strong><time>'+(r.online?r.ms+'ms':'不可用')+'</time></div>'+
 safe((r.query?'「'+r.query+'」':'')+r.summary)+'</div>'
}
let previewURL
modal.addEventListener('close',()=>{
 modal.classList.remove('large','inspect','report')
 modal.onpaste=null
 if(previewURL)URL.revokeObjectURL(previewURL)
 content.replaceChildren()
})
const shortNames=['大客流','车辆','倒地','冲突','聚集','刀具/道具']
function verifyResult(target,results){
 const summaries=shortNames.map((_,i)=>results.find(r=>r.code==='#0'+(i+1)&&r.online)?.summary)
 if(summaries.some(s=>!s))return null
 const [crowd,traffic,fall,fight,group,tool]=summaries
 const count=(s,re)=>Number(s.match(re)?.[1])
 const hits=[
  /黄色预警|橙色预警|红色预警/.test(crowd)||count(crowd,/检出\s*(\d+)/)>=20,
  count(traffic,/待复核\s*(\d+)/)>=1||count(traffic,/(?<!非)机动车\s*(\d+)/)+count(traffic,/非机动车\s*(\d+)/)>=1,
  count(fall,/低姿态\s*(\d+)/)>=1,
  count(fight,/近距离接触\s*(\d+)/)>=1,
  count(group,/最大聚集簇\s*(\d+)/)>=6,
  !tool.includes('未检出')
 ]
 return target==='NONE'?!hits.some(Boolean):hits[Number(target.slice(1))-1]
}
let openQuickInspect
$('#quick').onclick=()=>openQuickInspect()
openQuickInspect=(initialFile)=>{
 modal.classList.add('inspect')
 content.innerHTML='<h2>实图协同快检 <small>本机离线 · 仅供人工复核</small></h2>'+
 '<div class="workspace"><div><input id="file" type="file" accept="image/png,image/jpeg,image/webp,image/bmp" hidden>'+
 '<button id="drop"><img hidden alt="快检预览"><span>选择或拖入照片 · Ctrl+V 粘贴</span></button>'+
 '<div id="pack">正在载入验真图…</div>'+
 '<div id="choices">'+shortNames.map((n,i)=>'<label><input type="checkbox" checked value="'+(i+1)+'">#0'+(i+1)+' '+n+'</label>').join('')+'</div>'+
 '<button id="run" disabled>开始协同快检</button><p>支持 JPG、PNG、WebP、BMP，最大 12 MB。入队前仅临时预览，入队后图片随记录保存在本机。</p></div>'+
 '<div><div id="verdict" role="status"></div><div id="progress" role="status">等待照片</div><div id="readings"></div></div></div><div id="queue"></div>'
 const drop=$('#drop'),file=$('#file'),run=$('#run'),progress=$('#progress'),cards=$('#readings'),queue=$('#queue')
 const pack=$('#pack'),verdict=$('#verdict'),base='/static/verify_pack/',scores=new Map()
 let selected,serial=0,samples=[],index=-1,playing=false,advance,busy=false
 function play(on){
  clearTimeout(advance)
  playing=on
  const button=pack.querySelector('#auto')
  if(button)button.textContent=on?'⏸ 暂停':'▶ 自动轮播'
 }
 modal.addEventListener('close',()=>{play(false);serial++},{once:true})
 function schedule(){
  clearTimeout(advance)
  if(playing&&modal.open)advance=setTimeout(()=>showSample(index+1),2500)
 }
 function compare(message,state=''){
  verdict.className=state
  verdict.textContent=index<0?'':'预期：'+samples[index].expected_label.replace('预期','')+' ｜ 实测判定：'+message
 }
 function mark(i){
  index=i
  Array.from(pack.querySelectorAll('.sample')).forEach((b,j)=>b.setAttribute('aria-pressed',j===i))
 }
 function resetPreview(){
 serial++
 busy=false
 compare('等待六路快检')
 cards.replaceChildren()
 queue.replaceChildren()
 run.disabled=!selected||!$('#choices :checked')
 progress.textContent=selected?'已选择照片，请开始快检':'等待照片'
 }
 function choose(f,i=-1){
 if(!f)return
 if(f.size>12000000||!/^image\/(png|jpeg|webp|bmp)$/.test(f.type))return toast('请选择 12 MB 以内的支持格式')
 if(i<0)play(false)
 mark(i)
 selected=f
 if(previewURL)URL.revokeObjectURL(previewURL)
 previewURL=URL.createObjectURL(f)
 const img=drop.querySelector('img')
 img.src=previewURL
 img.hidden=false
 drop.querySelector('span').textContent='点击更换 · 拖入或粘贴新照片'
 resetPreview()
 }
 async function showSample(offset){
 clearTimeout(advance)
 mark((offset+samples.length)%samples.length)
 const sample=samples[index]
 const t=++serial
 busy=true
 selected=null
 drop.querySelector('img').hidden=true
 compare('载入中…')
 run.disabled=true
 cards.replaceChildren()
 queue.replaceChildren()
 progress.textContent='正在载入本地实景图…'
 try{
 const response=await fetch(base+sample.file)
 if(!response.ok)throw Error()
 const blob=await response.blob()
 if(t!==serial||!drop.isConnected)return
 choose(new File([blob],sample.file,{type:blob.type}),index)
 inspect(true)
 }catch{
 if(t!==serial||!drop.isConnected)return
 play(false)
 mark(-1)
 resetPreview()
 progress.textContent='预设图载入失败，请重试或上传照片'
 }
 }
 fetch(base+'manifest.json').then(r=>r.json()).then(list=>{
  if(!pack.isConnected)return
  if(list.length!==10)throw Error()
  samples=list
  pack.innerHTML='<div><strong title="六路并发 · 6 正例 + 4 反例">🎬 10图正反例验真</strong><span id="score">已验 0/10 · 准确 —</span></div>'+
   '<div><button id="prev">◀ 上一张</button><button id="auto">▶ 自动轮播</button><button id="next">下一张 ▶</button></div><div id="samples"></div>'
  samples.forEach((s,i)=>{
   const b=document.createElement('button')
   b.className='sample '+(s.expected?'positive':'negative')
   b.title=s.title+' · '+s.expected_label
   b.innerHTML='<img alt=""><span>'+String(i+1).padStart(2,'0')+(s.expected?' 正':' 反')+'</span><b></b>'
   b.querySelector('img').src=base+s.file
   b.onclick=()=>{play(false);showSample(i)}
   $('#samples').append(b)
  })
  $('#prev').onclick=()=>{play(false);showSample(index<0?9:index-1)}
  $('#next').onclick=()=>{play(false);showSample(index+1)}
  $('#auto').onclick=()=>{
   play(!playing)
   if(!playing)return
   if(index<0)showSample(0)
   else if(!busy)schedule()
  }
 }).catch(()=>{pack.textContent='验真图清单载入失败，仍可上传照片'})
 drop.onclick=()=>file.click()
 queue.onfocusin=()=>play(false)
 file.onchange=()=>choose(file.files[0])
 $('#choices').onchange=()=>{play(false);if(!selected)mark(-1);resetPreview()}
 drop.ondragover=e=>e.preventDefault()
 drop.ondrop=e=>{e.preventDefault();choose(e.dataTransfer.files[0])}
 modal.onpaste=e=>{if(drop.isConnected&&e.clipboardData?.files?.length){e.preventDefault();choose(e.clipboardData.files[0])}}
 run.onclick=()=>{play(false);inspect(false)}
 async function inspect(automatic){
 const t=++serial,data=new FormData()
 busy=true
 const engines=automatic?'1,2,3,4,5,6':all('#choices :checked').map(x=>x.value).join(',')
 compare('研判中…')
 data.append('file',selected)
 data.append('engines',engines)
 run.disabled=true
 progress.textContent='本机引擎并行研判中…'
 cards.replaceChildren()
 queue.replaceChildren()
 try{
 const d=await api('quick-inspect',data)
 if(t!==serial||!drop.isConnected)return
 const ready=d.results.filter(r=>r.online)
 if(index>=0){
  const pass=verifyResult(samples[index].target_engine,d.results)
  if(pass==null)compare('六路结果不全，未计分')
  else{
   scores.set(index,pass)
   const badge=pack.querySelectorAll('.sample b')[index]
   badge.textContent=pass?'✓':'✕'
   badge.className=pass?'match':'miss'
   const correct=[...scores.values()].filter(Boolean).length
   $('#score').textContent='已验 '+scores.size+'/10 · 准确 '+Math.round(correct*100/scores.size)+'%'
   compare((pass?'✓ 一致':'✕ 不一致')+'（总耗时 '+d.elapsed_ms+' ms）',badge.className)
  }
 }
 progress.textContent='完成 '+ready.length+' / '+d.results.length+' 路　·　总耗时 '+d.elapsed_ms+'ms'
 cards.innerHTML=d.results.map(r=>'<section><b>'+r.code+' '+shortNames[r.port-8001]+'</b>'+reading(r)+'</section>').join('')
 if(!ready.length)return
 queue.innerHTML='<small>'+d.notice+'</small><div class="line"><select aria-label="入队专项">'+ready.map(r=>'<option value="'+(r.port-8000)+'">'+r.code+' '+shortNames[r.port-8001]+'</option>').join('')+
 '</select><select aria-label="现场点位"><option value="">选择现场点位</option>'+meta.cameras.map(c=>'<option value="'+c.id+'">'+c.id+' '+c.name+'</option>').join('')+
 '</select><select aria-label="人工风险分级"><option value="low">低风险</option><option value="medium">中风险</option><option value="high">高风险</option></select><button class="resolve">加入指挥舱待复核队列</button></div>'
 const submit=queue.querySelector('button')
 submit.onclick=async()=>{
 const [engine,cam,level]=queue.querySelectorAll('select')
 if(!cam.value)return toast('请先选择现场点位')
 submit.disabled=true
 try{
 const a=await api('quick-inspect/enqueue',{token:d.token,engine:+engine.value,camera_id:cam.value,level:level.value})
 if(submit.isConnected)modal.close()
 clearFilters();current=a.id;await load();$('#list').scrollTop=0;tab(2,true);toast('已加入待复核队列 · #'+a.id)
 }finally{submit.disabled=false}
 }
 }catch(e){
  if(t===serial){progress.textContent=e.message;compare('快检失败，未计分');play(false)}
 }finally{
  if(t===serial){busy=false;run.disabled=!$('#choices :checked');schedule()}
 }
 }
 modal.showModal()
 if(initialFile){choose(initialFile);toast('已从剪贴板载入照片，可点击「开始协同快检」')}
}
window.addEventListener('paste',e=>{
 if(modal.open)return
 const img=[...(e.clipboardData?.files||[])].find(f=>/^image\/(png|jpeg|webp|bmp)$/.test(f.type))
 if(!img)return
 e.preventDefault()
 openQuickInspect(img)
})
window.addEventListener('keydown',e=>{
 if(modal.open||/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName||''))return
 if(e.key==='/'){e.preventDefault();$('#q')?.focus();return}
 if((e.key==='ArrowDown'||e.key==='ArrowUp')&&items.length){
  e.preventDefault()
  const idx=Math.max(0,items.findIndex(a=>a.id===current))
  const next=items[(idx+(e.key==='ArrowDown'?1:-1)+items.length)%items.length]
  if(next){select(next.id,false);$('.selected')?.scrollIntoView({block:'nearest'})}
 }
})
