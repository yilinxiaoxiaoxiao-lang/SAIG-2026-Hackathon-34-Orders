'use strict';
function staffLogin(){
  if(modal.dataset.view==='login')return;
  openModal('店员登录',`<form id="login" class="entry"><label>店员口令<input autocomplete="current-password" required type="password" name="pin"></label><button class="primary">进入工作台</button></form>`,'login');
  $('#login').onsubmit=async e=>{
    e.preventDefault();
    try{await api('staff','POST',{pin:e.target.pin.value});location.reload()}catch(e){warn(e)}
  };
}
function printSheet(html){
  $('#printArea').innerHTML=html;
  window.print();
}
const emptyState = text=>`<div class="cartEmpty"><img src="/static/images/empty.svg" alt="">${text}</div>`;
