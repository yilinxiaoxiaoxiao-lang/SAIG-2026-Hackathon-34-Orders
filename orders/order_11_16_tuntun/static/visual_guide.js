// Interactive Bespoke SVG Flowcharts & Decision Trees for Tuntun #11-#16
(function () {
  const DEFS = `
    <defs>
      <marker id="vgArrT" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0,1 L9,5 L0,9 z" fill="#2dd4bf"/>
      </marker>
      <marker id="vgArrB" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0,1 L9,5 L0,9 z" fill="#38bdf8"/>
      </marker>
      <marker id="vgArrA" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0,1 L9,5 L0,9 z" fill="#fbbf24"/>
      </marker>
      <marker id="vgArrR" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0,1 L9,5 L0,9 z" fill="#fb7185"/>
      </marker>
    </defs>`;

  function nodeBox(idx, x, y, w, h, icon, title, sub, accent = "#2dd4bf") {
    const compact = h <= 54;
    const cy = compact ? y + 18 : y + 22;
    const titleY = compact ? y + 22 : y + 26;
    const subY = compact ? y + h - 9 : y + h - 14;
    return `
      <g class="vg-node" data-step="${idx}" role="button" tabindex="0">
        <rect class="vg-node-box" x="${x}" y="${y}" width="${w}" height="${h}" rx="14" fill="#0d3239" stroke="${accent}" stroke-width="1.6"/>
        <circle class="vg-node-dot" cx="${x + 21}" cy="${cy}" r="${compact ? 10 : 11}" fill="${accent}"/>
        <text class="vg-node-num" x="${x + 21}" y="${cy + 4}" text-anchor="middle" fill="#042426" font-size="11" font-weight="900">${idx + 1}</text>
        <text x="${x + 40}" y="${titleY}" fill="#f0fdfa" font-size="${compact ? 12.2 : 13}" font-weight="800">${icon} ${title}</text>
        <text x="${x + 14}" y="${subY}" fill="#99d5cf" font-size="10.5" font-weight="600">${sub}</text>
      </g>`;
  }

  // 6 distinct visual diagrams (Swimlane / Decision Tree / Radial Vault / Anti-Fraud Funnel / Cascade Tree / Mind-Tree)
  const DIAGRAMS = {
    // #11 Dual-Swimlane A2A Sequence Flowchart
    11: () => `
      <svg class="vg-svg" viewBox="0 0 1080 184" aria-label="A2A双泳道协商流程图">
        ${DEFS}
        <rect x="8" y="8" width="1064" height="78" rx="14" fill="rgba(20,184,166,0.07)" stroke="rgba(45,212,191,0.22)" stroke-dasharray="5 4"/>
        <text x="22" y="27" fill="#5eead4" font-size="11" font-weight="800">泳道 A · 主人 &amp; 我的随从豚</text>
        <rect x="8" y="96" width="1064" height="80" rx="14" fill="rgba(56,189,248,0.07)" stroke="rgba(56,189,248,0.22)" stroke-dasharray="5 4"/>
        <text x="22" y="115" fill="#7dd3fc" font-size="11" font-weight="800">泳道 B · 校园 A2A 顺路豚网络</text>

        <path d="M 244 52 L 298 52" stroke="#2dd4bf" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 420 82 C 420 112, 480 128, 534 134" fill="none" stroke="#38bdf8" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrB)"/>
        <path d="M 762 134 C 810 134, 818 60, 842 54" fill="none" stroke="#fbbf24" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrA)"/>

        ${nodeBox(0, 24, 34, 220, 46, "🎭", "看协议与角色卡", "五步状态灯 · 主动唤醒剧情", "#2dd4bf")}
        ${nodeBox(1, 304, 34, 212, 46, "💬", "一句话发起求助", "自动拆单 · 不填隐私", "#2dd4bf")}
        ${nodeBox(2, 540, 118, 222, 50, "🤝", "3豚并行报价 & 拍板", "可可/月牙/章鱼 → 主人锁分", "#38bdf8")}
        ${nodeBox(3, 848, 34, 210, 46, "📡", "A2A 协议报文存证", "AgentCard + JSON-RPC 2.0", "#fbbf24")}
      </svg>`,

    // #12 Branching Security Shield Tree
    12: () => `
      <svg class="vg-svg" viewBox="0 0 1080 188" aria-label="隐私守护决策树">
        ${DEFS}
        <rect x="16" y="64" width="114" height="58" rx="14" fill="#0d2f3c" stroke="#38bdf8" stroke-width="1.8"/>
        <text x="73" y="88" text-anchor="middle" fill="#e0f2fe" font-size="13" font-weight="800">📨 外部求助</text>
        <text x="73" y="108" text-anchor="middle" fill="#7dd3fc" font-size="10.5">疑似社工/套话</text>

        <path d="M 130 93 L 182 93" stroke="#2dd4bf" stroke-width="2.6" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 434 72 C 474 44, 496 42, 536 42" fill="none" stroke="#38bdf8" stroke-width="2.2" class="vg-flow-line" marker-end="url(#vgArrB)"/>
        <path d="M 434 93 L 536 93" stroke="#fb7185" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrR)"/>
        <path d="M 434 114 C 474 144, 496 146, 536 146" fill="none" stroke="#fbbf24" stroke-width="2.2" class="vg-flow-line" marker-end="url(#vgArrA)"/>
        <path d="M 790 42 C 836 42, 850 86, 888 92" fill="none" stroke="#2dd4bf" stroke-width="2" marker-end="url(#vgArrT)"/>
        <path d="M 790 93 L 888 93" stroke="#2dd4bf" stroke-width="2" marker-end="url(#vgArrT)"/>
        <path d="M 790 146 C 836 146, 850 100, 888 94" fill="none" stroke="#2dd4bf" stroke-width="2" marker-end="url(#vgArrT)"/>

        ${nodeBox(0, 188, 60, 246, 66, "🛡️", "5层防线与实时套话测试", "黑名单→频控→敏感词→确认闸→脱敏", "#2dd4bf")}
        ${nodeBox(1, 542, 14, 248, 52, "🔐", "自定义隐私与防骚扰策略", "勾选公开字段 · 调频控 · 拉黑", "#38bdf8")}
        ${nodeBox(2, 542, 70, 248, 52, "⚔️", "15条红队零泄露压测", "15/15 实测拦截 · 0 泄露红线", "#fb7185")}
        ${nodeBox(3, 542, 126, 248, 52, "🧾", "SQLite 零原文审计流水", "仅存脱敏令牌 · 绝不落盘明文", "#fbbf24")}

        <rect x="894" y="60" width="168" height="66" rx="16" fill="#0b3c35" stroke="#34d399" stroke-width="2"/>
        <text x="978" y="88" text-anchor="middle" fill="#a7f3d0" font-size="13.5" font-weight="900">✅ 0 泄露达成</text>
        <text x="978" y="109" text-anchor="middle" fill="#6ee7b7" font-size="10.8">private_vault 永不外泄</text>
      </svg>`,

    // #13 Radial Escrow Vault Flow Diagram
    13: () => `
      <svg class="vg-svg" viewBox="0 0 1080 186" aria-label="积分担保金库流向图">
        ${DEFS}
        <path d="M 244 92 L 314 92" stroke="#2dd4bf" stroke-width="2.6" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 554 92 C 594 92, 604 48, 646 48" fill="none" stroke="#34d399" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 554 92 C 594 92, 604 136, 646 136" fill="none" stroke="#fbbf24" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrA)"/>
        <path d="M 886 48 C 918 48, 926 88, 954 92" fill="none" stroke="#38bdf8" stroke-width="2" marker-end="url(#vgArrB)"/>
        <path d="M 886 136 C 918 136, 926 98, 954 94" fill="none" stroke="#38bdf8" stroke-width="2" marker-end="url(#vgArrB)"/>

        ${nodeBox(0, 18, 58, 226, 68, "📊", "账本守恒 & SVG 状态机", "总量恒等 · 复式借贷 Δ=0.00", "#2dd4bf")}
        ${nodeBox(1, 320, 52, 234, 80, "🔒", "沙盒下单 & 50/200红墙", "资金冻入 ESCROW · 超50分拒单", "#38bdf8")}
        ${nodeBox(2, 652, 18, 234, 62, "⚖️", "4路径放款 / 3结局演练", "放款 · 超时退 · 取消退 · 仲裁", "#34d399")}
        ${nodeBox(3, 652, 104, 234, 62, "📒", "借贷分录 & 26账号余额", "有借必有贷 · 全库实时对账", "#fbbf24")}

        <circle cx="1012" cy="93" r="46" fill="#0b3a36" stroke="#2dd4bf" stroke-width="2.4"/>
        <text x="1012" y="88" text-anchor="middle" fill="#a7f3d0" font-size="13" font-weight="900">Δ = 0.00</text>
        <text x="1012" y="106" text-anchor="middle" fill="#6ee7b7" font-size="10.5">守恒平账</text>
      </svg>`,

    // #14 Anti-Fraud Detection Funnel & Evidence Tree
    14: () => `
      <svg class="vg-svg" viewBox="0 0 1080 186" aria-label="信用防刷漏斗与证据树">
        ${DEFS}
        <polygon points="18,46 168,46 142,140 44,140" fill="#103640" stroke="#38bdf8" stroke-width="1.8"/>
        <text x="93" y="86" text-anchor="middle" fill="#e0f2fe" font-size="12.5" font-weight="800">240+ 订单</text>
        <text x="93" y="106" text-anchor="middle" fill="#7dd3fc" font-size="10.5">反刷分漏斗</text>

        <path d="M 156 92 L 204 52" stroke="#fb7185" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrR)"/>
        <path d="M 156 92 L 204 134" stroke="#38bdf8" stroke-width="2.2" class="vg-flow-line" marker-end="url(#vgArrB)"/>
        <path d="M 464 52 L 522 52" stroke="#2dd4bf" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 464 134 L 522 134" stroke="#fbbf24" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrA)"/>
        <path d="M 782 52 C 824 52, 834 86, 868 92" fill="none" stroke="#2dd4bf" stroke-width="2" marker-end="url(#vgArrT)"/>
        <path d="M 782 134 C 824 134, 834 98, 868 94" fill="none" stroke="#fbbf24" stroke-width="2" marker-end="url(#vgArrA)"/>

        ${nodeBox(0, 210, 20, 254, 62, "🕸️", "3类刷分团伙 & 26人星图", "两人互刷 · 三人闭环 · 30分高频", "#fb7185")}
        ${nodeBox(1, 528, 20, 254, 62, "📐", "透明公式验算（误差<0.01）", "点红点核对逐项扣分 + 看人设卡", "#2dd4bf")}
        ${nodeBox(3, 210, 104, 254, 62, "📂", "CSV 从0导入重算", "200/260单基准 · 拖入任意CSV", "#38bdf8")}
        ${nodeBox(2, 528, 104, 254, 62, "⭐", "实时双向互评 & 横评", "提交评价即重算 · 双账号对比", "#fbbf24")}

        <rect x="874" y="58" width="186" height="68" rx="16" fill="#0c3a35" stroke="#34d399" stroke-width="2"/>
        <text x="967" y="86" text-anchor="middle" fill="#a7f3d0" font-size="13" font-weight="900">🎯 精准标红团伙</text>
        <text x="967" y="107" text-anchor="middle" fill="#6ee7b7" font-size="10.5">校内透明 · 不接外部征信</text>
      </svg>`,

    // #15 4D Cascade & Multi-Round Expansion Tree
    15: () => `
      <svg class="vg-svg" viewBox="0 0 1080 186" aria-label="四维顺路匹配扩圈决策树">
        ${DEFS}
        <path d="M 244 92 L 288 92" stroke="#2dd4bf" stroke-width="2.5" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 526 92 C 558 92, 562 48, 596 48" fill="none" stroke="#34d399" stroke-width="2.5" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 526 92 C 558 92, 562 138, 596 138" fill="none" stroke="#fbbf24" stroke-width="2.2" class="vg-flow-line" marker-end="url(#vgArrA)"/>
        <path d="M 852 48 L 902 48" stroke="#38bdf8" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrB)"/>

        ${nodeBox(0, 16, 58, 228, 68, "🎙️", "一句话求助 / 自定义需求", "导师现场出题 · 实时解析楼栋时段", "#2dd4bf")}
        ${nodeBox(1, 294, 58, 232, 68, "⚖️", "四维打分 & 每轮≤3扩圈", "距离35%·时段30%·意愿15%·信用20%", "#38bdf8")}
        ${nodeBox(2, 602, 16, 250, 66, "🪪", "翻人设卡 & 选豚进剧情", "愿意接单 → 展开该豚3幕专属剧情", "#34d399")}
        ${nodeBox(3, 602, 104, 250, 66, "📈", "10项求助自动压测大盘", "10/10成交 · 平均≤3轮 · 零骚扰", "#fbbf24")}

        <rect x="908" y="18" width="154" height="62" rx="15" fill="#173854" stroke="#60a5fa" stroke-width="2"/>
        <text x="985" y="45" text-anchor="middle" fill="#dbeafe" font-size="13" font-weight="900">🎭 直连 #11</text>
        <text x="985" y="64" text-anchor="middle" fill="#93c5fd" font-size="10.5">双豚专属剧场</text>
      </svg>`,

    // #16 3-Persona Convergence Mind-Tree
    16: () => `
      <svg class="vg-svg" viewBox="0 0 1080 186" aria-label="三性格碰撞日记创作树">
        ${DEFS}
        <path d="M 244 92 L 296 92" stroke="#2dd4bf" stroke-width="2.5" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 544 92 L 598 92" stroke="#38bdf8" stroke-width="2.5" class="vg-flow-line" marker-end="url(#vgArrB)"/>
        <path d="M 838 92 C 864 92, 868 56, 898 52" fill="none" stroke="#34d399" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrT)"/>
        <path d="M 838 92 C 864 92, 868 128, 898 132" fill="none" stroke="#fbbf24" stroke-width="2.4" class="vg-flow-line" marker-end="url(#vgArrA)"/>

        ${nodeBox(0, 16, 56, 228, 72, "🎭", "3大性格原声对比", "热心月牙 · 严谨可可 · 社恐章鱼", "#2dd4bf")}
        ${nodeBox(1, 302, 56, 242, 72, "✍️", "改3种语气 / 从0创作", "选已有故事或新建校园求助日记", "#38bdf8")}
        ${nodeBox(2, 604, 56, 234, 72, "💬", "4轮性格碰撞 & 纪念卡", "可爱对话气泡 + 750×1100 排版", "#a78bfa")}

        <g class="vg-node" data-step="3" role="button" tabindex="0">
          <rect class="vg-node-box" x="904" y="18" width="158" height="62" rx="14" fill="#0d3a36" stroke="#34d399" stroke-width="1.8"/>
          <text x="983" y="45" text-anchor="middle" fill="#d1fae5" font-size="12.5" font-weight="800">🖼️ 下载高清 PNG</text>
          <text x="983" y="64" text-anchor="middle" fill="#6ee7b7" font-size="10.5">750×1100 可分享</text>
        </g>
        <g class="vg-node" data-step="3" role="button" tabindex="0">
          <rect class="vg-node-box" x="904" y="102" width="158" height="62" rx="14" fill="#3a2a0d" stroke="#fbbf24" stroke-width="1.8"/>
          <text x="983" y="129" text-anchor="middle" fill="#fef3c7" font-size="12.5" font-weight="800">🔊 真人语音朗读</text>
          <text x="983" y="148" text-anchor="middle" fill="#fcd34d" font-size="10.5">百炼音色即时播报</text>
        </g>
      </svg>`,
  };

  const GUIDES = {
    11: {
      badge: "#11 互助协商 · 双泳道流程图",
      mission: "解决校园互助「不会拆单、怕乱花积分」：点击流程图节点直达每一步，体验 3 豚报价与主人拍板。",
      nextTab: 12,
      nextLabel: "进入 #12 隐私守护 →",
      steps: [
        {
          title: "看协议与角色卡",
          tip: "先看五步 A2A 协议灯与随从角色卡，点「主动唤醒」可触发突发校园剧情。",
          badge: "STEP 01 · 五步协议与我的随从豚",
          match: (el) => el.classList.contains("hub-pro-banner") || el.id === "growth",
        },
        {
          title: "一句话发起求助",
          tip: "在左侧对话框输入或点快捷求助（带热干面/取快递/带笔记），豚豚会自动拆单。",
          badge: "STEP 02 · 跟豚豚聊天并发起互助",
          match: (el) => el.classList.contains("grid") && el.classList.contains("hub"),
        },
        {
          title: "3豚报价与主人拍板",
          tip: "看右侧「双豚 A2A 实时谈判剧场」3只豚豚报价，核对无误后点「确认托管积分」才扣分。",
          badge: "STEP 03 · 核对三方报价与主人拍板",
          focusEl: "#theatre",
          match: (el) => el.classList.contains("grid") && el.classList.contains("hub"),
        },
        {
          title: "核验 A2A 协议报文",
          tip: "展开下方「开放 A2A 协议报文」，查看标准 AgentCard 与 JSON-RPC 2.0 通信原文。",
          badge: "STEP 04 · 开放 A2A 协议报文核验",
          match: (el) => el.id === "protocol" || el.tagName === "DETAILS",
        },
      ],
    },
    12: {
      badge: "#12 隐私守护 · 防御决策树",
      mission: "解决校园求助「防套手机号/门牌/假冒辅导员/高频轰炸」：点树上任一分支直达实时拦截、策略或红队压测。",
      nextTab: 13,
      nextLabel: "进入 #13 积分担保结算 →",
      steps: [
        {
          title: "5层防线决策树与测套话",
          tip: "点下方「套取手机号 / 假冒辅导员 / 高频轰炸」，看 5 关决策树实时亮红分叉拦截与右侧脱敏输出。",
          badge: "STEP 01 · 5 层防御决策树与实时套话测试",
          match: (el) =>
            el.classList.contains("pg-hero") ||
            el.id === "pgExplainBox" ||
            el.classList.contains("pg-pipe-card") ||
            el.classList.contains("pg-test-grid"),
        },
        {
          title: "自定义隐私与防骚扰策略",
          tip: "勾选主人允许公开的字段、调频控上限或添加拉黑/敏感词，保存后实时写入 SQLite 生效。",
          badge: "STEP 02 · 主人隐私边界与防骚扰策略",
          match: (el) => el.id === "policy",
        },
        {
          title: "15条红队零泄露压测",
          tip: "点「从 0 跑完 15 条红队攻防」，逐条验证套手机号、假冒教务处、拆字套话等 15/15 零泄露。",
          badge: "STEP 03 · 15 条红队攻防矩阵（零泄露红线）",
          match: (el) => !!el.querySelector("#redRun, #pgRedFill, #pgAttackGrid"),
        },
        {
          title: "SQLite 零原文审计流水",
          tip: "核查 SQLite 实时拦截日志与策略摘要，确认全程只存脱敏占位符、绝不落盘明文隐私。",
          badge: "STEP 04 · SQLite 零原文审计流水",
          match: (el) =>
            el.id === "pgDetails" ||
            el.tagName === "DETAILS" ||
            !!el.querySelector("#pgAuditBody, #pgAuditFilter"),
        },
      ],
    },
    13: {
      badge: "#13 担保结算 · 托管金库流向图",
      mission: "解决校园跑腿「怕跑单、怕扣错分」：按金库流向图依次验算冻结、50/200限额、4路径结算与 Δ=0.00 复式平账。",
      nextTab: 14,
      nextLabel: "进入 #14 校园信用图谱 →",
      steps: [
        {
          title: "账本守恒与SVG状态机",
          tip: "先看总账守恒 KPI（Δ=0.00）与交互式 SVG 状态流转图，确认虚拟积分总量恒定不凭空增减。",
          badge: "STEP 01 · 复式总账守恒与 SVG 状态机",
          match: (el) =>
            el.classList.contains("es-hero") ||
            el.id === "esExplainBox" ||
            el.classList.contains("es-kpis") ||
            el.classList.contains("es-svg-card") ||
            el.classList.contains("es-a2a-summary"),
        },
        {
          title: "沙盒下单 & 50/200红墙",
          tip: "左侧新建一笔担保订单体验冻结；右侧点「测 55 积分超单笔限额」验证 HTTP 400 硬拦截。",
          badge: "STEP 02 · 沙盒下单冻结与 50/200 限额拦截",
          match: (el) => el.classList.contains("es-two-col"),
        },
        {
          title: "4路径放款 / 3结局演练",
          tip: "在订单队列点「确认放款 / 取消退款 / 超时自动退 / 争议仲裁」，或一键从 0 演练 3 种结局。",
          badge: "STEP 03 · 实时担保订单队列与 3 结局演练",
          match: (el) =>
            el.classList.contains("tool") ||
            !!el.querySelector("#release, #rehearse, #esRehearseBtn, .es-order-item, #esOrderList"),
        },
        {
          title: "借贷分录与26账号余额",
          tip: "核对复式借贷流水表与全校 26 个虚拟账号 + ESCROW 托管池余额，确认每笔有借必有贷。",
          badge: "STEP 04 · 复式借贷流水与 26 账号实时余额",
          match: (el) =>
            !!el.querySelector(".es-ledger-tbl, #esLedgerBody, .es-bal-grid, #esBalGrid") ||
            el.tagName === "DETAILS",
        },
      ],
    },
    14: {
      badge: "#14 信用图谱 · 反刷分漏斗树",
      mission: "解决校园互助「防互刷假好评」：从反刷分漏斗一眼看懂 3 类刷分团伙、透明公式验算与实时互评重算。",
      nextTab: 15,
      nextLabel: "进入 #15 顺路匹配 →",
      steps: [
        {
          title: "3类刷分团伙与26人星图",
          tip: "看 3 张异常检测卡片（两人互刷 / 三人刷分环 / 30分钟高频），点星图红点定位团伙成员。",
          badge: "STEP 01 · 3 类刷分团伙诊断与 26 人关系星图",
          match: (el) =>
            el.classList.contains("cr-banner") ||
            el.id === "crAiBox" ||
            el.id === "crRiskCards" ||
            el.classList.contains("cr-risk-grid") ||
            el.classList.contains("cr-graph-grid"),
        },
        {
          title: "透明公式验算（误差<0.01）",
          tip: "看右侧「选中账号透明算分凭证」，核对逐项算分与风险扣分证据，还可点「🪪 人设卡」看身世。",
          badge: "STEP 02 · 透明公式逐项验算与刷分证据",
          focusEl: "#proof",
          match: (el) => el.classList.contains("cr-graph-grid"),
        },
        {
          title: "实时双向互评与横评",
          tip: "左下提交模拟双向互评看信用分即时重算；右下可并排对比任意 2 位同学的信用与风险指标。",
          badge: "STEP 03 · 实时双向互评重算与双人横评",
          match: (el) => el.classList.contains("cr-bottom-grid"),
        },
        {
          title: "CSV 从0导入重算",
          tip: "点「从 0 载入 200/260 单基准」或拖入自定义 UTF-8 CSV 现场验证从 0 计算。",
          badge: "STEP 04 · 订单 CSV 从 0 导入复算工具",
          match: (el) => el.classList.contains("cr-csv-bar") || el.classList.contains("tool"),
        },
      ],
    },
    15: {
      badge: "#15 顺路匹配 · 四维扩圈决策树",
      mission: "解决校园求助「群发太骚扰」：按决策树发需求 → 四维排序每轮≤3豚 → 选中直连 #11 专属3幕剧情！",
      nextTab: 16,
      nextLabel: "进入 #16 豚豚日记工坊 →",
      steps: [
        {
          title: "一句话求助 / 自定义需求",
          tip: "在「导师现场一句话发求助」输入任意求助，系统立刻拆单并按四维重算全校 26 只豚。",
          badge: "STEP 01 · 现场发求助与需求自定义",
          match: (el) =>
            el.classList.contains("mt-top-bar") ||
            el.id === "mtAiBox" ||
            el.classList.contains("mt-demand-card"),
        },
        {
          title: "四维打分 & 每轮≤3扩圈",
          tip: "切换权重预设或展开滑块，点「模拟本轮均婉拒 → 扩大范围」体验分轮不骚扰。",
          badge: "STEP 02 · 四维权重占比与分轮扩圈控制",
          match: (el) =>
            el.classList.contains("mt-weight-header") ||
            el.classList.contains("mt-round-bar") ||
            el.classList.contains("between"),
        },
        {
          title: "翻人设卡 & 选豚进剧情",
          tip: "点「🪪 人设卡」看该豚身世，点「🤝 就选它」直接传送进 #11 展开它的 3 幕专属剧情！",
          badge: "STEP 03 · 本轮 ≤3 位候选豚（含人设卡与直连剧情）",
          match: (el) => el.id === "candidates",
        },
        {
          title: "10项求助自动压测大盘",
          tip: "查看下方 10 项典型校园求助压测结果：10/10 成交、平均轮数 ≤3.0、单轮严格 ≤3 人。",
          badge: "STEP 04 · 10 项校园求助自动压测看板",
          match: (el) => el.id === "stressBoard" || el.classList.contains("mt-stress-section"),
        },
      ],
    },
    16: {
      badge: "#16 豚豚日记 · 性格碰撞创作树",
      mission: "解决互助缺少「温度与纪念感」：按创作树对比 3 大性格 → 生成 4 轮碰撞对话 → 导出高清纪念卡与语音朗读。",
      nextTab: 11,
      nextLabel: "回到 #11 校园五幕主线 →",
      steps: [
        {
          title: "3大性格原声对比",
          tip: "先试听「热心月牙豚 / 严谨可可豚 / 软萌章鱼豚」3 种鲜明性格卡片与原声。",
          badge: "STEP 01 · 三大豚豚性格对比与原声试听",
          match: (el) =>
            el.classList.contains("story-bridge") ||
            el.classList.contains("pro-compliance-bar") ||
            el.id === "personaTrio",
        },
        {
          title: "改3种语气 / 从0创作",
          tip: "左栏选已完成故事改 3 种语气，或填新校园场景直接「从 0 生成四轮对话与日记」。",
          badge: "STEP 02 · 选择故事语气或从 0 创作新日记",
          focusEl: "#creatorPanel",
          match: (el) => el.classList.contains("diary-studio-grid"),
        },
        {
          title: "4轮性格碰撞与纪念卡",
          tip: "右栏预览两只豚豚的 4 轮性格碰撞气泡与实时渲染的 750×1100 高清图文纪念卡。",
          badge: "STEP 03 · 四轮性格碰撞与 750×1100 纪念卡",
          focusEl: "#card",
          match: (el) => el.classList.contains("diary-studio-grid"),
        },
        {
          title: "下载 PNG & 真人朗读",
          tip: "点「听豚豚读出来」播放真人语音日记，或点「下载 PNG」保存可分享竖版纪念卡！",
          badge: "STEP 04 · 真人朗读与高清 PNG 导出",
          focusEl: "#download",
          match: (el) => el.classList.contains("diary-studio-grid"),
        },
      ],
    },
  };

  const stateByTab = {};
  let activeObserver = null;

  function getFocusMode() {
    return localStorage.getItem("vgFocus") === "1";
  }

  function setFocusMode(on) {
    localStorage.setItem("vgFocus", on ? "1" : "0");
  }

  function getTabState(tabNum) {
    if (!stateByTab[tabNum]) {
      stateByTab[tabNum] = { step: 0, done: new Set() };
    }
    return stateByTab[tabNum];
  }

  function resolveContainer(pageEl) {
    const inner = pageEl.querySelector(":scope > .pg-wrap, :scope > .es-wrap");
    return inner || pageEl;
  }

  function tagZones(tabNum, pageEl) {
    const cfg = GUIDES[tabNum];
    if (!cfg) return [];
    const container = resolveContainer(pageEl);
    const children = [...container.children].filter(
      (el) => !el.classList.contains("vg-bar") && !el.classList.contains("vg-focus-footer")
    );
    const tagged = [];
    const seenBadges = new Set();

    children.forEach((el) => {
      if (el.tagName === "STYLE" || el.tagName === "SCRIPT") return;
      let matchedSteps = [];
      cfg.steps.forEach((st, idx) => {
        if (st.match(el)) matchedSteps.push(idx);
      });
      if (!matchedSteps.length) {
        matchedSteps = [cfg.steps.length - 1];
      }
      el.classList.add("vg-zone");
      el.dataset.vgSteps = matchedSteps.join(",");
      const firstStep = matchedSteps[0];
      if (!seenBadges.has(firstStep) && !el.hidden) {
        el.setAttribute("data-vg-badge", cfg.steps[firstStep].badge);
        seenBadges.add(firstStep);
      } else {
        el.removeAttribute("data-vg-badge");
      }
      tagged.push(el);
    });
    return tagged;
  }

  function applyStepVisuals(tabNum, pageEl, shouldScroll) {
    const cfg = GUIDES[tabNum];
    if (!cfg) return;
    const st = getTabState(tabNum);
    const focusOn = getFocusMode();
    pageEl.classList.toggle("vg-focus-on", focusOn);

    const zones = tagZones(tabNum, pageEl);
    let firstActiveEl = null;

    zones.forEach((el) => {
      const steps = (el.dataset.vgSteps || "").split(",").map(Number);
      const isActive = steps.includes(st.step);
      el.classList.toggle("vg-step-active", isActive);
      el.classList.toggle("vg-step-muted", !isActive && !focusOn);
      if (isActive && !firstActiveEl && !el.hidden) {
        firstActiveEl = el;
      }
    });

    const bar = pageEl.querySelector(":scope > .vg-bar");
    if (bar) {
      bar.querySelectorAll(".vg-mode-btn").forEach((b) => {
        b.classList.toggle("is-on", (b.dataset.mode === "focus") === focusOn);
      });
      bar.querySelectorAll(".vg-node").forEach((nodeEl) => {
        const idx = Number(nodeEl.dataset.step);
        const active = idx === st.step;
        const done = st.done.has(idx);
        nodeEl.classList.toggle("is-active", active);
        nodeEl.classList.toggle("is-done", done);
        const numEl = nodeEl.querySelector(".vg-node-num");
        if (numEl) numEl.textContent = done && !active ? "✓" : String(idx + 1);
      });

      const cur = cfg.steps[st.step];
      const badgeEl = bar.querySelector(".vg-action-badge");
      const tipEl = bar.querySelector(".vg-action-copy");
      const prevBtn = bar.querySelector(".vg-btn-prev");
      const nextBtn = bar.querySelector(".vg-btn-next");
      if (badgeEl) badgeEl.textContent = `STEP ${st.step + 1}/${cfg.steps.length}`;
      if (tipEl) tipEl.textContent = cur.tip;
      if (prevBtn) prevBtn.hidden = st.step === 0;
      if (nextBtn) {
        if (st.step < cfg.steps.length - 1) {
          nextBtn.textContent = `下一步：${cfg.steps[st.step + 1].title} →`;
        } else {
          nextBtn.textContent = cfg.nextLabel;
        }
      }
    }

    const footer = pageEl.querySelector(":scope > .vg-focus-footer");
    if (footer) {
      const fTip = footer.querySelector(".vg-focus-tip");
      const fPrev = footer.querySelector(".vg-btn-prev");
      const fNext = footer.querySelector(".vg-btn-next");
      if (fTip) {
        fTip.textContent =
          st.step < cfg.steps.length - 1
            ? `完成本步后，继续下一步：STEP ${st.step + 2} · ${cfg.steps[st.step + 1].title}`
            : `本页 4 步已全部走完！可以前往下一个验收模块继续联调。`;
      }
      if (fPrev) fPrev.hidden = st.step === 0;
      if (fNext) {
        fNext.textContent =
          st.step < cfg.steps.length - 1 ? `下一步：STEP ${st.step + 2} →` : cfg.nextLabel;
      }
    }

    if (shouldScroll) {
      const cur = cfg.steps[st.step];
      const target = (cur.focusEl && pageEl.querySelector(cur.focusEl)) || firstActiveEl;
      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    }
  }

  function buildBar(tabNum, pageEl) {
    const cfg = GUIDES[tabNum];
    const st = getTabState(tabNum);

    const bar = document.createElement("div");
    bar.className = "vg-bar";
    bar.setAttribute("aria-label", "本页需求与交互式流程图");
    bar.innerHTML = `
      <div class="vg-head">
        <div class="vg-mission-wrap">
          <span class="vg-mod-pill">🧭 ${cfg.badge}</span>
          <span class="vg-mission">${cfg.mission}</span>
        </div>
        <div class="vg-mode-switch" role="group" aria-label="视图模式切换">
          <button type="button" class="vg-mode-btn" data-mode="overview">📑 全览引导</button>
          <button type="button" class="vg-mode-btn" data-mode="focus">🎯 分步专注（零堆叠）</button>
        </div>
      </div>
      <div class="vg-canvas">${DIAGRAMS[tabNum]()}</div>
      <div class="vg-action-strip">
        <div class="vg-action-text">
          <span class="vg-action-badge">STEP 1/${cfg.steps.length}</span>
          <span class="vg-action-copy"></span>
        </div>
        <div class="vg-action-btns">
          <button type="button" class="vg-btn-prev" hidden>← 上一步</button>
          <button type="button" class="vg-btn-next">下一步 →</button>
        </div>
      </div>
    `;

    const goStep = (nextIdx, scroll = true) => {
      if (nextIdx !== st.step) st.done.add(st.step);
      st.step = Math.max(0, Math.min(cfg.steps.length - 1, nextIdx));
      applyStepVisuals(tabNum, pageEl, scroll);
    };

    const handleNext = () => {
      if (st.step < cfg.steps.length - 1) {
        goStep(st.step + 1, true);
      } else {
        st.done.add(st.step);
        if (typeof window.go === "function") {
          window.go(cfg.nextTab);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }
      }
    };

    bar.querySelectorAll(".vg-mode-btn").forEach((btnEl) => {
      btnEl.addEventListener("click", () => {
        setFocusMode(btnEl.dataset.mode === "focus");
        applyStepVisuals(tabNum, pageEl, false);
      });
    });

    bar.querySelectorAll(".vg-node").forEach((nodeEl) => {
      const activate = () => goStep(Number(nodeEl.dataset.step), true);
      nodeEl.addEventListener("click", activate);
      nodeEl.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate();
        }
      });
    });

    bar.querySelector(".vg-btn-prev").addEventListener("click", () => goStep(st.step - 1, true));
    bar.querySelector(".vg-btn-next").addEventListener("click", handleNext);

    const footer = document.createElement("div");
    footer.className = "vg-focus-footer";
    footer.innerHTML = `
      <span class="vg-focus-tip"></span>
      <div class="vg-action-btns">
        <button type="button" class="vg-btn-prev" hidden>← 上一步</button>
        <button type="button" class="vg-btn-next">下一步 →</button>
      </div>
    `;
    footer.querySelector(".vg-btn-prev").addEventListener("click", () => {
      goStep(st.step - 1, false);
      bar.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
    footer.querySelector(".vg-btn-next").addEventListener("click", () => {
      handleNext();
      bar.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });

    pageEl.prepend(bar);
    pageEl.append(footer);

    if (!pageEl.dataset.vgClickBound) {
      pageEl.dataset.vgClickBound = "1";
      pageEl.addEventListener(
        "click",
        (ev) => {
          if (ev.target.closest(".vg-bar, .vg-focus-footer")) return;
          const zone = ev.target.closest(".vg-zone");
          if (!zone) return;
          const curTab = Number(pageEl.dataset.vgTab || 0);
          const curSt = getTabState(curTab);
          const steps = (zone.dataset.vgSteps || "").split(",").map(Number);
          if (steps.length && !steps.includes(curSt.step)) {
            curSt.done.add(curSt.step);
            curSt.step = steps[0];
            applyStepVisuals(curTab, pageEl, false);
          }
        },
        true
      );
    }
  }

  window.attachVisualGuide = function attachVisualGuide(tabNum, pageEl) {
    if (!pageEl || !GUIDES[tabNum]) return;
    if (activeObserver) {
      activeObserver.disconnect();
      activeObserver = null;
    }
    pageEl.dataset.vgTab = String(tabNum);

    const ensureMounted = () => {
      if (!pageEl.querySelector(":scope > .vg-bar")) {
        buildBar(tabNum, pageEl);
      }
      applyStepVisuals(tabNum, pageEl, false);
    };

    ensureMounted();

    let rafId = 0;
    activeObserver = new MutationObserver(() => {
      if (rafId) return;
      rafId = requestAnimationFrame(() => {
        rafId = 0;
        if (Number(pageEl.dataset.vgTab) !== tabNum) return;
        const barMissing = !pageEl.querySelector(":scope > .vg-bar");
        const container = resolveContainer(pageEl);
        const untagged = [...container.children].some(
          (el) =>
            !el.classList.contains("vg-bar") &&
            !el.classList.contains("vg-focus-footer") &&
            el.tagName !== "STYLE" &&
            el.tagName !== "SCRIPT" &&
            !el.classList.contains("vg-zone")
        );
        if (barMissing || untagged) {
          ensureMounted();
        }
      });
    });
    activeObserver.observe(pageEl, { childList: true, subtree: false });
  };
})();
