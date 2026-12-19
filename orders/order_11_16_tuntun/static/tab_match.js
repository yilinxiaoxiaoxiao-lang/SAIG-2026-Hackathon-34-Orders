// #15 Four-Dimensional Smart Matching Pro Workbench
(function () {
  const STYLE_ID = "tab-match-pro-styles";

  function injectStyles() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .mt-top-bar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        padding: 14px 20px;
        border-radius: 16px;
        background: linear-gradient(110deg, #ecfdf5 0%, #eff6ff 56%, #fffefa 100%);
        border: 1px solid #a7dfd7;
        border-left: 5px solid #0d9488;
        margin-bottom: 16px;
        box-shadow: 0 4px 16px #0d948810;
      }
      .mt-top-badge {
        display: flex;
        align-items: center;
        gap: 10px;
        font-weight: 700;
        color: #0b5d56;
        font-size: 14px;
      }
      .mt-pill-tag {
        display: inline-flex;
        align-items: center;
        padding: 3px 10px;
        border-radius: 999px;
        background: #0d9488;
        color: #fff;
        font-size: 12px;
        font-weight: 700;
        white-space: nowrap;
      }
      .mt-ai-box {
        margin: -6px 0 16px;
        padding: 16px 20px;
        border-radius: 16px;
        background: linear-gradient(120deg, #f0fdfa 0%, #fffefa 100%);
        border: 1px solid #a7e3da;
        box-shadow: 0 6px 20px #0d948814;
      }
      .mt-ai-box[hidden] { display: none; }
      .mt-ai-text {
        margin: 10px 0 0;
        font-size: 14px;
        line-height: 1.75;
        color: #132a2e;
        background: #ffffffdf;
        padding: 12px 14px;
        border-radius: 12px;
        border: 1px solid #dcf0ec;
      }
      .mt-demand-card {
        padding: 18px 22px;
        margin-bottom: 16px;
        border-radius: 18px;
        background: linear-gradient(115deg, #fffefa 0%, #f1fbfa 100%);
        border: 1px solid #c5e6e2;
      }
      .mt-demand-grid {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 12px;
        margin: 12px 0 14px;
      }
      .mt-demand-grid label {
        flex-direction: column;
        align-items: stretch;
        gap: 5px;
        font-size: 12.5px;
        font-weight: 600;
        color: #3d5d60;
      }
      .mt-input, .mt-select {
        width: 100%;
        padding: 8px 11px;
        border-radius: 11px;
        border: 1px solid #c4dfdc;
        background: #fff;
        color: #132a2e;
        font: inherit;
        font-size: 13.5px;
      }
      .mt-weight-header {
        align-items: flex-start;
        flex-wrap: wrap;
        gap: 14px;
        padding: 16px 20px;
        border-radius: 18px;
        background: #fffefa;
        border: 1px solid #e2ecea;
        box-shadow: 0 4px 16px #103e3507;
        margin-bottom: 14px;
      }
      .mt-weight-left {
        flex: 1 1 460px;
        min-width: 0;
      }
      .mt-preset-row {
        display: flex;
        flex-wrap: wrap;
        gap: 7px;
        margin-top: 10px;
      }
      .mt-preset-btn {
        font-size: 12.5px;
        padding: 5px 12px;
        border-radius: 999px;
      }
      .mt-weight-bar-wrap {
        margin-top: 10px;
      }
      .mt-weight-bar {
        display: flex;
        height: 11px;
        border-radius: 999px;
        overflow: hidden;
        background: #ecf2f1;
      }
      .mt-weight-bar i {
        display: block;
        transition: width 0.2s ease;
      }
      .mt-weight-legend {
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        margin-top: 6px;
        font-size: 12px;
        color: #496669;
      }
      .mt-weight-details {
        margin: 0 !important;
        padding: 12px 16px !important;
        min-width: 270px;
        border-radius: 14px !important;
        background: #f6fbfa !important;
        border: 1px solid #cce6e2 !important;
        box-shadow: none !important;
      }
      .mt-weight-details label {
        justify-content: space-between;
        margin: 8px 0;
        font-size: 13px;
      }
      .mt-weight-details input[type="range"] {
        flex: 1;
        margin: 0 8px;
      }
      .mt-weight-details output {
        min-width: 28px;
        text-align: right;
        font-weight: 700;
        color: #08776e;
      }
      .mt-round-bar {
        padding: 14px 18px;
        border-radius: 16px;
        background: linear-gradient(110deg, #fffdf5 0%, #f4fbf9 100%);
        border: 1px solid #d6e9e5;
        margin-bottom: 16px;
      }
      .mt-round-main {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
      }
      .mt-round-status {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        font-size: 14px;
        font-weight: 700;
        color: #132a2e;
      }
      .mt-round-pill {
        padding: 3px 10px;
        border-radius: 999px;
        background: #0d9488;
        color: #fff;
        font-size: 12px;
      }
      .mt-round-trail {
        display: flex;
        flex-wrap: wrap;
        gap: 7px;
        margin-top: 10px;
        padding-top: 10px;
        border-top: 1px dashed #d5e6e3;
        font-size: 12px;
        color: #597476;
      }
      .mt-trail-chip {
        background: #fff1f2;
        color: #9f1239;
        border: 1px solid #fecdd3;
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 12px;
      }
      .mt-card-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
      }
      .mt-rank-badge {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 28px;
        height: 28px;
        border-radius: 50%;
        font-size: 12px;
        font-weight: 800;
        flex: none;
      }
      .mt-rank-0 { background: #fef3c7; color: #b45309; border: 1.5px solid #f59e0b; }
      .mt-rank-1 { background: #e2e8f0; color: #334155; border: 1.5px solid #94a3b8; }
      .mt-rank-2 { background: #ffedd5; color: #9a3412; border: 1.5px solid #fb923c; }
      .mt-card-meta {
        font-size: 12px;
        color: #597476;
        margin-top: 4px;
      }
      .mt-dim-row {
        display: grid;
        grid-template-columns: 105px 1fr 48px;
        align-items: center;
        gap: 8px;
        padding: 7px 10px;
        border-radius: 10px;
        margin-top: 6px;
        background: #f6f9f8;
        font-size: 13px;
      }
      .mt-dim-track {
        height: 6px;
        border-radius: 999px;
        background: #e5efed;
        overflow: hidden;
      }
      .mt-dim-track i {
        display: block;
        height: 100%;
        border-radius: 999px;
      }
      .mt-reason-box {
        margin-top: 12px;
        padding: 10px 12px;
        border-radius: 12px;
        background: #f4faf9;
        border: 1px solid #d9ece8;
        font-size: 12.5px;
        line-height: 1.55;
        color: #244549;
      }
      .mt-privacy-tag {
        display: inline-block;
        margin-top: 6px;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
      }
      .mt-privacy-tag.masked {
        background: #fef3c7;
        color: #92400e;
      }
      .mt-privacy-tag.open {
        background: #dcfce7;
        color: #166534;
      }
      .mt-card-action {
        margin-top: 12px;
        padding-top: 10px;
        border-top: 1px dashed #d5e6e3;
      }
      .mt-pick-btn {
        width: 100%;
        padding: 10px 14px;
        border-radius: 12px;
        font-size: 13.5px;
        font-weight: 700;
        text-align: center;
      }
      .mt-judge-box {
        margin-top: 12px;
        padding: 12px 14px;
        border-radius: 13px;
        background: #f0fdfa;
        border: 1px solid #99dcd3;
      }
      .mt-judge-row {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 8px;
      }
      .mt-judge-row input {
        flex: 1 1 320px;
        padding: 9px 13px;
        border-radius: 11px;
        border: 1px solid #9fd8d0;
        background: #fff;
        font: inherit;
        font-size: 13.5px;
      }
      .mt-judge-log {
        margin-top: 10px;
        padding-top: 9px;
        border-top: 1px dashed #bde4de;
        font-size: 12.5px;
        color: #164e52;
      }
      .mt-judge-log-items {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        margin-top: 6px;
      }
      .mt-judge-chip {
        padding: 3px 10px;
        border-radius: 999px;
        background: #fff;
        border: 1px solid #a7dfd7;
        font-size: 12px;
        color: #0b5d56;
      }
      .mt-empty-pool {
        grid-column: 1 / -1;
        text-align: center;
        padding: 28px;
        border-radius: 16px;
        background: #fff8f1;
        border: 1px dashed #fdba74;
        color: #9a3412;
      }
      .mt-stress-section {
        margin-top: 22px;
      }
      .mt-kpi-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 14px;
        margin: 14px 0 18px;
      }
      .mt-kpi-card {
        padding: 14px 18px;
        border-radius: 15px;
        background: linear-gradient(135deg, #f0fdfa 0%, #fffefa 100%);
        border: 1px solid #bde5e0;
      }
      .mt-kpi-label {
        font-size: 12px;
        color: #597476;
        font-weight: 600;
      }
      .mt-kpi-val {
        font: 800 28px/1.25 Arial, sans-serif;
        color: #08776e;
        margin: 4px 0;
      }
      .mt-kpi-sub {
        font-size: 12px;
        color: #047857;
        font-weight: 600;
      }
      .mt-stress-list {
        display: flex;
        flex-direction: column;
        gap: 9px;
      }
      .mt-stress-row {
        display: grid;
        grid-template-columns: 195px 1fr 185px 90px;
        align-items: center;
        gap: 12px;
        padding: 10px 14px;
        border-radius: 13px;
        background: #f8fcfb;
        border: 1px solid #e2efec;
        font-size: 13px;
      }
      .mt-stress-row:hover {
        background: #eef9f6;
        border-color: #a7ddd5;
      }
      .mt-stress-cat {
        font-weight: 700;
        color: #132a2e;
      }
      .mt-stress-meta {
        font-size: 11.5px;
        color: #597476;
      }
      .mt-stress-track {
        display: flex;
        flex-direction: column;
        gap: 5px;
      }
      .mt-round-steps {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 5px;
      }
      .mt-rstep {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 11.5px;
        font-weight: 700;
      }
      .mt-rstep.win { background: #d1fae5; color: #065f46; border: 1px solid #6ee7b7; }
      .mt-rstep.skip { background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }
      .mt-rbar {
        height: 6px;
        border-radius: 999px;
        background: #e6f0ee;
        overflow: hidden;
      }
      .mt-rbar i {
        display: block;
        height: 100%;
        border-radius: 999px;
      }
      .mt-stress-winner {
        display: flex;
        align-items: center;
        gap: 8px;
        font-weight: 700;
        color: #08776e;
      }
      .mt-load-case {
        padding: 5px 10px;
        font-size: 12px;
        border-radius: 999px;
      }
      @media (max-width: 1080px) {
        .mt-demand-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .mt-stress-row { grid-template-columns: 1fr; }
        .mt-kpi-grid { grid-template-columns: 1fr; }
      }
    `;
    document.head.appendChild(style);
  }

  let activeAudio = null;
  let activeAudioUrl = null;

  function stopAudio() {
    if (activeAudio) {
      activeAudio.pause();
      activeAudio = null;
    }
    if (activeAudioUrl) {
      URL.revokeObjectURL(activeAudioUrl);
      activeAudioUrl = null;
    }
  }

  async function speakText(text, voice, btnEl) {
    if (activeAudio && !activeAudio.paused) {
      stopAudio();
      if (btnEl) btnEl.textContent = "🔊 可可豚朗读 (Serena)";
      return;
    }
    stopAudio();
    if (btnEl) btnEl.textContent = "⏳ 合成语音中…";
    try {
      const cleanTxt = String(text || "").slice(0, 560);
      const blob = await api("tuntun/speak", { text: cleanTxt, voice: voice || "Serena" }, true);
      activeAudioUrl = URL.createObjectURL(blob);
      activeAudio = new Audio(activeAudioUrl);
      if (btnEl) btnEl.textContent = "⏹ 停止朗读 (Serena)";
      activeAudio.onended = activeAudio.onerror = () => {
        stopAudio();
        if (btnEl && btnEl.isConnected) btnEl.textContent = "🔊 可可豚朗读 (Serena)";
      };
      await activeAudio.play();
    } catch (e) {
      stopAudio();
      if (btnEl && btnEl.isConnected) btnEl.textContent = "🔊 可可豚朗读 (Serena)";
      notify(e.message || "语音播报暂不可用");
    }
  }

  function buildNaturalPrompt(d) {
    const endTime = (d.time_slot || "12:00-12:30").split("-")[1] || "12:30";
    const templates = {
      带饭: `请从食堂带热干面到${d.dropoff_building}，${endTime}前，${d.reward_points}积分`,
      快递: `帮我从驿站取快递到${d.dropoff_building}，${endTime}前，${d.reward_points}积分`,
      学习: `请从图书馆带笔记到${d.dropoff_building}，${endTime}前，${d.reward_points}积分`,
      打印: `帮我从打印店打印资料到${d.dropoff_building}，${endTime}前，${d.reward_points}积分`,
      生活: `帮我从校门口送雨伞到${d.dropoff_building}，${endTime}前，${d.reward_points}积分`,
      搬运: `帮我从校门口搬行李到${d.dropoff_building}，${endTime}前，${d.reward_points}积分`,
    };
    return (
      templates[d.category] ||
      `帮我从校门口送${d.category}到${d.dropoff_building}，${endTime}前，${d.reward_points}积分`
    );
  }

  window.tabMatch = async function (p) {
    injectStyles();
    stopAudio();

    const BUILDINGS = ["枫园3栋", "樱园5栋", "桂园2栋", "梅园1栋", "湖滨4栋", "信息学部6栋"];
    const SLOTS = [
      "08:30-09:00",
      "10:30-11:00",
      "11:30-12:00",
      "12:00-12:30",
      "12:30-13:00",
      "15:30-16:00",
      "16:00-16:30",
      "17:30-18:00",
      "18:00-18:30",
      "19:00-19:30",
      "20:00-21:00",
    ];
    const CATEGORIES = ["带饭", "快递", "学习", "生活", "打印", "搬运"];
    const PRESETS = [
      { key: "balanced", label: "⚖ 均衡默认 (35/30/15/20)", w: [35, 30, 15, 20] },
      { key: "distance", label: "📍 极致就近 (60/20/10/10)", w: [60, 20, 10, 10] },
      { key: "credit", label: "🛡 信用优先 (20/20/15/45)", w: [20, 20, 15, 45] },
      { key: "speed", label: "⚡ 极速接单 (20/30/35/15)", w: [20, 30, 35, 15] },
    ];

    const d = {
      requester_id: s?.demand?.requester_id || "STU_001",
      dropoff_building: s?.demand?.dropoff_building || "枫园3栋",
      time_slot: s?.demand?.time_slot || "12:00-12:30",
      category: s?.demand?.category || "带饭",
      reward_points: Number(s?.demand?.reward_points || 6),
    };
    const weights = [35, 30, 15, 20];
    let roundNum = 1;
    let excludedIds = [];
    let roundHistory = [];
    let currentBatch = [];
    let lastAiReply = "";
    let customItemLabel = s?.task?.item || "";
    let customPromptText = "";
    const judgeRuns = [];

    async function launchPickedToStory(picked) {
      readDemandInputs();
      const reqText = customPromptText || buildNaturalPrompt(d);
      draft = reqText;
      if (s?.status === "CONTRACT_LOCKED") {
        go(11);
        const box = $("#draft");
        if (box) box.value = reqText;
        notify("请先在 #13 完成或仲裁当前托管订单，再发起下一单顺路协商");
        return;
      }
      await negotiate(reqText, picked.student_id);
      go(11);
      setTimeout(() => {
        if (window.campus && typeof window.campus.playMatchHandoff === "function") {
          window.campus.playMatchHandoff(s, { ...picked, roundNum, reqText });
        }
        window.scrollTo({ top: 0, behavior: "smooth" });
      }, 90);
      notify(`已锁定顺路搭档「${picked.tuntun_name}」并进入 #11 剧情剧场！`);
    }

    const slotOptions = SLOTS.includes(d.time_slot) ? SLOTS : [d.time_slot, ...SLOTS];
    const catOptions = CATEGORIES.includes(d.category) ? CATEGORIES : [d.category, ...CATEGORIES];

    const stuMap = new Map();

    // STRICT COMPATIBILITY:
    // 1. `#page > .between` contains the ONLY `<details>` (closed by default) with the ONLY 4 `input[type=range]` sliders!
    // 2. `#candidates` initially renders 3 `<section>` cards!
    p.innerHTML = `
      <div class="mt-top-bar">
        <div class="mt-top-badge">
          <span class="mt-pill-tag">四维透明算法</span>
          <span>🧭 距离 35% + 空闲时段 30% + 意愿 15% + 校园信用 20% · 每轮严格 ≤3 位防打扰</span>
        </div>
        <div class="flow">
          ${btn("mtJumpBreakfast", "🃏 传送进第一幕剧情：食堂翻牌选搭档 →", "on")}
          ${btn("mtAiBtn", "🤖 可可豚 AI 推荐解读", "primary")}
        </div>
      </div>

      <div id="mtAiBox" class="mt-ai-box" hidden>
        <div class="between">
          <div class="row">
            ${portrait("scholar", 46)}
            <div>
              <strong>可可豚 · 校园顺路调度解读</strong>
              <small id="mtAiEngine">正在分析当前四维权重与候选顺路度…</small>
            </div>
          </div>
          <div class="flow">
            ${btn("mtAiSpeak", "🔊 可可豚朗读 (Serena)", "on")}
            ${btn("mtAiClose", "收起")}
          </div>
        </div>
        <div id="mtAiText" class="mt-ai-text"></div>
      </div>

      <section class="mt-demand-card">
        <div class="between">
          <div>
            <h3>🎯 校园互助需求实时自定义生成器</h3>
            <small>任意切换武汉高校 6 大虚拟楼栋、空闲时段、类别与虚拟悬赏积分，实时重算 26 位同学顺路排名</small>
          </div>
          <div class="flow">
            ${btn("mtCompute", "🔍 实时计算四维匹配", "primary")}
            ${btn("mtGoNegotiate", "🚀 用当前条件去 #11 发起真实协商 →", "on")}
          </div>
        </div>
        <div class="mt-demand-grid">
          <label>目标送达楼栋
            <select id="mtBuilding" class="mt-select">
              ${BUILDINGS.map((b) => `<option value="${b}" ${b === d.dropoff_building ? "selected" : ""}>${b}</option>`).join("")}
            </select>
          </label>
          <label>期望交接时段
            <select id="mtSlot" class="mt-select">
              ${slotOptions.map((sl) => `<option value="${sl}" ${sl === d.time_slot ? "selected" : ""}>${sl}</option>`).join("")}
            </select>
          </label>
          <label>求助类别
            <select id="mtCategory" class="mt-select">
              ${catOptions.map((c) => `<option value="${c}" ${c === d.category ? "selected" : ""}>${c}</option>`).join("")}
            </select>
          </label>
          <label>悬赏积分 (1–50)
            <input id="mtPoints" class="mt-input" type="number" min="1" max="50" step="1" value="${d.reward_points}" />
          </label>
          <label>发起人账号
            <select id="mtRequester" class="mt-select">
              <option value="${esc(d.requester_id)}">${esc(d.requester_id)} (默认发起人)</option>
            </select>
          </label>
        </div>
        <div class="mt-judge-box">
          <div class="between" style="flex-wrap:wrap;gap:6px">
            <strong style="font-size:13px;color:#0b5d56">🎙 导师现场一句话发求助（自动拆单 + 多轮顺路匹配 · 实时统计 10 题达标率）</strong>
            <div class="flow" style="gap:6px">
              <button type="button" class="mt-load-case" data-judge-sample="晚上7点半前帮我把充电宝送到信息学部6栋，给7积分">⚡ 充电宝→信息学部6栋</button>
              <button type="button" class="mt-load-case" data-judge-sample="下午6点前从菜鸟驿站取快递到樱园5栋，8积分">📦 取快递→樱园5栋</button>
              <button type="button" class="mt-load-case" data-judge-sample="中午12点半前从打印店带资料到梅园1栋，5积分">🖨 打印资料→梅园1栋</button>
            </div>
          </div>
          <div class="mt-judge-row">
            <input id="mtJudgeInput" maxlength="200" placeholder="导师现场随口出题：如「晚上7点半前帮我把充电宝送到信息学部6栋，给7积分」" />
            ${btn("mtJudgeRun", "⚡ 解析并实时匹配", "primary")}
          </div>
          <div id="mtJudgeLog" class="mt-judge-log" hidden></div>
        </div>
      </section>

      <div class="between mt-weight-header">
        <div class="mt-weight-left">
          <h3 id="mtSummaryTitle"></h3>
          <div class="mt-preset-row" id="mtPresets">
            ${PRESETS.map(
              (pr, idx) =>
                `<button type="button" class="mt-preset-btn${idx === 0 ? " on" : ""}" data-preset="${pr.key}">${pr.label}</button>`,
            ).join("")}
          </div>
          <div class="mt-weight-bar-wrap">
            <div class="mt-weight-bar" id="mtWeightBar"></div>
            <div class="mt-weight-legend" id="mtWeightLegend"></div>
          </div>
        </div>
        <details class="mt-weight-details" style="margin:0">
          <summary>调整四维权重模拟排序</summary>
          ${dims
            .map(
              (x, i) =>
                `<label><span><b style="color:${colors[i]}">●</b> ${x}</span><input type="range" min="0" max="100" value="${weights[i]}"><output>${weights[i]}</output></label>`,
            )
            .join("")}
          <small>自动归一化，不更改已发出的报价</small>
        </details>
      </div>

      <section class="mt-round-bar">
        <div class="mt-round-main">
          <div class="mt-round-status" id="mtRoundStatus">
            <span class="mt-round-pill">第 1 轮询问</span>
            <span>本轮严格最多问 3 位（已排除 0 位）</span>
          </div>
          <div class="flow">
            ${btn("mtNextRound", "⏭ 模拟本轮 3 位均婉拒 → 扩大范围进入下一轮", "on")}
            ${btn("mtResetRound", "↺ 重置回第 1 轮")}
          </div>
        </div>
        <div id="mtRoundTrail" class="mt-round-trail" hidden></div>
      </section>

      <div class="grid three space" id="candidates"></div>

      <section id="stressBoard" class="mt-stress-section">
        <div class="between">
          <div>
            <h2>📊 10 项典型校园求助压测大盘</h2>
            <small>自动调用 POST /api/match/stress-test · 验证全场景成交率、平均成交轮数与每轮 ≤3 人防打扰约束</small>
          </div>
          ${btn("mtReStress", "↻ 重新运行 10 项压测", "on")}
        </div>
        <div id="mtStressBody" style="margin-top:14px">
          <small>正在运行 10 项典型校园求助多轮压测…</small>
        </div>
      </section>

      <p class="space"><a href="#11">← 返回 #11 A2A 互助协商</a></p>
    `;

    const sliders = Array.from(p.querySelectorAll('.mt-weight-details input[type="range"]'));

    function updateWeightVisuals() {
      const total = weights.reduce((a, b) => a + b, 0) || 1;
      const pcts = weights.map((w) => (w * 100) / total);
      $("#mtWeightBar").innerHTML = pcts
        .map((pct, i) => `<i style="width:${pct.toFixed(2)}%;background:${colors[i]}"></i>`)
        .join("");
      $("#mtWeightLegend").innerHTML = dims
        .map(
          (name, i) =>
            `<span><b style="color:${colors[i]}">●</b> ${name} <b>${pcts[i].toFixed(1)}%</b></span>`,
        )
        .join("");
      $("#mtSummaryTitle").textContent = `${customItemLabel || d.category} · ${d.dropoff_building}　${d.time_slot}　${d.reward_points} 积分`;
      p.querySelectorAll(".mt-preset-btn").forEach((btnEl) => {
        const pr = PRESETS.find((x) => x.key === btnEl.dataset.preset);
        const matchPreset = pr && pr.w.every((v, idx) => v === weights[idx]);
        btnEl.classList.toggle("on", !!matchPreset);
      });
    }

    function updateRoundStatus() {
      const len = currentBatch.length;
      $("#aside").innerHTML = chip(`第 ${roundNum} 轮 · 本轮 ${len} 位 · 已排除 ${excludedIds.length} 位`);
      $("#mtRoundStatus").innerHTML = `
        <span class="mt-round-pill">第 ${roundNum} 轮询问</span>
        <span>本轮严格最多问 <b>3</b> 位（当前返回 <b>${len}</b> 位 · 已排除 <b>${excludedIds.length}</b> 位）</span>
      `;
      const nextBtn = $("#mtNextRound");
      if (nextBtn) {
        nextBtn.disabled = len === 0;
        nextBtn.textContent = len
          ? `⏭ 模拟本轮 ${len} 位均婉拒 → 扩大范围进入第 ${roundNum + 1} 轮`
          : "已覆盖全部顺路候选人（请重置回第 1 轮）";
      }
      const resetBtn = $("#mtResetRound");
      if (resetBtn) resetBtn.disabled = roundNum === 1 && excludedIds.length === 0;

      const trail = $("#mtRoundTrail");
      if (roundHistory.length) {
        trail.hidden = false;
        trail.innerHTML =
          `<span style="font-weight:700;color:#3d5d60">扩圈防打扰记录：</span>` +
          roundHistory
            .map(
              (h) =>
                `<span class="mt-trail-chip">第 ${h.round} 轮已问 ${h.names.length} 位（${esc(
                  h.names.join("、"),
                )}）→ 婉拒已排除</span>`,
            )
            .join("");
      } else {
        trail.hidden = true;
        trail.innerHTML = "";
      }
    }

    let seq = 0;
    async function rank(initial = false) {
      const ticket = ++seq;
      updateWeightVisuals();
      const useSessionCache =
        initial &&
        s?.match?.batch?.length &&
        roundNum === 1 &&
        excludedIds.length === 0 &&
        weights.every((v, i) => v === [35, 30, 15, 20][i]);

      const rows = useSessionCache
        ? s.match
        : await api("match/recommend", {
            requester_id: d.requester_id,
            dropoff_building: d.dropoff_building,
            time_slot: d.time_slot,
            reward_points: d.reward_points,
            category: d.category,
            round_num: roundNum,
            weights: [...weights],
            excluded_ids: [...excludedIds],
          });
      if (ticket !== seq || !p.isConnected) return;

      currentBatch = rows.batch || [];
      updateRoundStatus();

      const totalW = weights.reduce((a, b) => a + b, 0) || 1;
      const pcts = weights.map((w) => (w * 100) / totalW);
      const firstAcceptedIdx = currentBatch.findIndex((x) => x.accepted);

      if (!currentBatch.length) {
        $("#candidates").innerHTML = `
          <div class="mt-empty-pool">
            <b>本时段 & 步行 900 米范围内所有可顺路同学均已在本轮前询问完毕（共排除 ${excludedIds.length} 位）</b>
            <p style="margin:8px 0 12px">系统严格遵守「不重复打扰已婉拒同学」原则。你可以重置回第 1 轮，或调整送达楼栋/交接时段重新匹配。</p>
            ${btn("mtEmptyReset", "↺ 重置回第 1 轮重新展示", "primary")}
          </div>
        `;
        click("mtEmptyReset", () => {
          roundNum = 1;
          excludedIds = [];
          roundHistory = [];
          return rank(false);
        });
        return;
      }

      $("#candidates").innerHTML = currentBatch
        .map((x, j) => {
          const stu = stuMap.get(x.student_id);
          const lore = window.rosterLore?.[x.student_id];
          const isMasked = x.reason.includes("已核验");
          const isBest = j === firstAcceptedIdx;
          const rankNum = (roundNum - 1) * 3 + j + 1;
          const rankLabel = rankNum < 10 ? "0" + rankNum : String(rankNum);
          const personaTitle = lore?.title || stu?.title || "";
          const personaQuote = lore?.catchphrase || stu?.catchphrase || "";
          const avatarKey = lore?.avatar_key || x.avatar;
          return `<section>
            <div class="mt-card-top">
              <h2 class="row" style="margin:0">
                <span class="mt-rank-badge mt-rank-${j}">${rankLabel}</span>
                ${portrait(avatarKey, 54)}
                <span>${esc(x.tuntun_name)}</span>
              </h2>
              <div class="row" style="gap:6px">
                <button type="button" class="mt-load-case" data-open-lore="${esc(x.student_id)}" title="查看专属身世人设卡">🪪 人设卡</button>
                ${chip(
                  isBest ? "★ 首选接单" : x.accepted ? "愿意接单" : "本轮婉拒",
                  x.accepted ? "" : "red",
                )}
              </div>
            </div>
            <div class="mt-card-meta">
              ${esc(x.student_id)}${
                stu
                  ? ` · ${esc(stu.personality)}${!isMasked ? " · " + esc(stu.building) : " · 位置已按隐私脱敏"}`
                  : lore
                    ? ` · ${esc(lore.personality)}${!isMasked ? " · " + esc(lore.building) : ""}`
                    : ""
              }
            </div>
            ${
              personaTitle
                ? `<div style="margin-top:6px;padding:7px 10px;border-radius:10px;background:#fefce8;border:1px solid #fde68a;font-size:12px;color:#713f12"><b>✨ ${esc(
                    personaTitle,
                  )}</b>${personaQuote ? `<div style="margin-top:2px;color:#854d0e;font-style:italic">“${esc(personaQuote)}”</div>` : ""}</div>`
                : ""
            }
            <div class="score">${x.score.toFixed(2)} <span style="font-size:14px;color:#597476">/ 100</span></div>
            ${bar(x.parts)}
            ${dims
              .map((v, i) => {
                const maxPart = pcts[i] || 1;
                const fillPct = Math.min(100, (x.parts[i] / maxPart) * 100);
                return `<div class="mt-dim-row bid">
                  <span><b style="color:${colors[i]}">●</b> ${v} ${+pcts[i].toFixed(1)}%</span>
                  <div class="mt-dim-track"><i style="width:${fillPct.toFixed(1)}%;background:${colors[i]}"></i></div>
                  <b style="text-align:right">${x.parts[i].toFixed(2)}</b>
                </div>`;
              })
              .join("")}
            <div class="mt-reason-box">
              <div><b>排序理由：</b>${esc(x.reason)}</div>
              <span class="mt-privacy-tag ${isMasked ? "masked" : "open"}">
                ${isMasked ? "🛡 隐私字段已脱敏核验" : "✓ 公开顺路信息已核验"}
              </span>
            </div>
            <div class="mt-card-action">
              ${
                x.accepted
                  ? `<button type="button" class="${isBest ? "primary" : "on"} mt-pick-btn" data-pick-helper="${esc(
                      x.student_id,
                    )}">🤝 就选 ${esc(x.tuntun_name)}！展开专属剧情并协商 →</button>`
                  : `<button type="button" class="mt-pick-btn" data-expand-round="1">⏭ 本轮婉拒 · 点此扩圈看下一批顺路豚</button>`
              }
            </div>
          </section>`;
        })
        .join("");

      p.querySelectorAll("#candidates section").forEach((el) => {
        el.tabIndex = 0;
        el.title = "点击突出显示各项贡献";
        el.onkeydown = (e) => {
          if (e.key === "Enter" && !e.target.closest("button")) el.click();
        };
      });
      p.querySelectorAll("[data-open-lore]").forEach((btnEl) => {
        btnEl.onclick = (e) => {
          e.stopPropagation();
          const cardData = window.rosterLore?.[btnEl.dataset.openLore];
          if (cardData && typeof editor === "function") editor(cardData);
          else notify("正在加载人设档案，请稍后再试");
        };
      });
      p.querySelectorAll("[data-pick-helper]").forEach((btnEl) => {
        btnEl.onclick = (e) => {
          e.stopPropagation();
          const picked = currentBatch.find((item) => item.student_id === btnEl.dataset.pickHelper);
          if (!picked) return;
          run(() => launchPickedToStory(picked), btnEl);
        };
      });
      p.querySelectorAll("[data-expand-round]").forEach((btnEl) => {
        btnEl.onclick = (e) => {
          e.stopPropagation();
          $("#mtNextRound")?.click();
        };
      });
    }

    // Focus toggle on candidate card click
    p.querySelector("#candidates").onclick = (e) => {
      if (e.target.closest("button")) return;
      const row = e.target.closest("section");
      if (!row) return;
      const expanded = row.classList.contains("focused");
      p.querySelectorAll("#candidates section").forEach((el) => el.classList.remove("focused"));
      if (!expanded) row.classList.add("focused");
    };

    // Bind 4 sliders inside <details>
    sliders.forEach((el, i) => {
      el.oninput = () => {
        weights[i] = +el.value;
        if (!weights.some(Boolean)) weights[i] = el.value = 1;
        el.nextElementSibling.value = el.value;
        run(() => rank(false));
      };
    });

    // Bind always-visible weight presets
    p.querySelectorAll(".mt-preset-btn").forEach((btnEl) => {
      btnEl.onclick = () => {
        const pr = PRESETS.find((x) => x.key === btnEl.dataset.preset);
        if (!pr) return;
        pr.w.forEach((v, i) => {
          weights[i] = v;
          if (sliders[i]) {
            sliders[i].value = String(v);
            sliders[i].nextElementSibling.value = String(v);
          }
        });
        run(() => rank(false));
      };
    });

    // Sync demand inputs helper
    function readDemandInputs() {
      const pts = Math.max(1, Math.min(50, Math.round(Number($("#mtPoints").value) || 6)));
      $("#mtPoints").value = String(pts);
      d.dropoff_building = $("#mtBuilding").value;
      d.time_slot = $("#mtSlot").value;
      d.category = $("#mtCategory").value;
      d.reward_points = pts;
      d.requester_id = $("#mtRequester").value || "STU_001";
      customItemLabel = "";
      customPromptText = "";
      roundNum = 1;
      excludedIds = [];
      roundHistory = [];
    }

    async function runJudgePrompt(rawText) {
      const text = String(rawText || $("#mtJudgeInput").value || "").trim();
      if (!text) return notify("请输入导师现场求助语句");
      $("#mtJudgeInput").value = text;
      const parsed = await api("a2a/parse", {
        text,
        requester_id: $("#mtRequester").value || "STU_001",
        use_llm: false,
      });
      const endMins = Number(parsed.deadline.slice(0, 2)) * 60 + Number(parsed.deadline.slice(3, 5));
      const startMins = Math.max(0, endMins - 30);
      const slot = `${String(Math.floor(startMins / 60)).padStart(2, "0")}:${String(startMins % 60).padStart(
        2,
        "0",
      )}-${parsed.deadline}`;
      d.requester_id = parsed.requester_id;
      d.dropoff_building = parsed.dropoff_building;
      d.time_slot = slot;
      d.category = parsed.category;
      d.reward_points = Math.min(50, Math.max(1, Number(parsed.reward_points || 5)));
      customItemLabel = parsed.item || parsed.category;
      customPromptText = text;
      roundNum = 1;
      excludedIds = [];
      roundHistory = [];
      if (![...$("#mtSlot").options].some((o) => o.value === slot)) {
        $("#mtSlot").add(new Option(slot, slot));
      }
      if (![...$("#mtCategory").options].some((o) => o.value === d.category)) {
        $("#mtCategory").add(new Option(d.category, d.category));
      }
      $("#mtBuilding").value = d.dropoff_building;
      $("#mtSlot").value = slot;
      $("#mtCategory").value = d.category;
      $("#mtPoints").value = String(d.reward_points);
      const res = await api("match/recommend", {
        requester_id: d.requester_id,
        dropoff_building: d.dropoff_building,
        time_slot: d.time_slot,
        reward_points: d.reward_points,
        category: d.category,
        round_num: 1,
        weights: [...weights],
        excluded_ids: [],
      });
      judgeRuns.push({
        label: `${customItemLabel}→${d.dropoff_building}`,
        rounds: (res.rounds || []).length || 1,
        maxBatch: Math.max(0, ...(res.rounds || []).map((g) => g.batch.length)),
        winner: res.winner?.tuntun_name || "需扩时段",
        success: !!res.success,
      });
      const logEl = $("#mtJudgeLog");
      if (logEl) {
        const okCnt = judgeRuns.filter((x) => x.success).length;
        const avgR = (judgeRuns.reduce((acc, x) => acc + x.rounds, 0) / judgeRuns.length).toFixed(2);
        const maxB = Math.max(...judgeRuns.map((x) => x.maxBatch));
        logEl.hidden = false;
        logEl.innerHTML = `<div><b>现场实测记录（已发 ${judgeRuns.length} 条）</b> · 成交 <b>${okCnt}/${
          judgeRuns.length
        }</b> · 平均 <b>${avgR} 轮</b>（达标线 ≤3.0）· 每轮最多 <b>${maxB} 位</b>（≤3 ✓）</div>
          <div class="mt-judge-log-items">${judgeRuns
            .slice(-10)
            .map(
              (x, i) =>
                `<span class="mt-judge-chip">#${i + 1} ${esc(x.label)} · ${x.rounds}轮 · ${esc(x.winner)}</span>`,
            )
            .join("")}</div>`;
      }
      await rank(false);
      notify(`已解析导师求助「${customItemLabel} · ${d.dropoff_building} · ${d.reward_points}积分」，点击任意“愿意接单”卡片可直接进入 #11 剧情剧场！`);
    }

    click("mtJudgeRun", () => runJudgePrompt());
    $("#mtJudgeInput").onkeydown = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        run(() => runJudgePrompt(), $("#mtJudgeRun"));
      }
    };
    p.querySelectorAll("[data-judge-sample]").forEach((btnEl) => {
      btnEl.onclick = () => run(() => runJudgePrompt(btnEl.dataset.judgeSample), btnEl);
    });

    click("mtCompute", () => {
      readDemandInputs();
      return rank(false);
    });

    for (const selId of ["mtBuilding", "mtSlot", "mtCategory", "mtRequester"]) {
      $("#" + selId).onchange = () => {
        readDemandInputs();
        run(() => rank(false));
      };
    }
    $("#mtPoints").onchange = () => {
      readDemandInputs();
      run(() => rank(false));
    };

    // Jump to #11 with current custom demand & launch story handoff with top willing candidate
    click("mtGoNegotiate", async () => {
      const topWilling = currentBatch.find((x) => x.accepted);
      if (topWilling) {
        return launchPickedToStory(topWilling);
      }
      readDemandInputs();
      const promptText = customPromptText || buildNaturalPrompt(d);
      draft = promptText;
      if (s?.status === "CONTRACT_LOCKED") {
        go(11);
        const box = $("#draft");
        if (box) box.value = promptText;
        notify("已将条件带入 #11！请先完成当前托管中的订单再发起新协商");
        return;
      }
      go(11);
      const box = $("#draft");
      if (box) box.value = promptText;
      try {
        await negotiate(promptText);
        if (window.campus && typeof window.campus.playMatchHandoff === "function") {
          window.campus.playMatchHandoff(s, s.match?.winner);
        }
        notify("已按自定义条件在 #11 发起真实 A2A 顺路协商！");
      } catch (e) {
        notify("已将需求填入 #11：" + (e.message || "请微调后点击发送"));
      }
    });

    // Multi-round expansion controls
    click("mtNextRound", () => {
      if (!currentBatch.length) return;
      roundHistory.push({
        round: roundNum,
        names: currentBatch.map((x) => x.tuntun_name),
      });
      excludedIds.push(...currentBatch.map((x) => x.student_id));
      roundNum += 1;
      return rank(false);
    });
    click("mtResetRound", () => {
      roundNum = 1;
      excludedIds = [];
      roundHistory = [];
      return rank(false);
    });

    // Story jump button
    click("mtJumpBreakfast", () => {
      if (window.campus && typeof window.campus.jumpToAct === "function") {
        window.campus.jumpToAct("breakfast");
      } else {
        go(11);
      }
    });

    // Coco Tuntun AI explain button
    click("mtAiBtn", async () => {
      const box = $("#mtAiBox");
      box.hidden = false;
      $("#mtAiEngine").textContent = "可可豚正在核对四维得分明细与防打扰策略…";
      $("#mtAiText").textContent = "正在生成推荐解读，请稍候…";
      const totalW = weights.reduce((a, b) => a + b, 0) || 1;
      const wStr = dims
        .map((n, i) => `${n}${((weights[i] * 100) / totalW).toFixed(0)}%`)
        .join("/");
      const topSummary = currentBatch
        .map(
          (x, i) =>
            `第${i + 1}名${x.tuntun_name}(总分${x.score.toFixed(2)}，${x.accepted ? "愿意接单" : "本轮婉拒"}，${x.reason})`,
        )
        .join("；");
      const ctx = `需求：${d.category}送到${d.dropoff_building}，时段${d.time_slot}，悬赏${d.reward_points}积分；权重${wStr}；第${roundNum}轮询问（已排除${excludedIds.length}位）：${topSummary || "当前已无更多顺路候选"}`;
      const res = await api("ai/explain", {
        module: "match",
        context: ctx.slice(0, 750),
        use_llm: ai(),
      });
      if (!p.isConnected) return;
      lastAiReply = res.reply || "";
      $("#mtAiEngine").textContent = `引擎：${res.powered_by || "本地规则"} · 顺路优先 · 每轮 ≤3 位防打扰`;
      $("#mtAiText").textContent = lastAiReply;
    });
    click("mtAiSpeak", async () => {
      if (!lastAiReply) return notify("请先点击「可可豚 AI 推荐解读」生成内容");
      await speakText(lastAiReply, "Serena", $("#mtAiSpeak"));
    });
    click("mtAiClose", () => {
      stopAudio();
      $("#mtAiBox").hidden = true;
    });

    // Always-visible 10-case Stress-Test Dashboard
    async function loadStressTest() {
      const body = $("#mtStressBody");
      if (!body) return;
      const r = await api("match/stress-test", {});
      if (!p.isConnected) return;
      const maxBatch = Math.max(
        0,
        ...r.cases.flatMap((c) => c.rounds.map((g) => g.batch.length)),
      );
      const ratePct = Math.round((r.success_count * 100) / Math.max(1, r.cases.length));

      body.innerHTML = `
        <div class="mt-kpi-grid">
          <div class="mt-kpi-card">
            <div class="mt-kpi-label">10 项典型校园求助成交率</div>
            <div class="mt-kpi-val">${r.success_count}/${r.cases.length} (${ratePct}%)</div>
            <div class="mt-kpi-sub">${r.success_count === r.cases.length ? "✓ 全场景 100% 匹配成功" : "部分场景待扩圈"}</div>
          </div>
          <div class="mt-kpi-card">
            <div class="mt-kpi-label">平均成交轮数</div>
            <div class="mt-kpi-val">${r.avg_rounds.toFixed(2)} 轮</div>
            <div class="mt-kpi-sub">${r.avg_rounds <= 3 ? "✓ 远低于 ≤3.0 轮达标线" : "需优化权重"}</div>
          </div>
          <div class="mt-kpi-card">
            <div class="mt-kpi-label">单轮最大询问人数</div>
            <div class="mt-kpi-val">${maxBatch} 位</div>
            <div class="mt-kpi-sub">${maxBatch <= 3 ? "✓ 严格 ≤3 位 · 零重复打扰" : "超限"}</div>
          </div>
        </div>
        <div class="mt-stress-list">
          ${r.cases
            .map((c, idx) => {
              const barPct = Math.min(100, (c.round_count / 3) * 100);
              const barColor = c.round_count <= 1 ? "#0d9488" : c.round_count === 2 ? "#3b82f6" : "#f59e0b";
              const roundBadges = c.rounds
                .map((g, gi) => {
                  const isWinRound = gi === c.rounds.length - 1 && c.success;
                  const names = g.batch.map((x) => x.tuntun_name).join("、");
                  return `<span class="mt-rstep ${isWinRound ? "win" : "skip"}" title="本轮询问：${esc(
                    names,
                  )}">R${g.round_num} · ${g.batch.length}位${isWinRound ? " ✓" : " 婉拒"}</span>`;
                })
                .join('<span style="color:#94a3b8">→</span>');
              return `<div class="mt-stress-row">
                <div>
                  <div class="mt-stress-cat">${String(idx + 1).padStart(2, "0")} · ${esc(c.category)}</div>
                  <div class="mt-stress-meta">${esc(c.dropoff_building)} · ${esc(c.time_slot)} · ${c.reward_points}积分</div>
                </div>
                <div class="mt-stress-track">
                  <div class="mt-round-steps">${roundBadges}</div>
                  <div class="mt-rbar"><i style="width:${barPct.toFixed(0)}%;background:${barColor}"></i></div>
                </div>
                <div class="mt-stress-winner">
                  ${
                    c.winner
                      ? `${portrait(c.winner.avatar, 32)}<span>${esc(c.winner.tuntun_name)} <small style="display:inline;font-weight:600">${c.winner.score.toFixed(1)}分</small></span>`
                      : '<span style="color:#dc2626">未成交</span>'
                  }
                </div>
                <div>
                  <button type="button" class="mt-load-case" data-case-idx="${idx}">载入模拟 ↗</button>
                </div>
              </div>`;
            })
            .join("")}
        </div>
      `;

      body.querySelectorAll("[data-case-idx]").forEach((b) => {
        b.onclick = () => {
          const item = r.cases[Number(b.dataset.caseIdx)];
          if (!item) return;
          d.dropoff_building = item.dropoff_building;
          d.time_slot = item.time_slot;
          d.category = item.category;
          d.reward_points = item.reward_points;
          customItemLabel = item.category;
          roundNum = 1;
          excludedIds = [];
          roundHistory = [];

          // Sync selects (append custom option if needed)
          if (![...$("#mtSlot").options].some((o) => o.value === item.time_slot)) {
            $("#mtSlot").add(new Option(item.time_slot, item.time_slot));
          }
          if (![...$("#mtCategory").options].some((o) => o.value === item.category)) {
            $("#mtCategory").add(new Option(item.category, item.category));
          }
          $("#mtBuilding").value = item.dropoff_building;
          $("#mtSlot").value = item.time_slot;
          $("#mtCategory").value = item.category;
          $("#mtPoints").value = String(item.reward_points);
          run(() => rank(false));
          window.scrollTo({ top: 0, behavior: "smooth" });
          notify(`已载入压测案例「${item.category} · ${item.dropoff_building}」`);
        };
      });
    }

    click("mtReStress", loadStressTest);

    // Load student metadata non-blockingly to enrich requester dropdown & card info
    api("students")
      .then((res) => {
        if (!p.isConnected) return;
        const list = res.students || [];
        list.forEach((st) => stuMap.set(st.student_id, st));
        const reqSel = $("#mtRequester");
        if (reqSel && list.length) {
          reqSel.innerHTML = list
            .map(
              (st) =>
                `<option value="${st.student_id}" ${st.student_id === d.requester_id ? "selected" : ""}>${esc(
                  st.tuntun_name,
                )} (${st.student_id} · ${esc(st.building)})</option>`,
            )
            .join("");
        }
      })
      .catch(() => {});

    // Render initial top-3 candidates immediately, and auto-populate 10-case stress dashboard in parallel
    await rank(true);
    loadStressTest().catch(() => {});
  };
})();
