/* 1910 Bagong House Concierge — 移步换景 Scenic Route + Multi-Turn DeepSeek 1214 Chat */
(function () {
  const $ = (s) => document.querySelector(s);

  const STOPS = [
    {
      id: "lobby",
      zone: "indoor",
      zoneLabel: { zh: "楼内 · 第 1/6 站", en: "Indoor · Stop 1/6" },
      walkLabel: { zh: "📍 起点 · 1F 复古礼宾大堂", en: "📍 Start · 1F Heritage Lobby" },
      title: { zh: "1F 复古红砖礼宾大堂", en: "1F Red-Brick Heritage Lobby" },
      short: { zh: "1F 礼宾大堂", en: "1F Lobby" },
      sub: { zh: "入住/行李寄存", en: "Check-in & Bags" },
      desc: {
        zh: "步入 1910 年巴公房子大堂，红砖拱门与黄铜吊灯映入眼帘。14:00 办理入住、12:00 退房，1F 前台免费寄存行李并提供国际转换插头借用。",
        en: "Step into Bagong House's 1910 lobby. Check-in is from 14:00, check-out by 12:00, with complimentary luggage storage and 220V international adapters at 1F.",
      },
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
      zoneLabel: { zh: "楼内 · 第 2/6 站", en: "Indoor · Stop 2/6" },
      walkLabel: { zh: "🏛️ 楼内步梯 1 分钟 · 百年红砖展馆", en: "🏛️ 1 min inside · Heritage Gallery" },
      title: { zh: "万里茶道与巴公房子历史展馆", en: "Great Tea Road & Red-Brick Gallery" },
      short: { zh: "万里茶道展馆", en: "Tea Road Gallery" },
      sub: { zh: "1901–1910史料", en: "1901–1910 History" },
      desc: {
        zh: "顺着百年木梯走进红砖展厅：1901年始建、1910年建成，俄国茶商巴诺夫兄弟出资兴建，是汉口作为「东方茶港」与万里茶道起点的重要历史见证。",
        en: "Explore the red-brick gallery: built 1901–1910 by Russian tea merchants J.K. and A.K. Panoff, witnessing Hankou's legacy along the Great Tea Road.",
      },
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
      zoneLabel: { zh: "楼内 · 第 3/6 站", en: "Indoor · Stop 3/6" },
      walkLabel: { zh: "☕ 楼内廊下 · 07:00–10:00 早餐", en: "☕ Veranda · 07:00–10:00 Breakfast" },
      title: { zh: "廊下复古早餐厅与红砖露台", en: "Veranda Breakfast Room & Terrace" },
      short: { zh: "廊下早餐厅", en: "Veranda Dining" },
      sub: { zh: "热干面/豆皮/咖啡", en: "Noodles & Coffee" },
      desc: {
        zh: "晨光穿过木百叶窗洒进红砖廊下：07:00–10:00 供应中西式自助早餐，可以边品尝地道武汉热干面与三鲜豆皮，边喝一杯现磨咖啡再出发逛老汉口。",
        en: "Morning sunlight fills the brick veranda: breakfast runs 07:00–10:00 with both Western dishes and Wuhan local specialties like hot dry noodles and doupi.",
      },
      img: "/static/scenes/scene_03_breakfast_terrace.png",
      prompt: {
        zh: "早餐几点开始，有热干面和豆皮吗？吃完适合怎么安排上午的路线？",
        en: "When is breakfast served and what local Wuhan dishes are available?",
      },
      x: 404,
      y: 66,
    },
    {
      id: "lihuangpi",
      zone: "outdoor",
      zoneLabel: { zh: "周边 · 第 4/6 站", en: "Outdoor · Stop 4/6" },
      walkLabel: { zh: "🚶 出门步行约 2 分钟 · 黎黄陂路", en: "🚶 ~2 min walk · Lihuangpi Rd" },
      title: { zh: "黎黄陂路街头博物馆", en: "Lihuangpi Road Street Museum" },
      short: { zh: "黎黄陂路", en: "Lihuangpi Rd" },
      sub: { zh: "步行约 2 分钟", en: "~2 min walk" },
      desc: {
        zh: "走出巴公房子正门步行 2 分钟即达黎黄陂路：法国梧桐成荫，沿街保留多处百年俄租界与近代老洋房、独立咖啡馆与文创书店，最适合拍照慢逛。",
        en: "Just a 2-minute walk outside Bagong House, Lihuangpi Road is Hankou's open-air street museum lined with French plane trees, historic villas, and cozy cafes.",
      },
      img: "/static/scenes/scene_04_lihuangpi.png",
      prompt: {
        zh: "从巴公房子出门去黎黄陂路怎么逛最有味道？有什么值得看的点？",
        en: "What are the highlights of walking along Lihuangpi Road from Bagong House?",
      },
      x: 576,
      y: 66,
    },
    {
      id: "jiangtan",
      zone: "outdoor",
      zoneLabel: { zh: "周边 · 第 5/6 站", en: "Outdoor · Stop 5/6" },
      walkLabel: { zh: "🌊 步行 5–10 分钟 · 汉口江滩", en: "🌊 5–10 min walk · Hankou River Beach" },
      title: { zh: "汉口江滩与长江夕阳步道", en: "Hankou River Beach Promenade" },
      short: { zh: "汉口江滩", en: "River Beach" },
      sub: { zh: "步行 5–10 分钟", en: "5–10 min walk" },
      desc: {
        zh: "沿黎黄陂路向东南方向步行 5–10 分钟即可抵达汉口江滩。傍晚吹着江风看长江落日、轮渡与对岸灯光，是武汉最具烟火气的江景散步段。",
        en: "Walk 5–10 minutes southeast to Hankou River Beach for wide Yangtze River views, evening breezes, and sunset lights.",
      },
      img: "/static/scenes/scene_05_jiangtan.png",
      prompt: {
        zh: "从巴公房子去汉口江滩要走多久？傍晚去散步有什么推荐？",
        en: "How long does it take to walk to Hankou River Beach and what is it like at sunset?",
      },
      x: 736,
      y: 66,
    },
    {
      id: "jianghan",
      zone: "outdoor",
      zoneLabel: { zh: "周边 · 第 6/6 站", en: "Outdoor · Stop 6/6" },
      walkLabel: { zh: "🚇 步行 15–20 分钟 · 江汉路 & 地铁", en: "🚇 15–20 min walk · Jianghan Rd & Metro" },
      title: { zh: "江汉路百年步行街与地铁枢纽", en: "Jianghan Road & Metro Hub" },
      short: { zh: "江汉路 & 地铁", en: "Jianghan & Metro" },
      sub: { zh: "步行 15–20 分钟", en: "15–20 min walk" },
      desc: {
        zh: "步行 15–20 分钟直达江汉路百年骑楼步行街与江汉关；周边覆盖大智路（1/6号线）、三阳路（1/7号线）、江汉路（2/6号线），直达天河机场与武汉站。",
        en: "Walk 15–20 minutes to Jianghan Road Pedestrian Street and metro hubs (Line 1/2/6/7) with direct connections to Tianhe Airport and Wuhan Railway Station.",
      },
      img: "/static/scenes/scene_06_jianghan_metro.png",
      prompt: {
        zh: "去江汉路步行街远吗？附近有哪些地铁站，怎么去天河机场和武汉站？",
        en: "How far is Jianghan Road, which metro stations are nearby, and how do I reach Tianhe Airport?",
      },
      x: 896,
      y: 66,
    },
  ];

  const QUICK_CHIPS = [
    { zh: "几点入住退房？", en: "Check-in & check-out?" },
    { zh: "早餐几点，有热干面吗？", en: "Breakfast hours?" },
    { zh: "黎黄陂路有什么看点？", en: "Lihuangpi Road highlights?" },
    { zh: "怎么坐地铁去天河机场？", en: "Metro to Tianhe Airport?" },
    { zh: "巴公房子谁建的？", en: "Who built Bagong House?" },
    { zh: "巴公房子有地下密室宝藏吗？", en: "Any hidden tunnel treasure?" },
  ];

  let langMode = "zh";
  let role = "foreign";
  let stopIdx = 0;
  let voiceOn = true;
  let history = [];
  let audioEl = null;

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
    toast._t = setTimeout(() => (el.hidden = true), 3400);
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
      const r = await fetch("/api/tts", {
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
        <text x="24" y="25" fill="#f3c87b" font-size="10.5" font-weight="800">🏛️ 巴公房子红砖洋楼内部</text>
        <rect x="498" y="10" width="470" height="112" rx="12" fill="rgba(56,189,248,0.1)" stroke="rgba(125,211,252,0.22)" stroke-dasharray="4 4"/>
        <text x="510" y="25" fill="#7dd3fc" font-size="10.5" font-weight="800">🚶 老汉口历史街区步行圈</text>
        ${lines}
        ${nodes}
      </svg>`;

    $("#routeSvgWrap").querySelectorAll(".bg-stop-node").forEach((g) => {
      g.onclick = () => selectStop(Number(g.dataset.idx), true);
    });
  }

  function renderScene(triggerChat = false) {
    const l = uiLang();
    const st = STOPS[stopIdx];
    const img = $("#sceneImg");
    img.classList.add("is-fading");
    const targetSrc = st.img;
    img.onerror = () => {
      img.onerror = null;
      img.src = "/static/bagong_map.png";
      img.classList.remove("is-fading");
    };
    img.onload = () => img.classList.remove("is-fading");
    img.src = targetSrc;
    setTimeout(() => img.classList.remove("is-fading"), 450);

    $("#sceneZone").textContent = st.zoneLabel[l];
    $("#sceneWalk").textContent = st.walkLabel[l];
    $("#sceneTitle").textContent = st.title[l];
    $("#sceneDesc").textContent = st.desc[l];

    $("#sceneDots").innerHTML = STOPS.map(
      (_, i) => `<button type="button" class="bg-dot ${i === stopIdx ? "on" : ""}" data-idx="${i}" aria-label="第${i + 1}站"></button>`
    ).join("");
    $("#sceneDots").querySelectorAll(".bg-dot").forEach((b) => {
      b.onclick = () => selectStop(Number(b.dataset.idx), true);
    });

    $("#prevStopBtn").disabled = stopIdx === 0;
    $("#nextStopBtn").textContent =
      stopIdx < STOPS.length - 1
        ? `下一站：${STOPS[stopIdx + 1].short[l]} →`
        : "回到起点：1F 礼宾大堂 ↺";

    renderRouteSvg();
    if (triggerChat) {
      sendQuestion(st.prompt[l]);
    }
  }

  function selectStop(idx, triggerChat = false) {
    stopIdx = (idx + STOPS.length) % STOPS.length;
    renderScene(triggerChat);
  }

  function appendMessage(who, text, meta = {}) {
    const log = $("#chatLog");
    const div = document.createElement("div");
    div.className = `bg-msg ${who}`;

    let metaHtml = "";
    if (who === "assistant") {
      const modeLabel =
        meta.blocked
          ? `<span class="bg-mode-pill blocked">🛡️ 隐私红线拦截</span>`
          : meta.mode === "rag"
            ? `<span class="bg-mode-pill">✨ DeepSeek 1214 实时生成</span>`
            : meta.mode === "unknown_history"
              ? `<span class="bg-mode-pill local">📜 史料核验 · 拒编野史</span>`
              : `<span class="bg-mode-pill local">📖 权威知识库</span>`;
      const cites = (meta.sources || [])
        .map((s) => `<a class="bg-cite" href="${esc(s.url)}" target="_blank" rel="noopener">📎 ${esc(s[meta.lang === "en" ? "en" : "zh"] || s.zh)}</a>`)
        .join("");
      metaHtml = `<div class="bg-msg-meta">${modeLabel}${cites}<button type="button" class="bg-speak-mini">🔊 朗读</button></div>`;
    }

    div.innerHTML = `<div class="bg-bubble">${esc(text)}</div>${metaHtml}`;
    const speakBtn = div.querySelector(".bg-speak-mini");
    if (speakBtn) {
      speakBtn.onclick = () => speakText(text, meta.lang || uiLang());
    }
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  async function sendQuestion(text) {
    const q = String(text || "").trim();
    if (!q) return;
    appendMessage("user", q);
    const sendBtn = $("#sendBtn");
    sendBtn.disabled = true;
    const useLlm = $("#useLlm").checked;
    $("#chatEngineTag").textContent = useLlm ? "DeepSeek 思考中…" : "检索知识库…";

    try {
      const r = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: q,
          lang: langMode,
          role,
          use_llm: useLlm,
          scene: STOPS[stopIdx].title[uiLang()],
          history: history.slice(-8),
        }),
      });
      const data = await r.json();
      appendMessage("assistant", data.answer || "请向 1F 前台确认。", data);
      if (!data.blocked) {
        history.push({ role: "user", content: q }, { role: "assistant", content: data.answer || "" });
        if (history.length > 16) history = history.slice(-16);
      }
      $("#chatEngineTag").textContent =
        data.mode === "rag"
          ? `DeepSeek 1214 · 实时回复`
          : data.blocked
            ? "隐私红线已拦截"
            : "离线权威知识库";
      if (!data.blocked && voiceOn) {
        speakText(data.answer, data.lang);
      }
    } catch (e) {
      appendMessage("assistant", "网络波动，请稍后再试或联系 1F 礼宾前台。", { mode: "local" });
      $("#chatEngineTag").textContent = "连接重试";
    } finally {
      sendBtn.disabled = false;
    }
  }

  async function refreshTickets() {
    try {
      const d = await (await fetch("/api/handoff")).json();
      const list = d.tickets || [];
      if (!list.length) {
        $("#ticketQueue").innerHTML = `<div class="bg-ticket-item"><span>当前暂无排队工单。点击右上角可随时向 1F 前台发起延迟退房或人工协助。</span></div>`;
        return;
      }
      $("#ticketQueue").innerHTML = list
        .slice(0, 6)
        .map(
          (t) => `<div class="bg-ticket-item">
            <div><strong>${esc(t.ticket_id)}</strong> · ${esc(t.summary)} <small style="color:#6e5a54">(${t.urgency === "urgent" ? "加急" : "普通"})</small></div>
            <div><span class="bg-mode-pill">${t.status === "assigned" ? "✓ 已分配前台" : `排队第 ${t.queue_position} 位 · 约 ${t.estimated_wait_minutes} 分钟`}</span></div>
          </div>`
        )
        .join("");
    } catch (_) {}
  }

  async function submitHandoff(extraText) {
    const h = [...history.slice(-6)];
    if (extraText) h.push({ role: "user", content: extraText });
    const r = await fetch("/api/handoff", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ history: h, urgency: $("#prioritySelect").value, lang: uiLang() }),
    });
    const d = await r.json();
    if (d.blocked) {
      toast("🛡️ 隐私拦截：工单含敏感证件号，请移步 1F 前台核验原件");
      return;
    }
    toast(`✅ 已生成 1F 礼宾工单 ${d.ticket_id}（约 ${d.estimated_wait_minutes} 分钟响应）`);
    refreshTickets();
  }

  async function loadKb() {
    try {
      const kb = await (await fetch("/api/kb")).json();
      $("#kbCountPill").textContent = `共 ${kb.kb_count} 条双语权威词条`;
      const allItems = Object.values(kb.categories || {}).flat();
      $("#kbList").innerHTML = allItems
        .map(
          (item) => `<div class="bg-kb-item">
            <strong>${esc(item.title_zh)} / ${esc(item.title_en)}</strong>
            <div>${esc(item.answer_zh)}</div>
          </div>`
        )
        .join("");
    } catch (_) {}
  }

  function renderQuickChips() {
    const l = uiLang();
    $("#quickBar").innerHTML = QUICK_CHIPS.map(
      (c, i) => `<button type="button" class="bg-qchip" data-qi="${i}">${esc(c[l])}</button>`
    ).join("");
    $("#quickBar").querySelectorAll(".bg-qchip").forEach((b) => {
      b.onclick = () => sendQuestion(QUICK_CHIPS[Number(b.dataset.qi)][l]);
    });
  }

  // Event bindings
  $("#prevStopBtn").onclick = () => selectStop(stopIdx - 1, true);
  $("#nextStopBtn").onclick = () => selectStop(stopIdx + 1, true);
  $("#narrateStopBtn").onclick = () => {
    const st = STOPS[stopIdx];
    const l = uiLang();
    speakText(st.desc[l], l);
    toast(`🔊 正在朗读：${st.title[l]}`);
  };

  $("#chatForm").onsubmit = (e) => {
    e.preventDefault();
    const val = $("#questionInput").value.trim();
    if (!val) return;
    $("#questionInput").value = "";
    $("#privacyAlert").hidden = true;
    sendQuestion(val);
  };

  $("#questionInput").oninput = (e) => {
    const alertEl = $("#privacyAlert");
    if (hasSensitiveId(e.target.value)) {
      alertEl.textContent = "🛡️ 隐私漏斗预警：检测到疑似身份证号或护照号，系统将拦截并拒绝上传，请移步 1F 前台出示原件。";
      alertEl.hidden = false;
    } else {
      alertEl.hidden = true;
    }
  };

  $("#voiceBtn").onclick = () => {
    voiceOn = !voiceOn;
    $("#voiceBtn").textContent = voiceOn ? "🔊 礼宾男声 · 开" : "🔇 礼宾男声 · 关";
    if (!voiceOn && audioEl) audioEl.pause();
  };

  $("#useLlm").onchange = () => {
    const on = $("#useLlm").checked;
    $("#llmLabel").textContent = on ? "DeepSeek 1214 智能对话" : "离线知识库模式";
    $("#chatEngineTag").textContent = on ? "DeepSeek 1214 就绪" : "离线权威知识库";
  };

  ["zh", "en", "auto"].forEach((k) => {
    $("#" + k).onclick = () => {
      langMode = k;
      ["zh", "en", "auto"].forEach((x) => $("#" + x).classList.toggle("on", x === k));
      renderScene(false);
      renderQuickChips();
    };
  });

  document.querySelectorAll(".bg-role-btn").forEach((b) => {
    b.onclick = () => {
      role = b.dataset.role;
      document.querySelectorAll(".bg-role-btn").forEach((x) => x.classList.toggle("on", x === b));
      toast(`已切换访客身份：${b.textContent}`);
    };
  });

  document.querySelectorAll(".bg-flow-node").forEach((b) => {
    b.onclick = () => {
      document.querySelectorAll(".bg-flow-node").forEach((x) => x.classList.toggle("is-active", x === b));
      const f = b.dataset.flow;
      if (f === "checkin") {
        selectStop(0, false);
        sendQuestion(STOPS[0].prompt[uiLang()]);
      } else if (f === "route") {
        selectStop(3, true);
        $("#routeSection").scrollIntoView({ behavior: "smooth", block: "nearest" });
      } else if (f === "history") {
        selectStop(1, true);
      } else if (f === "handoff") {
        $("#handoffSection").scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    };
  });

  $("#handoffBtn").onclick = () => submitHandoff("需要 1F 礼宾前台人工协助");
  $("#lateCheckoutBtn").onclick = () => submitHandoff("申请延迟退房，请前台确认房态");
  $("#humanHelpBtn").onclick = () => submitHandoff("预约 1F 人工礼宾协助");

  $("#micBtn").onclick = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      toast("当前浏览器未开放麦克风语音接口，可直接打字提问");
      return;
    }
    const rec = new SR();
    rec.lang = langMode === "en" ? "en-US" : "zh-CN";
    rec.onresult = (ev) => {
      const txt = ev.results[0][0].transcript;
      $("#questionInput").value = txt;
      sendQuestion(txt);
    };
    rec.onerror = () => toast("未识别到语音，请检查麦克风权限");
    rec.start();
    toast("🎙️ 请开始说话…");
  };

  // Init
  renderScene(false);
  renderQuickChips();
  refreshTickets();
  loadKb();
  appendMessage(
    "assistant",
    "贵宾您好，欢迎下榻 1910 巴公房子！左侧您可以沿「楼内 3 站 → 汉口周边步行 3 站」移步换景，点哪一站我就带您看哪里的实景并做讲解；右侧已接入 DeepSeek 1214，中英文随时多轮畅聊。",
    { mode: "rag", lang: "zh" }
  );
})();
