'use strict';
const baseCents = d => d.cents ?? d.price_cents;
const unitCents = (d,line) => baseCents(d)+line.addons.reduce((n,a)=>n+a.cents,0);
const variantKey = ({id,options=[],addons=[],note=''}) => JSON.stringify([id,options,addons,note]);
function specLabels(line){
  const labels=[...(line.options||[]),...(line.addons||[]).map(a=>'+'+a.name)];
  if(line.note)labels.push('备注／'+line.note);
  return labels.length?'<div class="specLabels">'+labels.map(esc).join(' · ')+'</div>':'';
}
function specForm(d){
  return d.spec_groups.map((g,index)=>{
    const choices=g.addons||g.options;
    return `<section class="specGroup"><strong>${esc(g.title)}</strong>
      <small>${g.multiple?'可多选':''}</small><div class="chips">
      ${choices.map((a,i)=>`<button type="button" data-group="${index}" data-choice="${i}" aria-pressed="${care.preset(d,a)}">${g.addons?esc(a.name)+' <span>+¥'+(a.cents/100).toFixed(2)+'</span>':esc(a)}</button>`).join('')}
      </div></section>`;
  }).join('')+`<input id="itemNote" aria-label="单品备注" maxlength="40" placeholder="单品备注（选填，限 40 字）">`;
}
function bindSpecs(root,d,add){
  const pick=root.querySelector('#pick'), input=root.querySelector('#itemNote');
  function selection(){
    const line={id:d.id,options:[],addons:[],note:input.value.normalize('NFKC').trim()};
    for(const b of root.querySelectorAll('[data-group][aria-pressed="true"]')){
      const g=d.spec_groups[b.dataset.group], i=b.dataset.choice;
      if(g.addons)line.addons.push(g.addons[i]);else line.options.push(g.options[i]);
    }
    return line;
  }
  function update(){
    if(!pick.disabled)pick.textContent='加入餐单 · ¥'+(unitCents(d,selection())/100).toFixed(2);
  }
  root.querySelectorAll('[data-group]').forEach(b=>b.onclick=()=>{
    const selected=b.getAttribute('aria-pressed')==='true';
    if(!d.spec_groups[b.dataset.group].multiple)
      b.parentElement.querySelectorAll('button').forEach(s=>s.setAttribute('aria-pressed','false'));
    b.setAttribute('aria-pressed',String(!selected));
    update();
  });
  pick.onclick=()=>add(selection());
  update();
}
