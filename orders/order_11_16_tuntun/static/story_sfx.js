// All sounds share one user-unlocked context. Each scene owns its fade and timers.
const storySfx = (() => {
  let ctx, master, noise, scene, bed, enabled = localStorage.storySound !== "off"
  let timer, source, request, generation = 0
  function unlock() {
    if (!enabled || !window.AudioContext) return
    if (!ctx) {
      ctx = new AudioContext()
      master = ctx.createGain()
      master.connect(ctx.destination)
      noise = ctx.createBuffer(1, ctx.sampleRate * 5, ctx.sampleRate)
      const data = noise.getChannelData(0)
      for (let i=0; i<data.length; i++) data[i] = Math.random()*2-1
      if (scene) ambient(scene)
    }
    if (ctx.state === "suspended") ctx.resume().catch(()=>{})
  }
  for (const event of ["pointerdown","keydown","click"])
    document.addEventListener(event, unlock, true)

  function tone(hz, delay=0, duration=.17, volume=.045, end=hz, out=master) {
    if (!ctx || !enabled) return
    const osc=ctx.createOscillator(), g=ctx.createGain(), t=ctx.currentTime+delay
    osc.frequency.setValueAtTime(hz,t)
    osc.frequency.exponentialRampToValueAtTime(end,t+duration*.72)
    g.gain.setValueAtTime(0,t)
    g.gain.linearRampToValueAtTime(volume,t+.015)
    g.gain.exponentialRampToValueAtTime(.0001,t+duration)
    osc.connect(g).connect(out)
    osc.start(t); osc.stop(t+duration)
  }
  function rustle(out, hz, level, length=0, offset=0) {
    const src=ctx.createBufferSource(), filter=ctx.createBiquadFilter(), gain=ctx.createGain()
    src.buffer=noise; src.loop=true
    filter.type="bandpass"; filter.frequency.value=hz; filter.Q.value=.75
    gain.gain.value=level
    src.connect(filter).connect(gain).connect(out)
    const t=ctx.currentTime+offset
    if (length) {
      gain.gain.setValueAtTime(0,t)
      gain.gain.linearRampToValueAtTime(level,t+.025)
      gain.gain.linearRampToValueAtTime(0,t+length)
    }
    src.start(t,Math.random()*4)
    if(length)src.stop(t+length)
    return src
  }
  const beds={
    breakfast:[[220,.105],[3800,.013]],
    rain:[[850,.075],[4900,.045]],
    privacy:[[430,.069]],
    credit:[[670,.039]],
    diary:[[290,.095],[1700,.022]]
  }
  function ambient(id) {
    scene=({fraud:"credit",epilogue:"diary"})[id] || id
    if (!ctx || (enabled && bed && bed.id===scene)) return
    const now=ctx.currentTime
    if (bed) {
      clearTimeout(bed.timer)
      bed.out.gain.cancelAndHoldAtTime(now)
      bed.out.gain.linearRampToValueAtTime(0,now+.6)
      for (const node of bed.nodes) node.stop(now+.61)
      bed=null
    }
    if (!enabled || !beds[scene]) return
    const out=ctx.createGain()
    out.gain.setValueAtTime(0,now)
    out.gain.linearRampToValueAtTime(1,now+.6)
    const nodes=beds[scene].map(([hz,v])=>rustle(out,hz,v))
    const swell=ctx.createOscillator(), depth=ctx.createGain()
    swell.frequency.value=scene==="diary"?.18:.09
    depth.gain.value=.16
    const waves=ctx.createGain()
    out.connect(waves).connect(master)
    swell.connect(depth).connect(waves.gain); swell.start(); nodes.push(swell)
    const current=bed={id:scene,out,nodes}
    function accent() {
      if (bed!==current) return
      if (scene==="rain") tone(680+Math.random()*300,0,.17,.023,1450,out)
      if (scene==="privacy") tone(1280,0,.12,.013,1280,out)
      if (scene==="credit") {
        tone(1700,0,.16,.014,2600,out); tone(2350,.18,.19,.012,1750,out)
      }
      if (scene==="diary") [659,988,1318].forEach((f,i)=>tone(f,i*.24,1.6,.016,f,out))
      current.timer=setTimeout(accent,(scene==="rain"?1.4:6)*(1+Math.random())*1000)
    }
    if (scene!=="breakfast") current.timer=setTimeout(accent,2200+Math.random()*3000)
  }
  function chord(notes, step, duration, volume=.04) {
    notes.forEach((f,i)=>tone(f,i*step,duration,volume))
  }
  const effects={
    playUiClick(){chord([660,988],.045,.105,.031)},
    playPortal(){chord([330,494,659,988,1318],.072,.59,.032)},
    playWhistle(){tone(1040,0,.235,.09,1740); tone(1630,.19,.36,.083,920)},
    playSlurp(){for(let i=0;i<5;i++) tone(220+Math.random()*200,i*.042,.085,.05,780)},
    playPaper(){if(ctx && enabled){rustle(master,3200,.12,.14);rustle(master,1600,.09,.19,.075)}},
    playAlert(){chord([740,1109],.09,.22,.032)},
    playCoin(){chord([1319,1760],.073,.32,.03)},
    playBond(){chord([523,659,988],.105,.72)}
  }
  function cue(text) {
    if (/口哨/.test(text)) effects.playWhistle()
    if (/吸溜|汽水|喝/.test(text)) effects.playSlurp()
    if (/纸条|笔记|日记|手账|翻牌/.test(text)) effects.playPaper()
    if (/警报|盾牌|护卫豚|套话|拦截|破案|红线|反光/.test(text)) effects.playAlert()
    if (/积分|托管|结算|省钱|零钱包/.test(text)) effects.playCoin()
  }
  function stop() {
    generation++
    clearTimeout(timer)
    request?.abort()
    if (source) {source.onended=null;source.stop();source.disconnect();source=null}
    player?.pause()
  }
  function speak(text,voice,hint="",delay=280,hintVoice=voice) {
    stop()
    if (!enabled || !ctx || !text) return
    const token=generation
    timer=setTimeout(async()=>{
      request=new AbortController()
      try {
        const response=await fetch("/api/tuntun/speak",{
          method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({text,voice,cache_only:true}),signal:request.signal
        })
        if (!response.ok) throw Error("预录语音暂不可用")
        const buffer=await ctx.decodeAudioData(await response.arrayBuffer())
        if (token!==generation) return
        source=ctx.createBufferSource()
        source.buffer=buffer; source.connect(master)
        source.onended=()=>{source=null;if(hint){cue(hint);speak(hint,hintVoice)}}
        source.start()
      } catch(e) {
        if (token===generation && e.name!=="AbortError") notify("预录语音暂不可用")
      }
    },delay)
  }
  function bind(button) {
    function label() {
      button.textContent=enabled?"🔊 音效与配音 · 开":"🔇 音效与配音 · 关"
      button.setAttribute("aria-pressed",String(enabled))
    }
    label()
    button.onclick=()=>{
      enabled=!enabled
      localStorage.storySound=enabled?"on":"off"
      stop()
      if (enabled) unlock()
      if (master) master.gain.setTargetAtTime(enabled?1:0,ctx.currentTime,.015)
      ambient(scene)
      label()
    }
  }
  document.addEventListener("click",e=>{
    if (e.target.closest("#choices button,.partner,#say,#send,#dialogue.advance")) effects.playUiClick()
  },true)
  Object.assign(effects,{ambient,stop,speak,bind,cue})
  return Object.defineProperties(effects,{enabled:{get:()=>enabled},generation:{get:()=>generation}})
})()

