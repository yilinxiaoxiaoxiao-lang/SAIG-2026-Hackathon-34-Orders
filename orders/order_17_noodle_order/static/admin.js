'use strict';
let stock=[],tab='all',inventoryFetch=0,busy=false;
async function refreshStock(){
  const seq=++inventoryFetch;
  try{
    const {items}=await api('menu');
    if(seq!==inventoryFetch)return;
    stock=items;renderStock();
  }catch(e){warn(e)}
}
function renderStock(){
  const on=stock.filter(d=>d.available).length;
  $('#inventoryTabs').innerHTML=[['all','全部',stock.length],['open','在售',on],['sold','售罄',stock.length-on]]
    .map(([key,label,n])=>`<button data-tab="${key}" aria-pressed="${key===tab}">${label} ${n}</button>`).join('');
  const rows=stock.filter(d=>(tab==='all'||(tab==='open')===d.available)&&d.name.includes($('#filter').value.trim()));
  $('#inventory').innerHTML=rows.map(d=>`<article class="stockRow" data-key="${d.id}">
    <div class="inline nameCell"><img class="thumb" alt="" src="${photo(d)}"><strong>${esc(d.name)}</strong></div>
    <div class="kind">${d.category}</div>
    <strong class="stockPrice">¥${d.price}</strong>
    <div><span class="state ${d.available?'ready':'pending'}">${d.available?'在售':'售罄'}</span></div>
    <div class="inline actions"><button class="edit" data-edit="${d.id}" aria-label="修改${esc(d.name)}价格">${icon('edit')}改价</button>
      <button class="outline" data-toggle="${d.id}">${d.available?'标记售罄':'恢复在售'}</button></div></article>`).join('')||emptyState('没有符合条件的菜品');
}
$('#inventoryTabs').onclick=e=>{
  const b=e.target.closest('[data-tab]');if(b){tab=b.dataset.tab;renderStock()}
};
$('#filter').oninput=renderStock;
async function saveDish(d,fields,message,b){
  if(busy)return;
  busy=true;b.disabled=true;
  try{
    await api(d?'menu/'+d.id:'menu',d?'PATCH':'POST',d?{...fields,version:d.version}:fields);
    if(modal.open)closeModal();
    if(!d){tab='all';$('#filter').value=''}
    await refreshStock();toast(message);
  }catch(e){warn(e);if(e.status===409)await refreshStock()}
  finally{busy=false;b.disabled=false}
}
function edit(d){
  openModal(d?'修改价格':'新增菜品',`<form class="entry" id="editForm">
    ${d?`<div class="inline"><img class="thumb" src="${photo(d)}" alt=""><strong>${esc(d.name)}</strong></div>`:
    `<label>菜品名称<input required name="name" maxlength="20" placeholder="填写菜名"></label>
    <label>分类<select name="category"><option>面食</option><option>小吃</option><option>饮品</option></select></label>
    <label>菜品描述<input name="description" maxlength="46" placeholder="食材与口味，可不填"></label>
    <label>配图<select name="photo"><option value="0">通用餐碗插画</option>${stock.filter(i=>i.id<=9).map(i=>`<option value="${i.photo}">${esc(i.name)}</option>`).join('')}</select></label>`}
    <label>单价（元）<input name="price" type="number" min="0.01" max="9999" step="0.01" inputmode="decimal" required value="${d?d.price:''}" placeholder="0.00"></label>
    <p class="muted">保存后顾客菜单会同步更新，已提交的订单保留原价。</p>
    <button class="primary wide">${d?'保存价格':'新增并上架'}</button></form>`,'edit');
  const f=$('#editForm');
  if(d){f.elements.price.focus();f.elements.price.select()}
  f.onsubmit=e=>{
    e.preventDefault();
    const data=Object.fromEntries(new FormData(f));
    if(!d)data.photo=+data.photo;
    saveDish(d,data,d?'价格已更新':'菜品已上架',f.querySelector('button'));
  };
}
$('#inventory').onclick=e=>{
  const b=e.target.closest('button');if(!b||busy)return;
  const d=stock.find(x=>x.id===+(b.dataset.toggle||b.dataset.edit));
  if(b.dataset.edit)edit(d);else saveDish(d,{available:!d.available},d.name+(d.available?'已售罄':'已恢复在售'),b);
};
$('#create').onclick=()=>edit(null);
$('#getQR').onclick=()=>{
  openModal('扫码点单',`<form class="entry" id="qrForm"><label>桌号（选填）<input name="table" inputmode="numeric" maxlength="3" pattern="[0-9]{0,3}" placeholder="留空生成通用点单码"></label>
  <div id="qrCard"></div><p class="muted">请让手机和本机连接同一网络，并确认手机可访问上方地址。</p>
  <button type="button" id="printQR" class="primary" disabled>${icon('print')}打印点单码</button></form>`,'qr');
  const f=$('#qrForm'), card=$('#qrCard'), print=$('#printQR');
  let serial=0;
  async function showQR(){
    const seq=++serial, table=f.elements.table.value;
    print.disabled=true;card.innerHTML='';
    if(!f.reportValidity())return;
    try{
      const q='qr?table='+table;
      const {url}=await api(q);
      if(seq!==serial)return;
      card.innerHTML=`<div class="qrPrint"><h3>陶仙居 · ${table?table+' 号桌':'扫码点单'}</h3>
        <img src="/api/${q}&image=true" alt="顾客扫码点单二维码"><p class="muted">${esc(url)}</p></div>`;
      await card.querySelector('img').decode();
      if(seq===serial)print.disabled=false;
    }catch(e){if(seq===serial)warn(e)}
  }
  f.oninput=showQR;f.onsubmit=e=>{e.preventDefault();showQR()};
  print.onclick=()=>printSheet(card.innerHTML);
  showQR();
};
api('qr').catch(warn);
refreshStock();
watch(t=>{if(t!=='orders')return refreshStock()});
