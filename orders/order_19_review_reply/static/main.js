'use strict';
const $ = id => document.getElementById(id);
const paths = {
  database:'M4 5a8 3 0 1 0 16 0 8 3 0 1 0-16 0M4 5v14a8 3 0 0 0 16 0V5M4 12a8 3 0 0 0 16 0',
  down:'m6 9 6 6 6-6', right:'m9 6 6 6-6 6', left:'m15 6-6 6 6 6', x:'M6 6l12 12M6 18 18 6',
  upload:'M12 16V3m-5 5 5-5 5 5M4 14v5q0 2 2 2h12q2 0 2-2v-5',
  bell:'M6 9a6 6 0 0 1 12 0c0 5 2 6 2 8H4c0-2 2-3 2-8m4 11q2 3 4 0M2 8q0-3 2-5m16 0q2 2 2 5',
  shield:'m12 2 8 3v6c0 5-3 8-8 11-5-3-8-6-8-11V5l8-3Zm-4 10 3 3 5-6',
  all:'M6 4h12a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3h-8l-6 3v-4q-1-.5-1-2V7a3 3 0 0 1 3-3ZM7 9h10M7 14h6',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5',
  sort:'M7 20V4L3 8M7 4l4 4M17 4v16l4-4m-4 4-4-4',
  bowl:'M3 11h18a9 8 0 0 1-18 0Zm5 10h8M7 8c2-2-2-3 0-5m5 5c2-2-2-3 0-5m5 5c2-2-2-3 0-5',
  stars:'M10 3c-1 7-2 8-8 9 6 1 7 2 8 9 1-7 2-8 8-9-6-1-7-2-8-9Zm9-1v6m-3-3h6m-3 11v5m-2.5-2.5h5',
  refresh:'M20 10a8 8 0 0 0-14-3L3 10m0-6v6h6M4 14a8 8 0 0 0 14 3l3-3m0 6v-6h-6',
  save:'M5 3h11l5 5v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5q0-2 2-2Zm2 0v7h9V3M7 21v-7h10v7',
  send:'m21 3-7 18-4-8-8-4 19-6Zm0 0L10 13',
  lock:'M7 10V7a5 5 0 0 1 10 0v3M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2ZM12 14v3',
  check:'m5 12 5 5 10-10', info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 7v.1M12 11v6',
  edit:'m15 5 4 4M4 20l5-1L21 7a2 2 0 0 0 0-3l-1-1a2 2 0 0 0-3 0L5 15Z'
};
for(const [id,exp] of Object.entries({good:'M8 14q4 5 8 0',mid:'M8.5 15h7',bad:'M8 17q4-5 8 0'}))
  paths[id]='M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM8.6 9v1m6.8-1v1'+exp;
const icon = (name,cls='') => `<svg aria-hidden="true" class="icon ${cls}" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon));
const escapeHTML = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const labels = {'全部评价':'all','好评':'good','中评':'mid','差评':'bad'};
const modal=$('modal');
let packs=[],packId=1,items=[],filtered=[],selected=null,category='全部评价',state='all';
let busy=false,toastTimer,version=0;
const edits=new Map();
const current=()=>items.find(r=>r.id===selected);
const code=r=>String(r.num).padStart(3,'0');
const url=r=>'/api/reviews/'+r.id;
const mobile=()=>matchMedia('(max-width:800px)').matches;
function flash(msg){
  clearTimeout(toastTimer);
  $('toast').textContent=msg;
  $('toast').hidden=false;
  toastTimer=setTimeout(()=>$('toast').hidden=true,3400);
}
async function api(path,method='GET',body){
  const opts={method};
  if(body instanceof FormData) opts.body=body;
  else if(body){opts.body=JSON.stringify(body);opts.headers={'Content-Type':'application/json'};}
  const res=await fetch(path,opts);
  const data=await res.json().catch(()=>({}));
  if(!res.ok) throw Error(data.detail || '操作失败，请稍后再试。');
  return data;
}
async function perform(action){
  if(busy) return;
  busy=true;
  document.querySelector('main').inert=true;
  document.querySelector('header').inert=true;
  $('urgent').disabled=true;
  try{await action();}
  catch(e){
    const msg=e instanceof TypeError?'暂时无法连接服务，请稍后重试。':e.message;
    if(modal.open && $('dialog-error')) $('dialog-error').textContent=msg;
    else if($('safety')) safety(msg,'error');
    else flash(msg);
  }finally{
    busy=false;
    document.querySelector('main').inert=false;
    document.querySelector('header').inert=false;
    $('urgent').disabled=false;
  }
}
function avatar(n){
  const designs=[
    ['#ffe2c7','#55332a','#cb673e','M10 22Q6 5 21 6Q35 7 30 22L27 15Q18 17 15 13Z'],
    ['#d8eee6','#44312e','#4e917e','M8 27Q3 5 20 5Q36 5 32 27L27 23L26 15L21 11Q19 16 13 16L13 23Z'],
    ['#e3e4fa','#3f3541','#737ab8','M8 21Q6 11 12 9Q23 1 29 10L32 10L30 20L26 15Q13 19 13 14Z'],
    ['#f9dfdd','#754534','#ad5f65','M8 26Q4 9 14 8Q24 2 30 12L32 25L26 20L25 16Q16 16 15 11L12 22Z'],
    ['#d9e9f8','#40302b','#4d82b5','M9 20Q5 13 10 12Q9 6 16 7Q20 2 25 7Q33 7 30 15L29 19L25 14Q23 16 20 13Q16 16 13 14Z'],
    ['#f1e6bf','#664133','#bf8836','M10 22Q6 15 10 10Q13 5 19 6Q33 5 30 22L27 15L23 16L22 12L20 16H13Z']
  ];
  const [bg,hair,shirt,bangs]=designs[(n-1)%designs.length];
  return `<svg class="avatar" aria-hidden="true" viewBox="0 0 40 40"><rect width="40" height="40" fill="${bg}"/><path fill="${hair}" d="${bangs}"/><path fill="${shirt}" d="M5 41q2-12 15-12t15 12"/><path fill="#ffddbd" d="M17 25h6v6q-3 4-6 0z"/><circle cx="20" cy="19" r="10" fill="#ffdfbf"/><path fill="${hair}" d="${bangs}"/><g fill="#473328"><circle cx="16" cy="20" r="1"/><circle cx="24" cy="20" r="1"/></g><path d="M18 24q2 1.6 4 0" stroke="#98533c" stroke-linecap="round" fill="none"/><path d="M13 22h2m10 0h2" stroke="#f6ad96" stroke-width="1.7" stroke-linecap="round"/></svg>`;
}
function who(r,detail=false){
  let stars='';
  for(let k=1;k<=5;k++) stars+=`<svg viewBox="0 0 24 24" class="${k<=r.rating?'lit':''}"><path d="M12 1.5 15.3 8.1 22.6 9.2 17.3 14.4 18.6 21.8 12 18.3 5.4 21.8 6.7 14.4 1.4 9.2 8.7 8.1Z"/></svg>`;
  return `<div class="${detail?'detail-name':'who'}">${avatar(r.num)}<b>顾客 ${code(r)}</b>
    <span class="stars" aria-label="${r.rating || '无'}星">${r.rating?stars:'未评分'}</span>
    <span class="chip ${labels[r.label]}">${r.label}</span><time>${r.stamp}</time></div>`;
}
function alertBar(count){
  $('notice').classList.toggle('calm',!count);
  $('alert-text').innerHTML=count?`有 <b>${count}</b> 条差评待回复`:'暂无待回复差评';
  $('urgent').hidden=!count;
}
function metrics(){
  $('metrics').innerHTML=Object.entries(labels).map(([name,key])=>{
    const n=key==='all'?items.length:items.filter(r=>r.label===name).length;
    const pct=Math.round(n*100/items.length);
    const graph=key==='all'?'<img src="/static/noodles.svg" alt="">':
      `<div class="ring"><svg viewBox="0 0 66 66"><circle cx="33" cy="33" r="28"/><circle cx="33" cy="33" r="28" pathLength="100" stroke-dasharray="${pct} 100" opacity="${pct?1:0}"/></svg>${pct}%</div>`;
    return `<button data-label="${name}" class="metric ${key}" aria-pressed="${name===category}" title="查看${name}"><div><div class="name">${icon(key)}${name}</div><div class="value">${n}<small>条</small></div></div>${graph}</button>`;
  }).join('');
}
function updateList(){
  const query=$('search').value.toLowerCase().trim();
  filtered=items.filter(r=>(category==='全部评价'||category===r.label)&&(state==='all'||state===r.status)&&
    [r.text,r.dish,...r.tags,code(r)].join(' ').toLowerCase().includes(query));
  if($('sort').value==='old') filtered.reverse();
  if($('sort').value==='bad') filtered.sort((a,b)=>Number(b.label==='差评')-Number(a.label==='差评'));
  if(!filtered.some(r=>r.id===selected)) selected=filtered[0]?.id??null;
  $('count').textContent=filtered.length;
  $('states').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.state===state));
  $('list').innerHTML=filtered.map(r=>`<button class="row" data-id="${r.id}" aria-current="${selected===r.id}">
    ${who(r)}<span class="excerpt">${escapeHTML(r.text)}</span>
    <span class="row-meta"><span class="meta">${icon('bowl')}${r.dish}</span>
    <span class="status ${r.status}">${r.status==='sent'?'已发送':edits.has(r.id)?'未保存':'待回复'}</span></span>
    </button>`).join('') || `<div class="empty">${icon('search')}没有符合条件的评价<button id="clear" class="button">清除筛选</button></div>`;
}
function safety(msg,cls){
  $('safety').className='safety '+cls;
  $('safety').innerHTML=icon(cls?'info':'shield')+escapeHTML(msg);
}
const sessions=new Map();
let recording;
function detail(){
  recording?.abort();
  const r=current(),idx=filtered.findIndex(t=>t.id===selected);
  $('position').textContent=`${idx+1} / ${filtered.length}`;
  $('prev').disabled=idx<=0;
  $('next').disabled=idx<0||idx===filtered.length-1;
  if(!r){
    $('detail').innerHTML=`<div class="empty">${icon('all')}请选择一条评价查看回复</div>`;
    document.body.classList.remove('reading');
    return;
  }
  const intro=`<div class="original">${who(r,true)}<p class="review">${escapeHTML(r.text)}</p><div class="tags"><span class="meta">${icon('bowl')}${r.dish}</span>${r.tags.map(tag=>`<span class="tag">${tag}</span>`).join('')}</div></div>`;
  if(r.status==='sent'){
    $('detail').innerHTML=intro+`<div class="composer"><h2 class="done-title">${icon('check')}已确认发送</h2><p class="done">${escapeHTML(r.draft)}</p><span class="mini">${r.sent_at.replace('T',' ')} · 本地模拟发送记录</span><div class="actions"><span class="hint">${icon('lock')}已发送内容不可更改</span><button class="button primary" id="pending">下一条待回复 ${icon('right')}</button></div></div>`;
    $('pending').onclick=()=>{
      const rest=items.slice(r.num).concat(items.slice(0,r.num)).find(x=>x.status==='draft');
      if(!rest) return flash('本评价包已全部处理完毕。');
      resetFilters();state='draft';selected=rest.id;render();reveal();
    };
    return;
  }
  const source={local:'本地拟稿',deepseek:'DeepSeek 1214',edited:'店主编辑'}[r.source];
  $('detail').innerHTML=intro+`<div class="workbench"><div class="composer">
    <div class="spread"><h2>${icon('stars')}回复草稿 <span class="source">${source}</span></h2>
    <button class="button generate" id="generate">${icon('refresh')}AI 重新生成</button></div>
    <div class="input-area"><textarea id="draft" rows="3" aria-label="编辑回复草稿" maxlength="300" placeholder="请填写回复内容"></textarea>
     <div class="subline"><span id="edit-note"></span><span id="length"></span></div></div>
    <div id="safety" role="status"></div>
    <div class="actions"><span class="hint">${icon('lock')}仅店主确认后模拟发送</span><div class="action-group">
      <button class="button" id="save">${icon('save')}保存草稿</button>
      <button class="button primary" id="preview">${icon('send')}预览并发送</button></div></div>
    </div>
    <aside class="assistant">
      <h2>💬 店主口述 · AI 委婉改稿</h2>
      <div class="presets">
        <button>🤝 更诚恳委婉道歉</button><button>📦 强调改进分装/保温</button>
        <button>🎁 补送小吃致歉</button><button>😊 简短亲切拉近距离</button>
      </div>
      <div id="conversation" role="log"></div>
      <textarea id="idea" aria-label="店主想法" maxlength="300" rows="3" placeholder="直接说想怎么改，比如「下次面和酱分开装，再送份面窝」"></textarea>
      <div class="voice-actions"><button class="button" id="voice">🎙️ 语音说出想法</button>
      <button class="button primary" id="refine">✨ 转成委婉回复</button></div>
    </aside></div>`;
  const field=$('draft');
  field.value=edits.get(r.id)??r.draft;
  function changes(){
    const dirty=field.value!==r.draft;
    if(dirty) edits.set(r.id,field.value); else edits.delete(r.id);
    $('length').textContent=field.value.length+' / 300';
    $('edit-note').textContent=dirty?'修改未保存':'可直接编辑';
    const status=$('list').querySelector('[aria-current=true] .status');
    if(status) status.textContent=dirty?'未保存':'待回复';
    $('preview').disabled=$('save').disabled=!field.value.trim();
    if(!field.value.trim()) safety('请填写不含顾客信息的回复。','warning');
    else if(dirty) safety('保存或预览时将重新检查隐私与用词','warning');
    else safety('已通过隐私与敏感词检查','');
  }
  const session=sessions.get(r.id) || {idea:'', history:[]};
  sessions.set(r.id,session);
  const idea=$('idea'), voice=$('voice'), submit=$('refine'), log=$('conversation');
  idea.value=session.idea;
  idea.oninput=()=>session.idea=idea.value;
  function conversation(){
    const last=session.history.at(-1);
    log.innerHTML=last?
      `<p class="request">${escapeHTML(last.instruction)}</p><p>${escapeHTML(last.summary)}</p>
       <button id="undo">↩ 撤销上一版</button>`:
      '<p>选一句快捷改稿，或用自己的话说说想法。请勿输入顾客个人信息。</p>';
    if(last){
      $('undo').onclick=()=>{
        field.value=session.history.pop().previous;
        changes();conversation();flash('已恢复上一版草稿');
      };
      log.scrollTop=log.scrollHeight;
    }
    const refined=last && last.draft===field.value;
    $('detail').querySelector('.source').textContent=refined?last.source:edits.has(r.id)?'店主编辑':source;
    if(refined)safety('已通过隐私与敏感词检查','');
  }
  field.oninput=()=>{changes();conversation();};
  function refine(instruction){
    if(recording)return flash('请先结束录音。');
    if(!instruction)return idea.focus();
    perform(async()=>{
      submit.textContent='正在润色…';
      try{
        const data=await api(url(r)+'/refine','POST',{instruction,current_draft:field.value,
          revision:r.revision,history:session.history.slice(-3).map(({instruction})=>({instruction}))});
        const online=data.source==='deepseek_1214';
        session.history.push({instruction,previous:data.previous_draft,draft:data.draft,
          summary:data.summary,source:online?'DeepSeek 1214':'本地拟稿'});
        if(session.history.length>8)session.history.shift();
        field.value=data.draft;
        if(idea.value.trim()===instruction)idea.value=session.idea='';
        changes();conversation();
        flash(online?'已按你的想法转成委婉回复':'已采用本地草稿，请核对后再保存。');
      }finally{submit.textContent='✨ 转成委婉回复';}
    });
  }
  submit.onclick=()=>refine(idea.value.trim());
  document.querySelectorAll('.presets button').forEach(b=>b.onclick=()=>refine(b.textContent.split(' ')[1]));
  voice.onclick=()=>{
    if(recording)return recording.stop();
    if(window.SpeechRecognition?.name!=='LocalRecognition')return flash('本地语音服务未加载，请检查 8000 端口或改用打字。');
    const rec=recording=new SpeechRecognition();
    rec.lang='zh-CN';
    rec.onstart=()=>voice.textContent='⏹ 结束录音';
    rec.onresult=e=>{
      const text=idea.value+e.results[0][0].transcript;
      if(text.length>300)return flash('口述后超过 300 字，请缩短后重试。');
      idea.value=session.idea=text;idea.focus();
    };
    rec.onerror=e=>{if(e.error!=='aborted')flash(e.error==='not-allowed'?'请允许浏览器使用麦克风。':'未能转写，请检查麦克风和本地语音服务。');};
    rec.onend=()=>{recording=null;voice.textContent='🎙️ 语音说出想法';};
    rec.start();
  };
  changes();conversation();
  $('generate').onclick=()=>{
    if(edits.has(r.id)||r.source==='edited'){
      dialog('重新生成草稿','<p class="info">新草稿将覆盖这条评价当前的编辑内容。是否继续？</p>','重新生成',()=>{modal.close();generate(r);});
    }else generate(r);
  };
  $('save').onclick=()=>perform(async()=>{await save(r);flash('草稿已保存，尚未发送。');});
  $('preview').onclick=()=>perform(async()=>{
    const saved=await save(r);
    const preview=await api(url(saved)+'/preview','POST',{revision:saved.revision});
    dialog('确认发送回复',`${who(saved)}<p class="info">${escapeHTML(saved.text)}</p><div class="box">${escapeHTML(preview.draft)}</div>
      <p class="info">请核对措辞和隐私。确认后将记为已发送，无法再编辑。本次为本地模拟，不会发往外卖平台。</p>`,
      '确认发送',async()=>{
        const res=await api(url(saved)+'/send','POST',{revision:saved.revision,confirmed:true,token:preview.token});
        modal.close();
        sessions.delete(saved.id);replace(res.item);edits.delete(saved.id);
        state=state==='draft'?'all':state;
        alertBar(res.alerts.count);render();reveal();
        flash('已确认，模拟发送记录已保存。');
      },'返回修改');
  });
}
function replace(row){
  const idx=items.findIndex(i=>i.id===row.id);
  version+=row.revision-items[idx].revision;
  items[idx]=row;
}
async function save(r){
  if(!edits.has(r.id))return r;
  const saved=await api(url(r)+'/draft','PUT',{revision:r.revision,draft:edits.get(r.id)});
  replace(saved);edits.delete(r.id);updateList();detail();
  return saved;
}
function generate(r){
  perform(async()=>{
    const b=$('generate');b.disabled=true;b.innerHTML=icon('refresh','spin')+'生成中…';
    try{
      const result=await api(url(r)+'/generate','POST',{revision:r.revision});
      sessions.delete(r.id);replace(result);edits.delete(r.id);updateList();detail();
      flash(result.source==='deepseek'?'DeepSeek 已生成新草稿，请核对。':'模型不可用或输出未通过检查，已采用本地草稿。');
    }finally{b.disabled=false;b.innerHTML=icon('refresh')+'AI 重新生成';}
  });
}
function resetFilters(){
  category='全部评价';state='all';$('search').value='';$('sort').selectedIndex=0;
  $('sort-label').textContent='最新优先';selected=null;
}
function render(){
  metrics();updateList();detail();
}
function reveal(){
  const list=$('list'),row=list.querySelector('[aria-current=true]');
  if(!row||!list.offsetHeight)return;
  const delta=row.getBoundingClientRect().top-list.getBoundingClientRect().top;
  if(delta<0)list.scrollTop+=delta;
  if(delta+row.offsetHeight>list.clientHeight)list.scrollTop+=delta+row.offsetHeight-list.clientHeight;
}
function select(id,open=true){
  selected=id;
  $('list').querySelector('[aria-current=true]')?.setAttribute('aria-current','false');
  $('list').querySelector(`[data-id="${id}"]`)?.setAttribute('aria-current','true');
  detail();
  if(mobile()&&open){document.body.classList.add('reading');window.scrollTo(0,0);}
  reveal();
}
function filter(){
  selected=null;render();$('list').scrollTop=0;
}
async function load(id,reset=true){
  const data=await api('/api/reviews?pack_id='+id);
  items=data.items;
  packId=id;localStorage.setItem('txj-pack',String(id));
  version=items.reduce((sum,r)=>sum+r.revision,0);
  $('pack-name').textContent=packs.find(p=>p.id===id).name;
  if(reset){resetFilters();document.body.classList.remove('reading');$('list').scrollTop=0;}
  alertBar(data.alerts.count);render();
  if(!reset)reveal();
}
function dialog(title,body,ok,action,cancel='取消'){
  $('modal-title').textContent=title;
  $('modal-body').innerHTML=body+'<p role="alert" class="error" id="dialog-error"></p>'+(ok?`<div class="modal-actions"><button id="cancel" class="button">${cancel}</button><button class="button primary" id="accept">${ok}</button></div>`:'');
  if(ok){
    $('cancel').onclick=()=>modal.close();
    $('accept').onclick=async()=>{
      const btn=$('accept');btn.disabled=true;
      try{await action();}
      catch(e){$('dialog-error').textContent=e.message||'操作失败，请重试。';}
      finally{btn.disabled=false;}
    };
  }
  modal.showModal();
}
$('close').onclick=()=>modal.close();
$('pack-choice').onclick=()=>perform(async()=>{
  packs=await api('/api/packs');
  dialog('切换评价包',`<p class="info">每个评价包独立保存草稿和发送记录。</p>`+packs.map(p=>`<div class="pack">
    <button data-pack="${p.id}" class="${p.id===packId?'selected':''}">${icon(p.id===packId?'check':'database')}<span><b>${p.name}</b> · ${p.count} 条<small>${p.description} · ${p.negative} 条差评待回复</small></span></button>
    ${p.file?`<a href="/api/examples/${p.file}" download>下载 ${p.file.split('.').pop().toUpperCase()}</a>`:''}</div>`).join(''));
  document.querySelectorAll('[data-pack]').forEach(b=>b.onclick=()=>perform(async()=>{await load(Number(b.dataset.pack));modal.close();}));
});
$('import').onclick=()=>{
  dialog('导入评价',`<label class="file">${icon('upload')}<b id="file-name">选择文件或拖放到此处</b><span class="mini">CSV / JSON · 最多 500 条 · 不超过 1 MB</span><input type="file" id="file" accept=".csv,.json" aria-label="选择评价文件"></label>
    <p class="info">必填「评价内容」或 text，可选「星级」或 rating（1–5）和「菜品」或 dish。JSON 请使用对象数组。</p>
    <p class="info">导入后创建独立评价包。请先移除顾客信息，仅导入有权处理的评价。</p>
    <a href="/api/examples/demo_lunch.csv" download>下载 CSV 示例</a>　<a href="/api/examples/demo_flavor.json" download>下载 JSON 示例</a>`,'导入并分类',async()=>{
      const file=$('file').files[0];if(!file)throw Error('请选择一个文件。');
      if(file.size>1048576)throw Error('文件不能超过 1 MB。');
      const form=new FormData();form.append('file',file);
      const info=await api('/api/import','POST',form);
      packs=await api('/api/packs');await load(info.pack_id);modal.close();
      flash(`已导入 ${info.count} 条评价，${info.alerts.count} 条差评待回复。`);
    });
  $('file').onchange=()=>{$('file-name').textContent=$('file').files[0]?.name||'选择文件或拖放到此处';$('dialog-error').textContent='';};
};
$('urgent').onclick=()=>{
  resetFilters();category='差评';state='draft';filter();
  if(selected)select(selected);
};
$('metrics').onclick=e=>{
  const b=e.target.closest('[data-label]');if(!b)return;
  category=b.dataset.label;filter();
};
$('states').onclick=e=>{if(e.target.dataset.state){state=e.target.dataset.state;filter();}};
$('list').onclick=e=>{
  const b=e.target.closest('[data-id]');
  if(b)select(Number(b.dataset.id));
  if(e.target.id==='clear'){resetFilters();filter();}
};
$('prev').onclick=()=>select(filtered[filtered.findIndex(r=>r.id===selected)-1].id);
$('next').onclick=()=>select(filtered[filtered.findIndex(r=>r.id===selected)+1].id);
$('back').onclick=()=>{recording?.abort();document.body.classList.remove('reading');reveal();};
$('search').oninput=filter;
$('sort').onchange=()=>{$('sort-label').textContent=$('sort').selectedOptions[0].text;filter();};
perform(async()=>{
  packs=await api('/api/packs');
  const id=Number(localStorage.getItem('txj-pack'));
  await load(packs.some(p=>p.id===id)?id:packs[0].id);
});
// Keep the pending count current across tabs without interrupting a manual edit.
setInterval(async()=>{
  if(document.hidden||busy||modal.open)return;
  try{
    const fresh=await api('/api/packs');
    if(busy||modal.open)return;
    const active=fresh.find(p=>p.id===packId);
    if(!active)return;
    if(fresh.length>packs.length&&fresh.at(-1).negative)flash('新评价包有差评待回复，可从顶部切换查看。');
    packs=fresh;
    if(active.version!==version){
      alertBar(active.negative);
      if(!edits.size&&!recording&&!$('idea')?.value)await perform(()=>load(packId,false));
    }
  }catch{ /* A temporary connection loss must not erase an unsaved edit. */ }
},3000);
