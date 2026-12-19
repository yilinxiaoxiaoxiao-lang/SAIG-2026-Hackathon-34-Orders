let rows=[], active=0, compare=false, generation=0
const demo=['mkt_10_wiki_ai_opera.jpg','mkt_11_wiki_ai_astronaut.jpg']
const welcome=()=>`<article class="welcome"><h2>从一张作品开始核查</h2>
<p>在左侧上传作品，或选择公开案例，查看来源线索、标识位置和相似图。</p>
<div class="examples">${demo.map((name,i)=>`<button data-demo="${i}"><img alt="" src="/api/corpus/image/${name}"><span class="row">${['空间歌剧院','宇航员骑马'][i]} <small>本地试查 ↗</small></span></button>`).join('')}</div>
<small>PNG / JPEG / BMP / WebP 支持全检（25 MB 以内、最多 2400 万像素）。视频关键帧及较大文件仅做来源与相似度初筛，单文件上限 60 MB。</small></article>`
const selected=()=>rows.filter(r=>r.checked)
const danger=r=>r.web?.live_web_images?.[0]?.duplicate_rate>=80
function render(changed){
 const done=rows.filter(r=>r.sim), n=done.length
 const stats=[n,n?Math.round(100*done.filter(r=>r.sim.forensics.predicted_class.startsWith('AIGC')).length/n)+'%':'—',
 done.filter(r=>r.mark?.compliance_status==='完全合规').length,rows.some(r=>r.web?.live_web_images?.length)?rows.filter(danger).length:'—']
 $('stats').innerHTML=['检测总数','AIGC 占比','显隐双合规','全网高风险预警'].map((t,i)=>`<article>${t}<strong>${stats[i]}</strong></article>`).join('')
 $('total').textContent=n+' / '+rows.length
 $('all').checked=!!rows.length&&selected().length===rows.length
 $('all').indeterminate=!!selected().length&&!$('all').checked
 $('bulk').disabled=!selected().some(r=>r.sim&&!r.busy)
 $('bulk').textContent='反查所选 ('+selected().length+')'
 $('compare').classList.toggle('on',compare)
 $('single').classList.toggle('on',!compare)
 $('heading').textContent=compare?'所选作品 · 横向对比':'一站式作品全检'
 $('queue').innerHTML=rows.map((r,i)=>`<div data-id="${i}" class="item ${active===i?'active':''}">
 <input aria-label="勾选作品" type="checkbox" ${r.checked?'checked':''}>
 ${r.sim||r.url?`<img alt="" src="${r.sim?.preview_data_url||r.url}">`:''}
 <div><b>${esc(r.file.name)}</b><small>${r.error?'解析失败':r.busy?'反查中…':r.webError?'反查失败':r.web?esc(r.web.copyright_risk):esc(r.sim?.forensics.predicted_class||'待检测')}</small></div>
 <button data-action="web" title="SerpAPI 全网原图反查" ${!r.sim||r.busy?'disabled':''}>反查</button></div>`).join('')
 const panel=$('results')
 panel.classList.toggle('pairs',compare)
 if(!rows.length){panel.innerHTML=welcome();return}
 if(changed){
   const el=panel.querySelector('[data-id="'+changed.id+'"]')
   if(el)el.outerHTML=card(changed)
 }else panel.innerHTML=(compare?selected():[rows[active]]).map(card).join('')||'请先勾选作品。'
}
function link(url,title){
 return /^https?:\/\//i.test(url)?`<a target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(title)} ↗</a>`:esc(title)
}
function matches(list){
 return list.map(m=>`<div class="source">${m.image_url?`<img alt="" src="${esc(m.image_url)}">`:''}<span>${link(m.source_url,m.title)}<br><small>${esc(m.platform)} · ORB ${m.orb_match_points} 点${m.exact_hash_match?' · SHA-256 相同':''}</small></span><b>${m.duplicate_rate}%</b></div>`).join('')||'<small>暂无可比图片</small>'
}
function visual(src,points){
 return src&&points?`<img alt="ORB 绿色匹配连线" src="${src}"><small>首位候选 · ORB 连线 ${points} 条</small>`:'<small>无可绘制的匹配点</small>'
}
function online(r){
 const w=r.web
 if(r.busy)return '正在联网检索与比对…'
 if(r.webError)return '<p class="warn">'+esc(r.webError)+'</p>'
 if(!w)return '<small>未执行联网反查。检索会将图片副本上传至第三方公开图床。</small>'
 return `<p class="${danger(r)?'warn':''}">Lens ${esc(w.lens_status)} · ${esc(w.search_provider)} · ${esc(w.copyright_risk)}</p>
 <div class="split"><div>候选出处与重复率${matches(w.live_web_images)}</div><div>${visual(w.live_match_visual_data_url,w.live_match_visual_points)}</div></div>
 <p>DeepSeek 1214 · ${esc(w.deepseek_report||'未返回报告，请人工复核')}</p>
 <details><summary>检索线索与来源页</summary>${esc(w.visual_summary)}${w.web_references.map(x=>'<p>'+link(x.url,x.title)+'</p>').join('')}</details>`
}
function card(r){
 const d=r.sim,m=r.mark, head=`<article data-id="${r.id}"><div class="row"><h2>${esc(r.file.name)}</h2><small>第 ${r.id+1} 件</small></div>`
 if(!d)return head+'<p>'+esc(r.error||'正在排队检测…')+'</p></article>'
 const f=d.forensics
 const score=f.scores[f.predicted_class], local=f.model_attribution
 const model=local.method!=='元数据指纹'&&f.predicted_class.startsWith('AIGC')&&r.web?.model_hint||local
 const risk=r.busy?'全网反查中…':r.webError?'联网失败':r.web?.copyright_risk||'尚未联网'
 return head+`<div class="verdict" aria-live="polite">
 <strong>判定结论：${score>=70?'大概率为':'初筛倾向'}${esc(f.predicted_class)}（${score}%）</strong>
 <b>🤖 疑似生成模型：${esc(model.suspected_model)}（${model.confidence}%）</b>
 <div>依据：${esc(model.method)} · ${esc(model.reasons[0])}</div>
 <small>${esc(model.reasons.slice(1).join(' '))} 分值为初筛权重。</small>
 </div><div class="row checkline"><span>参考库最高相似度 <b>${d.top_duplicate_rate}%</b></span><span>全网查重 · ${esc(risk)}</span></div>
 <div class="split"><div><img class="preview" alt="作品与疑似角标定位" src="${m?.annotated_preview||d.preview_data_url}">
 ${m?`<p>${badgeStatus(m)}　显式 · ${corners[m.detected_corner]}　${Math.round(m.confidence*100)}%</p>
 <p>TC260 AIGC/1.0 字段 · ${m.implicit_mark_detected?'已检出':'未检出'}</p>
 ${m.implicit_metadata?`<details><summary>查看隐式字段</summary><pre>${esc(JSON.stringify(m.implicit_metadata,null,2))}</pre></details>`:''}`:'<p>标识未核验 · '+esc(r.markError||'请使用 25 MB 内的静态图片')+'</p>'}
 C2PA · ${d.media_type==='video'?'未检查视频容器':f.c2pa_detected?'检出线索，未验签':'未发现线索'}
 <p><button class="primary" data-action="save" ${r.saved||r.saving?'disabled':''}>${r.saved?'已入库':'一键入库版权台账'}</button> ${m?'<button data-action="advice">复核建议</button>':''}</p>${esc(r.advice)}</div>
 <div><h3>来源初筛 · ${f.predicted_class}</h3>
 ${Object.entries(f.scores).map(([k,v],i)=>`<div class="row">${k}<b>${v}%</b></div><div class="bar"><div style="width:${v}%;--tone:${['#855dac','#13866e','#c48132'][i]}"></div></div>`).join('')}
 ${f.evidences.map(t=>'<div class="fact">'+esc(t)+'</div>').join('')}<small>${f.disclaimer}</small></div></div>
 <div class="row band"><h3>联网溯源</h3><button class="primary" data-action="web" ${r.busy?'disabled':''}>🌐 SerpAPI 全网原图反查</button></div>${online(r)}
 <h3 class="band">文件指纹与离线查重</h3>
 <code>SHA-256　${d.fingerprints.sha256}<br>pHash　${d.fingerprints.phash}　 dHash　${d.fingerprints.dhash}</code>
 <div class="split"><div>公开参考库 · ${d.corpus_size} 件${matches(d.top_matches)}<br>内部素材库 · ${d.local_corpus_size} 件${matches(d.local_matches)}</div><div>${visual(d.match_visual_data_url,d.match_visual_points)}</div></div>
 <small>重复率为哈希、色彩和局部特征综合分，不能证明原作者身份或侵权。联网首位结果达到 80% 时预警。</small></article>`
}
function badgeStatus(m){return '<mark class="'+(m.compliance_status==='完全合规'?'ok':'')+'">'+esc(m.compliance_status)+'</mark>'}
function postFile(path,file){
 const data=new FormData()
 data.append('file',file)
 return api(path,data)
}
async function start(files,auto=false){
 if(!files.length)return
 const token=++generation
 rows.forEach(r=>{if(r.url)URL.revokeObjectURL(r.url)})
 rows=Array.from(files,(file,id)=>({file,id,checked:true,url:file.type.startsWith('image/')?URL.createObjectURL(file):''}))
 active=0
 compare=false
 render()
 $('results').scrollLeft=0
 for(const r of rows){
   if(token!==generation)return
   const file=r.file
   try{
     r.sim=await postFile('similarity/check',file)
     if(r.sim.media_type==="image"&&file.size<=25*1024**2){
       try{r.mark=await postFile('detect/single',file)}catch(e){r.markError=e.message}
     }
   }catch(e){r.error=e.message}
   if(token!==generation)return
   render(r)
   if(auto&&r.sim)web(r)
 }
}
async function web(r){
 if(!r.sim||r.busy||rows[r.id]!==r)return
 r.busy=true;r.webError='';r.web=null;render(r)
 try{r.web=await postFile('similarity/web-audit',r.file)}
 catch(e){r.webError='联网失败，请重试。'+e.message}
 finally{r.busy=false;if(rows[r.id]===r)render(r)}
}
async function register(r){
 if(r.saving||r.saved)return
 r.saving=true
 const m=r.mark,meta=m?.implicit_metadata||{}
 try{
   await api('registry',{work_title:r.file.name,filename:r.file.name,author:String(meta.Author||''),model_used:String(meta.Model||''),
   produce_id:String(meta.AIGC?.ProduceID||''),explicit_mark_status:m?(m.explicit_mark_detected?'已加显式':'未加显式'):'待核验',
   implicit_mark_status:m?(m.implicit_mark_detected?'已写隐式':'未写隐式'):'待核验',
   compliance_status:states.includes(m?.compliance_status)&&!danger(r)?m.compliance_status:states[0],
   notes:[r.sim.forensics.predicted_class,r.web?.copyright_risk||'联网待核',r.web?.live_web_images?.[0]?.source_url||'','SHA-256 '+r.sim.fingerprints.sha256].join(' · ')})
   r.saved=true;toast('已登记，请在台账中补录授权依据')
 }finally{r.saving=false;if(rows[r.id]===r)render(r)}
}
async function localFile(path,name){
 const res=await fetch('/api/'+path+'/'+encodeURIComponent(name))
 if(!res.ok)throw Error('样本加载失败')
 const blob=await res.blob()
 return new File([blob],name,{type:blob.type})
}
$('results').onclick=async e=>{
 const b=e.target.closest('button')
 if(!b)return
 if(b.dataset.demo!==undefined)return start([await localFile('corpus/image',demo[b.dataset.demo])])
 const r=rows[b.closest('article').dataset.id]
 if(b.dataset.action==='web')return web(r)
 if(b.dataset.action==='save')return register(r)
 if(b.dataset.action==='advice'){
   const a=await api('detect/advice',{compliance_status:r.mark.compliance_status})
   r.advice=a.source+' · '+a.advice
   if(rows[r.id]===r)render(r)
 }
}
$('queue').onclick=e=>{
 const el=e.target.closest('.item')
 if(!el)return
 const r=rows[el.dataset.id]
 if(e.target.closest('button'))return web(r)
 if(e.target.matches('input'))r.checked=e.target.checked
 else{active=r.id;compare=false}
 render()
}
$('sample').onclick=async()=>{
 const list=await api('samples')
 await start(await Promise.all(list.map(t=>localFile('samples',t.filename))))
}
$('files').onchange=e=>{start(e.target.files,$('auto').checked);e.target.value=''}
$('drop').ondragover=e=>{e.preventDefault();$('drop').classList.add('over')}
$('drop').ondragleave=()=>$('drop').classList.toggle('over',false)
$('drop').ondrop=e=>{e.preventDefault();$('drop').ondragleave();start(e.dataTransfer.files,$('auto').checked)}
$('compare').onclick=()=>{compare=true;render()}
$('single').onclick=()=>{compare=false;render()}
$('all').onchange=e=>{rows.forEach(r=>r.checked=e.target.checked);render()}
$('bulk').onclick=async()=>{
 const batch=selected(), token=generation
 $('bulk').hidden=true
 try{
   for(const r of batch){
     while(token===generation&&!r.sim&&!r.error)await new Promise(resolve=>setTimeout(resolve,200))
     if(token!==generation)break
     await web(r)
   }
 }finally{$('bulk').hidden=false}
}
render()

