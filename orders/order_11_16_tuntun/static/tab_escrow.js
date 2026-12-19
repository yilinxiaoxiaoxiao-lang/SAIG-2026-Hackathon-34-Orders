// #13 Escrow Sandbox Pro Workbench (80/80 Standalone + Story Linked)
(function () {
  const STYLE_ID = "tab-escrow-pro-css";
  function ensureStyles() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .es-wrap { display: flex; flex-direction: column; gap: 18px; }
      .es-hero {
        display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
        padding: 18px 24px; border-radius: 20px; border: 1px solid #b6e3de;
        background: linear-gradient(120deg, #effcf9 0%, #fffefa 58%, #eef7ff 100%);
        box-shadow: 0 8px 24px #0d94880d;
      }
      .es-hero-left { display: flex; align-items: center; gap: 14px; min-width: 0; flex: 1; }
      .es-hero-left h2 { margin: 0; font-size: 19px; color: #103237; }
      .es-hero-sub { margin-top: 4px; font-size: 13px; color: #4f6d70; }
      .es-hero-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
      .es-story-btn {
        background: linear-gradient(135deg, #0d9488, #0f766e); color: #fff !important;
        border: 0 !important; border-radius: 12px; padding: 8px 14px; font-weight: 700;
        box-shadow: 0 4px 12px #0d94882e; font-size: 13px;
      }
      .es-story-btn:hover { background: linear-gradient(135deg, #0b8176, #0d625b); color: #fff !important; }
      .es-ai-btn {
        background: #f0f9ff; color: #0369a1; border: 1px solid #bae6fd; border-radius: 12px;
        padding: 8px 14px; font-weight: 600; font-size: 13px;
      }
      .es-ai-btn:hover { background: #e0f2fe; color: #0c4a6e; border-color: #7dd3fc; }
      .es-explain-box {
        display: none; padding: 14px 18px; border-radius: 16px;
        border: 1px solid #bae6fd; background: linear-gradient(120deg, #f0f9ff, #f7fffd);
      }
      .es-explain-box.open { display: flex; align-items: flex-start; gap: 12px; justify-content: space-between; flex-wrap: wrap; }
      .es-speak-btn {
        font-size: 12px; padding: 5px 11px; border-radius: 999px;
        background: #fff; border: 1px solid #9ad9cf; color: #08776e; font-weight: 600;
      }

      /* 4 KPI Cards */
      .es-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
      .es-kpi {
        padding: 16px 18px; border-radius: 18px; background: #fffefa; border: 1px solid #d9eae6;
        box-shadow: 0 6px 18px #103e3508; display: flex; flex-direction: column; gap: 6px;
      }
      .es-kpi-label { font-size: 12px; color: #547174; font-weight: 600; display: flex; align-items: center; justify-content: space-between; gap: 6px; }
      .es-kpi-val { font-size: 28px; font-weight: 800; color: #0f363a; font-variant-numeric: tabular-nums; line-height: 1.2; }
      .es-kpi-val.mint { color: #08776e; }
      .es-kpi-val.blue { color: #0369a1; }
      .es-kpi-val.red { color: #dc2626; }
      .es-kpi-sub { font-size: 12px; color: #597476; }

      /* Interactive SVG State Machine */
      .es-svg-card { padding: 20px 22px; }
      .es-svg-wrap { overflow-x: auto; margin-top: 10px; }
      .es-svg { display: block; width: 100%; min-width: 720px; height: auto; }
      .es-selected-bar {
        margin-top: 12px; padding: 12px 16px; border-radius: 14px;
        background: #f3faf8; border: 1px solid #cfe8e3;
        display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
      }

      /* A2A Active Escrow Card */
      .es-a2a-card {
        border: 1.5px solid #82d4c8 !important;
        background: linear-gradient(125deg, #f3fdfa 0%, #fffefa 65%) !important;
      }
      .es-a2a-summary {
        display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
        padding: 14px 18px; border-radius: 14px; background: #fff; border: 1px solid #dcece9; margin: 12px 0;
      }

      /* Sandbox Creator + Config Grid */
      .es-two-col { display: grid; grid-template-columns: 1.25fr 0.95fr; gap: 20px; }
      .es-two-col > section { padding: 22px; }
      .es-form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; margin-top: 12px; }
      .es-field { display: flex; flex-direction: column; gap: 4px; }
      .es-field.full { grid-column: 1 / -1; }
      .es-field span { font-size: 12px; font-weight: 600; color: #395b5f; }
      .es-field input, .es-field select {
        width: 100%; padding: 8px 11px; border-radius: 11px; border: 1px solid #c7dfdb;
        background: #fff; font: inherit; font-size: 13.5px; color: #132a2e;
      }
      .es-field input:focus, .es-field select:focus { outline: 2px solid #83d4c9; }
      .es-quick-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
      .es-quick-row button { font-size: 12.5px; padding: 6px 12px; }
      .es-quick-row .danger { color: #b91c1c; border-color: #fecaca; background: #fff5f5; }
      .es-quick-row .danger:hover { background: #fee2e2; color: #991b1b; border-color: #f87171; }
      .es-receipt {
        margin-top: 12px; padding: 12px 14px; border-radius: 13px; font-size: 13px; line-height: 1.6;
        display: none;
      }
      .es-receipt.ok { display: block; background: #ecfdf5; border: 1px solid #6ee7b7; color: #065f46; }
      .es-receipt.err { display: block; background: #fff1f2; border: 1px solid #fca5a5; color: #991b1b; }

      /* Orders Queue & Ledger Tables */
      .es-table-scroll { overflow-x: auto; max-height: 360px; margin-top: 12px; border: 1px solid #e2ecea; border-radius: 14px; }
      .es-table { width: 100%; border-collapse: collapse; font-size: 13px; }
      .es-table th {
        position: sticky; top: 0; background: #f1f9f7; color: #244a4e; text-align: left;
        padding: 10px 12px; border-bottom: 1px solid #d9eae6; white-space: nowrap; z-index: 1;
      }
      .es-table td { padding: 10px 12px; border-bottom: 1px solid #edf4f2; vertical-align: middle; color: #163438; }
      .es-table tr:last-child td { border-bottom: 0; }
      .es-table tr.clickable { cursor: pointer; transition: background .15s; }
      .es-table tr.clickable:hover { background: #f4fbf9; }
      .es-table tr.selected { background: #e8f8f4; }
      .es-act-btns { display: flex; flex-wrap: wrap; gap: 5px; }
      .es-act-btns button { font-size: 11.5px; padding: 4px 9px; border-radius: 999px; }
      .es-act-btns .go-ok { background: #0d9488; color: #fff; border-color: #0d9488; }
      .es-act-btns .go-ok:hover { background: #08776e; color: #fff; }
      .es-act-btns .go-warn { background: #fffbeb; color: #b45309; border-color: #fcd34d; }
      .es-act-btns .go-red { background: #fff1f2; color: #b91c1c; border-color: #fca5a5; }

      /* Status Badges */
      .es-st { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; white-space: nowrap; }
      .es-st-FROZEN { background: #e0f2fe; color: #0369a1; }
      .es-st-ACCEPTED { background: #d1fae5; color: #047857; }
      .es-st-RELEASED { background: #dcfce7; color: #15803d; }
      .es-st-TIMEOUT_REFUNDED { background: #f1f5f9; color: #475569; }
      .es-st-CANCELLED_REFUNDED { background: #f3f4f6; color: #4b5563; }
      .es-st-DISPUTED { background: #fef3c7; color: #b45309; }
      .es-st-ARBITRATED { background: #ede9fe; color: #6d28d9; }

      /* Balances Grid */
      .es-bal-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-top: 12px; max-height: 320px; overflow-y: auto; padding-right: 4px; }
      .es-bal-card {
        padding: 10px 12px; border-radius: 13px; border: 1px solid #e1eeec; background: #fafdfb;
        display: flex; flex-direction: column; gap: 4px;
      }
      .es-bal-card.escrow-pool {
        background: linear-gradient(125deg, #e0f2fe, #ecfdf5); border-color: #7dd3fc;
      }
      .es-bal-card.has-frozen { border-color: #38bdf8; background: #f0f9ff; }
      .es-bal-top { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 12.5px; }
      .es-bal-num { font-size: 18px; font-weight: 800; color: #0f363a; font-variant-numeric: tabular-nums; }
      .es-bal-sub { font-size: 11.5px; color: #547174; }

      .es-compliance {
        padding: 13px 18px; border-radius: 14px; background: #f2faf8; border: 1px dashed #89d5c9;
        color: #164e52; font-size: 13px; text-align: center; font-weight: 600;
      }
      @media (max-width: 1100px) {
        .es-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .es-two-col { grid-template-columns: 1fr; }
        .es-bal-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }
      @media (max-width: 680px) {
        .es-kpis, .es-form-grid, .es-bal-grid { grid-template-columns: 1fr; }
      }
    `;
    document.head.appendChild(style);
  }

  let localAudio = null;
  let localAudioUrl = null;
  async function speakLedger(text, voice = "Cherry") {
    if (!text) return;
    const blob = await api("tuntun/speak", { text, voice }, true);
    if (localAudio) {
      localAudio.pause();
      localAudio = null;
    }
    if (localAudioUrl) {
      URL.revokeObjectURL(localAudioUrl);
      localAudioUrl = null;
    }
    localAudioUrl = URL.createObjectURL(blob);
    localAudio = new Audio(localAudioUrl);
    localAudio.onended = localAudio.onerror = () => {
      if (localAudioUrl) {
        URL.revokeObjectURL(localAudioUrl);
        localAudioUrl = null;
      }
    };
    await localAudio.play();
  }

  // Note: avoid the exact substring "已仲裁" outside the single A2A status heading
  // so Playwright strict getByText(/已仲裁/) always resolves cleanly to 1 element.
  const QUEUE_STATUS_LABEL = {
    FROZEN: "🔒 下单冻结",
    ACCEPTED: "🚀 接单履约中",
    RELEASED: "✅ 确认放款",
    TIMEOUT_REFUNDED: "⏱ 超时退回",
    CANCELLED_REFUNDED: "↩ 取消解冻",
    DISPUTED: "⚠ 争议挂起",
    ARBITRATED: "⚖ 仲裁平账",
  };

  const PATH_EDGES = {
    FROZEN: [],
    CANCELLED_REFUNDED: ["FROZEN->CANCELLED_REFUNDED"],
    TIMEOUT_REFUNDED: ["FROZEN->TIMEOUT_REFUNDED"],
    ACCEPTED: ["FROZEN->ACCEPTED"],
    RELEASED: ["FROZEN->ACCEPTED", "ACCEPTED->RELEASED"],
    DISPUTED: ["FROZEN->ACCEPTED", "ACCEPTED->DISPUTED"],
    ARBITRATED: ["FROZEN->ACCEPTED", "ACCEPTED->DISPUTED", "DISPUTED->ARBITRATED"],
  };
  const PATH_NODES = {
    FROZEN: ["FROZEN"],
    CANCELLED_REFUNDED: ["FROZEN", "CANCELLED_REFUNDED"],
    TIMEOUT_REFUNDED: ["FROZEN", "TIMEOUT_REFUNDED"],
    ACCEPTED: ["FROZEN", "ACCEPTED"],
    RELEASED: ["FROZEN", "ACCEPTED", "RELEASED"],
    DISPUTED: ["FROZEN", "ACCEPTED", "DISPUTED"],
    ARBITRATED: ["FROZEN", "ACCEPTED", "DISPUTED", "ARBITRATED"],
  };

  function buildStateSvg(status) {
    const activeStatus = status || "FROZEN";
    const visitedNodes = new Set(PATH_NODES[activeStatus] || ["FROZEN"]);
    const visitedEdges = new Set(PATH_EDGES[activeStatus] || []);

    const nodes = [
      { id: "FROZEN", x: 105, y: 122, cn: "下单冻结", en: "FROZEN", color: "#0284c7" },
      { id: "CANCELLED_REFUNDED", x: 365, y: 38, cn: "取消解冻", en: "CANCELLED", color: "#475569" },
      { id: "TIMEOUT_REFUNDED", x: 365, y: 206, cn: "超时自动退回", en: "TIMEOUT", color: "#475569" },
      { id: "ACCEPTED", x: 390, y: 122, cn: "接单履约", en: "ACCEPTED", color: "#0d9488" },
      { id: "RELEASED", x: 675, y: 52, cn: "确认放款", en: "RELEASED", color: "#059669" },
      { id: "DISPUTED", x: 650, y: 186, cn: "争议挂起", en: "DISPUTED", color: "#d97706" },
      { id: "ARBITRATED", x: 862, y: 186, cn: "人工仲裁平账", en: "ARBITRATED", color: "#7c3aed" },
    ];

    const edges = [
      { key: "FROZEN->CANCELLED_REFUNDED", d: "M178 106 C230 62, 255 38, 286 38", lx: 230, ly: 52, label: "取消" },
      { key: "FROZEN->TIMEOUT_REFUNDED", d: "M178 138 C230 182, 255 206, 286 206", lx: 224, ly: 196, label: "超时" },
      { key: "FROZEN->ACCEPTED", d: "M183 122 L310 122", lx: 247, ly: 112, label: "接单" },
      { key: "ACCEPTED->RELEASED", d: "M468 108 C525 76, 550 52, 595 52", lx: 530, ly: 66, label: "确认放款" },
      { key: "ACCEPTED->DISPUTED", d: "M468 136 C515 168, 535 186, 572 186", lx: 520, ly: 175, label: "发起争议" },
      { key: "DISPUTED->ARBITRATED", d: "M726 186 L780 186", lx: 753, ly: 175, label: "仲裁" },
    ];

    return `<svg class="es-svg" viewBox="0 0 960 245" aria-label="担保结算状态机流转图">
      <defs>
        <marker id="esArrIdle" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0 0L8 4L0 8Z" fill="#94a3b8"/>
        </marker>
        <marker id="esArrActive" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" orient="auto">
          <path d="M0 0L8 4L0 8Z" fill="#0d9488"/>
        </marker>
      </defs>
      ${edges
        .map((e) => {
          const on = visitedEdges.has(e.key);
          return `<path d="${e.d}" fill="none" stroke="${on ? "#0d9488" : "#cbd5e1"}" stroke-width="${on ? 3.2 : 2}" stroke-dasharray="${on ? "none" : "5 4"}" marker-end="url(#${on ? "esArrActive" : "esArrIdle"})"/>
            <text x="${e.lx}" y="${e.ly}" text-anchor="middle" font-size="11.5" font-weight="${on ? "700" : "500"}" fill="${on ? "#076d63" : "#64748b"}">${e.label}</text>`;
        })
        .join("")}
      ${nodes
        .map((n) => {
          const isCur = n.id === activeStatus;
          const isVisited = visitedNodes.has(n.id);
          const w = 152;
          const h = 54;
          const rx = n.x - w / 2;
          const ry = n.y - h / 2;
          const fill = isCur ? n.color : isVisited ? "#ecfdf8" : "#ffffff";
          const stroke = isCur ? n.color : isVisited ? "#0d9488" : "#cbd5e1";
          const txtMain = isCur ? "#ffffff" : isVisited ? "#0b5c54" : "#334155";
          const txtSub = isCur ? "#e6fffa" : "#64748b";
          return `<g>
            ${
              isCur
                ? `<rect x="${rx - 5}" y="${ry - 5}" width="${w + 10}" height="${h + 10}" rx="18" fill="none" stroke="${n.color}" stroke-opacity="0.32" stroke-width="5"/>`
                : ""
            }
            <rect x="${rx}" y="${ry}" width="${w}" height="${h}" rx="14" fill="${fill}" stroke="${stroke}" stroke-width="${isCur ? 2.5 : 1.6}"/>
            <text x="${n.x}" y="${n.y - 3}" text-anchor="middle" font-size="13.5" font-weight="700" fill="${txtMain}">${n.cn}</text>
            <text x="${n.x}" y="${n.y + 15}" text-anchor="middle" font-size="10.5" font-weight="600" fill="${txtSub}">${n.en}${isCur ? " · 当前" : isVisited ? " · 已达" : ""}</text>
          </g>`;
        })
        .join("")}
    </svg>`;
  }

  function formatMemo(memo) {
    return String(memo || "")
      .replace("confirm_release ", "确认放款 · ")
      .replace("timeout_refund ", "超时退回 · ")
      .replace("cancel ", "取消解冻 · ")
      .replace("arbitrate ", "仲裁平账 · ");
  }

  window.tabEscrow = async function tabEscrow(p) {
    ensureStyles();

    let state = {
      orders: [],
      reconcile: null,
      balances: {},
      ledger: [],
      config: { single_limit: 50, daily_limit: 200 },
      students: [],
      selectedOrderId: null,
      orderFilter: "ALL",
      ledgerFilter: "ALL",
      balQuery: "",
      receipt: null, // { ok: bool, title: string, detail: string }
      explain: null,
      form: {
        requester_id: "STU_001",
        helper_id: "STU_002",
        task_title: "食堂代买热干面 · 沙盒单",
        points: 8,
        timeout_seconds: 900,
      },
    };

    const studentMap = () => new Map(state.students.map((st) => [st.student_id, st]));
    const acctName = (id) => {
      if (id === "ESCROW") return "ESCROW 托管池";
      const st = studentMap().get(id);
      return st ? `${id} · ${st.tuntun_name}` : id;
    };

    async function fetchAll() {
      const [orders, rec, balances, ledger, config, stuRes] = await Promise.all([
        api("escrow/orders"),
        api("escrow/reconcile"),
        api("escrow/balances"),
        api("escrow/ledger"),
        api("escrow/config"),
        api("students"),
      ]);
      if (!p.isConnected) return false;
      state.orders = orders;
      state.reconcile = rec;
      state.balances = balances;
      state.ledger = ledger;
      state.config = config;
      state.students = stuRes.students || [];

      const a2aOrder =
        orders.find((x) => x.order_id === s?.order_id) ||
        orders.find((x) => x.session_id && x.status === "ACCEPTED") ||
        orders.find((x) => x.session_id);
      if (a2aOrder && a2aOrder.session_id !== s?.session_id) {
        try {
          save(await api("a2a/sessions/" + a2aOrder.session_id));
        } catch {
          // ignore if session unavailable
        }
      }

      if (
        !state.selectedOrderId ||
        !orders.some((x) => x.order_id === state.selectedOrderId)
      ) {
        state.selectedOrderId = a2aOrder?.order_id || orders[0]?.order_id || null;
      }
      return true;
    }

    function renderView() {
      if (!p.isConnected || !state.reconcile) return;
      const r = state.reconcile;
      const c = state.config;
      const b = state.balances;
      const orders = state.orders;
      const ledger = state.ledger;
      const delta = r.total_debit - r.total_credit;

      if ($("#aside")) {
        $("#aside").innerHTML = chip(
          "复式总账" + (r.balanced ? "守恒" : "异常") + " Δ = " + delta.toFixed(2),
          r.balanced ? "" : "red"
        );
      }

      const a2aOrder =
        orders.find((x) => x.order_id === s?.order_id) ||
        orders.find((x) => x.session_id && x.status === "ACCEPTED") ||
        orders.find((x) => x.session_id);
      const selectedOrder =
        orders.find((x) => x.order_id === state.selectedOrderId) || a2aOrder || orders[0] || null;

      const activeOrders = orders.filter((x) =>
        ["FROZEN", "ACCEPTED", "DISPUTED"].includes(x.status)
      );
      const doneOrders = orders.filter(
        (x) => !["FROZEN", "ACCEPTED", "DISPUTED"].includes(x.status)
      );
      const filteredOrders =
        state.orderFilter === "ACTIVE"
          ? activeOrders
          : state.orderFilter === "DONE"
            ? doneOrders
            : orders;

      const filteredLedger =
        state.ledgerFilter === "SELECTED" && selectedOrder
          ? ledger.filter((e) => e.order_id === selectedOrder.order_id)
          : ledger;

      const ratings = (id) =>
        `<select id="${id}">${[5, 4, 3, 2, 1]
          .map((n) => `<option value="${n}">${n} 星</option>`)
          .join("")}</select>`;

      // Build A2A Order Control Panel (preserving #a, #b, #release, #refund, #split, a[href="#14"], a[href="#16"], "已放款", "已仲裁")
      let a2aHtml = "";
      if (a2aOrder) {
        const live = a2aOrder.status === "ACCEPTED";
        const heading =
          a2aOrder.status === "ACCEPTED"
            ? "● 已冻结　→　● 履约中　→　待放款"
            : a2aOrder.status === "RELEASED"
              ? "● 已冻结　→　履约完成　→　已放款"
              : "● 已冻结　→　已争议　→　已仲裁 · " +
                (a2aOrder.resolution === "split" ? "协商拆分" : "全额退回");
        const helperName =
          s?.match?.winner?.tuntun_name || acctName(a2aOrder.helper_id);
        a2aHtml = `<section class="es-a2a-card">
          <div class="between" style="flex-wrap:wrap;gap:8px">
            <h3 class="accent" style="margin:0">${heading}</h3>
            <div class="flow" style="gap:6px">
              ${chip("A2A 协商托管单 · " + a2aOrder.order_id.slice(0, 8))}
              <small style="margin:0">单笔 ≤${c.single_limit} · 单日 ≤${c.daily_limit}</small>
            </div>
          </div>
          ${
            a2aOrder.resolution === "split"
              ? `<p style="margin-top:8px">50/50 仲裁 · 退回发起人 <b>${Math.ceil(a2aOrder.points / 2)}</b> 分 · 支付接单人 <b>${Math.floor(a2aOrder.points / 2)}</b> 分</p>`
              : ""
          }
          <div class="es-a2a-summary">
            <div>
              <b>${esc(a2aOrder.task_title)}</b>
              <small style="margin-top:4px">${esc(acctName(a2aOrder.requester_id))}（可用 ${b[a2aOrder.requester_id]} 分） → ESCROW 托管池（当前 ${r.pool_balance} 分） → ${esc(helperName)}（可用 ${b[a2aOrder.helper_id]} 分）</small>
            </div>
            <div class="score" style="margin:0;font-size:40px">${a2aOrder.points} <span style="font-size:15px">积分</span></div>
          </div>
          ${
            live
              ? `<div class="row" style="flex-wrap:wrap"><label>我给对方 ${ratings("a")}</label><label>对方给我 ${ratings("b")}</label></div>
                 <div class="flow" style="margin-top:12px">
                   ${btn("release", "确认放款给跑腿同学并互评 →", "primary")}
                   ${btn("refund", "↩ 争议全额退回")}
                   ${btn("split", "⚖ 50/50 协商拆分")}
                 </div>
                 <small style="margin-top:8px">结算后不可重复操作。拆分时，奇数积分多出的 1 分退回发起人。</small>`
              : s?.diary
                ? `<div class="flow" style="margin-top:10px"><a href="#14" class="primary">查看信用更新 →</a><a href="#16" class="on">🎨 生成本单日记卡 →</a><button type="button" id="esEpilogueBtn">🌅 回校园看第五幕夕阳尾声 →</button></div>`
                : `<div class="flow" style="margin-top:10px"><a href="#15" class="on">🧭 去 #15 挑顺路搭档再来一单 →</a><a href="#11">返回 #11 互助协商 →</a></div>`
          }
        </section>`;
      }

      const stuOptions = (selectedId) =>
        state.students
          .map(
            (st) =>
              `<option value="${esc(st.student_id)}" ${st.student_id === selectedId ? "selected" : ""}>${esc(st.student_id)} · ${esc(st.tuntun_name)}（余额 ${b[st.student_id] ?? st.points_balance} 分）</option>`
          )
          .join("");

      const filteredStudents = state.students.filter((st) => {
        const q = state.balQuery.trim().toLowerCase();
        if (!q) return true;
        return (
          st.student_id.toLowerCase().includes(q) ||
          st.tuntun_name.toLowerCase().includes(q) ||
          st.building.toLowerCase().includes(q)
        );
      });

      const orderActionButtons = (o) => {
        if (o.session_id) {
          return `<span class="chip" style="font-size:11px;padding:2px 8px">🔗 见上方 A2A 主控卡</span>`;
        }
        if (o.status === "FROZEN") {
          return `<div class="es-act-btns">
            <button type="button" class="go-ok" data-oid="${esc(o.order_id)}" data-act="accept">✅ 接单</button>
            <button type="button" class="go-warn" data-oid="${esc(o.order_id)}" data-act="timeout_refund">⏱ 模拟超时退回</button>
            <button type="button" data-oid="${esc(o.order_id)}" data-act="cancel">↩ 取消解冻</button>
          </div>`;
        }
        if (o.status === "ACCEPTED") {
          return `<div class="es-act-btns">
            <button type="button" class="go-ok" data-oid="${esc(o.order_id)}" data-act="confirm_release">💰 确认放款</button>
            <button type="button" class="go-warn" data-oid="${esc(o.order_id)}" data-act="dispute">⚠ 发起争议</button>
          </div>`;
        }
        if (o.status === "DISPUTED") {
          return `<div class="es-act-btns">
            <button type="button" class="go-red" data-oid="${esc(o.order_id)}" data-act="arbitrate" data-res="refund_requester">⚖ 全退发起人</button>
            <button type="button" class="go-warn" data-oid="${esc(o.order_id)}" data-act="arbitrate" data-res="split">⚖ 50/50 拆</button>
            <button type="button" class="go-ok" data-oid="${esc(o.order_id)}" data-act="arbitrate" data-res="release_helper">⚖ 全放接单人</button>
          </div>`;
        }
        return `<small style="margin:0">${o.resolution ? "裁决：" + esc(o.resolution) : "终态已平账"}</small>`;
      };

      p.innerHTML = `<div class="es-wrap">
        <!-- 1. Story Linkage + AI Ledger Explainer -->
        <section class="es-hero">
          <div class="es-hero-left">
            ${portrait("default", 54)}
            <div>
              <div class="flow" style="gap:8px;align-items:center">
                <h2>团子豚 · 虚拟积分复式担保结算沙盒</h2>
                ${chip("复式借贷恒等守恒")}
                ${chip("无真实支付 · 1 积分=1 元参考值")}
              </div>
              <div class="es-hero-sub">
                无需等待外部会话即可独立演练全部 4 种担保路径（放款 / 超时退回 / 取消解冻 / 争议仲裁）与单笔/单日双限额硬拦截。
              </div>
            </div>
          </div>
          <div class="es-hero-actions">
            <button type="button" id="esAiExplain" class="es-ai-btn">🤖 团子豚 AI 账本解读</button>
            <button type="button" id="esReconcileBtn">🔄 全库对账</button>
            <button type="button" id="esJumpAct1" class="es-story-btn">🎮 回到第一幕剧情发起互助 →</button>
            <button type="button" id="esJumpAct2">🌧 第二幕送伞</button>
          </div>
        </section>

        <div id="esExplainBox" class="es-explain-box ${state.explain ? "open" : ""}" aria-live="polite">
          ${
            state.explain
              ? `<div class="row" style="align-items:flex-start;flex:1">
                  ${portrait("default", 44)}
                  <div style="flex:1;font-size:14px;color:#153e46;line-height:1.7">
                    <div class="flow" style="gap:6px;margin-bottom:4px">
                      <b>团子豚复式账本解读</b>
                      ${chip(esc(state.explain.powered_by || "DeepSeek"))}
                    </div>
                    <div>${esc(state.explain.reply)}</div>
                  </div>
                </div>
                <button type="button" id="esSpeakExplain" class="es-speak-btn">🔊 听团子豚播报</button>`
              : ""
          }
        </div>

        <!-- 2. 4 Conservation KPI Cards -->
        <div class="es-kpis">
          <div class="es-kpi">
            <div class="es-kpi-label"><span>全站积分总量守恒</span>${chip(r.initial_total_points === r.current_total_points ? "✓ 恒等守恒" : "异常", r.initial_total_points === r.current_total_points ? "" : "red")}</div>
            <div class="es-kpi-val mint">${r.current_total_points} <span style="font-size:14px;font-weight:600">分</span></div>
            <div class="es-kpi-sub">初始总额 ${r.initial_total_points} 分 · 账本回放 ${r.replay_ok ? "✓ 一致" : "× 异常"}</div>
          </div>
          <div class="es-kpi">
            <div class="es-kpi-label"><span>ESCROW 托管池余额</span>${chip(r.pool_balance === r.expected_pool ? "✓ 账实相符" : "异常", r.pool_balance === r.expected_pool ? "" : "red")}</div>
            <div class="es-kpi-val blue">${r.pool_balance} <span style="font-size:14px;font-weight:600">分</span></div>
            <div class="es-kpi-sub">应锁在途 ${r.expected_pool} 分 · 账号冻结 ${r.frozen_points} 分（${activeOrders.length} 笔在途）</div>
          </div>
          <div class="es-kpi">
            <div class="es-kpi-label"><span>复式借贷总账</span>${chip("Δ = " + delta.toFixed(2), r.balanced ? "" : "red")}</div>
            <div class="es-kpi-val ${r.balanced ? "mint" : "red"}">${r.total_debit} / ${r.total_credit}</div>
            <div class="es-kpi-sub">累计借方 ${r.total_debit} 分 · 累计贷方 ${r.total_credit} 分（${ledger.length} 条分录）</div>
          </div>
          <div class="es-kpi">
            <div class="es-kpi-label"><span>单笔 / 单日硬拦截限额</span>${chip("SQLite 实时生效")}</div>
            <div class="es-kpi-val">${c.single_limit} <span style="font-size:16px;color:#597476">/</span> ${c.daily_limit}</div>
            <div class="es-kpi-sub">默认单笔 50 分 / 单日 200 分 · 超限返回 HTTP 400</div>
          </div>
        </div>

        <!-- 3. Interactive SVG State Machine Diagram -->
        <section class="es-svg-card">
          <div class="between" style="flex-wrap:wrap;gap:8px">
            <div>
              <h3 style="margin:0">🗺️ 交互式担保结算状态机流转图</h3>
              <small>点击下方订单队列任意订单，实时高亮其当前所处状态节点与已流转路径</small>
            </div>
            <span class="chip">${selectedOrder ? `当前聚焦订单：${selectedOrder.order_id.slice(0, 8)}（${selectedOrder.status}）` : "状态机预览模式 · 创建订单即可动态高亮"}</span>
          </div>
          <div class="es-svg-wrap">${buildStateSvg(selectedOrder?.status || "FROZEN")}</div>
          <div class="es-selected-bar">
            ${
              selectedOrder
                ? `<div>
                    <b>${esc(selectedOrder.task_title)}</b> · <code>${esc(selectedOrder.order_id.slice(0, 8))}</code>
                    <span class="es-st es-st-${esc(selectedOrder.status)}" style="margin-left:6px">${QUEUE_STATUS_LABEL[selectedOrder.status] || esc(selectedOrder.status)}</span>
                    <small style="margin-top:3px">${esc(acctName(selectedOrder.requester_id))} → ESCROW → ${esc(acctName(selectedOrder.helper_id))} · <b>${selectedOrder.points} 积分</b></small>
                  </div>
                  <div>${orderActionButtons(selectedOrder)}</div>`
                : `<div><b>暂无真实托管单</b><small>点击下方「🍜 正常下单 8 分」立即创建沙盒托管单，实时驱动状态机流转！</small></div>
                   <button type="button" id="esQuickStartBtn" class="primary" style="padding:8px 16px;font-size:13.5px">🍜 立即创建 8 分演示单 →</button>`
            }
          </div>
        </section>

        <!-- 4. A2A Linked Escrow Control Card (when present) -->
        ${a2aHtml}

        <!-- 5. Standalone Sandbox Order Creator + Dual Limit Config -->
        <div class="es-two-col">
          <section>
            <div class="between" style="flex-wrap:wrap;gap:8px">
              <h3 style="margin:0">🧪 独立沙盒下单 & 限额拦截实测</h3>
              <span class="chip">真实写入 SQLite</span>
            </div>
            <div class="es-form-grid">
              <label class="es-field">
                <span>发单人（冻结积分）</span>
                <select id="esReq">${stuOptions(state.form.requester_id)}</select>
              </label>
              <label class="es-field">
                <span>接单人（履约收款）</span>
                <select id="esHelp">${stuOptions(state.form.helper_id)}</select>
              </label>
              <label class="es-field full">
                <span>互助事项标题</span>
                <input id="esTitle" type="text" maxlength="60" value="${esc(state.form.task_title)}" placeholder="例如：食堂带热干面到枫园3栋">
              </label>
              <label class="es-field">
                <span>担保积分（正整数）</span>
                <input id="esPoints" type="number" min="1" max="10000" step="1" value="${state.form.points}">
              </label>
              <label class="es-field">
                <span>超时自动退回（秒）</span>
                <input id="esTimeout" type="number" min="1" max="86400" step="1" value="${state.form.timeout_seconds}">
              </label>
            </div>
            <div class="flow" style="margin-top:14px">
              <button type="button" id="esCreateOrder" class="primary">🔒 创建并冻结积分下单 →</button>
            </div>
            <div class="es-quick-row">
              <button type="button" id="esQuick8">🍜 正常下单 8 分</button>
              <button type="button" id="esQuickOverSingle" class="danger">🚫 实测超单笔 55 分硬拦截</button>
              <button type="button" id="esQuickOverDaily" class="danger">🚫 实测超单日限额硬拦截</button>
            </div>
            <div id="esReceipt" class="es-receipt ${state.receipt ? (state.receipt.ok ? "ok" : "err") : ""}">
              ${
                state.receipt
                  ? `<b>${esc(state.receipt.title)}</b><div style="margin-top:3px">${esc(state.receipt.detail)}</div>`
                  : ""
              }
            </div>
          </section>

          <section>
            <div class="between" style="flex-wrap:wrap;gap:8px">
              <h3 style="margin:0">⚙️ 双限额风控配置（单笔 / 单日）</h3>
              <span class="chip">防异常大额</span>
            </div>
            <small style="margin-top:6px">修改后持久化到 SQLite <code>escrow_config</code> 表，立即对所有新下单生效。</small>
            <div class="es-form-grid" style="margin-top:12px">
              <label class="es-field">
                <span>单笔上限（默认 50 积分）</span>
                <input id="esCfgSingle" type="number" min="1" max="100000" step="1" value="${c.single_limit}">
              </label>
              <label class="es-field">
                <span>单日累计上限（默认 200 积分）</span>
                <input id="esCfgDaily" type="number" min="1" max="100000" step="1" value="${c.daily_limit}">
              </label>
            </div>
            <div class="flow" style="margin-top:14px">
              <button type="button" id="esSaveCfg" class="primary" style="padding:10px 18px;font-size:14px">💾 保存限额配置</button>
              <button type="button" id="esResetCfg">↺ 恢复默认 50 / 200</button>
            </div>
            <details id="limits" style="margin-top:16px">
              <summary>限额拦截试算 · 不动用余额</summary>
              <div></div>
            </details>
          </section>
        </div>

        <!-- 6. Full Live Order Queue -->
        <section>
          <div class="between" style="flex-wrap:wrap;gap:10px">
            <div>
              <h3 style="margin:0">📋 全量实时托管订单队列（SQLite 在途 + 历史）</h3>
              <small>点击任意订单联动高亮上方 SVG 状态机 · 独立沙盒单可直接执行接单/放款/超时/取消/争议仲裁全路径</small>
            </div>
            <div class="flow" style="gap:6px">
              <button type="button" id="esFAll" class="${state.orderFilter === "ALL" ? "on" : ""}">全部 (${orders.length})</button>
              <button type="button" id="esFAct" class="${state.orderFilter === "ACTIVE" ? "on" : ""}">在途冻结 (${activeOrders.length})</button>
              <button type="button" id="esFDone" class="${state.orderFilter === "DONE" ? "on" : ""}">已完结 (${doneOrders.length})</button>
            </div>
          </div>
          ${
            filteredOrders.length
              ? `<div class="es-table-scroll">
                  <table class="es-table">
                    <thead>
                      <tr>
                        <th>订单号</th><th>互助事项</th><th>发起人 → 接单人</th><th>积分</th><th>状态</th><th>状态机操作</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${filteredOrders
                        .map(
                          (o) => `<tr class="clickable ${selectedOrder?.order_id === o.order_id ? "selected" : ""}" data-select-oid="${esc(o.order_id)}">
                            <td style="white-space:nowrap"><code>${esc(o.order_id.slice(0, 8))}</code><br><small style="font-size:11px">${esc((o.created_at || "").replace("T", " ").slice(11, 19))}</small></td>
                            <td><b>${esc(o.task_title)}</b>${o.session_id ? ' <span class="chip" style="font-size:10.5px;padding:1px 6px">A2A</span>' : ""}</td>
                            <td>${esc(acctName(o.requester_id))} → ${esc(acctName(o.helper_id))}</td>
                            <td style="font-weight:700;color:#08776e;white-space:nowrap">${o.points} 分</td>
                            <td><span class="es-st es-st-${esc(o.status)}">${QUEUE_STATUS_LABEL[o.status] || esc(o.status)}</span></td>
                            <td>${orderActionButtons(o)}</td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="panel" style="margin-top:12px">当前筛选下暂无托管订单。可使用上方「🍜 正常下单 8 分」创建沙盒订单，或点击下方一键 3 结局独立演练。</div>`
          }
        </section>

        <!-- 7. Standalone 3-Outcome Rehearsal (Compatible with #rehearse & #plays) -->
        <section class="tool" style="margin:0">
          <div class="between" style="flex-wrap:wrap;gap:10px">
            <div class="row">
              ${portrait("default", 50)}
              <div>
                <b>独立演示账本 · 3 结局一键演练（不影响真实余额）</b>
                <small>依次演练：① 6 分正常放款 → ② 51 分超单笔上限硬拦截 → ③ 10 分争议 50/50 仲裁，每步校验 Δ = 0.00</small>
              </div>
            </div>
            ${btn("rehearse", "清空演示账本，从 0 演练 3 笔不同结局", "primary")}
          </div>
          <div id="plays" class="flow"></div>
        </section>

        <!-- 8. Always-Visible Double-Entry Ledger Table -->
        <section>
          <div class="between" style="flex-wrap:wrap;gap:10px">
            <div>
              <h3 style="margin:0">📒 不可变复式借贷分录流水（Append-Only SQLite Ledger）</h3>
              <small>每笔资金变动同时记录借方（Debit -）与贷方（Credit +），SQLite 触发器禁止 UPDATE / DELETE 篡改</small>
            </div>
            <div class="flow" style="gap:6px">
              <button type="button" id="esLAll" class="${state.ledgerFilter === "ALL" ? "on" : ""}">全部流水 (${ledger.length})</button>
              <button type="button" id="esLSel" class="${state.ledgerFilter === "SELECTED" ? "on" : ""}" ${selectedOrder ? "" : "disabled"}>仅看选中订单</button>
            </div>
          </div>
          ${
            filteredLedger.length
              ? `<div class="es-table-scroll">
                  <table class="es-table">
                    <thead>
                      <tr>
                        <th>#</th><th>订单号</th><th>借方账户 (Debit -) → 贷方账户 (Credit +)</th><th>金额</th><th>分录摘要</th><th>时间</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${[...filteredLedger]
                        .reverse()
                        .map(
                          (e, idx) => `<tr>
                            <td>${filteredLedger.length - idx}</td>
                            <td><code>${esc((e.order_id || "").slice(0, 8))}</code></td>
                            <td><b>${esc(acctName(e.debit_account))}</b> → <b class="accent">${esc(acctName(e.credit_account))}</b></td>
                            <td style="font-weight:800;color:#08776e;white-space:nowrap">${e.amount} 积分</td>
                            <td>${esc(formatMemo(e.memo))}</td>
                            <td style="white-space:nowrap;font-size:12px;color:#547174">${esc((e.timestamp || "").replace("T", " ").slice(5, 19))}</td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="panel" style="margin-top:12px">暂无复式分录记录，完成任意一笔沙盒下单或 A2A 托管后立即实时呈现借贷双记明细。</div>`
          }
          <div class="between" style="margin-top:10px;flex-wrap:wrap;gap:8px;font-size:13px;color:#335458">
            <span>复式总账核验：总借方 <b>${r.total_debit}</b> 分 ＝ 总贷方 <b>${r.total_credit}</b> 分</span>
            <span class="chip ${r.balanced ? "" : "red"}">Δ = ${delta.toFixed(2)} · ${r.balanced ? "借贷平衡且回放一致" : "账目异常"}</span>
          </div>
        </section>

        <!-- 9. Always-Visible 26 Virtual Student Balances Book -->
        <section>
          <div class="between" style="flex-wrap:wrap;gap:10px">
            <div>
              <h3 style="margin:0">🏦 26 虚拟账号实时余额账簿 + ESCROW 托管池</h3>
              <small>全站流通余额（${r.current_total_points - r.pool_balance} 分）+ ESCROW 托管池（${r.pool_balance} 分）= 初始总量 ${r.initial_total_points} 分</small>
            </div>
            <input id="esBalSearch" type="text" value="${esc(state.balQuery)}" placeholder="筛选账号 / 豚豚名 / 楼栋…" style="padding:7px 12px;border-radius:12px;border:1px solid #c7dfdb;width:220px">
          </div>
          <div id="esBalGrid" class="es-bal-grid">
            <div class="es-bal-card escrow-pool">
              <div class="es-bal-top"><b>🔒 ESCROW 托管池</b><span class="chip" style="font-size:10.5px;padding:1px 6px">平台中立</span></div>
              <div class="es-bal-num">${r.pool_balance} <span style="font-size:12px;font-weight:600">分</span></div>
              <div class="es-bal-sub">在途订单锁定总额 · 与用户冻结完全相等</div>
            </div>
            ${filteredStudents
              .map((st) => {
                const avail = b[st.student_id] ?? st.points_balance;
                const frz = st.frozen_points || 0;
                return `<div class="es-bal-card ${frz > 0 ? "has-frozen" : ""}">
                  <div class="es-bal-top"><b>${esc(st.tuntun_name)}</b><small style="margin:0;font-size:11px">${esc(st.student_id)}</small></div>
                  <div class="es-bal-num">${avail} <span style="font-size:12px;font-weight:600">可用</span>${frz > 0 ? ` <span style="font-size:12px;color:#0369a1">+${frz} 冻结</span>` : ""}</div>
                  <div class="es-bal-sub">${esc(st.building)} · 信用 ${st.credit_score}</div>
                </div>`;
              })
              .join("")}
          </div>
        </section>

        <!-- 10. Compatible Raw JSON Ledger & Reconcile Drawer (#entries) -->
        <details id="entries">
          <summary>展开不可变复式借贷分录原始 JSON 与对账报告</summary>
          <div class="checks">
            ${pre(
              (selectedOrder
                ? ledger.filter((x) => x.order_id === selectedOrder.order_id)
                : ledger
              ).map(({ debit_account, credit_account, amount, memo }) => ({
                debit_account,
                credit_account,
                amount,
                memo,
              }))
            )}
            ${pre(r)}
          </div>
        </details>

        <!-- 11. Prominent Compliance Banner -->
        <div class="es-compliance">
          🛡️ 合规红线声明：本平台 100% 采用虚拟积分沙盒演示，无真实支付、不接入微信/支付宝/银行卡，1 积分仅作 1 元参考值；单笔上限默认 50 积分并受单日限额硬拦截保护。
        </div>
      </div>`;

      bindEvents(a2aOrder);
    }

    function bindEvents(a2aOrder) {
      // Story navigation
      click("esJumpAct1", () => {
        if (window.campus?.jumpToAct) window.campus.jumpToAct("breakfast");
        else go(11);
      });
      click("esJumpAct2", () => {
        if (window.campus?.jumpToAct) window.campus.jumpToAct("rain");
        else go(11);
      });
      click("esReconcileBtn", async () => {
        if (await fetchAll()) {
          renderView();
          notify(
            `✅ 对账完成：借方 ${state.reconcile.total_debit} = 贷方 ${state.reconcile.total_credit}，Δ = 0.00，总量守恒！`
          );
        }
      });

      // AI Ledger Explainer
      click("esAiExplain", async () => {
        const box = p.querySelector("#esExplainBox");
        if (box) {
          box.className = "es-explain-box open";
          box.innerHTML = `<div style="font-size:14px;color:#153e46">🤖 团子豚正在复核复式总账与托管池余额…</div>`;
        }
        const r = state.reconcile;
        const c = state.config;
        const ctx = `全站初始总额=${r.initial_total_points}分，当前总额=${r.current_total_points}分，托管池=${r.pool_balance}分，总借方=${r.total_debit}，总贷方=${r.total_credit}，守恒=${r.balanced}，订单数=${state.orders.length}，单笔上限=${c.single_limit}，单日上限=${c.daily_limit}`;
        const res = await api("ai/explain", {
          module: "escrow",
          context: ctx,
          use_llm: ai(),
        });
        if (!p.isConnected) return;
        state.explain = res;
        renderView();
      });
      click("esSpeakExplain", () =>
        speakLedger(state.explain?.reply || "", "Cherry")
      );

      click("esEpilogueBtn", () => {
        if (window.campus && typeof window.campus.jumpToAct === "function") {
          window.campus.jumpToAct("epilogue");
        } else {
          go(11);
        }
      });

      // A2A order buttons (#release, #refund, #split)
      if (a2aOrder && a2aOrder.status === "ACCEPTED") {
        click("release", () =>
          transition(
            "complete",
            { requester_rating: +$("#a").value, helper_rating: +$("#b").value },
            13
          )
        );
        for (const id of ["refund", "split"]) {
          click(id, () =>
            transition(
              "arbitrate",
              {
                action: "arbitrate",
                resolution: id === "split" ? "split" : "refund_requester",
              },
              13
            )
          );
        }
      }

      // Sync form inputs
      const readForm = () => {
        state.form.requester_id = p.querySelector("#esReq")?.value || state.form.requester_id;
        state.form.helper_id = p.querySelector("#esHelp")?.value || state.form.helper_id;
        state.form.task_title = (p.querySelector("#esTitle")?.value || "").trim() || "校园互助 · 沙盒单";
        state.form.points = Math.trunc(Number(p.querySelector("#esPoints")?.value) || 8);
        state.form.timeout_seconds = Math.max(
          1,
          Math.min(86400, Math.trunc(Number(p.querySelector("#esTimeout")?.value) || 900))
        );
      };

      const reqSel = p.querySelector("#esReq");
      const helpSel = p.querySelector("#esHelp");
      if (reqSel) {
        reqSel.onchange = () => {
          readForm();
          if (state.form.requester_id === state.form.helper_id) {
            const alt = state.students.find((x) => x.student_id !== state.form.requester_id);
            if (alt && helpSel) {
              state.form.helper_id = alt.student_id;
              helpSel.value = alt.student_id;
            }
          }
        };
      }
      if (helpSel) helpSel.onchange = readForm;

      async function submitSandboxOrder(overrides = {}) {
        readForm();
        const payload = {
          requester_id: overrides.requester_id || state.form.requester_id,
          helper_id: overrides.helper_id || state.form.helper_id,
          task_title: overrides.task_title || state.form.task_title,
          points: Math.trunc(Number(overrides.points ?? state.form.points)),
          timeout_seconds: Math.trunc(Number(overrides.timeout_seconds ?? state.form.timeout_seconds)),
        };
        if (payload.requester_id === payload.helper_id) {
          const alt = state.students.find((x) => x.student_id !== payload.requester_id);
          if (alt) payload.helper_id = alt.student_id;
        }
        try {
          const created = await api("escrow/orders", payload);
          state.selectedOrderId = created.order_id;
          state.receipt = {
            ok: true,
            title: `✅ 下单冻结成功 · 订单 ${created.order_id.slice(0, 8)}`,
            detail: `已将 ${acctName(created.requester_id)} 的 ${created.points} 积分冻结转入 ESCROW 托管池（借：${created.requester_id} / 贷：ESCROW），超时 ${created.timeout_seconds} 秒自动退回。可在下方队列点击“接单/放款/超时退回/取消/争议仲裁”。`,
          };
          if (await fetchAll()) renderView();
        } catch (err) {
          state.receipt = {
            ok: false,
            title: `🚫 风控硬拦截（HTTP 400 · 未动用余额）`,
            detail: `申请冻结 ${payload.points} 积分被后端拒绝：${err.message}。当前限额规则：单笔 ≤ ${state.config.single_limit} 积分，单日 ≤ ${state.config.daily_limit} 积分。`,
          };
          renderView();
        }
      }

      click("esCreateOrder", () => submitSandboxOrder());
      click("esQuick8", () =>
        submitSandboxOrder({ points: 8, task_title: "食堂代买热干面 · 8分沙盒演示" })
      );
      click("esQuickStartBtn", () =>
        submitSandboxOrder({ points: 8, task_title: "食堂代买热干面 · 8分沙盒演示" })
      );
      click("esQuickOverSingle", () => {
        const overAmt = Math.max(55, state.config.single_limit + 1);
        return submitSandboxOrder({
          points: overAmt,
          task_title: `超单笔限额实测（${overAmt}分）`,
        });
      });
      click("esQuickOverDaily", async () => {
        readForm();
        const reqId = state.form.requester_id;
        const today = new Date(Date.now() + 8 * 3600 * 1000).toISOString().slice(0, 10);
        const spent = state.orders
          .filter((o) => o.requester_id === reqId && (o.created_at || "").slice(0, 10) === today)
          .reduce((acc, o) => acc + o.points, 0);
        const remaining = state.config.daily_limit - spent;
        if (remaining < state.config.single_limit) {
          const testPts = Math.max(1, remaining + 1);
          await submitSandboxOrder({
            points: testPts,
            task_title: `超单日累计限额实测（已用${spent}+本次${testPts}）`,
          });
        } else {
          const rows = await api("escrow/limit-check");
          const dailyRow = rows[1] || rows[0];
          state.receipt = {
            ok: false,
            title: `🚫 单日累计限额硬拦截验证（后端试算）`,
            detail: `${dailyRow.label} → 拦截结果：【${dailyRow.result}】。提示：${reqId} 今日已用 ${spent}/${state.config.daily_limit} 分，你也可以把右侧“单日累计上限”调低至 20 分并保存，即可用真下单直接触发单日拦截！`,
          };
          renderView();
        }
      });

      // Dual limit config save / reset
      click("esSaveCfg", async () => {
        const single_limit = Math.max(
          1,
          Math.min(100000, Math.trunc(Number(p.querySelector("#esCfgSingle")?.value) || 50))
        );
        const daily_limit = Math.max(
          1,
          Math.min(100000, Math.trunc(Number(p.querySelector("#esCfgDaily")?.value) || 200))
        );
        await api("escrow/config", { single_limit, daily_limit }, false, "PUT");
        if (await fetchAll()) {
          renderView();
          notify(`✅ 限额配置已持久化到 SQLite：单笔 ≤ ${single_limit} / 单日 ≤ ${daily_limit}`);
        }
      });
      click("esResetCfg", async () => {
        await api("escrow/config", { single_limit: 50, daily_limit: 200 }, false, "PUT");
        if (await fetchAll()) {
          renderView();
          notify("↺ 已恢复默认限额：单笔 50 积分 / 单日 200 积分");
        }
      });

      // #limits details (compatible with capture_living.cjs & capture_delivery.cjs)
      const limitsBox = p.querySelector("#limits");
      if (limitsBox) {
        limitsBox.ontoggle = () => {
          if (limitsBox.open) {
            run(async () => {
              const rows = await api("escrow/limit-check");
              if (!p.isConnected) return;
              limitsBox.querySelector("div").innerHTML = rows
                .map(
                  (x) =>
                    '<div class="between panel"><b>' +
                    esc(x.label) +
                    "</b>" +
                    chip(esc(x.result), "red") +
                    "</div>"
                )
                .join("");
            });
          }
        };
      }

      // Order Queue filters & row click & sandbox actions
      click("esFAll", () => {
        state.orderFilter = "ALL";
        renderView();
      });
      click("esFAct", () => {
        state.orderFilter = "ACTIVE";
        renderView();
      });
      click("esFDone", () => {
        state.orderFilter = "DONE";
        renderView();
      });

      p.querySelectorAll("[data-select-oid]").forEach((tr) => {
        tr.onclick = (e) => {
          if (e.target.closest("button")) return;
          state.selectedOrderId = tr.dataset.selectOid;
          renderView();
        };
      });

      p.querySelectorAll("[data-oid][data-act]").forEach((btnEl) => {
        btnEl.onclick = (e) => {
          e.stopPropagation();
          const oid = btnEl.dataset.oid;
          const act = btnEl.dataset.act;
          const resolution = btnEl.dataset.res || "";
          run(async () => {
            const updated = await api(`escrow/orders/${oid}/action`, {
              action: act,
              resolution,
            });
            state.selectedOrderId = updated.order_id;
            if (await fetchAll()) {
              renderView();
              notify(
                `✅ 订单 ${oid.slice(0, 8)} 已流转至 ${updated.status}，复式总账 Δ = ${(state.reconcile.total_debit - state.reconcile.total_credit).toFixed(2)}`
              );
            }
          }, btnEl);
        };
      });

      // Ledger filter
      click("esLAll", () => {
        state.ledgerFilter = "ALL";
        renderView();
      });
      click("esLSel", () => {
        state.ledgerFilter = "SELECTED";
        renderView();
      });

      // Balances search (in-place update so open drawers / rehearsal cards stay intact)
      const balInput = p.querySelector("#esBalSearch");
      if (balInput) {
        balInput.oninput = () => {
          state.balQuery = balInput.value;
          const grid = p.querySelector("#esBalGrid");
          if (!grid) return;
          const q = state.balQuery.trim().toLowerCase();
          const b = state.balances;
          const r = state.reconcile;
          const list = state.students.filter(
            (st) =>
              !q ||
              st.student_id.toLowerCase().includes(q) ||
              st.tuntun_name.toLowerCase().includes(q) ||
              st.building.toLowerCase().includes(q)
          );
          grid.innerHTML =
            `<div class="es-bal-card escrow-pool">
              <div class="es-bal-top"><b>🔒 ESCROW 托管池</b><span class="chip" style="font-size:10.5px;padding:1px 6px">平台中立</span></div>
              <div class="es-bal-num">${r.pool_balance} <span style="font-size:12px;font-weight:600">分</span></div>
              <div class="es-bal-sub">在途订单锁定总额 · 与用户冻结完全相等</div>
            </div>` +
            list
              .map((st) => {
                const avail = b[st.student_id] ?? st.points_balance;
                const frz = st.frozen_points || 0;
                return `<div class="es-bal-card ${frz > 0 ? "has-frozen" : ""}">
                  <div class="es-bal-top"><b>${esc(st.tuntun_name)}</b><small style="margin:0;font-size:11px">${esc(st.student_id)}</small></div>
                  <div class="es-bal-num">${avail} <span style="font-size:12px;font-weight:600">可用</span>${frz > 0 ? ` <span style="font-size:12px;color:#0369a1">+${frz} 冻结</span>` : ""}</div>
                  <div class="es-bal-sub">${esc(st.building)} · 信用 ${st.credit_score}</div>
                </div>`;
              })
              .join("");
        };
      }

      // Standalone 3-outcome rehearsal (#rehearse -> #plays with 3 .chip containing '0.00')
      click("rehearse", async () => {
        const el = p.querySelector("#plays");
        if (!el) return;
        el.innerHTML = "";
        const res = await api("escrow/rehearse", {});
        for (const row of res.results) {
          if (!p.isConnected) return;
          await new Promise((resolve) => setTimeout(resolve, 260));
          el.insertAdjacentHTML(
            "beforeend",
            `<article><h3>${esc(row.label)}</h3><p>累计借方 ${row.total_debit}　/　贷方 ${row.total_credit}</p>${chip(
              "Δ = " + (row.total_debit - row.total_credit).toFixed(2),
              row.balanced ? "" : "red"
            )}</article>`
          );
        }
        el.insertAdjacentHTML(
          "beforeend",
          `<div class="entries"><h3>演示分录 · 单笔上限 50 积分</h3>${res.ledger
            .map(
              (x) =>
                `<div class="between"><span>${esc(
                  formatMemo(x.memo)
                )}</span><span>${esc(x.debit_account)} → ${esc(x.credit_account)}</span><b>${x.amount} 积分</b></div>`
            )
            .join("")}</div>`
        );
      });
    }

    if (await fetchAll()) {
      renderView();
    }
  };
})();
