// #11 A2A Hub Pro Workbench — Open A2A Protocol + DeepSeek Companion + Human-in-the-Loop
(function () {
  const STYLE_ID = "tab-hub-pro-style";
  function ensureStyle() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
.hub-pro-banner {
  padding: 16px 22px 18px;
  margin: 18px 0 14px;
  background: linear-gradient(125deg, #fffefa 0%, #effbf8 58%, #e4f6fd 100%);
  border: 1px solid #bfe6e0;
  border-radius: 20px;
  box-shadow: 0 8px 26px #0d948810;
}
.hub-pro-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
}
.hub-pro-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.hub-s-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: linear-gradient(135deg, #0d9488, #0f766e);
  color: #ffffff;
  font-weight: 700;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 999px;
  letter-spacing: 0.4px;
}
.hub-pro-title strong {
  font-size: 16px;
  color: #132a2e;
}
.hub-proto-tag {
  font-size: 12px;
  color: #08776e;
  background: #ffffffd9;
  border: 1px solid #c6e8e2;
  padding: 2px 9px;
  border-radius: 999px;
}
.hub-stepper {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
  position: relative;
}
.hub-step {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 11px;
  border-radius: 14px;
  background: #ffffffcc;
  border: 1px solid #dcebe8;
  transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}
.hub-step.is-done {
  background: #f0fbf7;
  border-color: #8fd9cc;
}
.hub-step.is-active {
  background: linear-gradient(135deg, #fffdf4, #ecfdf5);
  border-color: #0d9488;
  box-shadow: 0 0 0 3px #0d94881f, 0 6px 16px #0d948818;
}
.hub-step.is-rejected {
  background: #fff4f2;
  border-color: #f4a49c;
}
.hub-step-idx {
  flex: none;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  background: #e5f1ef;
  color: #597476;
}
.hub-step.is-done .hub-step-idx {
  background: #0d9488;
  color: #ffffff;
}
.hub-step.is-active .hub-step-idx {
  background: #f59e0b;
  color: #ffffff;
}
.hub-step.is-rejected .hub-step-idx {
  background: #dc2626;
  color: #ffffff;
}
.hub-step-body {
  min-width: 0;
  flex: 1;
}
.hub-step-code {
  display: block;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 11px;
  font-weight: 700;
  color: #0f766e;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.hub-step.is-idle .hub-step-code {
  color: #6b8486;
}
.hub-step-name {
  display: block;
  font-size: 13px;
  font-weight: 700;
  color: #132a2e;
  line-height: 1.3;
  margin-top: 1px;
}
.hub-step-meta {
  display: block;
  font-size: 11px;
  color: #597476;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.hub-step.is-active .hub-step-meta {
  color: #b45309;
  font-weight: 600;
}
.hub-step.is-rejected .hub-step-meta {
  color: #b91c1c;
  font-weight: 600;
}
.hub-task-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 9px;
}
.hub-capsule {
  padding: 8px 11px;
  border-radius: 12px;
  background: #f4faf8;
  border: 1px solid #d9ece8;
}
.hub-capsule.is-accent {
  background: linear-gradient(135deg, #e7faf4, #eff8ff);
  border-color: #93dbd0;
}
.hub-capsule span {
  display: block;
  font-size: 11px;
  color: #597476;
  line-height: 1.25;
}
.hub-capsule b {
  display: block;
  font-size: 13.5px;
  color: #132a2e;
  margin-top: 2px;
  overflow-wrap: anywhere;
}
.hub-capsule.is-accent b {
  color: #08776e;
}
.hub-constraints {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.hub-constraints .chip {
  font-size: 11.5px;
  padding: 2px 9px;
  background: #f3f9f8;
  border: 1px solid #d8ebe7;
}
.hub-filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
  padding: 6px 10px;
  border-radius: 10px;
  background: #eef9f6;
  border: 1px solid #cdebe4;
  font-size: 12px;
  color: #08776e;
}
.hub-bid-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 13px;
  margin-top: 8px;
  background: #f6faf9;
  border: 1px solid #e2eeec;
}
.hub-bid-card.winner {
  background: linear-gradient(120deg, #e9faf4, #f2fbff);
  border-color: #7cd0c3;
  box-shadow: 0 4px 12px #0d948812;
}
.hub-bid-left {
  display: flex;
  align-items: center;
  gap: 9px;
  flex: none;
  min-width: 128px;
}
.hub-bid-name {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.hub-bid-name b {
  font-size: 13.5px;
  color: #132a2e;
}
.hub-bid-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.hub-mini-tag {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: #ffffff;
  border: 1px solid #cfe6e2;
  color: #3f6266;
}
.hub-mini-tag.is-win {
  background: #0d9488;
  border-color: #0d9488;
  color: #ffffff;
  font-weight: 600;
}
.hub-bid-mid {
  flex: 1;
  min-width: 0;
}
.hub-bid-reply {
  font-size: 13px;
  color: #1c3a3f;
  line-height: 1.5;
  overflow-wrap: anywhere;
}
.hub-bid-reason {
  font-size: 11.5px;
  color: #617d80;
  margin-top: 3px;
}
.hub-bid-price {
  flex: none;
  text-align: right;
  font-weight: 700;
  font-size: 13.5px;
  color: #08776e;
  white-space: nowrap;
}
.hub-bid-price.is-decline {
  color: #8a9ea0;
  font-weight: 600;
}
.hub-hitl-box {
  margin-top: 9px;
  padding: 14px 15px;
  border-radius: 15px;
  background: linear-gradient(135deg, #fffdf4 0%, #f1fbf8 100%);
  border: 1.5px solid #59bfb3;
  box-shadow: 0 6px 18px #0d948814;
}
.hub-hitl-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}
.hub-hitl-badge {
  font-size: 12px;
  font-weight: 700;
  color: #9a3412;
  background: #ffedd5;
  border: 1px solid #fdba74;
  padding: 2px 10px;
  border-radius: 999px;
}
.hub-hitl-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 12px;
}
.hub-hitl-item {
  padding: 8px 10px;
  border-radius: 11px;
  background: #ffffff;
  border: 1px solid #d9ece8;
}
.hub-hitl-item span {
  display: block;
  font-size: 11.5px;
  color: #597476;
}
.hub-hitl-item b {
  display: block;
  font-size: 13.5px;
  color: #132a2e;
  margin-top: 2px;
}
.hub-hitl-item b.hub-pass {
  color: #059669;
}
.hub-hitl-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.hub-state-box {
  margin-top: 9px;
  padding: 12px 14px;
  border-radius: 13px;
  background: #f2faf8;
  border: 1px solid #cbe7e1;
}
.hub-state-box.is-warn {
  background: #fff6f5;
  border-color: #f3c4be;
}
.hub-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
  padding: 12px 18px;
  background: #fffefa;
  border: 1px solid var(--line);
  border-radius: 16px;
  box-shadow: 0 5px 18px #103e3506;
}
.hub-quick-links {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.hub-quick-links a {
  font-size: 13px;
  padding: 5px 11px;
  border-radius: 999px;
  background: #f2faf8;
  border: 1px solid #d2eae5;
  color: #0f5f59;
}
.hub-quick-links a:hover {
  background: #dff6ef;
  border-color: #7cd0c3;
}
.hub-footer-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
#protocol > div.hub-proto-wrap {
  display: block;
}
.hub-proto-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.hub-proto-cols {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 18px;
  margin-bottom: 12px;
}
.hub-proto-cols h3,
.hub-proto-stream h3 {
  grid-row: auto;
  margin: 0 0 8px;
  font-size: 14px;
  color: #08776e;
}
.hub-proto-wrap pre {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
}
@media (max-width: 1080px) {
  .hub-stepper {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 760px) {
  .hub-stepper,
  .hub-task-grid,
  .hub-hitl-grid,
  .hub-proto-cols {
    grid-template-columns: 1fr;
  }
  .hub-bid-card {
    flex-wrap: wrap;
  }
  .hub-bid-left {
    min-width: 0;
  }
}
`;
    document.head.append(style);
  }

  let cachedAgentCard = null;
  async function loadAgentCard() {
    if (!cachedAgentCard) {
      cachedAgentCard = await api("/.well-known/agent-card.json");
    }
    return cachedAgentCard;
  }

  async function copyJsonRpcBundle() {
    const card = await loadAgentCard().catch(() => null);
    const payload = {
      standard: "Open A2A Protocol (JSON-RPC 2.0)",
      agent_card: card,
      jsonrpc: rpc || {
        note: "当前会话尚未在浏览器侧发起 JSON-RPC 请求",
        endpoint: "/a2a",
        method: "message/send",
      },
      session_status: s?.status || "IDLE",
      session_id: s?.session_id || null,
      a2a_messages: s?.messages || [],
    };
    const text = JSON.stringify(payload, null, 2);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.append(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    notify("📋 已复制 A2A AgentCard + JSON-RPC 2.0 报文到剪贴板");
  }

  function backToCampus3D() {
    const to3 = $("#to3");
    if (to3 && !to3.disabled && !to3.classList.contains("active")) {
      to3.click();
    }
    const stage = $("#campus");
    if (stage) {
      stage.scrollIntoView({ behavior: "smooth", block: "start" });
    } else {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  const PERSONALITY_MAP = {
    scholar: "严谨学霸",
    social: "热心话痨",
    shy: "软萌社恐",
    default: "软萌陪伴",
  };

  window.tabHub = function (p) {
    ensureStyle();
    const live = s?.status === "CONTRACT_LOCKED";
    const pending = s?.status === "PENDING_CONFIRM";
    const rejected = s?.status === "REJECTED";
    const completed = s?.status === "COMPLETED";
    const arbitrated = s?.status === "ARBITRATED";
    const t = s?.task;
    const msgs = s?.messages || [];
    const lastBatch = s?.match?.rounds?.at(-1)?.batch || [];
    const offers = lastBatch.length
      ? msgs.filter((m) => m.intent === "PROPOSAL").slice(-lastBatch.length)
      : [];
    const filterMsgs = msgs.filter((m) => m.intent === "RULE_FILTER");
    const passedFilters = filterMsgs.filter((m) => m.payload?.privacy_ok).length;
    const selectMsg = msgs.find((m) => m.intent === "COUNTER_OR_SELECT");
    const review = msgs.find((m) => m.intent === "MUTUAL_REVIEW")?.payload;
    const winner = s?.match?.winner;
    const statusLabel = s
      ? {
          PENDING_CONFIRM: "等待你确认",
          COMPLETED: "履约完成",
          REJECTED: "已拒绝",
          ARBITRATED: "已仲裁",
          CONTRACT_LOCKED: "积分托管中",
        }[s.status] || s.status
      : "等待发起";

    const hasSession = Boolean(s && t);
    const stepStates = [
      {
        num: 1,
        code: "TASK_BROADCAST",
        name: "自然语言拆单",
        state: hasSession ? "done" : "active",
        meta: hasSession
          ? `${t.item} · ${t.reward_points}积分`
          : "等待输入互助需求",
      },
      {
        num: 2,
        code: "RULE_FILTER",
        name: "隐私与预算过滤",
        state: hasSession ? "done" : "idle",
        meta: hasSession
          ? `${passedFilters}/${filterMsgs.length} 项零泄露 PASS`
          : "前置核验隐私红线",
      },
      {
        num: 3,
        code: "PROPOSAL",
        name: "三方性格报价",
        state: hasSession ? "done" : "idle",
        meta: hasSession
          ? `${offers.length} 只豚豚实时回应`
          : "每轮最多问 3 位",
      },
      {
        num: 4,
        code: "COUNTER_OR_SELECT",
        name: "最优推荐",
        state: hasSession ? "done" : "idle",
        meta:
          hasSession && winner
            ? `${winner.tuntun_name} · ${(selectMsg?.payload?.score ?? winner.score).toFixed(1)}分`
            : "四维透明加权排序",
      },
      {
        num: 5,
        code: "OWNER_CONFIRM_REQUEST",
        name: "主人拍板锁单",
        state: !hasSession
          ? "idle"
          : pending
            ? "active"
            : rejected
              ? "rejected"
              : "done",
        meta: !hasSession
          ? "花钱/见面必须确认"
          : pending
            ? "待主人确认托管"
            : rejected
              ? "已拒绝 · 0分冻结"
              : live
                ? "已锁单 · 托管中"
                : completed
                  ? "已放款 · 互评完成"
                  : arbitrated
                    ? "已仲裁平账"
                    : statusLabel,
      },
    ];

    const stage = (n, title, html) =>
      `<div class="stage"><span class="num">${n}</span><h3>${title}</h3>${html}</div>`;

    const extraTaste = t?.constraints?.length > 3 ? t.constraints.slice(3) : [];
    const meetupZone = s?.pending_confirm?.meetup || (t ? t.dropoff_building + "公共区" : "");
    const confirmDeadline = s?.pending_confirm?.deadline || t?.deadline || "";
    const privacyPassAll = filterMsgs.length > 0 && passedFilters === filterMsgs.length;

    const taskCardHtml = t
      ? `<div class="hub-task-grid">
          <div class="hub-capsule"><span>🏷️ 互助物品</span><b>${esc(t.item)}${extraTaste.length ? "（" + esc(extraTaste.join("、")) + "）" : ""}</b></div>
          <div class="hub-capsule"><span>📍 取件点</span><b>${esc(t.pickup_hint)}</b></div>
          <div class="hub-capsule"><span>🏫 交接公共区</span><b>${esc(t.dropoff_building)}公共区</b></div>
          <div class="hub-capsule"><span>⏰ 截止时间</span><b>${esc(t.deadline)} 前</b></div>
          <div class="hub-capsule is-accent"><span>🪙 虚拟积分</span><b>${t.reward_points} 积分</b></div>
          <div class="hub-capsule"><span>📂 任务品类</span><b>${esc(t.category)}</b></div>
        </div>
        <div class="hub-constraints">${(t.constraints || [])
          .map((c) => chip("🛡️ " + esc(c)))
          .join("")}</div>`
      : "<p>豚豚会自动拆解物品、取件点、楼栋公共区、截止时间、虚拟积分与安全约束清单。</p>";

    const offersHtml = offers.length
      ? `<div class="hub-filter-bar">
          <span>🛡️ RULE_FILTER 前置核验：隐私 ${passedFilters}/${filterMsgs.length} PASS · 虚拟积分预算通过</span>
          <span>第 ${s.match.rounds.at(-1).round_num} 轮（每轮 ≤ 3 位）</span>
        </div>` +
        offers
          .map((m, i) => {
            const r = lastBatch.find((x) => x.student_id === m.from_agent);
            if (!r) return "";
            const isWin = s.helper_id === m.from_agent;
            const roleStyle = PERSONALITY_MAP[r.avatar] || "校园搭子";
            const rf = filterMsgs.findLast
              ? filterMsgs.findLast((x) => x.to_agent === m.from_agent)
              : filterMsgs.filter((x) => x.to_agent === m.from_agent).slice(-1)[0];
            const privacyOk = rf ? rf.payload?.privacy_ok : true;
            return `<div class="bid hub-bid-card ${isWin ? "winner" : ""}">
              <div class="hub-bid-left">
                ${portrait(r.avatar, 44)}
                <div class="hub-bid-name">
                  <b>${esc(r.tuntun_name)}</b>
                  <div class="hub-bid-tags">
                    <span class="hub-mini-tag">${esc(roleStyle)}</span>
                    <span class="hub-mini-tag">${r.score.toFixed(1)}分</span>
                    ${isWin ? '<span class="hub-mini-tag is-win">⭐ 推荐</span>' : ""}
                  </div>
                </div>
              </div>
              <div class="hub-bid-mid">
                <small class="hub-bid-reply">${esc(m.payload.reply)} ${btn("bid" + i, "🔊", "hear")}</small>
                <div class="hub-bid-reason">${esc(r.reason)} · ${privacyOk ? "🛡️ 隐私 PASS" : "待复核"}</div>
              </div>
              <b class="hub-bid-price ${r.accepted ? "" : "is-decline"}">${r.accepted ? m.payload.points + " 积分" : "婉拒"}</b>
            </div>`;
          })
          .join("")
      : "<p>每轮严格最多询问 3 位顺路同学，逐一核验隐私边界与空闲时段后再生成性格报价。</p>";

    const confirmHtml = pending
      ? `<div class="hub-hitl-box">
          <div class="hub-hitl-head">
            <span class="hub-hitl-badge">⚠️ 高危动作确认核对单 · Human-in-the-Loop</span>
            <span>推荐 <b>${esc(winner?.tuntun_name || "顺路搭档")}</b>　·　<a href="#12" class="accent">隐私已核验 ↗</a></span>
          </div>
          <div class="hub-hitl-grid">
            <div class="hub-hitl-item"><span>💰 需确认花钱金额</span><b>${t.reward_points} 虚拟积分（无真实支付）</b></div>
            <div class="hub-hitl-item"><span>📍 需确认交接地点</span><b>${esc(meetupZone)}</b></div>
            <div class="hub-hitl-item"><span>⏰ 需确认截止时间</span><b>${esc(confirmDeadline)} 前送达</b></div>
            <div class="hub-hitl-item"><span>🛡️ 隐私前置检查结果</span><b class="hub-pass">${privacyPassAll ? "PASS · 零泄露通过" : "已拦截复核"}（${passedFilters}/${filterMsgs.length}）</b></div>
          </div>
          <div class="hub-hitl-actions">
            ${btn("yes", "确认托管 " + t.reward_points + " 积分 →", "primary")}
            ${btn("no", "拒绝")}
          </div>
        </div>`
      : live
        ? `<div class="hub-state-box">
            <p>🔒 主人已确认拍板，担保池已冻结 <b>${t.reward_points} 积分</b>（订单 ${esc((s.order_id || "").slice(0, 8))}）。</p>
            <div class="flow" style="margin-top:8px">
              <a class="primary" href="#13">去 #13 担保结算与双向互评 →</a>
              <a href="#12">查看隐私审计 ↗</a>
            </div>
          </div>`
        : s?.diary
          ? `<div class="hub-state-box">
              <p>🎉 本单已履约放款并完成双向互评，复式总账守恒 Δ = 0.00。</p>
              <div class="flow" style="margin-top:8px">
                <a href="#13">查看结算分录 ↗</a>
                <a href="#14">查看信用更新 ↗</a>
                <a href="#16" class="accent">生成日记卡 →</a>
              </div>
            </div>`
          : rejected
            ? `<div class="hub-state-box is-warn">
                <p>已按主人指令拒绝本次托管（0 积分冻结）。可在左侧调整需求后重新发起 A2A 协商。</p>
              </div>`
            : arbitrated
              ? `<div class="hub-state-box">
                  <p>本单已完成担保仲裁结案，账目平账。 <a href="#13" class="accent">查看仲裁分录 ↗</a></p>
                </div>`
              : "<p>涉及花钱或公共区交接时强制暂停，展示高危动作核对单，经主人亲自确认后才托管积分，交接完成再放款。</p>";

    p.innerHTML = `<section class="hub-pro-banner" aria-label="开放 A2A 协议五步状态条">
      <div class="hub-pro-head">
        <div class="hub-pro-title">
          <span class="hub-s-badge">#11 · S·100</span>
          <strong>开放 A2A 互助协商五步状态条</strong>
          <span class="hub-proto-tag">Open A2A v0.2.5</span>
          <span class="hub-proto-tag">JSON-RPC 2.0</span>
          <span class="hub-proto-tag">${ai() ? "🧠 DeepSeek 1214 增强已开启" : "⚡ 本地确定性规则"}</span>
        </div>
        ${btn("backToCampusTop", "🎮 回到 3D 校园五幕主线", "on")}
      </div>
      <div class="hub-stepper">
        ${stepStates
          .map(
            (st) => `<div class="hub-step is-${st.state}">
              <span class="hub-step-idx">${st.state === "done" ? "✓" : st.state === "rejected" ? "×" : st.num}</span>
              <div class="hub-step-body">
                <span class="hub-step-code">${st.code}</span>
                <span class="hub-step-name">${st.name}</span>
                <span class="hub-step-meta">${esc(st.meta)}</span>
              </div>
            </div>`,
          )
          .join("")}
      </div>
    </section>
    <section id="growth" class="between"></section>
    <div class="grid hub">
      <section>
        <div class="between">
          <h2>和我的豚豚聊天</h2>
          ${chip("平时解闷 · 突发求助")}
        </div>
        <div id="chats" aria-live="polite"></div>
        <div class="flow shortcuts">${btn("casual", "闲聊 · 高数好难")}${btn("rain", "求助 · 雨天送伞")}</div>
        <div class="field">
          <textarea id="draft" maxlength="240" aria-label="互助需求">${esc(draft)}</textarea>
          <button class="mic" title="语音输入" id="mic"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5m-4 0h8"/></svg></button>
        </div>
        <div class="flow">${["🍜 带热干面", "📦 取快递", "📚 带笔记"].map((x, i) => btn("ex" + i, x)).join("")}</div>
        ${btn("send", live ? "发送闲聊 / 留空查看托管 →" : "发送给豚豚 →", "primary wide")}
        <small style="text-align:center;margin-top:10px">仅在你确认后冻结积分 · 无真实支付（1 积分 = 1 元参考值）· 请勿填写个人信息</small>
      </section>
      <section id="theatre">
        <div class="between" style="margin-bottom:18px">
          <div>
            <h2 style="margin:0">双豚 A2A 实时谈判剧场</h2>
            ${s ? `<small>Trace ID: ${esc(s.session_id.slice(0, 12))} · ${msgs.length} 条标准 A2A 消息</small>` : "<small>自然语言拆单 → 隐私过滤 → 三方报价 → 主人拍板</small>"}
          </div>
          ${chip(statusLabel, rejected ? "red" : "")}
        </div>
        ${stage(1, "拆解任务卡", taskCardHtml)}
        ${stage(2, '顺路豚豚报价　<a class="accent" href="#15">查看匹配 ↗</a>', offersHtml)}
        ${review ? `<p class="accent" style="margin:0 0 14px 40px">★ 双方互评已记录 · 发起人给出 ${review.requester_rating} 星 / 接单人给出 ${review.helper_rating} 星</p>` : ""}
        ${stage(3, "主人拍板", confirmHtml)}
      </section>
    </div>
    <div class="hub-footer-bar">
      <div class="hub-quick-links">
        <small style="margin-right:4px">联动模块：</small>
        <a href="#12">🛡️ #12 隐私守护</a>
        <a href="#13">💰 #13 担保结算</a>
        <a href="#14">🕸️ #14 信用图谱</a>
        <a href="#15">🧭 #15 顺路匹配</a>
        <a href="#16">📔 #16 豚豚日记</a>
      </div>
      <div class="hub-footer-actions">
        ${btn("copyRpc", "📋 复制 JSON-RPC 报文")}
        ${btn("backToCampus", "🎮 回到 3D 校园五幕主线", "on")}
      </div>
    </div>
    <details id="protocol">
      <summary>查看 A2A 协议报文（AgentCard + JSON-RPC 2.0）</summary>
      <div class="hub-proto-wrap"></div>
    </details>`;

    $("#draft").oninput = (e) => (draft = e.target.value);
    preset.forEach((x, i) =>
      click("ex" + i, () => ($("#draft").value = draft = x)),
    );
    click("mic", () => speak("draft"));
    bindChat(offers);
    click(
      "send",
      live
        ? () => ($("#draft").value.trim() ? talk($("#draft").value) : go(13))
        : () => talk($("#draft").value),
    );
    click("yes", () => transition("confirm", { approved: true }, 13));
    click("no", () => transition("confirm", { approved: false }, 11));
    click("copyRpc", copyJsonRpcBundle);
    click("backToCampus", backToCampus3D);
    click("backToCampusTop", backToCampus3D);

    $("#protocol").ontoggle = (e) => {
      if (e.target.open)
        run(async () => {
          const box = p.querySelector("#protocol .hub-proto-wrap");
          const card = await loadAgentCard();
          box.innerHTML = `<div class="hub-proto-toolbar">
            <small>遵循 Open A2A Protocol (Apache-2.0) · 8 必填字段 Schema（protocol_version / msg_id / trace_id / from_agent / to_agent / intent / payload / timestamp）</small>
            <div class="flow">${btn("copyRpcInner", "📋 复制 JSON-RPC 报文")}${btn("backToCampusInner", "🎮 回到 3D 校园五幕主线", "on")}</div>
          </div>
          <div class="hub-proto-cols">
            <div><h3>AgentCard · 服务发现</h3>${pre(card)}</div>
            <div><h3>JSON-RPC 2.0 · 请求与响应</h3>${pre(rpc || "本页尚未发起协商")}</div>
          </div>
          <div class="hub-proto-stream">
            <h3>A2A 协商消息流水（${msgs.length} 条）</h3>
            ${pre(msgs)}
          </div>`;
          click("copyRpcInner", copyJsonRpcBundle);
          click("backToCampusInner", backToCampus3D);
        });
    };
  };
})();
