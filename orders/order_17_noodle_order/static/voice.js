// Shared by the two online ordering views. A new utterance supersedes pending audio.
window.orderVoice = (() => {
  let active;
  function stop(){
    if(!active)return;
    const old=active;
    active=null;
    old.controller.abort();
    old.audio?.pause();
    if(old.url)URL.revokeObjectURL(old.url);
    if(old.local)window.speechSynthesis?.cancel();
    old.done();
  }
  async function play(message,done=()=>{}){
    stop();
    // Keep a dish and its price together across the API's 240-character boundary.
    const end=message.length<=240?message.length:
      (message.lastIndexOf('。',239)+1 || message.lastIndexOf('，',239)+1 || 240);
    const text=message.slice(0,end);
    const job=active={controller:new AbortController(),done};
    const finish=()=>{if(active===job)stop()};
    function next(){
      if(active!==job)return;
      if(end===message.length)return finish();
      job.done=()=>{};
      play(message.slice(end),done);
    }
    function fallback(){
      if(active!==job||job.local)return;
      job.local=true;
      job.audio?.pause();
      try{
        const utterance=new SpeechSynthesisUtterance(text);
        utterance.lang='zh-CN';
        utterance.rate=.93;
        utterance.onend=next;
        utterance.onerror=finish;
        speechSynthesis.speak(utterance);
      }catch{finish()}
    }
    const timer=setTimeout(()=>job.controller.abort(),13000);
    try{
      const response=await fetch('/api/voice/speak',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({text}),signal:job.controller.signal
      });
      if(active!==job)return;
      // Never replay rejected copy through the local synthesizer.
      if(response.status>=400&&response.status<500)return finish();
      if(!response.ok)return fallback();
      const blob=await response.blob();
      if(active!==job)return;
      job.url=URL.createObjectURL(blob);
      job.audio=new Audio(job.url);
      job.audio.onended=next;
      job.audio.onerror=fallback;
      await job.audio.play();
    }catch{fallback()}
    finally{clearTimeout(timer)}
  }
  function menu(items){
    let text='今日菜单，';
    for(const d of items){
      const line=d.name+'，'+(d.available===false?'已售罄':(d.cents??d.price_cents)/100+'元')+'。';
      text+=line;
    }
    return text;
  }
  return {stop,play,menu};
})();
