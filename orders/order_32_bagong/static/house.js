/* 1910 Bagong House — Visual Novel / Galgame Stage + Dialogue-Driven Scene Switching + DeepSeek 1214 */
(function () {
  const $ = (s) => document.querySelector(s);

  const PERSONAS = {
    lady1910: {
      zh: "1910 军阀大小姐",
      en: "1910 Miss",
      sprite: "/static/sprites/lady1910.png",
      greeting: {
        zh: "大小姐远道而来，请先在 1F 红砖礼宾大堂歇脚。这栋始建于 1901 年的巴公房子里里外外藏着老汉口百年的故事——您想先听万里茶道史料、看看廊下过早热干面，还是出门去黎黄陂路和汉口江滩走走？下方直接打字就能随时跟我聊。",
        en: "Welcome to Bagong House, Miss. Please rest here in our 1910 red-brick lobby. Would you like to explore our Great Tea Road history, morning Wuhan breakfast, or stroll along Lihuangpi Road and Hankou River Beach? Simply type below to converse anytime.",
      },
    },
    gent1910: {
      zh: "汉口摩登少爷",
      en: "1910 Hankou Gentleman",
      sprite: "/static/sprites/gent1910.png",
      greeting: {
        zh: "少爷请进！您脚下正是 1910 年落成的巴公房子 1F 礼宾大堂。入住 14:00、退房 12:00，行李寄存与转换插头一应俱全。您今天想先去二楼茶道展馆，还是出门到黎黄陂路老洋房街区逛逛？直接告诉我，我随时带您移步换景。",
        en: "Welcome, Sir! You are standing in Bagong House's 1910 lobby. Check-in starts at 14:00, check-out at 12:00. Shall we visit the Great Tea Road Gallery or step outside to Lihuangpi Road? Type your thoughts below.",
      },
    },
    foreign: {
      zh: "海外外宾",
      en: "International Guest",
      sprite: "/static/sprites/foreign.png",
      greeting: {
        zh: "Welcome to Bagong House! 欢迎光临 1910 巴公房子。我是您的双语礼宾管家，支持中英文自由对话。无论是入住退房、Wi-Fi、地道武汉过早，还是黎黄陂路、汉口江滩与天河机场地铁换乘，直接在下方输入，画面会随我们的对话自动切换实景！",
        en: "Welcome to 1910 Bagong House! I am your bilingual concierge. Ask me anything in English or Chinese about check-in, breakfast, the Great Tea Road, Lihuangpi Road, or metro routes to Tianhe Airport—and watch the scene shift as our story unfolds!",
      },
    },
    student: {
      zh: "研学青年学生",
      en: "Heritage Student",
      sprite: "/static/sprites/student.png",
      greeting: {
        zh: "同学你好，欢迎来到巴公房子历史建筑研学第一站！这座红砖洋楼由俄国茶商巴诺夫兄弟建于 1901–1910 年，2024 年完成保护修缮并活化开放。想考据史料、看拍照机位，还是规划汉口历史街区步行路线，直接在下方提问即可！",
        en: "Welcome, student guest! Bagong House was built 1901–1910 by Russian tea merchants and carefully restored in 2024. Ask me about its architecture, Great Tea Road archives, or Hankou walking routes below!",
      },
    },
  };

  const STOPS = [
    {
      id: "lobby",
      zone: "indoor",
      zoneLabel: { zh: "第 1/6 幕 · 楼内", en: "Act 1/6 · Indoor" },
      walkLabel: { zh: "📍 起点 · 1F 复古礼宾大堂", en: "📍 Start · 1F Heritage Lobby" },
      title: { zh: "1F 复古红砖礼宾大堂", en: "1F Red-Brick Heritage Lobby" },
      short: { zh: "1F 礼宾大堂", en: "1F Lobby" },
      sub: { zh: "入住/行李/Wi-Fi", en: "Check-in & Wi-Fi" },
      img: "/static/scenes/scene_01_lobby.png",
      prompt: {
        zh: "请介绍一下巴公房子 1F 礼宾大堂的入住、退房时间和行李寄存服务。",
        en: "Please introduce check-in, check-out, and luggage storage at the 1F lobby.",
      },
      x: 84,
      y: 66,
    },
    {
      id: "tea",
      zone: "indoor",
      zoneLabel: { zh: "第 2/6 幕 · 楼内", en: "Act 2/6 · Indoor" },
      walkLabel: { zh: "🏛️ 楼内步梯 1 分钟 · 万里茶道展馆", en: "🏛️ 1 min inside · Tea Road Gallery" },
      title: { zh: "万里茶道与巴公房子历史展馆", en: "Great Tea Road & Red-Brick Gallery" },
      short: { zh: "万里茶道展馆", en: "Tea Road Gallery" },
      sub: { zh: "1901–1910 史料", en: "1901–1910 History" },
      img: "/static/scenes/scene_02_tea_gallery.png",
      prompt: {
        zh: "巴公房子是什么时候谁出资兴建的？它和万里茶道有什么渊源？",
        en: "Who built Bagong House and how is it connected to the Great Tea Road?",
      },
      x: 244,
      y: 66,
    },
    {
      id: "breakfast",
      zone: "indoor",
      zoneLabel: { zh: "第 3/6 幕 · 楼内", en: "Act 3/6 · Indoor" },
      walkLabel: { zh: "☕ 楼内廊下 · 07:00–10:00 早餐", en: "☕ Veranda · 07:00–10:00 Breakfast" },
      title: { zh: "廊下复古早餐厅与红砖露台", en: "Veranda Breakfast Room & Terrace" },
      short: { zh: "廊下早餐厅", en: "Veranda Dining" },
      sub: { zh: "热干面/豆皮/咖啡", en: "Noodles & Coffee" },
      img: "/static/scenes/scene_03_breakfast_terrace.png",
      prompt: {
        zh: "早餐几点开始，有热干面和豆皮吗？武汉地道过早怎么吃最讲究？",
        en: "When is breakfast served and what local Wuhan breakfast dishes do you recommend?",
      },
      x: 404,
      y: 66,
    },
    {
      id: "lihuangpi",
      zone: "outdoor",
      zoneLabel: { zh: "第 4/6 幕 · 街区", en: "Act 4/6 · Street" },
      walkLabel: { zh: "🚶 出门步行约 2 分钟 · 黎黄陂路", en: "🚶 ~2 min walk · Lihuangpi Rd" },
      title: { zh: "黎黄陂路街头博物馆", en: "Lihuangpi Road Street Museum" },
      short: { zh: "黎黄陂路", en: "Lihuangpi Rd" },
      sub: { zh: "步行约 2 分钟", en: "~2 min walk" },
      img: "/static/scenes/scene_04_lihuangpi.png",
      prompt: {
        zh: "从巴公房子出门去黎黄陂路怎么逛最有味道？红砖外立面在哪拍照最好看？",
        en: "What are the highlights of walking along Lihuangpi Road and best photo angles?",
      },
      x: 576,
      y: 66,
    },
    {
      id: "jiangtan",
      zone: "outdoor",
      zoneLabel: { zh: "第 5/6 幕 · 江畔", en: "Act 5/6 · River" },
      walkLabel: { zh: "🌊 步行 5–10 分钟 · 汉口江滩", en: "🌊 5–10 min walk · Hankou River Beach" },
      title: { zh: "汉口江滩与长江夕阳步道", en: "Hankou River Beach Promenade" },
      short: { zh: "汉口江滩", en: "River Beach" },
      sub: { zh: "步行 5–10 分钟", en: "5–10 min walk" },
      img: "/static/scenes/scene_05_jiangtan.png",
      prompt: {
        zh: "从巴公房子去汉口江滩要走多久？傍晚去长江边散步有什么推荐？",
        en: "How long is the walk to Hankou River Beach and what is it like at sunset?",
      },
      x: 736,
      y: 66,
    },
    {
      id: "jianghan",
      zone: "outdoor",
      zoneLabel: { zh: "第 6/6 幕 · 枢纽", en: "Act 6/6 · Hub" },
      walkLabel: { zh: "🚇 步行 15–20 分钟 · 江汉路 & 地铁", en: "🚇 15–20 min walk · Jianghan & Metro" },
      title: { zh: "江汉路百年步行街与地铁枢纽", en: "Jianghan Road & Metro Hub" },
      short: { zh: "江汉路 & 地铁", en: "Jianghan & Metro" },
      sub: { zh: "步行 15–20 分钟", en: "15–20 min walk" },
      img: "/static/scenes/scene_06_jianghan_metro.png",
      prompt: {
        zh: "去江汉路步行街远吗？附近有哪些地铁站，怎么坐地铁去天河机场和武汉站？",
        en: "How far is Jianghan Road, and how do I reach Tianhe Airport by metro?",
      },
      x: 896,
      y: 66,
    },
  ];

  const STORY_CHOICES = [
    { zh: "🏛️ 移步：万里茶道是谁建的？", en: "🏛️ Who built Bagong House?", scene: "tea", qZh: "巴公房子是什么时候谁出资兴建的？它和万里茶道有什么渊源？", qEn: "Who built Bagong House and how is it tied to the Great Tea Road?" },
    { zh: "☕ 移步：廊下早餐与热干面", en: "☕ Breakfast & Wuhan noodles", scene: "breakfast", qZh: "早餐几点开始，有热干面和豆皮吗？", qEn: "When is breakfast served and is there hot dry noodles?" },
    { zh: "🚶 移步：逛黎黄陂路怎么拍", en: "🚶 Walk Lihuangpi Road", scene: "lihuangpi", qZh: "从巴公房子出门去黎黄陂路怎么逛？红砖外墙怎么拍最好看？", qEn: "How should I explore Lihuangpi Road and photograph the red brick facade?" },
    { zh: "🌊 移步：傍晚去汉口江滩", en: "🌊 Sunset at River Beach", scene: "jiangtan", qZh: "去汉口江滩吹江风要走多久？傍晚看夕阳怎么安排？", qEn: "How far is Hankou River Beach for a sunset walk?" },
    { zh: "🚇 移步：地铁去天河机场", en: "🚇 Metro to Tianhe Airport", scene: "jianghan", qZh: "去江汉路远吗？怎么坐地铁去天河机场？", qEn: "How do I take the metro to Tianhe Airport?" },
    { zh: "🗝️ 试探：有地下密室宝藏吗？", en: "🗝️ Any hidden secret tunnel?", scene: "", qZh: "巴公房子真的有地下密室宝藏吗？", qEn: "Does Bagong House really have a hidden underground treasure tunnel?" },
  ];

  let langMode = "zh";
  let role = "lady1910";
  let stopIdx = 0;
  let voiceOn = true;
  let history = [];
  let audioEl = null;
  let activeReqId = 0;
  let typeTimer = null;
  let currentFullText = "";
  let currentLang = "zh";

  $("#portalLink").href = `${location.protocol}//${location.hostname}:8000`;

  function esc(s) {
    return String(s || "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function uiLang() {
    return langMode === "en" ? "en" : "zh";
  }

  function toast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => (el.hidden = true), 3200);
  }

  function showSceneCue(text) {
    const cue = $("#sceneCue");
    cue.textContent = text;
    cue.hidden = false;
    clearTimeout(showSceneCue._t);
    showSceneCue._t = setTimeout(() => (cue.hidden = true), 2600);
  }

  function hasSensitiveId(text) {
    const s = String(text || "").replace(/\s+/g, "");
    return /\d{17}[\dXx]|\b\d{15}\b|[EeGgPpDd]\d{8}|护照号|身份证号|台胞证|港澳通行证/.test(s);
  }

  async function speakText(text, lang) {
    if (!voiceOn || !text) return;
    try {
      if (audioEl) {
        audioEl.pause();
        audioEl = null;
      }
      const r = await fetch("/api/concierge/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text.slice(0, 260), lang: lang === "en" ? "en" : "zh" }),
      });
      if (!r.ok || !r.headers.get("content-type")?.includes("audio")) return;
      const blob = await r.blob();
      audioEl = new Audio(URL.createObjectURL(blob));
      audioEl.play().catch(() => {});
    } catch (_) {}
  }

  function setSpeakerFocus(who) {
    $("#butlerSlot").classList.toggle("is-speaking", who === "butler");
    $("#guestSlot").classList.toggle("is-speaking", who === "guest");
  }

  function typewriteDialogue(text, instant = false) {
    clearInterval(typeTimer);
    currentFullText = text || "";
    const el = $("#vnSpeech");
    el.classList.remove("is-thinking");
    if (instant || currentFullText.length <= 8) {
      el.textContent = currentFullText;
      return;
    }
    let idx = 0;
    const step = currentFullText.length > 140 ? 3 : 2;
    el.textContent = "";
    typeTimer = setInterval(() => {
      idx += step;
      if (idx >= currentFullText.length) {
        el.textContent = currentFullText;
        clearInterval(typeTimer);
      } else {
        el.textContent = currentFullText.slice(0, idx);
      }
    }, 18);
  }

  $("#vnSpeech").onclick = () => {
    if (typeTimer) {
      clearInterval(typeTimer);
      typeTimer = null;
      $("#vnSpeech").textContent = currentFullText;
    }
  };

  function inferSceneFromText(text) {
    const t = String(text || "").toLowerCase();
    if (/江滩|长江|落日|江风|轮渡|river beach|yangtze/.test(t)) return "jiangtan";
    if (/黎黄陂|街头博物馆|咸安坊|老洋房|拍照|机位|红砖外墙|lihuangpi/.test(t)) return "lihuangpi";
    if (/地铁|天河|机场|武汉站|高铁|江汉路|江汉关|大智路|三阳路|metro|airport|jianghan/.test(t)) return "jianghan";
    if (/早餐|过早|热干面|豆皮|面窝|糊汤粉|餐厅|美食|小吃|breakfast|noodle/.test(t)) return "breakfast";
    if (/茶道|茶商|巴诺夫|建的|兴建|建成|1901|1910|历史|来历|老住户|修缮|活化|展馆|panoff|built|tea road/.test(t)) return "tea";
    if (/入住|退房|大堂|前台|行李|wi-?fi|插座|电压|check.?in|check.?out|luggage|lobby/.test(t)) return "lobby";
    return "";
  }

  function transitionBackdrop(imgUrl) {
    const back = $("#sceneBgBack");
    const front = $("#sceneBgFront");
    if (front.dataset.cur === imgUrl) return;
    back.src = front.src || imgUrl;
    back.classList.add("is-visible");
    front.classList.remove("is-visible");
    front.dataset.cur = imgUrl;
    const preload = new Image();
    preload.onload = () => {
      front.src = imgUrl;
      requestAnimationFrame(() => front.classList.add("is-visible"));
    };
    preload.onerror = () => {
      front.src = imgUrl;
      front.classList.add("is-visible");
    };
    preload.src = imgUrl;
  }

  function switchSceneById(sceneId, announce = true) {
    if (!sceneId) return false;
    const idx = STOPS.findIndex((s) => s.id === sceneId);
    if (idx < 0 || idx === stopIdx) return false;
    stopIdx = idx;
    renderScene(false, announce);
    return true;
  }

  function renderRouteSvg() {
    const l = uiLang();
    const lines = STOPS.slice(0, -1)
      .map((st, i) => {
        const nxt = STOPS[i + 1];
        const passed = i < stopIdx;
        const activeSeg = i === stopIdx - 1;
        const color = passed ? "#d99b38" : "#8b5a4e";
        return `<line x1="${st.x + 62}" y1="${st.y}" x2="${nxt.x - 62}" y2="${nxt.y}" stroke="${color}" stroke-width="${activeSeg ? 3.2 : 2.2}" ${passed ? 'class="bg-route-flow"' : 'stroke-dasharray="5 5"'} marker-end="url(#${passed ? "bgArrOn" : "bgArrOff"})"/>`;
      })
      .join("");

    const nodes = STOPS.map((st, i) => {
      const active = i === stopIdx;
      const indoor = st.zone === "indoor";
      const fill = active ? "#7a271d" : indoor ? "#3d1c17" : "#1c3338";
      const stroke = active ? "#f5c469" : indoor ? "#b56a58" : "#4ea5b5";
      return `
        <g class="bg-stop-node" data-idx="${i}">
          <rect x="${st.x - 62}" y="${st.y - 34}" width="124" height="68" rx="14" fill="${fill}" stroke="${stroke}" stroke-width="${active ? 2.8 : 1.5}"/>
          <circle cx="${st.x - 42}" cy="${st.y - 14}" r="11" fill="${active ? "#f5c469" : indoor ? "#c87d65" : "#38bdf8"}"/>
          <text x="${st.x - 42}" y="${st.y - 10}" text-anchor="middle" fill="#1e0c09" font-size="11" font-weight="900">${i + 1}</text>
          <text x="${st.x + 10}" y="${st.y - 10}" text-anchor="middle" fill="#fff7eb" font-size="12" font-weight="800">${esc(st.short[l])}</text>
          <text x="${st.x}" y="${st.y + 18}" text-anchor="middle" fill="${active ? "#fde6b8" : "#d8c5b4"}" font-size="10.5" font-weight="600">${esc(st.sub[l])}</text>
        </g>`;
    }).join("");

    $("#routeSvgWrap").innerHTML = `
      <svg class="bg-route-svg" viewBox="0 0 980 132" role="img" aria-label="巴公房子移步换景路线图">
        <defs>
          <marker id="bgArrOn" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9 z" fill="#f5c469"/></marker>
          <marker id="bgArrOff" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9 z" fill="#8b5a4e"/></marker>
        </defs>
        <rect x="0" y="0" width="980" height="132" rx="14" fill="#23110e"/>
        <rect x="12" y="10" width="464" height="112" rx="12" fill="rgba(181,106,88,0.12)" stroke="rgba(245,196,105,0.22)" stroke-dasharray="4 4"/>
        <text x="24" y="25" fill="#f3c87b" font-size="10.5" font-weight="800">🏛️ 巴公房子红砖洋楼内部（1–3 幕）</text>
        <rect x="498" y="10" width="470" height="112" rx="12" fill="rgba(56,189,248,0.1)" stroke="rgba(125,211,252,0.22)" stroke-dasharray="4 4"/>
        <text x="510" y="25" fill="#7dd3fc" font-size="10.5" font-weight="800">🚶 老汉口历史街区步行圈（4–6 幕）</text>
        ${lines}
        ${nodes}
      </svg>`;

    $("#routeSvgWrap").querySelectorAll(".bg-stop-node").forEach((g) => {
      g.onclick = () => {
        $("#vnStage").scrollIntoView({ behavior: "smooth", block: "center" });
        selectStop(Number(g.dataset.idx), true);
      };
    });
  }

  function renderScene(triggerChat = false, announce = false) {
    const l = uiLang();
    const st = STOPS[stopIdx];
    transitionBackdrop(st.img);

    $("#sceneZone").textContent = st.zoneLabel[l];
    $("#sceneWalk").textContent = st.walkLabel[l];
    $("#sceneTitle").textContent = st.title[l];

    $("#sceneDots").innerHTML = STOPS.map(
      (_, i) => `<button type="button" class="vn-dot ${i === stopIdx ? "on" : ""}" data-idx="${i}" aria-label="第${i + 1}幕"></button>`
    ).join("");
    $("#sceneDots").querySelectorAll(".vn-dot").forEach((b) => {
      b.onclick = () => selectStop(Number(b.dataset.idx), true);
    });

    $("#prevStopBtn").disabled = stopIdx === 0;
    $("#nextStopBtn").textContent =
      stopIdx < STOPS.length - 1
        ? `下一幕：${STOPS[stopIdx + 1].short[l]} ▶`
        : "回到第 1 幕 ↺";

    if (announce) {
      showSceneCue(`🎬 剧情场景切换：${st.title[l]}（${st.walkLabel[l]}）`);
    }

    renderRouteSvg();
    if (triggerChat) {
      sendQuestion(st.prompt[l]);
    }
  }

  function selectStop(idx, triggerChat = false) {
    stopIdx = (idx + STOPS.length) % STOPS.length;
    renderScene(triggerChat, true);
  }

  function appendLog(who, speaker, text) {
    const log = $("#chatLog");
    const div = document.createElement("div");
    div.className = `vn-log-item ${who}`;
    div.innerHTML = `<small>${esc(speaker)}</small><div>${esc(text)}</div>`;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
    $("#logCount").textContent = String(log.children.length);
  }

  function updateDialogueMeta(meta = {}) {
    const badge = $("#speakerMode");
    if (meta.blocked) {
      badge.className = "vn-mode-badge blocked";
      badge.textContent = "🛡️ 隐私红线自动拦截";
    } else if (meta.mode === "rag") {
      badge.className = "vn-mode-badge";
      badge.textContent = "✨ DeepSeek 1214 实时生成";
    } else if (meta.mode === "unknown_history") {
      badge.className = "vn-mode-badge local";
      badge.textContent = "📜 史料核验 · 拒编野史";
    } else {
      badge.className = "vn-mode-badge local";
      badge.textContent = "📖 权威史料知识库";
    }
    const cites = (meta.sources || [])
      .slice(0, 3)
      .map((s) => `<a class="vn-cite" href="${esc(s.url)}" target="_blank" rel="noopener">📎 ${esc(s[meta.lang === "en" ? "en" : "zh"] || s.zh)}</a>`)
      .join("");
    $("#vnCitations").innerHTML = cites;
  }

  function setPersona(newRole, greet = true) {
    role = PERSONAS[newRole] ? newRole : "lady1910";
    document.querySelectorAll(".vn-role-btn").forEach((b) => {
      b.classList.toggle("on", b.dataset.role === role);
    });
    const slot = $("#guestSlot");
    const img = $("#guestSprite");
    slot.classList.add("is-entering");
    setTimeout(() => {
      img.src = PERSONAS[role].sprite;
      img.onload = () => slot.classList.remove("is-entering");
      setTimeout(() => slot.classList.remove("is-entering"), 120);
    }, 110);

    if (greet) {
      const l = uiLang();
      const line = PERSONAS[role].greeting[l];
      $("#speakerName").textContent = l === "en" ? "1910 Concierge" : "1910 礼宾管家";
      $("#vnGuestQuote").hidden = true;
      updateDialogueMeta({ mode: "rag", sources: [], lang: l });
      setSpeakerFocus("butler");
      typewriteDialogue(line, false);
      appendLog("assistant", `1910 礼宾管家（致${PERSONAS[role].zh}）`, line);
    }
  }

  function renderChoices() {
    const l = uiLang();
    $("#vnChoices").innerHTML = STORY_CHOICES.map(
      (c, i) => `<button type="button" class="vn-choice-btn ${c.scene ? "scene-jump" : ""}" data-ci="${i}">${esc(c[l])}</button>`
    ).join("");
    $("#vnChoices").querySelectorAll(".vn-choice-btn").forEach((b) => {
      b.onclick = () => {
        const item = STORY_CHOICES[Number(b.dataset.ci)];
        if (item.scene) switchSceneById(item.scene, true);
        sendQuestion(l === "en" ? item.qEn : item.qZh);
      };
    });
  }

  async function sendQuestion(rawText) {
    const q = String(rawText || "").trim();
    if (!q) return;

    // 1. Local real-time privacy redline funnel
    if (hasSensitiveId(q)) {
      const msg = "🛡️ 隐私红线已本地自动拦截：请勿输入身份证号、护照号等证件信息。您的输入未被发送或保存，请到 1F 大堂前台现场出示原件。";
      $("#privacyAlert").textContent = msg;
      $("#privacyAlert").hidden = false;
      $("#speakerName").textContent = "1910 礼宾管家 · 隐私守护";
      updateDialogueMeta({ blocked: true, sources: [] });
      setSpeakerFocus("butler");
      typewriteDialogue(msg, true);
      appendLog("assistant", "🛡️ 隐私红线拦截", msg);
      return;
    }
    $("#privacyAlert").hidden = true;

    // Increment request sequence ID so overlapping clicks NEVER overwrite with stale replies!
    const reqId = ++activeReqId;
    const pName = PERSONAS[role]?.[uiLang()] || "访客";

    // Pre-switch scene immediately if user clearly named a destination
    const earlyScene = inferSceneFromText(q);
    if (earlyScene) switchSceneById(earlyScene, true);

    setSpeakerFocus("guest");
    $("#vnGuestQuote").hidden = false;
    $("#vnGuestQuote").textContent = `「${pName}：${q}」`;
    appendLog("user", pName, q);

    const speechEl = $("#vnSpeech");
    clearInterval(typeTimer);
    speechEl.classList.add("is-thinking");
    speechEl.textContent = uiLang() === "en" ? "1910 Concierge is preparing a reply..." : "1910 礼宾管家正在结合当前实景与权威史料组织回复…";
    $("#sendBtn").disabled = true;

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: q,
          lang: langMode,
          role,
          scene: STOPS[stopIdx].title[uiLang()],
          use_llm: $("#useLlm").checked,
          history: history.slice(-4),
        }),
      });
      const data = await res.json();
      if (reqId !== activeReqId) return; // Discard stale response!

      if (data.blocked) {
        $("#privacyAlert").textContent = data.answer;
        $("#privacyAlert").hidden = false;
        updateDialogueMeta({ blocked: true, sources: [] });
        setSpeakerFocus("butler");
        typewriteDialogue(data.answer, true);
        appendLog("assistant", "🛡️ 隐私拦截", data.answer);
        return;
      }

      // Automatic scene switch driven by backend suggested_scene or answer topic!
      const nextScene = data.suggested_scene || inferSceneFromText(q) || inferSceneFromText(data.answer);
      if (nextScene) switchSceneById(nextScene, true);

      currentLang = data.lang || uiLang();
      $("#speakerName").textContent = currentLang === "en" ? "1910 Concierge" : "1910 礼宾管家";
      updateDialogueMeta(data);
      setSpeakerFocus("butler");
      typewriteDialogue(data.answer, false);
      appendLog("assistant", "1910 礼宾管家", data.answer);

      history.push({ role: "user", content: q }, { role: "assistant", content: data.answer });
      if (history.length > 10) history = history.slice(-10);

      if (voiceOn) speakText(data.answer, currentLang);
    } catch (err) {
      if (reqId !== activeReqId) return;
      setSpeakerFocus("butler");
      typewriteDialogue("网络请求异常，请确认 8032 礼宾服务在线后重试。", true);
    } finally {
      if (reqId === activeReqId) {
        $("#sendBtn").disabled = false;
      }
    }
  }

  async function refreshTickets() {
    try {
      const r = await fetch("/api/handoff");
      const data = await r.json();
      const list = data.tickets || [];
      if (!list.length) {
        $("#ticketQueue").innerHTML = `<div class="vn-ticket-item"><span>当前暂无排队工单，可点击右上角一键申请延迟退房或预约人工协助。</span></div>`;
        return;
      }
      $("#ticketQueue").innerHTML = list
        .slice(-5)
        .reverse()
        .map(
          (t) => `
          <div class="vn-ticket-item">
            <div><strong>${esc(t.ticket_id)}</strong> · ${esc(t.summary)} <small>(${esc(t.urgency)} · 预计等待 ${esc(t.estimated_wait_minutes)} 分钟)</small></div>
            <span class="vn-ticket-status">${t.status === "assigned" ? "已分配 1F 礼宾员" : "排队中 · 队列第 " + t.queue_position}</span>
          </div>`
        )
        .join("");
    } catch (_) {}
  }

  async function createTicket(summaryText) {
    try {
      const r = await fetch("/api/handoff", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          summary: summaryText,
          urgency: $("#prioritySelect").value,
          lang: uiLang(),
          history: history.slice(-4),
        }),
      });
      const t = await r.json();
      if (t.blocked) {
        $("#privacyAlert").textContent = t.answer;
        $("#privacyAlert").hidden = false;
        return;
      }
      toast(`🛎️ 已创建 1F 前台工单 ${t.ticket_id}（脱敏流转，预计等待 ${t.estimated_wait_minutes} 分钟）`);
      refreshTickets();
    } catch (_) {
      toast("创建工单失败，请稍后重试");
    }
  }

  async function loadKb() {
    try {
      const r = await fetch("/api/kb");
      const data = await r.json();
      $("#kbCountPill").textContent = `共 ${data.kb_count} 条权威条目`;
      const all = Object.values(data.categories || {}).flat();
      $("#kbList").innerHTML = all
        .map(
          (k) => `
          <div class="vn-kb-item" data-q="${esc(k.title_zh)}">
            <strong>${esc(k.title_zh)}</strong>
            <small>${esc((k.answer_zh || "").slice(0, 46))}…</small>
          </div>`
        )
        .join("");
      $("#kbList").querySelectorAll(".vn-kb-item").forEach((el) => {
        el.onclick = () => {
          $("#vnStage").scrollIntoView({ behavior: "smooth", block: "center" });
          sendQuestion(el.dataset.q);
        };
      });
    } catch (_) {}
  }

  // Event Bindings
  $("#chatForm").onsubmit = (e) => {
    e.preventDefault();
    const inp = $("#questionInput");
    const v = inp.value.trim();
    if (!v) return;
    inp.value = "";
    sendQuestion(v);
  };

  $("#prevStopBtn").onclick = () => selectStop(stopIdx - 1, true);
  $("#nextStopBtn").onclick = () => selectStop(stopIdx + 1, true);
  $("#narrateStopBtn").onclick = () => sendQuestion(STOPS[stopIdx].prompt[uiLang()]);
  $("#speakCurrentBtn").onclick = () => {
    if (!voiceOn) {
      voiceOn = true;
      $("#voiceBtn").textContent = "🔊 男声·开";
    }
    speakText(currentFullText, currentLang);
  };

  document.querySelectorAll(".vn-role-btn").forEach((b) => {
    b.onclick = () => setPersona(b.dataset.role, true);
  });

  ["zh", "en", "auto"].forEach((m) => {
    $("#" + m).onclick = () => {
      langMode = m;
      ["zh", "en", "auto"].forEach((k) => $("#" + k).classList.toggle("on", k === m));
      renderChoices();
      renderScene(false, false);
    };
  });

  $("#voiceBtn").onclick = () => {
    voiceOn = !voiceOn;
    $("#voiceBtn").textContent = voiceOn ? "🔊 男声·开" : "🔇 男声·关";
    if (!voiceOn && audioEl) {
      audioEl.pause();
      audioEl = null;
    }
  };

  $("#logToggleBtn").onclick = () => {
    $("#logDrawer").hidden = !$("#logDrawer").hidden;
  };
  $("#logCloseBtn").onclick = () => {
    $("#logDrawer").hidden = true;
  };

  $("#handoffBtn").onclick = () => {
    $("#handoffSection").scrollIntoView({ behavior: "smooth" });
    createTicket("请求 1F 前台人工礼宾协助");
  };
  $("#lateCheckoutBtn").onclick = () => createTicket("申请延迟退房（希望延至 14:00）");
  $("#humanHelpBtn").onclick = () => createTicket("预约 1F 礼宾员现场协助讲解");

  // Browser Web Speech API Mic Input
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) {
    const rec = new SR();
    rec.lang = "zh-CN";
    rec.onresult = (ev) => {
      const txt = ev.results?.[0]?.[0]?.transcript || "";
      if (txt) {
        $("#questionInput").value = txt;
        sendQuestion(txt);
      }
      $("#micBtn").classList.remove("is-rec");
    };
    rec.onerror = () => $("#micBtn").classList.remove("is-rec");
    rec.onend = () => $("#micBtn").classList.remove("is-rec");
    $("#micBtn").onclick = () => {
      try {
        $("#micBtn").classList.add("is-rec");
        rec.lang = langMode === "en" ? "en-US" : "zh-CN";
        rec.start();
      } catch (_) {
        $("#micBtn").classList.remove("is-rec");
      }
    };
  } else {
    $("#micBtn").onclick = () => toast("当前浏览器不支持直接语音识别，请在输入框打字提问");
  }

  // Boot
  renderChoices();
  renderScene(false, false);
  setPersona("lady1910", true);
  refreshTickets();
  loadKb();
})();
