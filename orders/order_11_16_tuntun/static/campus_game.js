const campus=(()=>{
  // World x/z, label height and 2D map coordinates.
  const locations={
    breakfast:[-5,-2,2.48,16,40], rain:[8,-2,2.35,82,37],
    privacy:[-2,1,1.88,37,53], fraud:[1.55,-6,1.85,53,31],
    epilogue:[4.6,1.3,1.35,67,55]
  }
  let campaign,events,busy=false
  async function load(){
    campaign=await api("campaign")
    events=campaign.acts
  }
  function progress(){
    const done=me.completed_acts
    const next=events.findIndex(a=>!done.includes(a.id))
    $("#count").textContent="主线进度 "+done.length+"/"+events.length
    events.forEach((act,i)=>{
      const complete=done.includes(act.id)
      for(const el of [pins[i],$("#step-"+act.id)]){
        el.classList.toggle("done",complete)
        el.classList.toggle("recommended",i===next)
        el.querySelector("i").textContent=complete?"✓":act.act_no
      }
    })
  }
  let stage,world,mode=3,speaker,line,timer,tip,active=false,previous,version=0
  let recording, previousBond, previousStamps, resumeStory=null
  // A compact route keeps the original campus map navigable during dialogue.
  let compact=sessionStorage.campusCompact==="1"
  const highlights={breakfast:[0,1,5],rain:[0,1,5],privacy:[1,2,4],fraud:[1,3,5],epilogue:[0,5]}
  function setCompact(on){
    compact=on
    sessionStorage.campusCompact=on?"1":"0"
    stage.classList.toggle("compact",on)
    $("#storyMode").textContent=on?"切换完整剧情":"主线速览"
  }
  const pins=[]
  function narrate(person,text,choices,advance,hint="",audio=null){
    recording=audio
    if(!audio)storySfx.stop()
    if(audio){
      storySfx.cue(text)
      storySfx.speak(audio.spokenText,audio.voice,audio.spokenHint,280,audio.hintVoice)
    }
    $("#hint").textContent=hint?"✨ "+hint:""
    $("#dialogue").onclick=e=>{if(advance&&!e.target.closest("button"))advance()}
    $("#dialogue").classList.toggle("advance",!!advance)
    $("#listenLine").title="声线 · "+person.voice+(compact&&person.id==="guardian"?" · 档案原声 "+me.guardian.voice:"")
    speaker=person;line=text
    $("#who").innerHTML=portrait(person.id,49)+'<strong>'+person.name+' · '+person.title+'</strong><small>羁绊 Lv.'+me.level+' · '+me.level_name+'　好感 '+me.bond+'/100</small>'
    clearInterval(timer)
    const el=$("#line")
    el.onclick=null
    let n=0
    el.textContent=""
    timer=setInterval(()=>{el.textContent=text.slice(0,n+=2);if(n>=text.length)clearInterval(timer)},28)

    $("#choices").replaceChildren(...choices.map(([title,fn])=>{
      const b=document.createElement("button")
      b.textContent=title
      b.onclick=()=>run(fn,b)
      return b
    }))
  }
  function answer(text){
    if(stage.dataset.event){
      const act=events.find(a=>a.id===stage.dataset.event)
      $("#sceneTitle").textContent=(act?act.tag+" · ":"")+"自由交谈"
      const btns=[]
      if(resumeStory)btns.push(["▶ 继续本幕剧情",resumeStory])
      else if(act)btns.push(["▶ 回到本幕剧情",()=>trigger(events.indexOf(act))])
      btns.push([me.chat_topics[0],()=>talk(me.chat_topics[0])])
      narrate(me,text,btns)
      return
    }
    version++
    clearPanel()
    storySfx.ambient(null)
    delete stage.dataset.event
    $("#sceneTitle").textContent="自由交谈"
    narrate(me,text,[[me.chat_topics[0],()=>talk(me.chat_topics[0])],["回到主线 →",intro]])
  }
  function intro(){
    trigger(Math.max(0,events.findIndex(a=>!me.completed_acts.includes(a.id))))
  }
  function character(id){
    return id==="guardian"?me.guardian:me.presets.find(p=>p.id===id)
  }
  function flash(){
    $("#flash").animate([{opacity:0},{opacity:1,offset:.18},{opacity:0}],{duration:650})
  }
  function clearPanel(){
    $("#scenePanel").replaceChildren()
    $("#cast").replaceChildren()
  }
  function plaza(){
    version++
    resumeStory=null
    clearPanel()
    storySfx.ambient(null)
    delete stage.dataset.event
    stage.style.removeProperty("--backdrop")
    switchMode(world?3:mode)
    $("#sceneTitle").textContent="东湖校园 · 自由漫游"
    narrate(me,"走进光柱或点击地标，和我一起去看看今天的校园故事吧。",[["继续主线 ▶",intro]])
  }
  function cast(list){
    const root=$("#cast")
    for(const el of [...root.children])if(!list.some(c=>c.id===el.dataset.actor))el.remove()
    for(const c of list){
      let el=root.querySelector('[data-actor="'+c.id+'"]')
      if(!el){
        el=document.createElement("div")
        el.dataset.actor=c.id
        el.innerHTML='<img src="'+esc(c.avatar)+'" alt=""><b>'+esc(c.name)+'</b>'
        root.append(el)
      }
      el.className=c.pos+(c.active?" speaking":"")
    }
  }
  function playReply(act,c){
    const p=character(c.reply_speaker)
    const group=act.beats.findLast(b=>b.cast.some(x=>x.id===p.id)).cast
    cast(group.map(x=>({...x,active:x.id===p.id})))
    return p
  }
  async function matchCards(act,c,token){
    const {batch,demand}=await api("match/rank",{text:c.prompt})
    if(token!==version)return
    const panel=$("#scenePanel")
    window.scrollTo(0,0)
    panel.innerHTML=`<div class="boardTitle">🃏 顺路搭档翻牌选择卡 <span>${demand.time_slot}　·　${demand.reward_points} 积分</span></div>
      <div class="trio">${batch.map((r,i)=>`<button class="partner" ${r.accepted?"":"disabled"} title="${esc(r.reason)}">
        <div>${portrait(r.avatar,60)}<b>0${i+1}　${esc(r.tuntun_name)}</b><strong>${r.score.toFixed(2)}</strong></div>
        ${dims.map((d,k)=>`<label>${d} ${demand.weights[k]}%<meter min="0" max="${demand.weights[k]}" value="${r.parts[k]}"></meter>${r.parts[k].toFixed(2)}</label>`).join("")}
        <em>${r.accepted?"愿意接单　→":"本轮婉拒"}</em></button>`).join("")}</div>`
    panel.querySelectorAll(".partner").forEach((button,k)=>{
      button.onclick=()=>run(async()=>{
        if(busy||chatBusy||token!==version)return
        if(s?.status==="CONTRACT_LOCKED")throw Error("请先完成当前托管订单")
        busy=true
        try{
          storySfx.stop()
          const row=batch[k]
          await negotiate(c.prompt,row.student_id)
          const result=await api("campaign/choice",{act_id:act.id,choice_index:act.choices.indexOf(c)})
          me=result.persona
          growth()
          if(token!==version)return
          panel.replaceChildren()
          const p={...character(row.avatar),name:row.tuntun_name}
          cast([{id:p.id,name:p.name,avatar:p.avatar,pos:"center",active:true}])
          const confirmation=act.confirmation
          narrate(p,confirmation,
            [["查看三方报价并确认 →",()=>$("#theatre").scrollIntoView({block:"center"})],["前往下一幕 →",()=>trigger(events.indexOf(act)+1)]],null,c.next_hint,{spokenText:confirmation,voice:p.voice,spokenHint:c.spokenHint,hintVoice:c.voice})
        }finally{busy=false}
      },button)
    })
  }
  function constellation(data,risks){
    const flagged=new Set(risks.flatMap(r=>r.order_ids))
    const danger=new Set(risks.flatMap(r=>r.student_ids))
    const pos={}
    for(const red of [false,true]){
      const ring=data.nodes.filter(n=>danger.has(n.id)===red)
      ring.forEach(({id},i)=>{
        const a=i*2*Math.PI/ring.length
        pos[id]=[155+Math.cos(a)*(red?67:139),100+Math.sin(a)*(red?44:86)]
      })
    }
    return `<svg viewBox="0 0 310 200" aria-label="互助关系星图">${data.edges.map(([a,b,id])=>
      `<path d="M${pos[a]}L${pos[b]}" stroke="${flagged.has(id)?"#ff9679":"#9ce8e526"}"/>`).join("")}
      ${Object.entries(pos).map(([id,xy])=>`<g transform="translate(${xy})"><title>${id}</title><circle r="10" fill="${danger.has(id)?"#ff9d80":"#9be5df"}"/><text y="4" text-anchor="middle" font-size="11" fill="#133540">${id.slice(-2)}</text></g>`).join("")}</svg>`
  }
  function blackboard([data,{risks,order_count}]){
    const names={PAIR_REPEAT:"高频对倒",SHORT_WINDOW_BURST:"短时爆单",CLIQUE_CYCLE:"循环互刷"}
    const panel=$("#scenePanel")
    window.scrollTo(0,0)
    panel.innerHTML=`<div class="boardTitle">🔍 教室黑板 · ${data.nodes.length} 人关系星图 <span>${order_count} 笔互助　/　${risks.length} 组线索</span></div>
      <div class="caseBody">${constellation(data,risks)}<div>
      <div class="files">${Object.entries(caseFaces).map(([id,[face,name]])=>`<button data-student="${id}">${portrait(face,52)}<b>${name}</b>${id}</button>`).join("")}</div>
      <div id="evidence"></div></div></div>`
    panel.querySelectorAll("[data-student]").forEach(b=>{
      b.onclick=()=>run(async()=>{
        const id=b.dataset.student
        panel.querySelector(".active")?.classList.remove("active")
        b.classList.add("active")
        const r=await api("credit/profile/"+id)
        if(!b.isConnected||!b.classList.contains("active"))return
        const hits=risks.filter(h=>h.student_ids.includes(id))
        $("#evidence").innerHTML=`<b>${caseFaces[id][1]} · 信用 ${r.credit_score.toFixed(2)}　风险扣分 ${Math.abs(r.breakdown.fraud)}</b>`+
          (hits.map(h=>`<div>${names[h.type]}　${esc(h.evidence.replaceAll("STU_0","#"))}</div>`).join("")||"<div>目击证人 · 未命中异常规则</div>")
      })
    })
    panel.querySelector("button").click()
  }

  function trigger(i){
    flash()
    clearPanel()
    world?.stop()
    const act=events[i]
    storySfx.ambient(act.id)
    storySfx.playPortal()
    stage.dataset.event=act.id
    stage.style.setProperty("--backdrop",'url("'+act.scene_bg+'")')
    $("#landmark").textContent="✦　0"+act.act_no+"　/　"+act.scene_name
    $("#weather").className=act.fx
    function beat(n){
      resumeStory=()=>beat(n)
      $("#sceneTitle").textContent=act.tag+"　/　"+act.title
      version++
      const route=compact?highlights[act.id]:null
      const b=act.beats[route?route[n]:n], total=route?route.length:act.beats.length
      cast(b.cast)
      const person={...character(b.speaker_id),id:b.speaker_id,name:b.speaker_name,title:b.speaker_role,voice:b.voice}
      const advance=n+1<total?()=>beat(n+1):null
      const choices=advance?[["继续剧情 ▶ ("+(n+1)+"/"+total+")",advance]]:
        act.choices.map((c,j)=>[compact && j===0 ?
          (act.show_match_cards?"◇ 自动匹配顺路搭档，查看报价（好感 +8）":"◇ "+c.label.replace(/^◇ /,"")):c.label,()=>choose(i,j,version)])
      narrate(person,b.text,choices,advance,"",b)
      $("#who img").src=b.avatar
      if(!compact && n===0){
        $("#sceneTitle").textContent+="　·　点台词进入速览"
        $("#line").onclick=e=>{e.stopPropagation();setCompact(true);beat(1)}
      }
    }
    beat(0)
  }
  async function choose(i,j,token){
    if(busy||chatBusy||token!==version)return
    storySfx.stop()
    busy=true
    try{
      const act=events[i], option=act.choices[j]
      const autoMatch=compact && option.kind==="match_cards"
      if(autoMatch||option.kind==="dispatch"){
        if(s?.status==="CONTRACT_LOCKED")throw Error("请先完成当前托管订单")
        await negotiate(option.prompt)
      }
      if(!autoMatch&&option.kind==="match_cards"){
        await matchCards(act,option,token)
        if(token!==version)return
        narrate(playReply(act,option),option.reply,[["重新选择剧情",()=>trigger(i)]],null,"",{...option,spokenHint:""})
        return
      }
      const board=!compact&&option.kind==="fraud_overlay"?
        await Promise.all([api("credit/graph"),api("credit/fraud-detect")]):null
      if(token!==version)return
      const result=await api("campaign/choice",{act_id:act.id,choice_index:j,auto_match:autoMatch})
      me=result.persona
      growth()
      if(token!==version||tab!==11)return
      const c=result.choice, actions=[]
      if(autoMatch){
        c.reply=c.spokenText=act.confirmation
        c.kind="dispatch"
        c.next_hint=(i===0?"下一站 · 东湖栈道　":"下一站 · 林荫道　")+c.next_hint
      }
      if(compact && c.kind==="fraud_overlay"){c.kind="jump_tab";c.jump_to=14}
      if(board){
        blackboard(board)
        actions.push(["前往 #14 完整星图 & CSV 从 0 重算 →",()=>{go(14);window.scrollTo(0,0)}])
      }
      if(c.kind==="dispatch")actions.push(["查看三方报价 →",()=>$("#theatre").scrollIntoView({block:"center"})])
      if(c.next_hint)actions.push(["前往下一幕 →",()=>trigger(i+1)])
      else actions.push(["返回本幕",()=>trigger(i)])
      narrate({...playReply(act,c),voice:c.voice},c.reply,actions,null,c.next_hint,c.kind==="jump_tab"?null:c)
      if(c.kind==="jump_tab"){
        const guide=speaker
        go(c.jump_to)
        storySfx.cue(c.reply)
        storySfx.speak(c.spokenText,c.voice,c.spokenHint)
        const note=document.createElement("section")
        note.className="campaignNote"
        note.innerHTML=portrait(guide.id,48)+"<div><b>"+esc(guide.name)+"</b>　"+esc(c.reply)+
          (c.next_hint?"<small>✨ "+esc(c.next_hint)+"</small>":"")+"</div>"
        const back=document.createElement("button")
        back.textContent=c.next_hint?"前往下一幕 →":"返回校园"
        back.onclick=()=>{
          go(11)
          if(c.next_hint)trigger(i+1)
          window.scrollTo(0,0)
        }
        note.append(back)
        main.prepend(note)
        window.scrollTo(0,0)
      }
    }finally{busy=false}
  }
  function switchMode(n){
    if(n===2)world?.stop()
    mode=n
    $("#world").hidden=n===2
    $("#to3").classList.toggle("active",n===3)
    $("#to2").classList.toggle("active",n===2)
    $(".guide").textContent=n===3?"WASD / 方向键　移动　 ·　点击地面寻路　 ·　拖动环视　 ·　滚轮缩放":"东湖 · 樱花季　 /　点击菱形标记，开启校园故事"
    if(n===2)pins.forEach((p,i)=>{
      const [,,,x,y]=locations[events[i].id]
      p.hidden=false;p.style.left=x+"%";p.style.top=y+"%"
    })
    else world?.resize()
  }
  function setup(){
    stage=$("#campus")
    stage.innerHTML=`<div id="world"></div><div id="pins"></div>
    <div class="topbar"><div><div class="season">✦　武汉青年卡　 /　樱花季</div><h1></h1><div id="steps"><span id="count"></span></div></div>
    <div><button id="storyMode"></button> <button id="to3" class="active">🎮 3D 开放校园漫游 · Blender</button> <button id="to2">🌸 2D 樱花剧情舞台</button></div></div>
    <div id="set"><div id="weather"></div><div id="arrive"><b id="landmark"></b><button id="returnCampus">← 返回 3D 校园总广场</button></div><div id="scenePanel"></div></div>
    <div id="flash"></div>
    <div id="campusStory"><div id="cast"></div><div class="guide"></div><div id="dialogue"><div><div id="sceneTitle"></div><div id="who" class="speaker"></div><div id="line"></div><div id="hint"></div></div><div id="choices"></div></div>
    <form><button type="button" id="archive">📖 身世档案</button><button type="button" id="listenLine">🔊 听它说</button><input id="ask" maxlength="240" placeholder="想知道我的故事，还是需要搭把手？" aria-label="与豚豚聊天"><button type="button" id="record" title="语音输入">🎙 麦克风</button><button id="say">发送</button></form></div>`
    const sound=document.createElement("button")
    sound.id="storySound"
    stage.append(sound)
    storySfx.bind(sound)
    setCompact(compact)
    $("#storyMode").onclick=()=>{setCompact(!compact);plaza()}
    $("#campus h1").textContent=campaign.campaign_title
    $("#campus h1").title=campaign.subtitle
    $("#returnCampus").onclick=()=>{flash();plaza()}
    $("#weather").innerHTML=Array.from({length:65},(_,i)=>`<i style="left:${i*37%105}%;animation-delay:-${(i*.73)%6}s"></i>`).join("")
    events.forEach((act,i)=>{
      const p=document.createElement("button"),step=document.createElement("button")
      p.className="pin";p.id="pin-"+act.id;step.id="step-"+act.id
      p.style.setProperty("--glow",act.id==="epilogue"?"#ffbb47":i%2?"#73e9ff":"#ffe092")
      const label=act.marker_label.replace("生成今日日记卡","日记卡")
      p.innerHTML=esc(act.landmark)+"<b><i></i></b>"
      step.innerHTML="<i></i>"
      for(const el of [p,step]){
        el.title=act.tag+" · "+act.landmark
        el.setAttribute("aria-label",label)
        el.onclick=()=>trigger(i)
      }
      $("#steps").append(step)
      pins.push(p);$("#pins").append(p)
    })
    progress()
    click("archive",()=>{
      const sid=speaker?.student_id;
      const rosterCard=sid&&window.rosterLore?.[sid];
      editor(rosterCard||(speaker?.likes?speaker:me));
    });click("listenLine",()=>{
      if(recording)return storySfx.speak(recording.spokenText,recording.voice,"",0)
      if($("#sceneTitle").textContent.includes("自由交谈"))return playLine(line,speaker.voice)
      storySfx.speak(line,speaker.voice,"",0)
    })
    click("record",()=>speak("ask"))
    $("#campusStory form").onsubmit=e=>{
      e.preventDefault()
      const el=$("#ask"),value=el.value.trim()
      if(!value||chatBusy||busy)return
      el.value="";run(()=>talk(value),$("#say"))
    }
    $("#to2").onclick=()=>switchMode(2)
    $("#to3").onclick=()=>switchMode(3)
    switchMode(3)
    plaza()
    buildWorld($("#world"),events,pins,locations,()=>active&&mode===3&&(compact||!stage.dataset.event),i=>run(()=>trigger(i))).then(w=>{world=w;stage.dataset.loaded="true"}).catch(err=>{console.warn(err.stack);
      switchMode(2);$("#to3").disabled=true;notify("3D 场景不可用，已切换樱花剧情舞台")
    })
  }
  function refresh(){
    if(previous===me.id && (me.bond>previousBond || me.completed_acts.length>previousStamps)) storySfx.playBond()
    previousBond=me.bond
    previousStamps=me.completed_acts.length
    $("#buddy img").src=me.avatar
    if(stage)progress()
    if(stage&&previous&&previous!==me.id)plaza()
    previous=me.id
    if(stage&&speaker)$("#who small").textContent="羁绊 Lv."+me.level+" · "+me.level_name+"　好感 "+me.bond+"/100"
  }
  function show(n){
    const buddy=$("#buddy")
    buddy.innerHTML=portrait(me.id,57)+"<span></span>"
    buddy.onclick=()=>editor()

    const greeting={default:"陪你一起",social:"搭子，走！",scholar:"划重点",shy:"悄悄提醒你"}
    buddy.lastChild.textContent=me.name+" · "+greeting[me.id]+"　"+[ "点我看档案","私人信息先问过你再说。","每一笔积分都得对上。","来，一起查查异常互评！","谁刚好顺路呢？","把今天的小事写进日记吧。"][n-11]
    clearTimeout(tip);tip=setTimeout(()=>buddy.lastChild.hidden=true,2400)
    if(n!==11 || !active)storySfx.stop()
    if(n!==11){world?.stop();if(stage&&active)plaza()}
    active=n===11;$("#campus").hidden=!active
    if(active&&!stage)setup()
    if(active&&world&&mode===3)world.resize()
    refresh()
  }
  function currentSceneContext(){
    const id=stage?.dataset?.event
    if(!id||!events)return ""
    const act=events.find(a=>a.id===id)
    if(!act)return ""
    const castNames=[...document.querySelectorAll("#cast b")].map(b=>b.textContent).join("、")
    return `当前位于剧情「${act.tag}·${act.title}」场景「${act.scene_name}」，同台角色：${castNames||speaker?.name||""}，刚才台词：「${(line||"").slice(0,90)}」`
  }
  function jumpToAct(indexOrId){
    const idx=typeof indexOrId==="number"?indexOrId:events.findIndex(a=>a.id===indexOrId)
    if(idx<0)return
    if(tab!==11)go(11)
    setTimeout(()=>{
      trigger(idx)
      window.scrollTo({top:0,behavior:"smooth"})
    },80)
  }
  function playMatchHandoff(session, picked){
    if(!session||!events||!stage)return
    const t=session.task||{}
    const cat=String(t.category||"")
    const sceneMap={带饭:"breakfast",生活:"rain",快递:"privacy",学习:"fraud",打印:"fraud",搬运:"epilogue"}
    const actId=sceneMap[cat]||(t.item&&t.item.includes("伞")?"rain":t.item&&t.item.includes("快递")?"privacy":"breakfast")
    const act=events.find(a=>a.id===actId)||events[0]
    flash()
    clearPanel()
    world?.stop()
    version++
    storySfx.ambient(act.id)
    storySfx.playPortal()
    stage.dataset.event=act.id
    stage.style.setProperty("--backdrop",'url("'+act.scene_bg+'")')
    $("#landmark").textContent="✦　#15 → #11 专属搭档剧情　/　"+(t.dropoff_building||act.scene_name)
    $("#weather").className=act.fx
    const helperId=picked?.student_id||session.helper_id
    const lore=window.rosterLore?.[helperId]||{}
    const proposalMsg=(session.messages||[]).find(m=>m.intent==="PROPOSAL"&&m.from_agent===helperId)
    const win=session.match?.winner||{}
    const helperName=lore.name||picked?.tuntun_name||win.tuntun_name||"顺路豚"
    const avatarKey=lore.avatar_key||picked?.avatar||win.avatar||"scholar"
    const basePreset=character(avatarKey)||me
    const scoreVal=Number(picked?.score||win.score||95).toFixed(2)
    const helperPerson={
      ...basePreset,
      ...lore,
      id:avatarKey,
      student_id:helperId,
      name:helperName,
      title:`${lore.title||"顺路接单搭档"} · 综合 ${scoreVal} 分`,
      voice:lore.voice||basePreset.voice||"Serena",
    }
    const helperAvatar=`/static/avatars/tuntun_${avatarKey}.png`
    const pts=t.reward_points||session.pending_confirm?.points||6
    const itemName=t.item||cat||"校园互助"
    const offerReply=proposalMsg?.payload?.reply||`我刚好顺路去${t.dropoff_building||"目标楼栋"}公共区，这单「${itemName}」我可以接！`
    const reason=picked?.reason||win.reason||""
    const openHelperCard=()=>editor(window.rosterLore?.[helperId]||helperPerson)

    function showCast(activeSide){
      cast([
        {id:me.id,name:me.name,avatar:me.avatar,pos:"left",active:activeSide==="left"},
        {id:helperId,name:helperName,avatar:helperAvatar,pos:"right",active:activeSide==="right"},
      ])
    }

    function step1(){
      resumeStory=step1
      showCast("right")
      $("#sceneTitle").textContent=`专属剧情 (1/3) · ${helperName} 顺路登场　/　${lore.building||t.dropoff_building||"武汉校园"}`
      const hook=lore.story_hook?`（${lore.story_hook}）` : ""
      const banter=lore.story_banter||`哈喽！我刚好在附近顺路，这单「${itemName}」交给我再合适不过啦！`
      storySfx.cue(hook+banter)
      narrate(helperPerson,hook+banter,[
        ["继续剧情互动 ▶ (1/3)",step2],
        [`🪪 查看 ${helperName} 专属人设卡`,openHelperCard],
        ["⚡ 跳过剧情，直接看报价拍板",step3],
      ],step2,`已自动贴上 ${helperName} 专属人设档案（${lore.personality||""} · ${lore.building||""}）`)
      $("#who img").src=helperAvatar
    }

    function step2(){
      resumeStory=step2
      showCast("left")
      $("#sceneTitle").textContent=`专属剧情 (2/3) · 双豚相认与校园人脉　/　${helperName}`
      const likeHint=(lore.likes&&lore.likes[0])?`听说你最喜欢「${lore.likes[0]}」`:"听说你在校园里口碑可好了"
      const relHint=lore.relations?`——${lore.relations}`:""
      const companionLine=`哇！原来今天接单的是 ${lore.building||"校园"} 的 ${helperName}（${lore.title||"顺路搭档"}）呀！${likeHint}${relHint}。主人，要不要趁机问问它藏着什么小秘密？`
      narrate(me,companionLine,[
        [`✨ 追问 ${helperName} 的隐藏小秘密（羁绊 +2）`,stepSecret],
        ["直接进入报价与拍板 ▶ (2/3)",step3],
        [`🪪 查看 ${helperName} 人设卡`,openHelperCard],
      ],null,`点选上方分支可解锁 ${helperName} 专属隐藏台词与羁绊加成`)
      $("#who img").src=me.avatar
    }

    async function stepSecret(){
      resumeStory=stepSecret
      showCast("right")
      try{
        const evKey=actId==="rain"?"rain":actId==="privacy"?"privacy":actId==="fraud"?"credit":"breakfast"
        me=await api("companion/event",{event:evKey})
        growth()
      }catch{}
      storySfx.playBond()
      $("#sceneTitle").textContent=`专属彩蛋 · ${helperName} 的隐藏小秘密　/　羁绊 +2`
      const secretSpeech=lore.story_secret_line||`悄悄告诉你一个小秘密：${lore.secret||"我每次完成互助都会默默开心一整天！"}`
      storySfx.cue(secretSpeech)
      narrate(helperPerson,secretSpeech,[
        ["继续进入报价拍板 ▶ (3/3)",step3],
        [`🪪 翻看 ${helperName} 完整人设卡`,openHelperCard],
      ],step3,`✨ 已解锁 ${helperName} 隐藏剧情！可在右下角或「身世档案」随时重温`)
      $("#who img").src=helperAvatar
    }

    function step3(){
      resumeStory=step3
      showCast("right")
      $("#sceneTitle").textContent=`专属剧情 (3/3) · ${helperName} 报价拍板　/　${itemName} · ${pts} 积分`
      const speech=`【顺路匹配锁定 · 第${picked?.roundNum||1}轮】${offerReply}${reason?`（${reason}）`:""}——已按 #12 核验隐私边界，动用 ${pts} 虚拟积分和楼栋公共区交接前，请主人亲自拍板！`
      const pending=session.status==="PENDING_CONFIRM"
      const btns=[]
      if(pending){
        btns.push([`✅ 主人拍板：确认托管 ${pts} 积分 → 进入 #13 担保`,()=>transition("confirm",{approved:true},13)])
      }else if(session.status==="CONTRACT_LOCKED"){
        btns.push(["💰 前往 #13 担保结算放款互评 →",()=>go(13)])
      }
      btns.push(["🛡 先查 #12 本单隐私守护核验",()=>go(12)])
      btns.push(["📋 下滑看 A2A 三方报价与协议 ↓",()=>$("#theatre")?.scrollIntoView({behavior:"smooth",block:"center"})])
      narrate(helperPerson,speech,btns,null,`全流程指引：#15 选搭档 ✓ → #11 专属剧情 ✓ → 拍板托管 → #13 放款 → #14 信用 → #16 日记卡`)
      $("#who img").src=helperAvatar
    }

    step1()
  }
  return {load,show,refresh,answer,currentSceneContext,jumpToAct,playMatchHandoff}
})()
window.campus=campus

// Blender exports static, uncompressed triangle primitives with baked transforms.
async function campusModel(name){
  const response=await fetch("/static/models/"+name+".glb")
  const data=await response.arrayBuffer(),view=new DataView(data)
  if(view.getUint32(0,true)!==0x46546c67)throw Error("Invalid GLB")
  const size=view.getUint32(12,true),start=size+28
  const doc=JSON.parse(new TextDecoder().decode(new Uint8Array(data,20,size)))
  function attr(id){
    const a=doc.accessors[id],v=doc.bufferViews[a.bufferView]
    const Type={5126:Float32Array,5123:Uint16Array,5125:Uint32Array}[a.componentType]
    const components=a.type==="SCALAR"?1:3
    return new THREE.BufferAttribute(new Type(data,start+(v.byteOffset||0)+(a.byteOffset||0),a.count*components),components)
  }
  const group=new THREE.Group()
  for(const mesh of doc.meshes)for(const p of mesh.primitives){
    const geo=new THREE.BufferGeometry()
    geo.setAttribute("position",attr(p.attributes.POSITION))
    geo.setAttribute("normal",attr(p.attributes.NORMAL))
    geo.setIndex(attr(p.indices))
    const m=doc.materials[p.material],pbr=m.pbrMetallicRoughness
    const mat=new THREE.MeshStandardMaterial({color:new THREE.Color().fromArray(pbr.baseColorFactor||[1,1,1]),
      roughness:pbr.roughnessFactor,emissive:new THREE.Color().fromArray(m.emissiveFactor||[0,0,0])})
    const piece=new THREE.Mesh(geo,mat)
    piece.name=mesh.name;piece.receiveShadow=true;piece.castShadow=true
    group.add(piece)
  }
  group.name=name
  return group
}

async function buildWorld(el,events,pins,locations,visible,enter){
  const T=THREE, V=T.Vector3
  const surface=document.createElement("canvas")
  const options={antialias:true,alpha:false,preserveDrawingBuffer:true}
  const context=surface.getContext("webgl2",options)||surface.getContext("webgl",options)
  if(!context)throw Error("WebGL unavailable")
  const renderer=new T.WebGLRenderer({...options,canvas:surface,context})
  const canvas=renderer.domElement
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.6))
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(55,1,.09,125)
  scene.background=new T.Color(0x97dafe);scene.fog=new T.FogExp2(0xc8edff,.027)
  const [island,pet]=await Promise.all(["wuhan_campus","tuntun_3d"].map(campusModel))
  scene.add(island,pet)
  const sun=new T.DirectionalLight(0xffe7cc,1.85)
  sun.position.set(-9,16,6);sun.castShadow=true
  sun.shadow.mapSize.set(2048,2048)
  Object.assign(sun.shadow.camera,{left:-18,right:18,bottom:-18,top:18,near:.1,far:55})
  sun.shadow.normalBias=.024
  scene.add(new T.HemisphereLight(0xfffafa,0xffe2ff,2.05),sun)
  function shape(parent,geo,color,x,y,z){
    const m=new T.Mesh(geo,new T.MeshStandardMaterial({color}))
    m.position.set(x,y,z);m.castShadow=true;parent.add(m);return m
  }
  function oval(parent,c,x,y,z,w,h,d){
    const m=shape(parent,new T.SphereGeometry(1,24,16),c,x,y,z);m.scale.set(w,h,d);return m
  }
  function sign(text,x,y,z,w){
    const c=document.createElement("canvas");c.width=512;c.height=128
    const ctx=c.getContext("2d");ctx.fillStyle="#67392c";ctx.fillRect(0,0,512,128)
    ctx.strokeStyle="#ffc465";ctx.lineWidth=6;ctx.strokeRect(6,6,500,116)
    ctx.fillStyle="#ffedbb";ctx.font="bold 78px KaiTi,serif";ctx.textAlign="center";ctx.fillText(text,256,92)
    const map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace
    const mesh=new T.Mesh(new T.PlaneGeometry(w,w/4),new T.MeshBasicMaterial({map}))
    mesh.position.set(x,y,z);scene.add(mesh)
  }
  sign("图 书 馆",0,3.37,-7.85,2.65);sign("热干面",-8,1.91,-2.47,2.4);sign("菜鸟驿站",-8,1.91,6.04,2.45)
  const hero=new T.Group()
  scene.add(hero);hero.position.set(0,.05,2.9)
  const navy=0x242f51,hair=0x442e38,ivory=0xfff5db
  oval(hero,ivory,0,1,0,.278,.4,.18)
  oval(hero,0xffd2ac,0,1.51,0,.268,.291,.257)
  oval(hero,hair,0,1.625,.043,.302,.26,.282)
  oval(hero,hair,0,1.47,.155,.27,.23,.166)
  oval(hero,hair,0,1.77,.23,.138,.146,.13)
  oval(hero,0xf77b56,0,1.68,.234,.148,.038,.115)
  oval(hero,navy,0,1.26,0,.28,.076,.213)
  const limbs=[]
  for(const k of [-1,1]){
    oval(hero,0x412837,k*.108,1.5,-.231,.024,.036,.019)
    oval(hero,hair,k*.217,1.53,-.11,.058,.164,.073)
    const leg=new T.Group();leg.position.set(k*.128,.74,0);hero.add(leg);limbs.push(leg)
    oval(leg,navy,0,-.32,0,.111,.397,.119)
    oval(leg,ivory,0,-.655,-.046,.119,.085,.183)
    oval(hero,ivory,k*.277,.998,0,.094,.307,.106).rotation.z=k*.22
    oval(hero,0xffcdac,k*.331,.746,0,.075,.1,.073)
    oval(hero,0xb25535,k*.165,1.11,.138,.034,.23,.044)
  }
  oval(hero,0xc56536,0,1,.228,.228,.284,.117)
  oval(hero,0xe7924c,0,1.096,.3,.206,.139,.056)
  oval(hero,0xffdf89,0,1.017,.358,.039,.044,.012)
  pet.scale.setScalar(.62);pet.position.set(.97,1.05,3.1)
  // Find the connected component containing the rightmost vertex of the GLB.
  const blueMesh=pet.children.find(m=>m.name.endsWith("_84cff7"))
  const {index,attributes}=blueMesh.geometry
  const rest=attributes.position.array, normals=attributes.normal.array
  const links=Array.from({length:attributes.position.count},()=>[])
  let tipIndex=0
  for(let j=0;j<index.count;j+=3){
    const [a,b,c]=index.array.subarray(j,j+3)
    links[a].push(b);links[b].push(c);links[c].push(a)
    for(const k of [a,b,c])if(rest[k*3]>rest[tipIndex*3])tipIndex=k
  }
  const fin=new Set([tipIndex])
  for(const j of fin)for(const k of links[j])fin.add(k)
  const residents=events.map(({id,npc_3d:{color,name,prop}},i)=>{
    const body=pet.clone()
    body.scale.setScalar([.71,.78,.58,.82,.61][i])
    const [x,z]=locations[id]
    body.position.set(x+[-1.2,1.08,-.94,1.43,-1.25][i],.42,z+(i===0?.95:.36))
    scene.add(body)
    if(prop==="headphones"){
      for(const k of [-1,1])oval(body,color,k*.8,1.1,0,.17,.32,.32)
      shape(body,new T.TorusGeometry(.81,.076,8,32,Math.PI),color,0,1.07,0)
    }else if(prop==="scarf"){
      oval(body,color,0,.54,0,.735,.157,.65)
      oval(body,color,.38,.34,.54,.14,.33,.1).rotation.z=.35
    }else if(prop==="star"){
      const star=new T.Shape()
      for(let j=0;j<10;j++){
        const a=j*Math.PI/5,r=j%2?.105:.23
        star[j?"lineTo":"moveTo"](Math.sin(a)*r,Math.cos(a)*r)
      }
      oval(body,color,0,1.68,0,.57,.15,.52)
      shape(body,new T.ExtrudeGeometry(star,{depth:.05,bevelEnabled:false}),0xffcb35,0,1.72,.53)
    }else{
      oval(body,color,0,1.65,0,.68,.31,.65)
      oval(body,color,0,1.52,.48,.69,.065,.43)
      if(prop==="cap"){
        for(const k of [-1,1])oval(body,navy,k*.346,1.15,.71,.305,.21,.075)
        oval(body,navy,0,1.18,.75,.15,.035,.035)
      }
    }
    // The GLB merges both fins with the blue body. Pivot only the outer right fin.
    const blue=body.getObjectByName(blueMesh.name)
    blue.geometry=blue.geometry.clone()
    const {position:attr,normal}=blue.geometry.attributes
    const tag=document.createElement("span")
    tag.className="resident";tag.textContent=name;tag.style.borderColor=color
    el.append(tag)
    return t=>{
      body.position.y=.42+.085*Math.sin(2*t+i)
      body.rotation.y=yaw+.18*Math.sin(t+i)
      const a=.56+.52*Math.sin(5*t+i),c=Math.cos(a),s=Math.sin(a)
      for(const j of fin){
        const dx=rest[j*3]-.6,dy=rest[j*3+1]-.52
        attr.setXY(j,.6+dx*c-dy*s,.52+dx*s+dy*c)
        const nx=normals[j*3],ny=normals[j*3+1]
        normal.setXY(j,nx*c-ny*s,nx*s+ny*c)
      }
      attr.needsUpdate=normal.needsUpdate=true
      const v=body.position.clone()
      v.y-=.03;v.project(camera)
      tag.hidden=Math.abs(v.z)>1||Math.abs(v.x)>1||v.y<-.55
      tag.style.left=(1+v.x)*50+"%";tag.style.top=(1-v.y)*50+"%"
    }
  })
  const sparks=Array.from({length:16},()=>shape(pet,new T.OctahedronGeometry(.035),0xffec90,0,0,0))
  const beams=events.map((e,i)=>{
    const m=new T.Mesh(new T.CylinderGeometry(.075,.41,2.15,32),new T.MeshBasicMaterial({
      color:0xffffff,transparent:true,depthWrite:false,blending:T.AdditiveBlending}))
    const [x,z]=locations[e.id]
    {
      const ring=new T.Mesh(new T.RingGeometry(.67,.77,48),new T.MeshBasicMaterial({color:i%2?0x4deaff:0xffbf50}))
      ring.rotation.x=-Math.PI/2
      ring.position.set(x,.06,z)
      scene.add(ring)
    }
    m.position.set(x,1.22,z);scene.add(m);return m
  })
  const petals=new T.InstancedMesh(new T.SphereGeometry(.033,5,3),new T.MeshBasicMaterial({color:0xffb9d5}),180)
  scene.add(petals)
  const seed=Array.from({length:180},()=>[Math.random()*20-10,Math.random()*7,Math.random()*24-13])
  const drops=new T.InstancedMesh(new T.CylinderGeometry(.008,.008,.19,4),new T.MeshBasicMaterial({color:0xe1f7ff,transparent:true,opacity:.6}),seed.length)
  scene.add(drops)
  const dummy=new T.Object3D()
  function resize(){
    if(!el.clientWidth||!el.clientHeight)return
    camera.aspect=el.clientWidth/el.clientHeight
    camera.fov=camera.aspect<1?75:61
    camera.updateProjectionMatrix();renderer.setSize(el.clientWidth,el.clientHeight,false)
  }
  el.prepend(canvas);new ResizeObserver(resize).observe(el);resize()
  let yaw=0,distance=7.15,angle=.33,drag,route=[],near=-1,time=0
  const keys=new Set(),pos=hero.position
  const blocked=[[-8,-5,2.85,2.3],[-8,4,2.3,1.8],[0,-12,6.8,2.3],[0,-9,2.9,1.3],
    ...[-7,2,11].map(y=>[-14,-y,2.8,3.3])]
  for(const k of [-1,1])for(const y of [-9,-5.8,5.4,9,14])blocked.push([k*(y<0?6.9:y<8?4.65:7.6),-y,.51,.51])
  function valid(x,z){
    return x>=-17.5&&z>=-17&&z<=13.5&&(x<9.72||x<17.55&&Math.abs(z+2)<1.22)&&
      !blocked.some(([a,b,w,d])=>Math.abs(x-a)<w&&Math.abs(z-b)<d)
  }
  function pathTo(point){
    const queue=[{x:pos.x,z:pos.z}],seen=new Set()
    let best=queue[0],score=Infinity
    for(let j=0;j<queue.length;j++){
      const v=queue[j],diff=Math.hypot(v.x-point.x,v.z-point.z)
      if(diff<score){best=v;score=diff}
      if(diff<.34)break
      for(const [dx,dz] of [[1,0],[0,1],[-1,0],[0,-1],[1,1],[-1,1],[1,-1],[-1,-1]]){
        const x=v.x+dx*.4,z=v.z+dz*.4,id=Math.round(x*10)+","+Math.round(z*10)
        if(!seen.has(id)&&valid(x,z)){seen.add(id);queue.push({x,z,parent:v})}
      }
    }
    route=[]
    for(let v=best;v.parent;v=v.parent)route.unshift(v)
  }
  function usable(){return visible()&&!document.querySelector("dialog[open]")&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)&&el.getBoundingClientRect().bottom>220}
  window.addEventListener("keydown",e=>{
    if(!usable()||e.ctrlKey||e.metaKey||e.altKey||!/^([wasd]|Arrow(Up|Down|Left|Right))$/i.test(e.key))return
    e.preventDefault();route=[];keys.add(e.key.toLowerCase())
  })
  window.addEventListener("keyup",e=>keys.delete(e.key.toLowerCase()))
  window.addEventListener("blur",()=>keys.clear())
  canvas.onpointerdown=e=>{drag={x:e.clientX,y:e.clientY,yaw,angle};canvas.setPointerCapture(e.pointerId)}
  canvas.onpointermove=e=>{
    if(!drag)return
    yaw=drag.yaw-(e.clientX-drag.x)*.006
    angle=T.MathUtils.clamp(drag.angle+(e.clientY-drag.y)*.004,.04,.86)
  }
  canvas.onpointercancel=()=>drag=null
  canvas.onpointerup=e=>{
    if(drag&&Math.hypot(drag.x-e.clientX,drag.y-e.clientY)<5){
      const b=canvas.getBoundingClientRect(),ray=new T.Raycaster()
      ray.setFromCamera(new T.Vector2(2*(e.clientX-b.left)/b.width-1,1-2*(e.clientY-b.top)/b.height),camera)
      const hit=ray.intersectObjects(beams)[0]
      if(hit)enter(beams.indexOf(hit.object))
      else{
        const p=ray.ray.intersectPlane(new T.Plane(new V(0,1,0),0),new V())
        if(p&&p.distanceTo(pos)<35)pathTo(p)
      }
    }
    drag=null
  }
  canvas.onwheel=e=>{e.preventDefault();distance=T.MathUtils.clamp(distance+e.deltaY*.005,3,10)}
  const clock=new T.Clock()
  const key=(a,b)=>+(keys.has(a)||keys.has(b))
  function frame(){
    requestAnimationFrame(frame)
    const dt=Math.min(.08,clock.getDelta())
    if(!visible()||el.getBoundingClientRect().bottom<0)return
    time+=dt
    if(!usable()){keys.clear();route=[]}
    const dx=key("d","arrowright")-key("a","arrowleft"),dz=key("s","arrowdown")-key("w","arrowup")
    let move=new V(dx,0,dz).applyAxisAngle(new V(0,1,0),yaw)
    if(route.length){
      move.set(route[0].x-pos.x,0,route[0].z-pos.z)
      if(move.length()<.12)route.shift()
    }
    if(move.lengthSq()){
      hero.rotation.y=Math.atan2(-move.x,-move.z)
      move.setLength(route.length?Math.min(move.length(),dt*3.3):dt*3.3)
      if(valid(pos.x+move.x,pos.z))pos.x+=move.x
      if(valid(pos.x,pos.z+move.z))pos.z+=move.z
    }
    pos.y=pos.x>9.7?.125:Math.abs(pos.x)<2.8&&pos.z<-6.6&&pos.z>-8?.13+(-pos.z-6.6)*.5:.04
    limbs.forEach((l,i)=>l.rotation.x=move.lengthSq()?Math.sin(time*10+i*Math.PI)*.55:0)
    const side=new V(Math.cos(yaw),0,-Math.sin(yaw)),back=new V(Math.sin(yaw),0,Math.cos(yaw))
    pet.position.lerp(pos.clone().addScaledVector(side,1.12).addScaledVector(back,.18),1-Math.exp(-dt*6))
    pet.position.y=pos.y+1.03+.09*Math.sin(time*2.55);pet.rotation.y=yaw-.24+.13*Math.sin(time*1.7)
    sparks.forEach((s,i)=>s.position.set(Math.cos(i*4+time)*1.05,.17+(time*.46+i*.32)%1.94,Math.sin(i*4+time)*.82))
    camera.position.copy(pos).addScaledVector(back,distance*Math.cos(angle))
    camera.position.y+=1.08+distance*Math.sin(angle)
    camera.lookAt(pos.x,pos.y+1.08,pos.z);camera.updateMatrixWorld()
    residents.forEach(update=>update(time))
    let current=-1
    beams.forEach((b,i)=>{
      const p=pins[i],v=b.position.clone()
      b.material.color.set(p.classList.contains("done")?"#66ffad":p.style.getPropertyValue("--glow"))
      b.material.opacity=p.classList.contains("recommended")?.56+.25*Math.sin(time*3):.36
      if(Math.hypot(pos.x-v.x,pos.z-v.z)<1.15)current=i
      v.y=locations[events[i].id][2];v.project(camera)
      p.hidden=v.z>1||v.z< -1||v.y<-.32||Math.abs(v.x)>1.22
      p.style.left=T.MathUtils.clamp((1+v.x)*el.clientWidth/2,72,el.clientWidth-72)+"px"
      p.style.top=T.MathUtils.clamp((1-v.y)*el.clientHeight/2,118,el.clientHeight*.62)+"px"
    })
    if(current!==near&&current>=0){route=[];enter(current)}
    near=current
    seed.forEach(([x,y,z],i)=>{
      dummy.position.set(x+Math.sin(i+time*.7),(y+7-time*.44%7)%7,z)
      dummy.rotation.set(time+i,i,time*1.6);dummy.scale.set(1,.24,.58);dummy.updateMatrix();petals.setMatrixAt(i,dummy.matrix)
    })
    drops.visible=el.parentElement.dataset.event==="rain"
    if(drops.visible){
      dummy.rotation.set(0,0,.17);dummy.scale.setScalar(1)
      seed.forEach(([x,y,z],i)=>{
        const h=(y+7-time*7%7)%7
        dummy.position.set(pos.x+x-h*.17,h,pos.z+z)
        dummy.updateMatrix();drops.setMatrixAt(i,dummy.matrix)
      })
      drops.instanceMatrix.needsUpdate=true
    }
    petals.instanceMatrix.needsUpdate=true
    canvas.dataset.position=[pos.x,pos.z].map(x=>x.toFixed(2)).join(",")
    renderer.render(scene,camera)
  }
  frame()
  return {resize,stop(){route=[];keys.clear()}}
}





