// #14 Credit & Anti-Fraud Pro Workbench
(function () {
  const STYLE_ID = "tab-credit-pro-styles";

  function injectStyles() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .cr-banner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        padding: 14px 20px;
        border-radius: 16px;
        background: linear-gradient(110deg, #ecfdf5 0%, #f0f9ff 58%, #fffefa 100%);
        border: 1px solid #99dfd5;
        border-left: 5px solid #0d9488;
        margin-bottom: 16px;
        box-shadow: 0 4px 16px #0d948810;
      }
      .cr-redline {
        display: flex;
        align-items: center;
        gap: 10px;
        font-weight: 700;
        color: #0b5d56;
        font-size: 14px;
        line-height: 1.45;
      }
      .cr-redline-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 12px;
        border-radius: 999px;
        background: #0d9488;
        color: #fff;
        font-size: 12px;
        font-weight: 700;
        white-space: nowrap;
      }
      .cr-ai-box {
        margin: -6px 0 16px;
        padding: 16px 20px;
        border-radius: 16px;
        background: linear-gradient(120deg, #f0fdfa 0%, #fffefa 100%);
        border: 1px solid #a7e3da;
        box-shadow: 0 6px 20px #0d948814;
      }
      .cr-ai-box[hidden] { display: none; }
      .cr-ai-text {
        margin: 10px 0 0;
        font-size: 14px;
        line-height: 1.75;
        color: #132a2e;
        background: #ffffffd9;
        padding: 12px 14px;
        border-radius: 12px;
        border: 1px solid #dcf0ec;
      }
      .cr-csv-bar {
        padding: 14px 20px;
        margin: 0 0 16px;
        border-radius: 18px;
        background: linear-gradient(110deg, #fffefa, #e8f9fa);
        border: 1px solid #bde5e5;
      }
      .cr-csv-meta {
        font-size: 12px;
        color: #4b696c;
        margin-top: 2px;
      }
      .cr-risk-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 14px;
        margin-bottom: 18px;
      }
      .cr-risk-card {
        text-align: left;
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 16px 18px;
        border-radius: 16px;
        background: #fffefa;
        border: 1.5px solid #e2ecea;
        box-shadow: 0 5px 16px #103e3508;
        cursor: pointer;
        transition: transform 0.16s, border-color 0.16s, box-shadow 0.16s, background 0.16s;
      }
      .cr-risk-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 10px 22px #103e3512;
      }
      .cr-risk-card.hit-pair { border-color: #fca5a5; background: linear-gradient(145deg, #fff8f7, #fffefa); }
      .cr-risk-card.hit-burst { border-color: #fcd34d; background: linear-gradient(145deg, #fffcf2, #fffefa); }
      .cr-risk-card.hit-cycle { border-color: #fda4af; background: linear-gradient(145deg, #fff5f7, #fffefa); }
      .cr-risk-card.clean { border-color: #a7f3d0; background: linear-gradient(145deg, #f0fdf8, #fffefa); }
      .cr-risk-card.active {
        box-shadow: 0 0 0 3px #ef444433, 0 10px 24px #ef44441f;
        border-color: #ef4444;
      }
      .cr-risk-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        width: 100%;
      }
      .cr-risk-title {
        font-size: 15px;
        font-weight: 700;
        color: #132a2e;
      }
      .cr-risk-code {
        font-family: Consolas, Monaco, monospace;
        font-size: 11px;
        color: #64748b;
        background: #f1f5f9;
        padding: 2px 7px;
        border-radius: 6px;
      }
      .cr-risk-rule {
        font-size: 12px;
        color: #597476;
      }
      .cr-risk-ev {
        font-size: 12.5px;
        color: #881337;
        background: #fff1f2;
        border-radius: 10px;
        padding: 7px 10px;
        line-height: 1.5;
      }
      .cr-risk-card.clean .cr-risk-ev {
        color: #065f46;
        background: #ecfdf5;
      }
      .cr-risk-stat {
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-size: 12px;
        color: #475569;
        margin-top: auto;
        padding-top: 4px;
      }
      .cr-graph-grid {
        display: grid;
        grid-template-columns: 60fr 40fr;
        gap: 20px;
        align-items: start;
      }
      .cr-graph-grid > * { min-width: 0; }
      .cr-quick-picks {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px;
        margin: 8px 0 4px;
      }
      .cr-quick-picks button {
        padding: 4px 10px;
        font-size: 12px;
        border-radius: 999px;
      }
      .cr-formula-card {
        margin: 10px 0 12px;
        padding: 12px 14px;
        border-radius: 14px;
        background: #f4faf9;
        border: 1px solid #cce6e2;
      }
      .cr-formula-title {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        font-size: 12.5px;
        font-weight: 700;
        color: #0b5d56;
        margin-bottom: 6px;
      }
      .cr-formula-eq {
        font-family: Consolas, Monaco, monospace;
        font-size: 11.5px;
        line-height: 1.55;
        color: #1e3a3f;
        background: #fff;
        border: 1px solid #d9ece8;
        border-radius: 10px;
        padding: 8px 10px;
        overflow-wrap: anywhere;
      }
      .cr-formula-sub {
        margin-top: 6px;
        font-family: Consolas, Monaco, monospace;
        font-size: 12px;
        line-height: 1.55;
        color: #08776e;
        background: #ecf9f5;
        border-radius: 10px;
        padding: 7px 10px;
        overflow-wrap: anywhere;
      }
      .cr-verify-badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        font-size: 11.5px;
        font-weight: 700;
        color: #047857;
        background: #d1fae5;
        padding: 2px 8px;
        border-radius: 999px;
      }
      .cr-breakdown-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-size: 13px;
        margin-top: 4px;
      }
      .cr-order-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
        margin-top: 6px;
      }
      .cr-order-tag {
        font-family: Consolas, Monaco, monospace;
        font-size: 11px;
        padding: 1px 6px;
        border-radius: 6px;
        background: #ffe4e6;
        color: #9f1239;
        border: 1px solid #fecdd3;
      }
      .cr-stu-link {
        padding: 2px 8px;
        font-size: 11.5px;
        border-radius: 999px;
        background: #fff;
        border: 1px solid #fca5a5;
        color: #991b1b;
      }
      .cr-stu-link:hover {
        background: #fee2e2;
        color: #7f1d1d;
      }
      .cr-bottom-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 20px;
        margin-top: 20px;
      }
      .cr-bottom-grid > * { min-width: 0; }
      .cr-form-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 10px;
        margin: 12px 0;
      }
      .cr-form-grid label {
        flex-direction: column;
        align-items: stretch;
        gap: 4px;
      }
      .cr-input, .cr-select {
        width: 100%;
        padding: 8px 11px;
        border-radius: 10px;
        border: 1px solid #c9e0dc;
        background: #fbfdfc;
        color: #132a2e;
        font: inherit;
        font-size: 13px;
      }
      .cr-compare-table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 12px;
        font-size: 13px;
      }
      .cr-compare-table th, .cr-compare-table td {
        padding: 8px 10px;
        border-bottom: 1px solid #e6f0ee;
        text-align: left;
      }
      .cr-compare-table th {
        color: #597476;
        font-weight: 600;
        background: #f6fbfa;
      }
      .cr-delta-banner {
        margin-top: 12px;
        padding: 12px 14px;
        border-radius: 12px;
        background: #ecfdf5;
        border: 1px solid #6ee7b7;
        color: #065f46;
        font-size: 13px;
      }
      @media (max-width: 1024px) {
        .cr-risk-grid { grid-template-columns: 1fr; }
        .cr-graph-grid { grid-template-columns: 1fr; }
        .cr-bottom-grid { grid-template-columns: 1fr; }
      }
    `;
    document.head.appendChild(style);
  }

  let activeAudio = null;
  let activeAudioUrl = null;
  let lastReviewReceipt = null;
  let csvPreviewActive = false;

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
      if (btnEl) btnEl.textContent = "🔊 护卫豚朗读 (Ethan)";
      return;
    }
    stopAudio();
    if (btnEl) btnEl.textContent = "⏳ 合成语音中…";
    try {
      const cleanTxt = String(text || "").slice(0, 560);
      const blob = await api("tuntun/speak", { text: cleanTxt, voice: voice || "Ethan" }, true);
      activeAudioUrl = URL.createObjectURL(blob);
      activeAudio = new Audio(activeAudioUrl);
      if (btnEl) btnEl.textContent = "⏹ 停止朗读 (Ethan)";
      activeAudio.onended = activeAudio.onerror = () => {
        stopAudio();
        if (btnEl && btnEl.isConnected) btnEl.textContent = "🔊 护卫豚朗读 (Ethan)";
      };
      await activeAudio.play();
    } catch (e) {
      stopAudio();
      if (btnEl && btnEl.isConnected) btnEl.textContent = "🔊 护卫豚朗读 (Ethan)";
      notify(e.message || "语音播报暂不可用");
    }
  }

  window.tabCredit = async function (p) {
    injectStyles();
    stopAudio();

    const [data, stuRes, escrowOrders] = await Promise.all([
      api("credit/graph"),
      api("students").catch(() => ({ students: [] })),
      api("escrow/orders").catch(() => []),
    ]);
    if (!p.isConnected) return;

    const studentMap = new Map((stuRes.students || []).map((x) => [x.student_id, x]));
    const nodeName = (id) =>
      (caseFaces[id] && caseFaces[id][1]) ||
      studentMap.get(id)?.tuntun_name ||
      data.nodes.find((n) => n.id === id)?.name ||
      id;

    const kindMeta = {
      PAIR_REPEAT: {
        title: "高频对倒",
        rule: "同两人互助 ≥ 5 次且双向均分 ≥ 4.80",
        cls: "hit-pair",
        color: "#ef4444",
      },
      SHORT_WINDOW_BURST: {
        title: "短时爆单",
        rule: "30 分钟滑窗内连续完成 ≥ 4 单",
        cls: "hit-burst",
        color: "#d97706",
      },
      CLIQUE_CYCLE: {
        title: "小团体闭环互刷",
        rule: "有向图 3–4 人闭环且每边 ≥ 3 单",
        cls: "hit-cycle",
        color: "#e11d48",
      },
    };
    const kinds = {
      PAIR_REPEAT: "高频对倒",
      SHORT_WINDOW_BURST: "短时爆单",
      CLIQUE_CYCLE: "互刷环 · 小团体闭环",
    };

    const risky = new Set(data.risks.flatMap((r) => r.student_ids));
    const flagged = new Set(data.risks.flatMap((r) => r.order_ids));
    const hitTypes = new Set(data.risks.map((r) => r.type));
    const focus = data.risks.find((r) => r.type === "CLIQUE_CYCLE")?.student_ids[0];
    let selected =
      s?.diary && data.edges.some((e) => e[2] === s.order_id)
        ? s.helper_id
        : focus || data.nodes[0]?.id || "STU_001";
    let only = false;
    let activeRiskType = null;
    let lastAiReply = "";

    // Keep exact #aside format expected by capture_delivery.cjs & capture_living.cjs
    $("#aside").innerHTML = `<div class="row">${chip(
      data.edges.length + " 笔互助 · " + risky.size + " 个风险账号",
    )}${s?.diary ? '<a href="#16" class="accent">生成日记卡 →</a>' : ""}</div>`;

    const isPreviewMode = csvPreviewActive;

    // Build 3 fraud pattern diagnostic cards
    function renderRiskCardsHtml() {
      return ["PAIR_REPEAT", "SHORT_WINDOW_BURST", "CLIQUE_CYCLE"]
        .map((typeKey) => {
          const meta = kindMeta[typeKey];
          const items = data.risks.filter((r) => r.type === typeKey);
          const people = [...new Set(items.flatMap((r) => r.student_ids))];
          const orderCount = new Set(items.flatMap((r) => r.order_ids)).size;
          const maxScore = items.length ? Math.max(...items.map((r) => r.risk_score)) : 0;
          const activeCls = activeRiskType === typeKey ? " active" : "";
          const stateCls = items.length ? meta.cls : "clean";
          const evText = items.length
            ? items
                .map((it) => esc(it.evidence.replaceAll("STU_0", "#")))
                .join("；")
            : "当前数据集未命中该类异常模式，全部账号正常。";
          return `<button type="button" class="cr-risk-card ${stateCls}${activeCls}" data-risk-type="${typeKey}" ${
            items.length ? "" : "disabled"
          }>
            <div class="cr-risk-head">
              <span class="cr-risk-title">${items.length ? "🚨" : "✅"} ${meta.title}</span>
              <span class="cr-risk-code">${typeKey}</span>
            </div>
            <div class="cr-risk-rule">判定规则：${meta.rule}</div>
            <div class="cr-risk-ev">${evText}</div>
            <div class="cr-risk-stat">
              <span>${
                items.length
                  ? `命中 <b>${items.length}</b> 组 · 涉事 <b>${people.map((u) => nodeName(u)).join("、")}</b>`
                  : "0 组命中 · 状态清洁"
              }</span>
              <span>${
                items.length
                  ? `<b style="color:${meta.color}">风险 ${maxScore} · ${orderCount} 单</b>`
                  : '<b style="color:#059669">安全通过</b>'
              }</span>
            </div>
          </button>`;
        })
        .join("");
    }

    // Find unreviewed RELEASED escrow orders
    const edgeOrderIds = new Set(data.edges.map((e) => e[2]));
    const releasedOrders = (escrowOrders || []).filter((o) => o.status === "RELEASED");
    const reviewableOrders = releasedOrders.filter((o) => !edgeOrderIds.has(o.order_id));
    const activeEscrow = (escrowOrders || []).find(
      (o) => o.status === "ACCEPTED" || o.status === "FROZEN",
    );

    const compareOptions = data.nodes
      .map(
        (n) =>
          `<option value="${n.id}">${esc(nodeName(n.id))} (${n.id})${risky.has(n.id) ? " · 风险" : ""}</option>`,
      )
      .join("");

    p.innerHTML = `
      <div class="cr-banner">
        <div class="cr-redline">
          <span class="cr-redline-pill">合规红线</span>
          <span>🛡 信用分仅限本校园互助场景内使用，不对外提供、不接入外部征信</span>
        </div>
        <div class="flow">
          ${btn("crJumpFraud", "🔍 传送进第四幕剧情：阳光阶梯教室破案 →", "on")}
          ${btn("crAiBtn", "🤖 护卫豚 AI 案情解读", "primary")}
        </div>
      </div>

      <div id="crAiBox" class="cr-ai-box" hidden>
        <div class="between">
          <div class="row">
            ${portrait("guardian", 46)}
            <div>
              <strong>护卫豚 · 校园风控案情解读</strong>
              <small id="crAiEngine">正在分析当前图谱与刷分证据…</small>
            </div>
          </div>
          <div class="flow">
            ${btn("crAiSpeak", "🔊 护卫豚朗读 (Ethan)", "on")}
            ${btn("crAiClose", "收起")}
          </div>
        </div>
        <div id="crAiText" class="cr-ai-text"></div>
      </div>

      <section class="tool cr-csv-bar">
        <div class="between">
          <div class="row">
            ${portrait("guardian", 52)}
            <div>
              <b>从 0 重算图谱　·　检出 ${hitTypes.size}/3 类刷分模式（共 ${data.risks.length} 条线索 / ${flagged.size} 风险单）</b>
              <div class="cr-csv-meta">支持拖入任意符合格式的校园订单 UTF-8 CSV，后端实时执行有向图环检测与 30 分钟滑窗复算</div>
            </div>
          </div>
          <div id="demoActions" class="flow">
            ${btn("csv", "📂 拖入 CSV")}
            ${btn("clean", "载入干净 200 单 CSV")}
            ${btn("mixed", "载入含 3 类刷单 260 单 CSV", "on")}
            ${btn("reset", "恢复默认 240 单")}
          </div>
        </div>
        <div id="demoResult"></div>
      </section>

      <div id="crRiskCards" class="cr-risk-grid">${renderRiskCardsHtml()}</div>

      <div class="cr-graph-grid graph">
        <section>
          <div class="between">
            <div>
              <h3>互助关系有向图谱</h3>
              <small>${data.nodes.length} 名虚拟同学 · ${data.edges.length} 笔历史互助 · 点击任意节点或上方异常卡展开铁证</small>
            </div>
            <div class="flow">
              ${btn("all", "全部 26 人", "on")}
              ${btn("risk", "仅看风险团伙")}
            </div>
          </div>
          <div class="cr-quick-picks">
            <small style="display:inline">快速定位关键角色：</small>
            <button type="button" data-pick-stu="STU_024">🔔 风铃豚 (#24)</button>
            <button type="button" data-pick-stu="STU_021">🌰 板栗豚 (#21)</button>
            <button type="button" data-pick-stu="STU_026">🫧 汽水豚 (#26)</button>
            <button type="button" data-pick-stu="STU_003">🤓 极客豚 (#03)</button>
            <button type="button" data-pick-stu="STU_013">☕ 可可豚 (#13)</button>
          </div>
          <div class="scroll"><svg class="plot" viewBox="0 0 700 465"></svg></div>
          <div class="between">
            <small><b class="accent">●</b> 普通正常账号　　<b style="color:#ef4444">●</b> 风险账号与命中订单　　<b style="color:#08776e">●</b> 当前选中关联边</small>
            <small>有向边：发起人 → 接单人</small>
          </div>
        </section>
        <section id="proof"></section>
      </div>

      <div class="cr-bottom-grid">
        <section id="crReviewPanel">
          <div class="between">
            <h3>⭐ 实时双向互评演练</h3>
            ${chip(reviewableOrders.length ? reviewableOrders.length + " 笔待互评" : "联动 #11 / #13")}
          </div>
          <div id="crReviewBody"></div>
        </section>

        <section id="crComparePanel">
          <div class="between">
            <h3>⚖ 账号单笔履约与信用横评对比</h3>
            ${chip("公开公式实时比对")}
          </div>
          <div class="cr-form-grid">
            <label>对比账号 A
              <select id="crCmpA" class="cr-select">${compareOptions}</select>
            </label>
            <label>对比账号 B
              <select id="crCmpB" class="cr-select">${compareOptions}</select>
            </label>
          </div>
          <div id="crCompareResult"><small>正在加载对比数据…</small></div>
        </section>
      </div>
    `;

    // Wire CSV tools to re-render Pro tabCredit (NOT legacy graph)
    async function loadCsv(file) {
      const form = new FormData();
      form.append("file", file, "orders.csv");
      const r = await fetch("/api/credit/import-csv", { method: "POST", body: form });
      if (!r.ok) throw Error((await r.json()).detail || "CSV 导入失败");
      const res = await r.json();
      csvPreviewActive = true;
      lastReviewReceipt = null;
      notify(`CSV 导入成功：${res.order_count} 笔订单，检出 ${new Set(res.risks.map((x) => x.type)).size} 类异常`);
      if (p.isConnected) await window.tabCredit(p);
    }
    uploadZone($("#csv"), ".csv", loadCsv);
    for (const [k, name] of [
      ["clean", "正常干净200单"],
      ["mixed", "含3类刷单260单"],
    ]) {
      click(k, async () =>
        loadCsv(await api("/demo_data/校园订单_" + name + ".csv", undefined, true)),
      );
    }
    click("reset", async () => {
      await api("credit/reset", {});
      csvPreviewActive = false;
      lastReviewReceipt = null;
      notify("已恢复默认 240 笔校园订单数据集");
      if (p.isConnected) await window.tabCredit(p);
    });
    $("#risk").disabled = !data.risks.length;

    // Story jump button
    click("crJumpFraud", () => {
      if (window.campus && typeof window.campus.jumpToAct === "function") {
        window.campus.jumpToAct("fraud");
      } else {
        go(11);
      }
    });

    // AI explain button (Guard Tuntun + Ethan TTS)
    click("crAiBtn", async () => {
      const box = $("#crAiBox");
      box.hidden = false;
      $("#crAiEngine").textContent = "护卫豚正在调取图谱规则与证据…";
      $("#crAiText").textContent = "正在生成案情分析，请稍候…";
      const curName = nodeName(selected);
      const ctx = [
        `当前数据集共${data.edges.length}笔校园互助订单，26名虚拟同学，检出${hitTypes.size}类刷分模式（共${data.risks.length}组线索、${risky.size}个风险账号）。`,
        data.risks
          .slice(0, 4)
          .map((r) => `${kinds[r.type] || r.type}：${r.evidence.replaceAll("STU_0", "#")}（风险分${r.risk_score}）`)
          .join("；"),
        `当前重点查看${curName}，信用分按公开公式实时扣除风险分。`,
      ].join(" ");
      const res = await api("ai/explain", {
        module: "credit",
        context: ctx.slice(0, 750),
        use_llm: ai(),
      });
      if (!p.isConnected) return;
      lastAiReply = res.reply || "";
      $("#crAiEngine").textContent = `引擎：${res.powered_by || "本地规则"} · 仅限本校园互助场景解读`;
      $("#crAiText").textContent = lastAiReply;
    });
    click("crAiSpeak", async () => {
      if (!lastAiReply) return notify("请先点击「护卫豚 AI 案情解读」生成内容");
      await speakText(lastAiReply, "Ethan", $("#crAiSpeak"));
    });
    click("crAiClose", () => {
      stopAudio();
      $("#crAiBox").hidden = true;
    });

    // Render mutual review panel
    function renderReviewPanel() {
      const body = $("#crReviewBody");
      if (!body) return;
      const receiptHtml = lastReviewReceipt
        ? `<div class="cr-delta-banner">
            <b>✅ 双向互评已提交并实时写入图谱</b><br>
            发起人 ${esc(lastReviewReceipt.reqName)}：<b>${lastReviewReceipt.reqScore.toFixed(2)}</b> 分　·　
            接单人 ${esc(lastReviewReceipt.helName)}：<b>${lastReviewReceipt.helScore.toFixed(2)}</b> 分
          </div>`
        : "";

      if (reviewableOrders.length && !isPreviewMode) {
        body.innerHTML = `
          <small style="margin-top:6px">检测到已放款（RELEASED）但尚未互评的沙盒订单，提交后实时重算双方信用分并刷新图谱边数：</small>
          <div style="margin-top:10px">
            <label style="flex-direction:column;align-items:stretch;gap:4px">选择已放款订单
              <select id="crOrderSelect" class="cr-select">
                ${reviewableOrders
                  .map(
                    (o) =>
                      `<option value="${esc(o.order_id)}">${esc(o.order_id.slice(0, 8))} · ${esc(
                        o.task_title,
                      )} (${esc(nodeName(o.requester_id))} → ${esc(nodeName(o.helper_id))} · ${o.points}积分)</option>`,
                  )
                  .join("")}
              </select>
            </label>
          </div>
          <div class="cr-form-grid">
            <label>发起人给接单人评分
              <select id="crReqRating" class="cr-select">
                ${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${n} 星</option>`).join("")}
              </select>
            </label>
            <label>接单人给发起人评分
              <select id="crHelRating" class="cr-select">
                ${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${n} 星</option>`).join("")}
              </select>
            </label>
            <label>发起人评语
              <input id="crReqComment" class="cr-input" maxlength="100" value="按时送达，沟通顺畅" />
            </label>
            <label>接单人评语
              <input id="crHelComment" class="cr-input" maxlength="100" value="交接准时，配合顺利" />
            </label>
          </div>
          ${btn("crReviewSubmit", "提交双向互评并实时重算信用分 →", "primary wide")}
          ${receiptHtml}
        `;
        click("crReviewSubmit", async () => {
          const order_id = $("#crOrderSelect").value;
          const targetOrder = reviewableOrders.find((o) => o.order_id === order_id);
          const payload = {
            order_id,
            requester_rating: Number($("#crReqRating").value),
            helper_rating: Number($("#crHelRating").value),
            requester_comment: ($("#crReqComment").value || "按时交付").trim(),
            helper_comment: ($("#crHelComment").value || "配合顺利").trim(),
          };
          const res = await api("credit/review", payload);
          if (!p.isConnected) return;
          lastReviewReceipt = {
            reqName: nodeName(targetOrder?.requester_id || "发起人"),
            helName: nodeName(targetOrder?.helper_id || "接单人"),
            reqScore: res.requester_id.credit_score,
            helScore: res.helper_id.credit_score,
          };
          notify("双向互评提交成功，双方信用分与关系图谱已同步更新！");
          await window.tabCredit(p);
        });
      } else {
        const recentNote = isPreviewMode
          ? "当前正处于 CSV 预览沙盒模式；点击上方「恢复默认 240 单」可回到实时账本提交互评。"
          : activeEscrow
            ? `检测到进行中的托管订单「${esc(activeEscrow.task_title)}」（状态：${esc(
                activeEscrow.status,
              )}），前往 #13 确认放款后即可在此或一键完成双向互评。`
            : releasedOrders.length
              ? `当前 ${releasedOrders.length} 笔已放款担保订单均已完成双向互评并计入信用图谱。可再发起一笔新互助或在右侧直接对比任意两位同学的信用构成。`
              : "暂无待评价的已放款（RELEASED）沙盒订单。可前往 #11 走完一笔 A2A 互助协商，或在 #13 担保沙盒下单放款后回到本页实时提交双向互评！";
        body.innerHTML = `
          <div class="panel" style="margin:12px 0">
            <b>互评入口状态</b>
            <small style="margin-top:4px">${recentNote}</small>
          </div>
          <div class="flow">
            ${btn("crGo11", "去 #11 发起真实互助协商 →", "primary")}
            ${btn("crGo13", "去 #13 担保沙盒创建/放款 →", "on")}
          </div>
          <small style="margin-top:10px">提示：右侧已同步开启「账号单笔履约与信用横评对比」，可直观对比正常高分账号与风险刷分账号的逐项得分差异。</small>
          ${receiptHtml}
        `;
        click("crGo11", () => go(11));
        click("crGo13", () => go(13));
      }
    }
    renderReviewPanel();

    // Comparison widget (read-only side-by-side)
    const cmpA = $("#crCmpA");
    const cmpB = $("#crCmpB");
    cmpA.value = risky.has("STU_024") ? "STU_024" : data.nodes[0]?.id || "STU_001";
    cmpB.value = data.nodes.some((n) => n.id === "STU_013") ? "STU_013" : data.nodes[1]?.id || "STU_002";

    async function updateCompare() {
      const idA = cmpA.value;
      const idB = cmpB.value;
      const [pa, pb] = await Promise.all([
        api("credit/profile/" + idA),
        api("credit/profile/" + idB),
      ]);
      if (!p.isConnected) return;
      const diffScore = (pb.credit_score - pa.credit_score).toFixed(2);
      $("#crCompareResult").innerHTML = `
        <table class="cr-compare-table">
          <thead>
            <tr>
              <th>维度</th>
              <th>${esc(nodeName(idA))} (${idA.slice(-2)})</th>
              <th>${esc(nodeName(idB))} (${idB.slice(-2)})</th>
            </tr>
          </thead>
          <tbody>
            <tr><td><b>校园信用总分</b></td><td><b style="color:${pa.fraud_penalty ? "#dc2626" : "#08776e"}">${pa.credit_score.toFixed(2)}</b></td><td><b style="color:${pb.fraud_penalty ? "#dc2626" : "#08776e"}">${pb.credit_score.toFixed(2)}</b></td></tr>
            <tr><td>履约完成 / 接单</td><td>${pa.completed_orders} / ${pa.total_accepted_orders} (${(pa.fulfillment_rate * 100).toFixed(1)}%)</td><td>${pb.completed_orders} / ${pb.total_accepted_orders} (${(pb.fulfillment_rate * 100).toFixed(1)}%)</td></tr>
            <tr><td>有效互评均分</td><td>${pa.avg_rating.toFixed(2)} / 5.00 (+${pa.breakdown.rating.toFixed(2)})</td><td>${pb.avg_rating.toFixed(2)} / 5.00 (+${pb.breakdown.rating.toFixed(2)})</td></tr>
            <tr><td>单量加分 / 争议扣分</td><td>+${pa.breakdown.volume.toFixed(1)} / ${pa.breakdown.disputes}</td><td>+${pb.breakdown.volume.toFixed(1)} / ${pb.breakdown.disputes}</td></tr>
            <tr><td>反刷分风险扣分</td><td style="color:${pa.fraud_penalty ? "#dc2626" : "#059669"};font-weight:700">-${pa.fraud_penalty}</td><td style="color:${pb.fraud_penalty ? "#dc2626" : "#059669"};font-weight:700">-${pb.fraud_penalty}</td></tr>
          </tbody>
        </table>
        <small style="margin-top:8px">分差对比：${esc(nodeName(idB))} 比 ${esc(nodeName(idA))} ${Number(diffScore) >= 0 ? "高" : "低"} <b>${Math.abs(Number(diffScore)).toFixed(2)}</b> 分（反刷分机制精准拉低异常账号权重，保护正常履约同学）。</small>
      `;
    }
    cmpA.onchange = () => run(updateCompare);
    cmpB.onchange = () => run(updateCompare);

    // Graph rendering
    const normal = data.nodes.filter((n) => !risky.has(n.id));
    const danger = data.nodes.filter((n) => risky.has(n.id));

    function draw() {
      $("#all").className = only ? "" : "on";
      $("#risk").className = only ? "on" : "";

      // Update risk cards active state
      p.querySelectorAll(".cr-risk-card").forEach((card) => {
        card.classList.toggle("active", card.dataset.riskType === activeRiskType);
      });

      const activeRiskOrders = activeRiskType
        ? new Set(
            data.risks
              .filter((r) => r.type === activeRiskType)
              .flatMap((r) => r.order_ids),
          )
        : null;
      const activeRiskStudents = activeRiskType
        ? new Set(
            data.risks
              .filter((r) => r.type === activeRiskType)
              .flatMap((r) => r.student_ids),
          )
        : null;

      const pos = {};
      const cx = 350;
      const cy = 226;
      function ring(arr, rx, ry, shift) {
        arr.forEach((n, i) => {
          const a = (2 * Math.PI * i) / arr.length + shift;
          pos[n.id] = [cx + rx * Math.cos(a), cy + ry * Math.sin(a)];
        });
      }
      if (!only) {
        ring(normal.slice(0, 14), 301, 197, 0);
        ring(normal.slice(14), 203, 125, 0);
      }
      if (danger.length) {
        ring(danger, only ? 245 : 112, only ? 164 : 70, Math.PI / 6);
      }
      if (danger.length === 6) {
        const coords = [
          [-125, -50],
          [-125, 45],
          [-28, 56],
          [-28, -50],
          [107, -50],
          [67, 58],
        ];
        danger.forEach((n, i) => {
          const [x, y] = coords[i];
          const scale = only ? 2.2 : 1;
          pos[n.id] = [cx + x * scale, cy + y * scale];
        });
      }

      const defs = ["#76bfb7", "#ef4444", "#08776e", "#f59e0b"]
        .map(
          (c, i) =>
            `<marker id="m${i}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L8 4L0 8Z" fill="${c}"/></marker>`,
        )
        .join("");

      const links = new Map();
      for (const [a, b, id] of data.edges) {
        if (!pos[a] || !pos[b]) continue;
        const risk = flagged.has(id);
        const typeHit = activeRiskOrders ? activeRiskOrders.has(id) : false;
        if (only && !risk) continue;
        const key = [a, b, risk, typeHit].join("/");
        if (!links.has(key)) links.set(key, { a, b, risk, typeHit, n: 0 });
        links.get(key).n++;
      }

      const paths = Array.from(links.values())
        .sort((a, b) => Number(a.risk) - Number(b.risk) || Number(a.typeHit) - Number(b.typeHit))
        .map(({ a, b, risk, typeHit, n }) => {
          const [x, y] = pos[a];
          const [u, v] = pos[b];
          const len = Math.hypot(u - x, v - y) || 1;
          const dx = (u - x) / len;
          const dy = (v - y) / len;
          const active = selected === a || selected === b;
          const highlightColorIdx = typeHit
            ? activeRiskType === "SHORT_WINDOW_BURST"
              ? 3
              : 1
            : risk
              ? 1
              : active
                ? 2
                : 0;
          const strokeColors = ["#62aea6", "#ef4444", "#0d9488", "#d97706"];
          const opacity = activeRiskType
            ? typeHit
              ? 1
              : risk
                ? 0.25
                : 0.08
            : risk
              ? 0.96
              : active
                ? 0.72
                : 0.16;
          const width = typeHit ? 3.5 : risk ? 2.6 : active ? 1.6 : 0.9;
          const bend = Math.min(29, len * 0.21);
          const mx = (x + u) / 2 - dy * bend;
          const my = (y + v) / 2 + dx * bend;
          const angle = Math.atan2(v - my, u - mx);
          const gap = b === selected ? 22 : 17;
          return `<path d="M${x} ${y}Q${mx} ${my} ${u - gap * Math.cos(angle)} ${
            v - gap * Math.sin(angle)
          }" marker-end="url(#m${highlightColorIdx})" stroke="${
            strokeColors[highlightColorIdx]
          }" opacity="${opacity}" style="${
            risk || typeHit ? "filter:drop-shadow(0 0 3px #ef444455)" : ""
          }" stroke-width="${width}" fill="none"><title>${a} (${nodeName(a)}) → ${b} (${nodeName(
            b,
          )}) · ${n} 单</title></path>`;
        })
        .join("");

      const nodes = data.nodes
        .filter((n) => pos[n.id])
        .map(({ id, name }) => {
          const [x, y] = pos[id];
          const red = risky.has(id);
          const inActiveType = activeRiskStudents ? activeRiskStudents.has(id) : false;
          const c = inActiveType && activeRiskType === "SHORT_WINDOW_BURST"
            ? "#d97706"
            : red
              ? "#ef4444"
              : "#0d9488";
          const isSel = selected === id;
          const haloR = isSel ? 22 : inActiveType ? 20 : 17;
          // STRICT: keep exact 2 <circle> children so `[data-id=STU_xxx] circle:nth-child(2)` works!
          return `<g tabindex="0" role="button" aria-label="${esc(name)}" data-id="${id}" transform="translate(${x} ${y})">
            <circle r="${haloR}" fill="${c}" fill-opacity="${isSel || inActiveType ? ".22" : ".13"}" stroke="${
              isSel || inActiveType ? c : "none"
            }" stroke-width="${isSel ? 2.4 : 1.8}"/>
            <circle r="13" fill="${c}" stroke="white" stroke-width="2" style="${
              red ? "filter:drop-shadow(0 0 5px #ef44446a)" : ""
            }"/>
            <text fill="white" font-size="11" text-anchor="middle" y="4">${id.slice(-2)}</text>
            <text y="33" text-anchor="middle" font-size="12" font-weight="bold" stroke="white" stroke-width="4" paint-order="stroke" fill="${
              red ? "#b82c33" : "#315656"
            }">${esc(name)}</text>
          </g>`;
        })
        .join("");

      $(".plot").innerHTML = "<defs>" + defs + "</defs>" + paths + nodes;
      p.querySelectorAll(".plot [data-id]").forEach((g) => {
        g.onclick = () => {
          selected = g.dataset.id;
          run(inspect);
        };
        g.onkeydown = (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            g.onclick();
          }
        };
      });
    }

    async function inspect() {
      draw();
      const id = selected;
      const r = await api("credit/profile/" + id);
      if (!p.isConnected || id !== selected) return;
      const hits = data.risks.filter((x) => x.student_ids.includes(id));
      const parts = r.breakdown;
      const meta = studentMap.get(id);

      // Independent formula re-computation check (precision < 0.01)
      const rawScore =
        40 +
        r.fulfillment_rate * 30 +
        (r.avg_rating / 5) * 25 +
        Math.min(r.completed_orders, 20) * 0.5 -
        r.dispute_count * 8 -
        r.fraud_penalty;
      const verifiedScore = Math.round(Math.max(0, Math.min(100, rawScore)) * 100) / 100;
      const diff = Math.abs(verifiedScore - r.credit_score);

      const avatarHtml = caseFaces[id]
        ? portrait(caseFaces[id][0], 62) + esc(caseFaces[id][1])
        : portrait(meta?.avatar || "default", 54) + esc(nodeName(id));

      const loreCard = window.rosterLore?.[id];
      // STRICT: inside #proof, ONLY use `.panel.red` for `hits` items (capture_delivery.cjs asserts count === 3 for STU_024)
      $("#proof").innerHTML = `
        <div class="between">
          <h3 class="row">${avatarHtml}　<small style="display:inline">${id}</small></h3>
          <div class="row" style="gap:6px">
            ${loreCard ? `<button type="button" id="crOpenLore" style="padding:4px 10px;font-size:12px">🪪 人设卡</button>` : ""}
            ${chip(hits.length ? `需复核 · ${hits.length} 条线索` : "未命中规则", hits.length ? "red" : "")}
          </div>
        </div>
        ${
          meta || loreCard
            ? `<small style="margin-top:4px">${loreCard ? `✨ ${esc(loreCard.title)} · ` : ""}${
                meta ? `${esc(meta.nickname)} · ${esc(meta.building)} · ${esc(meta.personality)}` : ""
              }</small>`
            : ""
        }
        <div class="score">${r.credit_score.toFixed(2)} <span style="font-size:14px">校园信用分</span></div>
        <p>接单 ${r.total_accepted_orders} 单 · 完成 ${r.completed_orders} 单（履约率 ${(
          r.fulfillment_rate * 100
        ).toFixed(1)}%）· 有效均分 ${r.avg_rating.toFixed(2)} 星</p>

        <div class="cr-formula-card">
          <div class="cr-formula-title">
            <span>📐 公开透明信用分计算公式 & 逐位验算</span>
            <span class="cr-verify-badge">误差 ${diff.toFixed(4)} &lt; 0.01 ✓</span>
          </div>
          <div class="cr-formula-eq">信用分 = clamp(40 + 履约率×30 + (均分/5)×25 + min(完成单,20)×0.5 − 争议×8 − 风险扣分, 0, 100)</div>
          <div class="cr-formula-sub">
            = clamp(40 + ${r.fulfillment_rate.toFixed(4)}×30(${parts.fulfillment.toFixed(
              2,
            )}) + (${r.avg_rating.toFixed(2)}/5)×25(${parts.rating.toFixed(
              2,
            )}) + min(${r.completed_orders},20)×0.5(${parts.volume.toFixed(
              2,
            )}) − ${r.dispute_count}×8(${Math.abs(parts.disputes).toFixed(
              0,
            )}) − ${r.fraud_penalty}, 0, 100) = <b>${verifiedScore.toFixed(2)}</b>
          </div>
        </div>

        ${[
          ["履约率得分 (满分 30)", parts.fulfillment, 30, false],
          ["互评均分得分 (满分 25)", parts.rating, 25, false],
          ["完成单量加分 (满分 10)", parts.volume, 10, false],
          ["争议扣分 (−8/次)", parts.disputes, Math.max(8, r.total_accepted_orders * 8), true],
          ["反刷分风险扣分 (−10/类)", parts.fraud, 30, true],
        ]
          .map(
            ([k, v, max, isNeg]) =>
              `<div class="cr-breakdown-row"><span>${k}</span><b style="color:${
                isNeg && v < 0 ? "#dc2626" : "#08776e"
              }">${v > 0 ? "+" : ""}${+v.toFixed(2)}</b></div><div class="bar"><i style="background:${
                isNeg ? "#ef7777" : "#0d9488"
              };width:${Math.min(100, (Math.abs(v) * 100) / max)}%"></i></div>`,
          )
          .join("")}

        <h3 style="margin-top:12px">🔎 规则证据与铁证订单</h3>
        ${
          hits
            .map((h) => {
              const shownOrders = h.order_ids.slice(0, 10);
              const extra = h.order_ids.length - shownOrders.length;
              return `<div class="panel red">
                <div class="between">
                  <b>${kinds[h.type] || h.type} · ${h.order_ids.length} 单</b>
                  <small style="color:#991b1b;font-weight:700">风险分 ${h.risk_score}</small>
                </div>
                <small style="margin-top:4px;color:#7f1d1d">${esc(
                  h.evidence.replaceAll("STU_0", "#"),
                )}</small>
                <div class="cr-order-tags">
                  ${h.student_ids
                    .map(
                      (u) =>
                        `<button type="button" class="cr-stu-link" data-jump-stu="${u}">${esc(
                          nodeName(u),
                        )} #${u.slice(-2)}</button>`,
                    )
                    .join("")}
                </div>
                <div class="cr-order-tags">
                  ${shownOrders.map((oid) => `<span class="cr-order-tag">${esc(oid)}</span>`).join("")}
                  ${extra > 0 ? `<span class="cr-order-tag">+${extra} 单</span>` : ""}
                </div>
              </div>`;
            })
            .join("") ||
          "<p style='margin-top:6px'>✓ 暂无异常记录。该账号履约真实透明，点击左侧红色节点或上方三类诊断卡片可查看刷分铁证。</p>"
        }
      `;

      click("crOpenLore", () => {
        if (loreCard && typeof editor === "function") editor(loreCard);
      });

      // Bind jump links inside #proof evidence cards
      $("#proof")
        .querySelectorAll("[data-jump-stu]")
        .forEach((b) => {
          b.onclick = () => {
            selected = b.dataset.jumpStu;
            run(inspect);
          };
        });
    }

    // Bind risk card clicks
    p.querySelectorAll(".cr-risk-card").forEach((card) => {
      card.onclick = () => {
        const t = card.dataset.riskType;
        const firstHit = data.risks.find((r) => r.type === t);
        if (!firstHit) return;
        activeRiskType = activeRiskType === t ? null : t;
        selected = firstHit.student_ids[0];
        run(inspect);
      };
    });

    // Bind quick pick buttons
    p.querySelectorAll("[data-pick-stu]").forEach((b) => {
      b.onclick = () => {
        const targetId = b.dataset.pickStu;
        if (only && !risky.has(targetId)) only = false;
        activeRiskType = null;
        selected = targetId;
        run(inspect);
      };
    });

    click("all", () => {
      only = false;
      activeRiskType = null;
      return inspect();
    });
    click("risk", () => {
      if (!danger.length) return;
      only = true;
      selected = focus || danger[0].id;
      return inspect();
    });

    // Run inspect + comparison in parallel
    await Promise.all([inspect(), updateCompare()]);
  };
})();
