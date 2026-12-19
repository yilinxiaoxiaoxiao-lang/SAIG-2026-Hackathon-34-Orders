'use strict';
const care=(()=>{
  const labels=['不吃辣','不要葱/香菜','鱼籽/海鲜过敏','芝麻过敏','开车/小孩不碰酒精'];
  const el=id=>document.getElementById(id);
  function read(key){
    try{return JSON.parse(localStorage.getItem('txj.'+key))}catch{return null}
  }
  function save(key,value){
    try{localStorage.setItem('txj.'+key,JSON.stringify(value))}catch{}
  }
  const prefs=new Set(Array.isArray(read('shield'))?read('shield'):[]);
  const has=i=>prefs.has(i);
  let last=read('lastMeal'), separate=true, config;
  const packText='打包面酱分装';
  const requests=['要温水','要纸巾','要醋与蒜水'];
  function warnings(d){
    const text=d.name+' '+d.description;
    return [has(0)&&/辣/.test(text)&&(/微辣/.test(text)?'微辣':'有辣味'),
      has(1)&&/葱|香菜/.test(text)&&'含葱或香菜',
      has(2)&&/鱼籽|海鲜|虾|蟹|贝类/.test(text)&&(/鱼籽/.test(text)?'含鱼籽':'含海鲜'),
      has(3)&&/芝麻|麻酱/.test(text)&&(/麻酱/.test(text)?'含芝麻酱':'含芝麻'),
      has(4)&&/米酒|酒精/.test(text)&&'含少量米酒酒精'].filter(Boolean);
  }
  function badge(d){
    const tags=warnings(d);
    return tags.length?'<span class="careWarn">⚠️ '+tags.join(' · ')+'</span>':'';
  }
  function preset(d,option){
    return d.category==='面食'&&((has(0)&&option==='免辣')||(has(1)&&['不要葱花','不要香菜'].includes(option)));
  }
  async function queue(){
    const bar=el('queueBar');
    if(!config.online())return bar.textContent='离线演示 · 暂无实时排队信息';
    try{
      const r=await fetch('/api/queue',{cache:'no-store',signal:AbortSignal.timeout(7000)});
      if(!r.ok)throw Error();
      const q=await r.json();
      bar.textContent='⏱️ 前面还有 '+q.waiting_orders+' 单 · 预计约 '+q.est_minutes+' 分钟出餐';
    }catch{bar.textContent='暂时无法获取排队信息'}
  }
  function pack(active){
    return active?'<label class="packCare"><input type="checkbox" data-pack '+(separate?'checked':'')+'> 打包默认面酱分装（防坨好拌开）</label>':'';
  }
  function orderNote(raw,active){
    const note=raw.trim();
    return active&&separate&&!note.includes(packText)?[note,packText].filter(Boolean).join('，'):note;
  }
  const find=id=>config.menu().find(d=>d.id===id&&d.available!==false);
  function pair(lines){
    const food=lines.map(l=>find(l.id));
    if(!food.some(d=>d&&(d.category==='面食'||/豆皮|面窝/.test(d.name)))||food.some(d=>d?.category==='饮品'))return '';
    const drinks=['冰镇酸梅汤','桂花米酒'].map(name=>config.menu().find(d=>d.name===name&&d.available!==false))
      .filter(d=>d&&!(has(4)&&/酒/.test(d.name)));
    if(!drinks.length)return '';
    const price=d=>'¥'+baseCents(d)/100;
    return `<div class="carePair">🥢 吃干面配口${drinks.map(d=>d.name+'（'+price(d)+'）').join('或')}更顺口，顺手带一杯？
      <div>${drinks.map(d=>`<button data-drink="${d.id}">+ ${d.name.replace('冰镇','')} ${price(d)}</button>`).join('')}</div></div>`;
  }
  function calls(){
    return `<div class="careCalls"><strong>🔔 桌边轻呼叫</strong>
      ${config.table?' · '+config.table+'号桌':'<input aria-label="呼叫桌号" placeholder="填桌号" inputmode="numeric" maxlength="3">'}
      <div>${['💧温水','🧻纸巾','🧄醋和蒜水'].map((v,i)=>`<button data-call="${i}">${v}</button>`).join('')}</div><small role="status"></small></div>`;
  }
  async function call(b){
    const box=b.closest('.careCalls'), msg=box.querySelector('small');
    const table=config.table||box.querySelector('input').value.trim();
    if(!config.online())return msg.textContent='离线演示，未通知店员';
    if(!/^[0-9]{1,3}$/.test(table))return msg.textContent='请先填写数字桌号';
    b.disabled=true;
    try{
      const r=await fetch('/api/service-call',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({table_no:table+'号桌',request:requests[b.dataset.call]})});
      if(!r.ok)throw Error();
      msg.textContent='已通知店员，马上送来';
    }catch{msg.textContent='未确认送达，请联系店员'}finally{b.disabled=false}
  }
  function remember(items,note,total,mode,packed){
    last={items:items.map(({id,qty,options,addons,note})=>({id,qty,options,addons,note,name:config.menu().find(d=>d.id===id)?.name})),note,total,mode,packed};
    save('lastMeal',last);
    separate=true;
    repeatBar();
  }
  function repeatBar(){
    const first=last?.items?.[0];
    let text='老街坊，试试热卖搭配';
    if(first){
      const specs=[...first.options,...first.addons.map(a=>'+'+a.name)].join('·');
      text='上次老规矩：'+first.name+(specs?'（'+specs+'）':'')+' 共 '+last.items.reduce((n,l)=>n+l.qty,0)+' 份 · ¥'+(last.total/100).toFixed(2);
    }
    el('repeatBar').innerHTML='<span>⚡ '+esc(text)+'</span><button data-repeat>'+(first?'一键加入餐单':'按热卖老规矩试一单')+'</button>';
  }
  const plain=id=>({id,qty:1,options:[],addons:[],note:''});
  function repeat(){
    const meal=last||{items:[plain(2),plain(9)],note:'',mode:'堂食',packed:true};
    const lines=[];
    for(const item of meal.items){
      const d=find(item.id);
      if(!d||(item.name&&item.name!==d.name))return alert('菜品已调整或售罄，请重新选择');
      const options=d.spec_groups.flatMap(g=>g.options||[]);
      const extras=d.spec_groups.flatMap(g=>g.addons||[]);
      if(item.options.some(o=>!options.includes(o))||item.addons.some(a=>!extras.some(x=>x.name===a.name&&x.cents===a.cents)))return alert('规格已调整，请重新选择');
      if(!last)item.options=options.filter(o=>preset(d,o));
      if(warnings(d).length&&!confirm(d.name+'：'+warnings(d).join('、')+'。请向店员核实，仍要加入吗？'))return;
      const {name,...line}=item;
      lines.push(line);
    }
    if(config.add(lines,meal))separate=meal.packed;
    config.render();
  }
  function init(settings){
    config=settings;
    el('shield').innerHTML='<strong>🛡️ 忌口护盾</strong>'+labels.map((l,i)=>`<button data-pref="${i}" aria-pressed="${has(i)}">${l}</button>`).join('');
    repeatBar();
    queue();setInterval(queue,8000);
    document.addEventListener('change',e=>{
      if(e.target.matches('[data-pack]')){separate=e.target.checked;config.changed()}
    });
    document.addEventListener('click',e=>{
      const b=e.target.closest('button');
      if(!b||b.disabled||config.busy())return;
      const x=b.dataset;
      if('pref' in x){
        const i=+x.pref;
        if(has(i))prefs.delete(i);else prefs.add(i);
        save('shield',[...prefs]);b.setAttribute('aria-pressed',has(i));
        config.render();
      }else if(x.drink&&find(+x.drink)){
        config.add([plain(+x.drink)]);config.render();
      }else if('repeat' in x)repeat();
      else if('call' in x)call(b);
    });
  }
  return {init,badge,preset,pack,pair,calls,orderNote,remember,get packed(){return separate},reset(){separate=true}};
})();
