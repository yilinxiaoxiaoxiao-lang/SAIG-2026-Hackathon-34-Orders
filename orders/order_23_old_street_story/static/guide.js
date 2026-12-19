'use strict';
const $=id=>document.getElementById(id);
const paths={
 book:'M12 6C9 4 5 4 2 5v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1v14',
 search:'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0M15.5 15.5 21 21',
 left:'M15 5 8 12l7 7',right:'m9 5 7 7-7 7',close:'M5 5l14 14M19 5 5 19',
 list:'M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5',
 sort:'M6 4v16m-4-4 4 4 4-4M12 5h10m-10 6h7m-7 6h4',
 calendar:'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h2m4 0h2m-8 3h2',
 pin:'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 headphones:'M3 16v-4a9 9 0 0 1 18 0v4M3 14a2 2 0 0 1 2-2h2v8H5a2 2 0 0 1-2-2zM21 14a2 2 0 0 0-2-2h-2v8h2a2 2 0 0 0 2-2z',
 mic:'M9 5a3 3 0 1 1 6 0v7a3 3 0 0 1-6 0zM5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-4 0h8',
 send:'M21 3 3 10l7.5 3.5L14 21zM10.5 13.5 21 3',refresh:'M4 11a8 8 0 1 1 2 7M4 5v6h6',
 shield:'M12 2 3 6v5c0 6 5 9 9 11 4-2 9-5 9-11V6zM8 12l3 3 5-6',
 play:'M6 4 20 12 6 20z',stop:'M5 5h14v14H5z',
 speak:'M3 9h4l5-5v16l-5-5H3zM16 8a6 6 0 0 1 0 8M19 5a10 10 0 0 1 0 14',
 download:'M12 3v12m-5-5 5 5 5-5M4 15v6h16v-6',
 link:'M14 3h7v7m-1-6L10 14m0-10H4v16h16v-6',
 file:'M5 2h10l5 5v15H5zM14 2v6h6M9 12h7m-7 4h5'
};
function icon(k){return '<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="'+(['play','stop'].includes(k)?'currentColor':'none')+'"><path d="'+paths[k]+'"/></svg>'}
document.querySelectorAll('[data-icon]').forEach(n=>n.innerHTML=icon(n.dataset.icon));
const lex={
 lead:['🚶 领队问你 · 点一个接着聊','🚶 Your turn · Pick a reply'],autoRead:['🔊 自动语音领读','🔊 Auto-read'],
 credit:['江岸区墨以文化 · 汉口百年建筑导览','Moyi Culture · Historic Hankou'],catalog:['建筑图录','Buildings'],
 find:['搜索建筑名称或街道','Search names or streets'],allRefs:['史实出处清单','All sources'],auto:['自动','Auto'],sort:['按年代','By year'],order:['按序号','By stop'],
 guide:['老街讲解员','Street guide'],dual:['双语导览','Bilingual'],refs:['史实出处','Sources'],sourceList:['史实出处清单','Historical sources'],
 pause:['暂停','Pause'],resume:['继续','Resume'],loading:['正在合成…','Loading…'],
 cloud:['🎙️ 百炼真人讲解','🎙️ Bailian voice'],localVoice:['浏览器朗读','Browser voice'],
 play:['播放讲解','Play guide'],stop:['停止播放','Stop'],speed:['切换朗读速度','Change reading speed'],read:['朗读此条','Read aloud'],
 prev:['上一站','Previous stop'],next:['下一站','Next stop'],art:['导览插画','Illustration'],close:['关闭','Close'],mic:['语音提问','Ask by voice'],
 ask:['问问这栋建筑的故事…','Ask about this building…'],send:['发送','Send'],verified:['讲解依据公开史料，点击出处可查原文','Based on public records. Tap a source to verify.'],
 reset:['重置对话','Reset chat'],download:['下载清单','Download list'],allInfo:['10 个点位 · 公开名录、出版物与报道。插画为 AI 示意，不作史料依据。','10 stops · Official records, publications and reporting. AI illustrations are interpretive, not historical evidence.'],
 noMatch:['没有匹配的建筑，请换个名称。','No matches. Try another name.'],searching:['正在核对史料…','Checking sources…'],
 network:['暂时无法连接讲解服务，请重试。','Guide unavailable. Please try again.'],scope:['核查范围','Search scope'],
 scopeNote:['仅列出核查范围。以下资料不能证实提问中的说法。','These references show the scope of the search. They do not substantiate the claim.'],
 noVoice:['当前设备没有可用的对应语音，请阅读文字讲解。','No suitable voice is available. The transcript is shown.'],
 noMic:['语音识别不可用，请点击快捷问题或输入文字。','Voice input unavailable. Pick a question or type below.'],
 listening:['正在听，请说话…','Listening…'],stopMic:['停止语音识别','Stop listening'],ext:['江汉区延伸点','Jianghan District'],
 autoInfo:['自动模式按提问语言作答，语音识别沿用当前导览语言。','Answers follow your question. Dictation uses the current guide language.']
};
let sites=[],refs={},active,language='zh',mode='auto',sorted=false,rate=1,rec=null,timer,request=null,spoken=null,turns=[],autoRead=false;
const t=k=>lex[k][language==='en'?1:0];
const shortNames=['巴公房子','八七会议会址','宋庆龄汉口旧居','中共中央机关旧址','平和打包厂旧址','江汉关大楼','新泰大楼','俄国巡捕房旧址','惠罗公司旧址','盐业银行大楼'];
const shortEnglish=['Bagong House','August 7th Conference','Soong’s Residence','CPC Headquarters','Pinghe Packing Plant','Customs House','Xintai Building','Yuantai Building','Huiluo Company','Salt Bank'];
const streets=['鄱阳街','鄱阳街139号','沿江大道162号','胜利街163号','青岛路10–12号','沿江大道129号','沿江大道与兰陵路口','黎黄陂路8号','黎黄陂路7号','中山大道988号'];
const roads=['Poyang St','139 Poyang St','162 Yanjiang Ave','163 Shengli St','10–12 Qingdao Rd','129 Yanjiang Ave','Yanjiang & Lanling','8 Lihuangpi Rd','7 Lihuangpi Rd','988 Zhongshan Ave'];
function el(tag,cls,txt){const n=document.createElement(tag);if(cls)n.className=cls;if(txt!=null)n.textContent=txt;return n}
function label(n,s){n.title=s;n.setAttribute('aria-label',s)}
function toast(s){clearTimeout(timer);$('notice').textContent=s;$('notice').hidden=false;timer=setTimeout(()=>$('notice').hidden=true,4200)}
function localize(){
 document.documentElement.lang=language==='zh'?'zh-CN':'en';
 document.querySelectorAll('[data-t]').forEach(n=>n.textContent=t(n.dataset.t));
 document.querySelectorAll('[data-label]').forEach(n=>label(n,t(n.dataset.label)));
 document.querySelectorAll('[data-lang]').forEach(n=>n.setAttribute('aria-pressed',String(n.dataset.lang===mode)));
 $('search').placeholder=t('find');$('question').placeholder=t('ask');$('auto').title=t('autoInfo');
}
function art(node,id){
 node.classList.toggle('mainArt',id===0);
 node.style.setProperty('--px',((id-1)%3)*50+'%');
 // The hand-drawn plate has slightly taller top and middle rows.
 node.style.setProperty('--py',[0,52.5,100][Math.floor((id-1)/3)]+'%');
}
function ordered(){return sorted?[...sites].sort((a,b)=>a.year-b.year):sites}
function renderNav(focus=false){
 const list=$('sites'),term=$('search').value.toLocaleLowerCase().trim();
 $('sort').querySelector('span').textContent=t(sorted?'order':'sort');
 $('sort').setAttribute('aria-pressed',String(sorted));
 list.replaceChildren();
 for(const b of ordered()){
   const i=b.art,zh=language==='zh';
   if(![b.zh,b.en,...b.aliases,b.facts.location.zh,b.facts.location.en,String(b.year)].join(' ').toLowerCase().includes(term))continue;
   const button=el('button','station'),thumb=el('span','thumb'),info=el('span'),meta=el('small');
   const name=zh?shortNames[i]:shortEnglish[i];
   button.setAttribute('aria-current',String(b===active));label(button,b[language]);
   if(document.body.classList.contains('mobileTour') && b.photos?.length){
     const img=el('img');img.src=b.photos[0].url;img.alt='';thumb.append(img);
   }else art(thumb,i);
   meta.append(el('b','',b.year_label[language]),el('em'),el('span','',zh?streets[i].replace(/[0-9–]+号/,''):roads[i].replace(/^[0-9–]+ /,'')));
   info.append(el('strong','',name),meta);button.append(thumb,info);
   button.onclick=()=>{closeRail();visit(b)};list.append(button);
 }
 if(!list.childElementCount)list.append(el('p','empty',t('noMatch')));
 const selected=list.querySelector('[aria-current=true]');
 if(focus&&selected){
   if(selected.offsetTop<list.scrollTop)list.scrollTop=selected.offsetTop-4;
   if(selected.offsetTop+selected.offsetHeight>list.scrollTop+list.clientHeight)list.scrollTop=selected.offsetTop+selected.offsetHeight-list.clientHeight+6;
 }
}
function showSources(ids,heading,scope=false,records=refs){
 const all=!ids;
 $('context').textContent=all?t('allInfo'):scope?t('scopeNote'):heading;
 $('viewAll').hidden=all;$('links').replaceChildren();
 for(const id of ids||Object.keys(refs)){
   const r=records[id],a=el('a','source');a.href=r.url;a.target='_blank';a.rel='noopener noreferrer';
   const title=el('b','',language==='zh'?r.title:r.en),arrow=el('i');arrow.innerHTML=icon('link');title.append(arrow);
   a.append(el('small','',id+'  ·  '+r.publisher),title,el('p','',language==='zh'?r.locator:r.title));$('links').append(a);
 }
 $('links').scrollTop=0;
 if(!$('sources').open)$('sources').showModal();
}
function paintPlayer(){
 const main=$('play'),active=spoken?.button===main;
 main.setAttribute('aria-pressed',String(active&&!spoken.paused&&!!spoken.engine));
 main.innerHTML=icon(active?'stop':'play')+'<span>'+t(active?'stop':'play')+'</span><span aria-hidden="true" class="bars">'+[6,13,18,10,15,7].map((h,i)=>'<b style="height:'+h+'px;animation-delay:-'+i*.18+'s"></b>').join('')+'</span>';
 if(!spoken)return;
 const {button,badge,pause,engine,paused}=spoken;
 if(!active){button.innerHTML=icon('stop');label(button,t('stop'))}
 badge.textContent=t(engine||'loading');
 pause.hidden=!engine;
 pause.textContent=t(paused?'resume':'pause');
}
function stopAudio(){
 const old=spoken;spoken=null;
 if(old){
   old.controller.abort();
   if(old.audio){old.audio.pause();old.audio.removeAttribute('src');URL.revokeObjectURL(old.url)}
   if(old.u)window.speechSynthesis.cancel();
   old.pause.remove();old.badge.remove();
   if(old.button!==$('play')){old.button.innerHTML=icon('speak');label(old.button,t('read'))}
 }
 paintPlayer();
}
function failedVoice(session){
 if(spoken===session){stopAudio();toast(t('noVoice'))}
}
function browserVoice(session){
 const synth=window.speechSynthesis;
 if(!synth||!window.SpeechSynthesisUtterance)return failedVoice(session);
 const {text,lang}=session,u=new SpeechSynthesisUtterance(text);
 u.lang=lang==='zh'?'zh-CN':'en-US';u.rate=rate;
 const voices=synth.getVoices(),voice=voices.find(v=>v.lang.replace('_','-').toLowerCase()===u.lang.toLowerCase())||voices.find(v=>v.lang.toLowerCase().startsWith(lang));
 if(voice)u.voice=voice;
 session.u=u;session.engine='localVoice';paintPlayer();
 u.onend=()=>{if(spoken===session)stopAudio()};
 u.onerror=()=>failedVoice(session);
 try{synth.speak(u)}catch{failedVoice(session)}
}
async function speak(text,lang,button,fallback=false){
 const same=spoken?.button===button;stopAudio();endMic();if(same)return;
 const pause=el('button','voicePause'),badge=el('span','voiceBadge');
 badge.setAttribute('role','status');button.after(pause,badge);
 const controller=new AbortController();
 const session=spoken={button,text,lang,controller,pause,badge,paused:false};
 pause.onclick=async()=>{
   if(spoken!==session)return;
   session.paused=!session.paused;
   const player=session.audio||window.speechSynthesis;
   try{
     if(session.paused)player.pause();
     else if(session.audio)await player.play();
     else player.resume();
     paintPlayer();
   }catch{failedVoice(session)}
 };
 paintPlayer();
 if(fallback)return browserVoice(session);
 const timer=setTimeout(()=>controller.abort(),22000);
 let blob;
 try{
   const response=await fetch('/api/tts',{method:'POST',headers:{'Content-Type':'application/json'},
     body:JSON.stringify({text,lang}),signal:controller.signal});
   if(!response.ok)throw Error('TTS unavailable');
   blob=await response.blob();
   if(!blob.size||!blob.type.startsWith('audio/'))throw Error('Invalid audio');
 }catch{
   if(spoken===session)browserVoice(session);
   return;
 }finally{clearTimeout(timer)}
 if(spoken!==session)return;
 session.url=URL.createObjectURL(blob);
 const audio=session.audio=new Audio(session.url);
 audio.playbackRate=rate;
 audio.onended=()=>{if(spoken===session)stopAudio()};
 audio.onerror=()=>failedVoice(session);
 try{
   await audio.play();
   if(spoken===session){session.engine='cloud';paintPlayer()}
 }catch{failedVoice(session)}
}
function endMic(){
 const old=rec;rec=null;if(old)old.abort();
 $('mic').setAttribute('aria-pressed','false');label($('mic'),t('mic'));$('question').placeholder=t('ask');
}
$('mic').onclick=()=>{
 if(rec){endMic();return}
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!Recognition||!window.isSecureContext)return toast(t('noMic'));
 stopAudio();
 try{
   const r=rec=new Recognition();r.lang=language==='zh'?'zh-CN':'en-US';r.interimResults=false;r.continuous=false;
   r.onresult=e=>{if(rec!==r)return;$('question').value=e.results[0][0].transcript;endMic();$('question').focus()};
   r.onerror=()=>{if(rec===r){endMic();toast(t('noMic'))}};
   r.onend=()=>{if(rec===r)endMic()};
   r.start();$('mic').setAttribute('aria-pressed','true');label($('mic'),t('stopMic'));$('question').placeholder=t('listening');
 }catch{endMic();toast(t('noMic'))}
};
function response(text,lang,ids,heading,scope=false,passages=[],records=refs){
 const item=el('article','response'),notes=el('div','notes'),read=el('button','read');
 const p=el('p','',text);p.lang=lang;item.append(p);
 read.innerHTML=icon('speak');label(read,t('read'));read.onclick=()=>speak(text,lang,read);
 notes.append(read);
 if(scope)notes.append(el('span','scope',t('scope')));
 for(const id of ids){
   const cite=el('button','cite'),r=records[id];
   cite.innerHTML=icon('file');cite.append(el('span','',scope?id:id+' · '+(lang==='zh'?r.title:r.en)));
   label(cite,r.publisher+' · '+r.title);
   cite.onclick=()=>{
     showSources([id],heading,scope,records);
     if(!scope && document.body.classList.contains('mobileTour')){
       for(const passage of passages.filter(p=>p.refs.includes(id))){
         $('context').append(el('p','excerpt',passage.text));
       }
     }
   };notes.append(cite);
 }
 item.append(notes);$('log').append(item);return item;
}
function prompts(qs=language==='en'?active.opener_options_en:active.opener_options,next=null){
 const jump=$('nextStop');
 jump.hidden=!next?.next_stop;
 jump.textContent=next?.next_stop||'';
 jump.onclick=()=>{ $('search').value='';visit(sites.find(b=>b.id===next.next_stop_id)) };
 $('quick').replaceChildren();
 for(const q of qs){const b=el('button','',q);b.onclick=()=>send(q);$('quick').append(b)}
 $('quick').scrollLeft=0;
}
function renderHero(){
 const i=active.art,zh=language==='zh';
 $('number').textContent=zh?'第 '+String(i+1).padStart(2,'0')+' 站':'STOP '+String(i+1).padStart(2,'0');
 $('district').textContent=i===5?t('ext'):(zh?'武汉 · 江岸区':'Jiang’an · Wuhan');
 $('siteName').textContent=i===7?(zh?'源泰洋行旧址':'Yuantai Building'):active[language];
 $('siteName').classList.toggle('long',$('siteName').textContent.length>(zh?6:18));
 $('altname').textContent=i===7?(zh?'黎黄陂路 · 旧称俄国巡捕房':'黎黄陂路 · 源泰洋行旧址'):active[zh?'en':'zh'];
 art($('heroArt'),i);$('heroArt').setAttribute('aria-label',active[language]+' · '+t('art'));
 $('year').textContent=active.year_label[language]+(zh?'年':'');
 $('address').textContent=zh?streets[i]:roads[i];
 $('play').onclick=()=>speak(active.facts.guide[language],language,$('play'));
 paintPlayer();prompts();window.renderHeritage?.();
}
function visit(b){
 request?.abort();request=null;turns=[];stopAudio();endMic();active=b;
 history.replaceState(null,'','#'+b.id);localize();renderNav(true);renderHero();
 $('log').replaceChildren();$('question').value='';busy(false);
 const guide=b.facts.guide;
 response(guide[language],language,guide.refs,b[language],false,[{text:guide[language],refs:guide.refs}]);
 turns.push({role:'assistant',content:guide[language]});
 if(autoRead)speak(guide[language],language,$('play'));
 $('log').scrollTop=0;
}
function busy(flag){
 $('nextStop').disabled=flag;$('send').disabled=flag;$('mic').disabled=flag;
 $('quick').querySelectorAll('button').forEach(b=>b.disabled=flag);
}
function query(body,signal){
 return fetch('/api/chat',{method:'POST',signal,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   .then(res=>{if(!res.ok)throw Error();return res.json()});
}
async function send(q){
 q=q.trim();if(!q||request)return;
 endMic();stopAudio();$('question').value='';busy(true);
 const log=$('log'),pending=el('div','pending',t('searching'));
 log.append(el('div','visitor',q),pending);log.scrollTop=log.scrollHeight;
 const ctl=request=new AbortController();
 try{
  const body={building_id:active.id,question:q,lang:mode,history:turns};
  const data=await query(body,ctl.signal);
  if(request!==ctl)return;
  pending.remove();
  const b=sites.find(s=>s.id===data.building_id);
  if(data.verified&&b&&b!==active){
    turns=[];active=b;history.replaceState(null,'','#'+b.id);$('search').value='';renderNav(true);renderHero();
    log.append(el('strong','',b[language]));
  }
  const result=response(data.answer,data.lang,data.sources.map(s=>s.id),q,data.refused,data.passages,Object.fromEntries(data.sources.map(s=>[s.id,s])));
  turns.push({role:'user',content:q},{role:'assistant',content:data.answer});
  if(data.followups)prompts(data.followups,data);
  if(autoRead)speak(data.answer,data.lang,result.querySelector('.read'));
  log.scrollTop=Math.min(log.scrollHeight-log.clientHeight,result.offsetTop);
 }catch(e){if(ctl===request){pending.remove();$('question').value=q;toast(t('network'))}}
 finally{if(request===ctl){request=null;busy(false)}}
}
function closeRail(){
 document.body.classList.remove('browsing');$('shade').hidden=true;
 document.querySelector('.stage').inert=false;document.querySelector('.top').inert=false;
}
function attach(){
 $('autoRead').onclick=()=>{
   autoRead=!autoRead;
   $('autoRead').setAttribute('aria-checked',String(autoRead));
   stopAudio();
   if(autoRead&&!request)$('log').lastElementChild?.querySelector('.read')?.click();
 };
 $('catalog').onclick=()=>{document.body.classList.add('browsing');$('shade').hidden=false;renderNav(true);
  document.querySelector('.stage').inert=true;document.querySelector('.top').inert=true;
  (document.body.classList.contains('mobileTour')?$('closeRail'):$('search')).focus()};
 $('closeRail').onclick=$('shade').onclick=closeRail;
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closeRail()});
 matchMedia('(max-width:880px)').addEventListener('change',closeRail);
 $('search').oninput=()=>{renderNav();$('sites').scrollTop=0};
 $('sort').onclick=()=>{sorted=!sorted;renderNav();$('sites').scrollTop=0};
 for(const [id,delta] of [['prev',-1],['next',1]])$(id).onclick=()=>{
   const list=ordered();$('search').value='';visit(list[(list.indexOf(active)+delta+list.length)%list.length])};
 $('currentRefs').onclick=()=>showSources([...new Set(Object.values(active.facts).flatMap(f=>f.refs))],active[language]+' · '+active.facts.year[language]);
 $('bibliography').onclick=$('viewAll').onclick=()=>showSources();
 $('close').onclick=()=>$('sources').close();
 $('sources').onclick=e=>{if(e.target===$('sources'))$('sources').close()};
 $('speed').onclick=()=>{
   const rates=[1,1.25,1.5];rate=rates[(rates.indexOf(rate)+1)%rates.length];$('speed').textContent=(rate===1?'1.0':rate)+'×';
   if(spoken?.audio)spoken.audio.playbackRate=rate;
   else if(spoken?.u){
     const {button,text,lang}=spoken;stopAudio();
     speak(text,lang,button,true);
   }
 };
 $('form').onsubmit=e=>{e.preventDefault();send($('question').value)};
 $('reset').onclick=()=>visit(active);
 document.querySelectorAll('[data-lang]').forEach(n=>n.onclick=()=>{
   if(mode===n.dataset.lang){if(mode==='auto')toast(t('autoInfo'));return}
   mode=n.dataset.lang;if(mode!=='auto')language=mode;
   visit(active);if(mode==='auto')toast(t('autoInfo'))
 });
 window.addEventListener('pagehide',()=>{stopAudio();endMic()});
}
async function init(){
 localize();
 try{
   const [catalog,sources]=await Promise.all(['/api/buildings','/api/sources'].map(async url=>(await fetch(url)).json()));
   sites=catalog.buildings;refs=Object.fromEntries(sources.sources.map(s=>[s.id,s]));
   attach();visit(sites.find(b=>'#'+b.id===location.hash)||sites[0]);
 }catch(e){$('log').textContent=t('network');console.error(e)}
}
if(!document.body.classList.contains('mobileTour'))init();

