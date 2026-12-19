/* =====================================================================
   蜂鸟创意 · 工程蓝图四视图 & 可点击点位属性引擎 (Zero-Blender CAD Studio)
   支持：平面图(可拖拽+0.1m吸附) / 正立面图 / 侧立面图 / 轴测图 / 2×2四视图同屏
   每个视图内所有物料均可直接点击选中，并与右侧「点位属性」及下方 BOM 双向联动
   ===================================================================== */
(function () {
  const SVG_NS = "http://www.w3.org/2000/svg";

  const STYLE_PALETTE = {
    stage:     { stroke: "#60a5fa", fill: "rgba(56, 189, 248, 0.24)",  accent: "#93c5fd", badgeBg: "#0a1730", label: "舞美舞台" },
    seating:   { stroke: "#f87171", fill: "rgba(248, 113, 113, 0.22)", accent: "#fca5a5", badgeBg: "#1e1224", label: "观众坐席" },
    seating2:  { stroke: "#38bdf8", fill: "rgba(56, 189, 248, 0.20)",  accent: "#7dd3fc", badgeBg: "#0a1d36", label: "观众坐席" },
    photo:     { stroke: "#c084fc", fill: "rgba(192, 132, 252, 0.22)", accent: "#e9d5ff", badgeBg: "#1d1333", label: "合影背板" },
    reception: { stroke: "#a5b4fc", fill: "rgba(129, 140, 248, 0.24)", accent: "#c7d2fe", badgeBg: "#161b3a", label: "签到接待" },
    booth:     { stroke: "#34d399", fill: "rgba(52, 211, 153, 0.20)",  accent: "#6ee7b7", badgeBg: "#0b2422", label: "展亭展台" },
    catering:  { stroke: "#fbbf24", fill: "rgba(251, 191, 36, 0.20)",  accent: "#fde68a", badgeBg: "#241d0f", label: "茶歇吧台" },
    lounge:    { stroke: "#2dd4bf", fill: "rgba(45, 212, 191, 0.20)",  accent: "#99f6e4", badgeBg: "#0d252b", label: "休息洽谈" },
    entrance:  { stroke: "#38bdf8", fill: "rgba(14, 165, 233, 0.22)",  accent: "#bae6fd", badgeBg: "#0c223b", label: "入口导览" },
    custom:    { stroke: "#fb923c", fill: "rgba(251, 146, 60, 0.22)",  accent: "#fed7aa", badgeBg: "#29180d", label: "自定义物料" },
  };

  function inferKind(name, idx) {
    const n = String(name || "");
    if (/舞台|主屏|讲台/.test(n)) return "stage";
    if (/观众|座椅|坐席/.test(n)) return idx % 2 === 0 ? "seating" : "seating2";
    if (/合影|背景|背板|打卡/.test(n)) return "photo";
    if (/签到|接待|前台|礼仪/.test(n)) return "reception";
    if (/茶歇|吧台|饮品|咖啡/.test(n)) return "catering";
    if (/休息|洽谈|VIP|贵宾/.test(n)) return "lounge";
    if (/入口|导览|导视|门楼|立牌/.test(n)) return "entrance";
    if (/展亭|展台|展位|摊位|互动|作品/.test(n)) return "booth";
    return "custom";
  }

  function defaultHeightFor(kind, venueH) {
    const cap = Math.max(2.6, (venueH || 5.5) - 0.5);
    const map = {
      stage: Math.min(4.6, cap),
      photo: Math.min(3.2, cap),
      booth: Math.min(3.4, cap),
      entrance: Math.min(3.6, cap),
      seating: 0.95,
      seating2: 0.95,
      reception: 1.15,
      catering: 1.25,
      lounge: 0.85,
      custom: 2.4,
    };
    return +(map[kind] || 2.4).toFixed(2);
  }

  function parseHeightFromLines(lines, kind, venueH) {
    let best = 0;
    for (const ln of lines || []) {
      const m = String(ln.spec_size || "").match(/×\s*([\d.]+)\s*m/g);
      if (m && m.length) {
        const last = m[m.length - 1].match(/([\d.]+)/);
        if (last) best = Math.max(best, parseFloat(last[1]));
      }
    }
    return best > 0.3 ? +best.toFixed(2) : defaultHeightFor(kind, venueH);
  }

  function fmtMoney(n) {
    return "¥" + Number(n || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function roundStep(v, snap) {
    return snap ? Math.round(v * 10) / 10 : Math.round(v * 100) / 100;
  }

  function svgEl(tag, attrs = {}, parent = null) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v !== undefined && v !== null) el.setAttribute(k, String(v));
    }
    if (parent) parent.appendChild(el);
    return el;
  }

  const state = {
    plan: null,
    items: [],
    selectedId: "",
    viewMode: "plan", // plan | front | side | iso | quad | render | three
    zoom: 1.0,
    showNames: true,
    gridOpacity: 0.72,
    snap01: true,
    undoStack: [],
    redoStack: [],
    dirty: false,
    dragging: null,
  };

  function getEl(id) {
    return document.getElementById(id);
  }

  function snapshotItems() {
    return JSON.parse(JSON.stringify(state.items));
  }

  function pushUndo() {
    state.undoStack.push(snapshotItems());
    if (state.undoStack.length > 40) state.undoStack.shift();
    state.redoStack = [];
    state.dirty = true;
    syncUndoButtons();
  }

  function syncUndoButtons() {
    const u = getEl("cadUndo");
    const r = getEl("cadRedo");
    if (u) u.disabled = state.undoStack.length === 0;
    if (r) r.disabled = state.redoStack.length === 0;
  }

  function buildItemsFromPlan(p) {
    const venueH = Number(p.brief?.height_m || 5.5);
    const lines = p.quotation?.lines || [];
    return (p.points || []).map((pt, idx) => {
      const ptLines = lines.filter((l) => l.point_id === pt.point_id);
      const kind = pt.kind || inferKind(pt.name, idx);
      const subtotalFromLines = ptLines.reduce((acc, l) => acc + Number(l.subtotal || 0), 0);
      const mats = [...new Set(ptLines.map((l) => `${l.name}(${l.material})`).filter(Boolean))];
      const matText = pt.material || (mats.length ? mats.join("、") : "钢架结构、哑光喷绘及基础灯光");
      const qty = Math.max(1, Number(pt.quantity || 1));
      const unitPrice = pt.unit_price !== undefined ? Number(pt.unit_price) : +(subtotalFromLines / qty).toFixed(2);
      return {
        point_id: pt.point_id || `P${String(idx + 1).padStart(2, "0")}`,
        codeNum: String(idx + 1).padStart(2, "0"),
        name: pt.name || `点位 ${idx + 1}`,
        x: +Number(pt.x || 0).toFixed(2),
        y: +Number(pt.y || 0).toFixed(2),
        width: +Number(pt.width || 3.0).toFixed(2),
        depth: +Number(pt.depth || 2.5).toFixed(2),
        height_m: pt.height_m !== undefined ? +Number(pt.height_m).toFixed(2) : parseHeightFromLines(ptLines, kind, venueH),
        quantity: qty,
        material: matText,
        unit_price: +unitPrice.toFixed(2),
        category: pt.category || (ptLines[0]?.category || STYLE_PALETTE[kind]?.label || "布置物料"),
        kind,
        rotation: Number(pt.rotation || 0),
        required: !!pt.required,
      };
    });
  }

  function getVenueDims() {
    const b = state.plan?.brief || {};
    return {
      L: Number(b.length_m || 20),
      W: Number(b.width_m || 12),
      H: Number(b.height_m || 5.5),
      entrance: b.entrance || "南",
      name: b.event_name || "活动空间布置方案",
    };
  }

  function getAisle() {
    return state.plan?.aisle || null;
  }

  function rectsOverlap(a, b, eps = 0.04) {
    return (
      a.x < b.x + b.width - eps &&
      a.x + a.width > b.x + eps &&
      a.y < b.y + b.depth - eps &&
      a.y + a.depth > b.y + eps
    );
  }

  function computeConstraints() {
    const issues = [];
    const { L, W, H } = getVenueDims();
    const aisle = getAisle();
    for (let i = 0; i < state.items.length; i++) {
      const a = state.items[i];
      if (a.x < -0.02 || a.y < -0.02 || a.x + a.width > L + 0.02 || a.y + a.depth > W + 0.02) {
        issues.push(`${a.codeNum} ${a.name} 超出场地边界 (${L}×${W} m)`);
      }
      if (a.height_m > H) {
        issues.push(`${a.codeNum} ${a.name} 高度 ${a.height_m}m 超过净高 ${H}m`);
      }
      if (aisle && rectsOverlap(a, aisle, 0.05)) {
        issues.push(`${a.codeNum} ${a.name} 与 消防主通道 重叠`);
      }
      for (let j = i + 1; j < state.items.length; j++) {
        const b = state.items[j];
        if (rectsOverlap(a, b, 0.04)) {
          issues.push(`${a.codeNum} ${a.name} 与 ${b.codeNum} ${b.name} 重叠`);
        }
      }
    }
    return issues;
  }

  function computeTotals() {
    const preTax = state.items.reduce((s, it) => s + Number(it.unit_price || 0) * Math.max(1, Number(it.quantity || 1)), 0);
    const taxRate = Number(state.plan?.quotation?.tax_rate ?? 0.06);
    const tax = preTax * taxRate;
    const grand = preTax + tax;
    return { preTax, taxRate, tax, grand };
  }

  function updateHeaderAndTotals() {
    const { L, W, name } = getVenueDims();
    const { preTax, taxRate, tax, grand } = computeTotals();
    const issues = computeConstraints();
    const metaEl = getEl("cadMetaLine");
    if (metaEl) {
      metaEl.innerHTML = `${name} · ${L} × ${W} m · <strong>${fmtMoney(grand)}</strong>`;
    }
    const cntEl = getEl("cadInsCount");
    if (cntEl) {
      cntEl.textContent = `${state.items.length} 个点位 · ${issues.length} 处约束`;
    }
    const totalEl = getEl("total");
    if (totalEl) totalEl.textContent = fmtMoney(grand);
    const finalPrice = getEl("finalPrice");
    if (finalPrice) finalPrice.textContent = fmtMoney(grand);

    const alertBox = getEl("cadAlertBox");
    if (alertBox) {
      if (issues.length === 0) {
        alertBox.className = "cad-alert-box is-clean";
        alertBox.innerHTML = `<div class="cad-alert-title">✅ 空间合规校验通过</div><div>全部 ${state.items.length} 个点位均在 ${L}×${W} m 红线内，与消防主通道零重叠。</div>`;
      } else {
        alertBox.className = "cad-alert-box";
        alertBox.innerHTML = `<div class="cad-alert-title">⚠️ 请核对 ${issues.length} 处问题</div><ul class="cad-alert-list">${issues.slice(0, 6).map((m) => `<li>${m}</li>`).join("")}</ul>`;
      }
    }

    // Also live-refresh the BOM summary strip if edited
    if (state.dirty && state.plan) {
      const budget = Number(state.plan.brief?.budget || 0);
      const sumEl = getEl("summary");
      if (sumEl) {
        sumEl.innerHTML = `未税 ${fmtMoney(preTax)}　税额 (${+(taxRate * 100).toFixed(2)}%) ${fmtMoney(tax)}　<b>含税 ${fmtMoney(grand)}</b><span class="${budget < grand ? "warning" : ""}">预算余量 ${fmtMoney(budget - grand)}</span>`;
      }
      const rowsEl = getEl("rows");
      if (rowsEl) {
        rowsEl.innerHTML = state.items.map((it) => {
          const sub = Number(it.unit_price || 0) * Math.max(1, Number(it.quantity || 1));
          const hit = it.point_id === state.selectedId ? ' class="hit"' : "";
          return `<tr data-id="${it.point_id}"${hit}><td>${it.point_id}</td><td>${it.codeNum} · ${it.name}</td><td>${it.category} / ${it.material}</td><td>${it.width.toFixed(2)}×${it.depth.toFixed(2)}×${it.height_m.toFixed(2)} m</td><td>${it.quantity}</td><td>${it.quantity} 套</td><td>${fmtMoney(it.unit_price)}</td><td>${fmtMoney(sub)}</td></tr>`;
        }).join("");
      }
    }
  }

  /* ==================== SHARED SVG DEFS (GRID + HATCHING) ==================== */
  function appendBlueprintDefs(svg, uid, gridPx, subPx) {
    const defs = svgEl("defs", {}, svg);
    const op = state.gridOpacity;

    const pSub = svgEl("pattern", { id: `subGrid_${uid}`, width: subPx, height: subPx, patternUnits: "userSpaceOnUse" }, defs);
    svgEl("path", { d: `M ${subPx} 0 L 0 0 0 ${subPx}`, fill: "none", stroke: `rgba(125, 185, 255, ${(0.11 * op).toFixed(3)})`, "stroke-width": 0.7 }, pSub);

    const pMaj = svgEl("pattern", { id: `majGrid_${uid}`, width: gridPx, height: gridPx, patternUnits: "userSpaceOnUse" }, defs);
    svgEl("rect", { width: gridPx, height: gridPx, fill: `url(#subGrid_${uid})` }, pMaj);
    svgEl("path", { d: `M ${gridPx} 0 L 0 0 0 ${gridPx}`, fill: "none", stroke: `rgba(130, 195, 255, ${(0.24 * op).toFixed(3)})`, "stroke-width": 1.0 }, pMaj);

    const hatchWarn = svgEl("pattern", { id: `hatchWarn_${uid}`, width: 10, height: 10, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
    svgEl("line", { x1: 0, y1: 0, x2: 0, y2: 10, stroke: "rgba(148, 163, 255, 0.42)", "stroke-width": 2.4 }, hatchWarn);

    const hatchFire = svgEl("pattern", { id: `hatchFire_${uid}`, width: 12, height: 12, patternUnits: "userSpaceOnUse", patternTransform: "rotate(-45)" }, defs);
    svgEl("line", { x1: 0, y1: 0, x2: 0, y2: 12, stroke: "rgba(56, 189, 248, 0.28)", "stroke-width": 2.2 }, hatchFire);

    const hatchOut = svgEl("pattern", { id: `hatchOut_${uid}`, width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
    svgEl("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "rgba(148, 163, 184, 0.25)", "stroke-width": 1.5 }, hatchOut);
  }

  /* ==================== DETAILED PLAN MATERIAL SYMBOLS ==================== */
  function drawPlanMaterialDetail(g, it, x, y, w, h, pal) {
    const k = it.kind;
    // Main translucent fill + crisp outline
    svgEl("rect", {
      class: "cad-outline",
      x, y, width: w, height: h, rx: 4,
      fill: pal.fill, stroke: pal.stroke, "stroke-width": 1.8,
    }, g);

    if (k === "stage") {
      // LED back screen bar
      svgEl("rect", { x: x + 6, y: y + 4, width: Math.max(10, w - 12), height: Math.max(4, h * 0.1), rx: 2, fill: "#93c5fd", opacity: 0.72 }, g);
      // Overhead lighting truss dots
      const dots = Math.max(3, Math.min(8, Math.floor(w / 28)));
      for (let i = 0; i < dots; i++) {
        const cx = x + (w / (dots + 1)) * (i + 1);
        svgEl("circle", { cx, cy: y + h - 7, r: 3.1, fill: "none", stroke: "#e0f2fe", "stroke-width": 1.3 }, g);
      }
      // Left & right PA speaker icon boxes
      if (w > 60) {
        for (const sx of [x + 8, x + w - 18]) {
          svgEl("rect", { x: sx, y: y + h * 0.36, width: 10, height: 14, rx: 2, fill: "rgba(10,23,48,0.65)", stroke: "#93c5fd", "stroke-width": 1.1 }, g);
          svgEl("circle", { cx: sx + 5, cy: y + h * 0.36 + 7, r: 2.6, fill: "#7dd3fc" }, g);
        }
      }
    } else if (k === "seating" || k === "seating2") {
      // Individual chair squares matrix just like the reference screenshot!
      const pad = 6;
      const innerW = Math.max(8, w - pad * 2);
      const innerH = Math.max(8, h - pad * 2);
      const cols = Math.max(3, Math.min(9, Math.floor(innerW / 15)));
      const rows = Math.max(2, Math.min(7, Math.floor(innerH / 14)));
      const cellW = innerW / cols;
      const cellH = innerH / rows;
      const cw = Math.max(4, cellW * 0.62);
      const ch = Math.max(4, cellH * 0.60);
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          svgEl("rect", {
            x: x + pad + c * cellW + (cellW - cw) / 2,
            y: y + pad + r * cellH + (cellH - ch) / 2,
            width: cw, height: ch, rx: 1.8,
            fill: pal.accent, opacity: 0.48,
            stroke: pal.stroke, "stroke-width": 0.7,
          }, g);
        }
      }
    } else if (k === "photo") {
      // Backdrop truss + spotlight triangles
      svgEl("line", { x1: x + 5, y1: y + 6, x2: x + w - 5, y2: y + 6, stroke: "#f3e8ff", "stroke-width": 2.4 }, g);
      for (let i = 1; i <= 3; i++) {
        const cx = x + (w * i) / 4;
        svgEl("circle", { cx, cy: y + h - 8, r: 3.2, fill: "#e9d5ff", opacity: 0.8 }, g);
      }
    } else if (k === "reception" || k === "catering") {
      // Long desk counter + service station circles
      svgEl("rect", { x: x + 6, y: y + h * 0.25, width: Math.max(8, w - 12), height: Math.max(8, h * 0.42), rx: 3, fill: "rgba(255,255,255,0.12)", stroke: pal.accent, "stroke-width": 1.1 }, g);
      const seats = Math.max(2, Math.min(5, Math.floor(w / 24)));
      for (let i = 0; i < seats; i++) {
        svgEl("circle", { cx: x + (w / (seats + 1)) * (i + 1), cy: y + h * 0.8, r: 3.3, fill: pal.accent, opacity: 0.78 }, g);
      }
    } else if (k === "booth") {
      // L-wall partition + display plinths
      svgEl("path", { d: `M ${x + 5} ${y + h - 5} L ${x + 5} ${y + 5} L ${x + w - 5} ${y + 5}`, fill: "none", stroke: pal.accent, "stroke-width": 2.6 }, g);
      const pw = Math.min(18, w * 0.26);
      const ph = Math.min(14, h * 0.26);
      svgEl("rect", { x: x + w * 0.25, y: y + h * 0.46, width: pw, height: ph, rx: 2, fill: "rgba(52,211,153,0.38)", stroke: "#a7f3d0", "stroke-width": 1 }, g);
      svgEl("rect", { x: x + w * 0.62, y: y + h * 0.46, width: pw, height: ph, rx: 2, fill: "rgba(52,211,153,0.38)", stroke: "#a7f3d0", "stroke-width": 1 }, g);
    } else if (k === "lounge") {
      // Two facing sofas + round coffee table
      const cx = x + w / 2, cy = y + h / 2;
      svgEl("circle", { cx, cy, r: Math.min(11, Math.min(w, h) * 0.2), fill: "rgba(45,212,191,0.3)", stroke: "#99f6e4", "stroke-width": 1.2 }, g);
      svgEl("rect", { x: x + 7, y: y + 6, width: Math.max(8, w - 14), height: Math.max(6, h * 0.18), rx: 3, fill: "rgba(45,212,191,0.32)", stroke: "#5eead4", "stroke-width": 1 }, g);
      svgEl("rect", { x: x + 7, y: y + h - Math.max(12, h * 0.18 + 6), width: Math.max(8, w - 14), height: Math.max(6, h * 0.18), rx: 3, fill: "rgba(45,212,191,0.32)", stroke: "#5eead4", "stroke-width": 1 }, g);
    } else if (k === "entrance") {
      // Entry directional chevrons ^^^
      const cy = y + h * 0.62;
      for (const dx of [-14, 0, 14]) {
        const px = x + w / 2 + dx;
        svgEl("path", { d: `M ${px - 4} ${cy + 4} L ${px} ${cy - 3} L ${px + 4} ${cy + 4}`, fill: "none", stroke: "#bae6fd", "stroke-width": 1.6 }, g);
      }
    }

    // Crisp Floating Dark Badge with Number + Name + Dimensions (like reference photo!)
    if (state.showNames) {
      const cx = x + w / 2;
      const cy = y + h / 2;
      const labelText = `${it.codeNum} ${it.name}`;
      const dimText = `${it.width.toFixed(2)} × ${it.depth.toFixed(2)} m`;
      const bw = Math.min(Math.max(labelText.length * 10 + 18, 86), Math.max(w + 24, 108));
      const bh = h > 42 ? 34 : 20;
      svgEl("rect", {
        x: cx - bw / 2, y: cy - bh / 2, width: bw, height: bh, rx: 4,
        fill: "rgba(7, 14, 28, 0.88)", stroke: pal.stroke, "stroke-width": 1,
      }, g);
      // Number pill
      svgEl("rect", { x: cx - bw / 2 + 4, y: cy - bh / 2 + 3, width: 18, height: 14, rx: 3, fill: pal.accent }, g);
      const numT = svgEl("text", { x: cx - bw / 2 + 13, y: cy - bh / 2 + 13.5, "text-anchor": "middle", fill: "#091224", "font-size": 9.5, "font-weight": 800, "font-family": "Consolas,monospace" }, g);
      numT.textContent = it.codeNum;
      const nameT = svgEl("text", { x: cx - bw / 2 + 26, y: cy - bh / 2 + 13.5, fill: "#f8fafc", "font-size": 10.5, "font-weight": 700 }, g);
      nameT.textContent = it.name;
      if (h > 42) {
        const dimT = svgEl("text", { x: cx, y: cy + 12, "text-anchor": "middle", fill: "#94a3b8", "font-size": 9.5, "font-family": "Consolas,monospace" }, g);
        dimT.textContent = dimText;
      }
    }

    // Selection corner handles
    if (it.point_id === state.selectedId) {
      for (const [hx, hy] of [[x, y], [x + w, y], [x, y + h], [x + w, y + h]]) {
        svgEl("rect", { x: hx - 4, y: hy - 4, width: 8, height: 8, rx: 1.5, fill: "#ffffff", stroke: "#0ea5e9", "stroke-width": 1.6 }, g);
      }
    }
  }

  /* ==================== 1. PLAN VIEW (平面俯视图) ==================== */
  function buildPlanSvg(uid, compact = false) {
    const { L, W, entrance } = getVenueDims();
    const aisle = getAisle();
    const vw = 960;
    const vh = compact ? 520 : 600;
    const padL = 72, padR = 46, padT = 64, padB = 64;
    const scale = Math.min((vw - padL - padR) / L, (vh - padT - padB) / W) * (compact ? 1 : state.zoom);
    const ox = (vw - L * scale) / 2 + 10;
    const oy = (vh - W * scale) / 2;

    const svg = svgEl("svg", { viewBox: `0 0 ${vw} ${vh}`, preserveAspectRatio: "xMidYMid meet" });
    svg.dataset.viewType = "plan";
    appendBlueprintDefs(svg, uid, scale, scale / 2);

    // Outer blueprint background + grid
    svgEl("rect", { x: 0, y: 0, width: vw, height: vh, fill: "#0c1d3c" }, svg);
    svgEl("rect", { x: ox, y: oy, width: L * scale, height: W * scale, fill: `url(#majGrid_${uid})` }, svg);

    // Top dimension bar (← L m →) + ticks every 5m
    svgEl("line", { x1: ox, y1: oy - 34, x2: ox + L * scale, y2: oy - 34, stroke: "#cbd5e1", "stroke-width": 1.2 }, svg);
    const topDim = svgEl("text", { x: ox + (L * scale) / 2, y: oy - 40, "text-anchor": "middle", fill: "#f8fafc", "font-size": 13, "font-weight": 800, "font-family": "Consolas,monospace" }, svg);
    topDim.textContent = `${L} m`;
    for (let m = 0; m <= L; m += L > 20 ? 5 : 4) {
      const tx = ox + m * scale;
      svgEl("line", { x1: tx, y1: oy - 8, x2: tx, y2: oy, stroke: "#94a3b8", "stroke-width": 1.2 }, svg);
      const t = svgEl("text", { x: tx, y: oy - 13, "text-anchor": "middle", fill: "#93c5fd", "font-size": 10.5, "font-family": "Consolas,monospace" }, svg);
      t.textContent = String(m);
    }

    // Left dimension bar (↕ W m) + ticks
    svgEl("line", { x1: ox - 36, y1: oy, x2: ox - 36, y2: oy + W * scale, stroke: "#cbd5e1", "stroke-width": 1.2 }, svg);
    const leftDim = svgEl("text", { x: ox - 44, y: oy + (W * scale) / 2, "text-anchor": "middle", fill: "#f8fafc", "font-size": 13, "font-weight": 800, "font-family": "Consolas,monospace", transform: `rotate(-90 ${ox - 44} ${oy + (W * scale) / 2})` }, svg);
    leftDim.textContent = `${W} m`;
    for (let m = 0; m <= W; m += W > 14 ? 5 : 3) {
      const ty = oy + m * scale;
      svgEl("line", { x1: ox - 8, y1: ty, x2: ox, y2: ty, stroke: "#94a3b8", "stroke-width": 1.2 }, svg);
      const t = svgEl("text", { x: ox - 13, y: ty + 3.5, "text-anchor": "end", fill: "#93c5fd", "font-size": 10.5, "font-family": "Consolas,monospace" }, svg);
      t.textContent = String(m);
    }

    // Main Fire Aisle (hatched zone!)
    if (aisle) {
      const ax = ox + aisle.x * scale;
      const ay = oy + aisle.y * scale;
      const aw = aisle.width * scale;
      const ah = aisle.depth * scale;
      svgEl("rect", { x: ax, y: ay, width: aw, height: ah, fill: `url(#hatchFire_${uid})`, stroke: "rgba(56,189,248,0.55)", "stroke-width": 1.3, "stroke-dasharray": "6 4" }, svg);
      const at = svgEl("text", { x: ax + aw / 2, y: ay + ah / 2, "text-anchor": "middle", fill: "#7dd3fc", "font-size": 11, "font-weight": 700, transform: `rotate(-90 ${ax + aw / 2} ${ay + ah / 2})` }, svg);
      at.textContent = `消防主通道 ${aisle.width_m || aisle.width}m（禁占）`;
    }

    // Venue crisp white perimeter wall
    svgEl("rect", { x: ox, y: oy, width: L * scale, height: W * scale, fill: "none", stroke: "#f8fafc", "stroke-width": 2.6 }, svg);

    // Main Entrance marker on matching wall
    const entX = entrance === "东" ? ox + L * scale : entrance === "西" ? ox : ox + (L * scale) / 2;
    const entY = entrance === "北" ? oy : entrance === "南" ? oy + W * scale : oy + (W * scale) / 2;
    svgEl("rect", { x: entX - 42, y: entY - 11, width: 84, height: 22, rx: 5, fill: "#07142b", stroke: "#34d399", "stroke-width": 1.4 }, svg);
    const entT = svgEl("text", { x: entX, y: entY + 4, "text-anchor": "middle", fill: "#6ee7b7", "font-size": 11, "font-weight": 800 }, svg);
    entT.textContent = `门 主入口(${entrance})`;

    // Clickable & Draggable Point Items
    for (const it of state.items) {
      const pal = STYLE_PALETTE[it.kind] || STYLE_PALETTE.custom;
      const x = ox + it.x * scale;
      const y = oy + it.y * scale;
      const w = it.width * scale;
      const h = it.depth * scale;
      const g = svgEl("g", {
        class: `cad-item cad-draggable ${it.point_id === state.selectedId ? "is-selected" : ""}`,
        "data-pid": it.point_id,
      }, svg);
      drawPlanMaterialDetail(g, it, x, y, w, h, pal);

      // Drag & click support in plan view (window-level drag survives SVG re-render!)
      g.addEventListener("pointerdown", (ev) => {
        ev.stopPropagation();
        if (!compact) {
          const pt = svg.createSVGPoint();
          pt.x = ev.clientX;
          pt.y = ev.clientY;
          const ctm = svg.getScreenCTM();
          if (ctm) {
            const startSvg = pt.matrixTransform(ctm.inverse());
            state.dragging = {
              pid: it.point_id,
              startSvgX: startSvg.x,
              startSvgY: startSvg.y,
              origX: it.x,
              origY: it.y,
              scale,
              moved: false,
            };
          }
        }
        selectItem(it.point_id);
      });
    }

    // Bottom CAD Footer Legend (inside SVG just like the reference screenshot!)
    const footY = oy + W * scale + 32;
    const origTxt = svgEl("text", { x: ox, y: footY, fill: "#94a3b8", "font-size": 11, "font-family": "Consolas,monospace" }, svg);
    origTxt.textContent = "原点在左上 · 单位 m";

    svgEl("rect", { x: ox + L * scale * 0.36, y: footY - 10, width: 16, height: 11, fill: `url(#hatchOut_${uid})`, stroke: "#94a3b8", "stroke-width": 1 }, svg);
    const areaTxt = svgEl("text", { x: ox + L * scale * 0.36 + 22, y: footY, fill: "#cbd5e1", "font-size": 11 }, svg);
    areaTxt.textContent = `边界外不可用 · 围合 ${(L * W).toFixed(1)} m²`;

    // Scale bar (0 — 3 m)
    const sbLen = Math.min(3 * scale, 110);
    const sbX = ox + L * scale - sbLen;
    svgEl("rect", { x: sbX, y: footY - 6, width: sbLen / 2, height: 5, fill: "#f8fafc" }, svg);
    svgEl("rect", { x: sbX + sbLen / 2, y: footY - 6, width: sbLen / 2, height: 5, fill: "#38bdf8" }, svg);
    const sb0 = svgEl("text", { x: sbX, y: footY - 11, fill: "#cbd5e1", "font-size": 10, "font-family": "Consolas,monospace" }, svg);
    sb0.textContent = "0";
    const sb3 = svgEl("text", { x: sbX + sbLen, y: footY - 11, "text-anchor": "end", fill: "#cbd5e1", "font-size": 10, "font-family": "Consolas,monospace" }, svg);
    sb3.textContent = "3 m";

    // Pointer move / up attached once on window (in wireControls) for smooth dragging across re-renders
    return svg;
  }

  /* ==================== 2 & 3. FRONT / SIDE ELEVATION (正视图 / 侧视图) ==================== */
  function buildElevationSvg(uid, axis = "front", compact = false) {
    const { L, W, H } = getVenueDims();
    const span = axis === "front" ? L : W;
    const vw = 960;
    const vh = compact ? 520 : 580;
    const padL = 74, padR = 46, padT = 66, padB = 74;
    const scaleX = ((vw - padL - padR) / span) * (compact ? 1 : state.zoom);
    const scaleY = Math.min((vh - padT - padB) / (H + 0.8), scaleX * 1.45);
    const ox = (vw - span * scaleX) / 2 + 12;
    const groundY = vh - padB;
    const ceilY = groundY - H * scaleY;

    const svg = svgEl("svg", { viewBox: `0 0 ${vw} ${vh}`, preserveAspectRatio: "xMidYMid meet" });
    appendBlueprintDefs(svg, uid, Math.max(24, scaleX), Math.max(12, scaleX / 2));
    svgEl("rect", { x: 0, y: 0, width: vw, height: vh, fill: "#0c1d3c" }, svg);
    svgEl("rect", { x: ox, y: ceilY, width: span * scaleX, height: H * scaleY, fill: `url(#majGrid_${uid})` }, svg);

    // Ceiling line & Height ruler
    svgEl("line", { x1: ox, y1: ceilY, x2: ox + span * scaleX, y2: ceilY, stroke: "#f8fafc", "stroke-width": 2, "stroke-dasharray": "8 5" }, svg);
    const ceilLbl = svgEl("text", { x: ox + span * scaleX - 4, y: ceilY - 8, "text-anchor": "end", fill: "#fde68a", "font-size": 11.5, "font-weight": 700, "font-family": "Consolas,monospace" }, svg);
    ceilLbl.textContent = `净高红线 H = ${H.toFixed(1)} m（${axis === "front" ? "正立面 X–Z" : "侧剖面 Y–Z"}）`;

    // Ground datum line
    svgEl("line", { x1: ox - 18, y1: groundY, x2: ox + span * scaleX + 18, y2: groundY, stroke: "#f8fafc", "stroke-width": 2.8 }, svg);
    for (let z = 0; z <= Math.ceil(H); z += 1) {
      if (z > H + 0.1) break;
      const zy = groundY - z * scaleY;
      svgEl("line", { x1: ox - 8, y1: zy, x2: ox, y2: zy, stroke: "#94a3b8", "stroke-width": 1.2 }, svg);
      const t = svgEl("text", { x: ox - 13, y: zy + 4, "text-anchor": "end", fill: "#93c5fd", "font-size": 10.5, "font-family": "Consolas,monospace" }, svg);
      t.textContent = `${z.toFixed(1)}m`;
    }
    for (let m = 0; m <= span; m += span > 16 ? 4 : 3) {
      const mx = ox + m * scaleX;
      svgEl("line", { x1: mx, y1: groundY, x2: mx, y2: groundY + 8, stroke: "#94a3b8", "stroke-width": 1.2 }, svg);
      const t = svgEl("text", { x: mx, y: groundY + 22, "text-anchor": "middle", fill: "#93c5fd", "font-size": 10.5, "font-family": "Consolas,monospace" }, svg);
      t.textContent = `${m}m`;
    }

    // Painter's sort: back items first so front items sit clearly in front
    const ordered = [...state.items].sort((a, b) => (axis === "front" ? a.y - b.y : b.x - a.x));
    for (const it of ordered) {
      const pal = STYLE_PALETTE[it.kind] || STYLE_PALETTE.custom;
      const u = axis === "front" ? it.x : it.y;
      const uw = axis === "front" ? it.width : it.depth;
      const ex = ox + u * scaleX;
      const ew = uw * scaleX;
      const eh = it.height_m * scaleY;
      const ey = groundY - eh;

      const g = svgEl("g", {
        class: `cad-item ${it.point_id === state.selectedId ? "is-selected" : ""}`,
        "data-pid": it.point_id,
      }, svg);

      // Architectural elevation envelope
      svgEl("rect", {
        class: "cad-outline",
        x: ex, y: ey, width: ew, height: eh, rx: 3,
        fill: pal.fill, stroke: pal.stroke, "stroke-width": 1.8,
      }, g);

      // Detailed architectural elevation structure by material kind
      if (it.kind === "stage") {
        // Raised stage deck
        const deckH = Math.max(8, 0.38 * scaleY);
        svgEl("rect", { x: ex, y: groundY - deckH, width: ew, height: deckH, fill: "rgba(96,165,250,0.45)", stroke: "#bfdbfe", "stroke-width": 1.2 }, g);
        // Overhead truss beam with diagonal cross-bracing
        const trussH = Math.max(10, 0.42 * scaleY);
        svgEl("rect", { x: ex, y: ey, width: ew, height: trussH, fill: "rgba(15,23,42,0.7)", stroke: "#93c5fd", "stroke-width": 1.3 }, g);
        const segs = Math.max(4, Math.floor(ew / 22));
        for (let s = 0; s < segs; s++) {
          const sx1 = ex + (ew / segs) * s;
          const sx2 = ex + (ew / segs) * (s + 1);
          svgEl("line", { x1: sx1, y1: ey, x2: sx2, y2: ey + trussH, stroke: "#7dd3fc", "stroke-width": 0.9 }, g);
          svgEl("line", { x1: sx2, y1: ey, x2: sx1, y2: ey + trussH, stroke: "#7dd3fc", "stroke-width": 0.9 }, g);
        }
        // Central LED Main Screen
        svgEl("rect", {
          x: ex + ew * 0.12, y: ey + trussH + 8,
          width: ew * 0.76, height: Math.max(16, eh - deckH - trussH - 16),
          rx: 2, fill: "rgba(14,165,233,0.34)", stroke: "#e0f2fe", "stroke-width": 1.4,
        }, g);
      } else if (it.kind === "seating" || it.kind === "seating2") {
        // Silhouettes of rows of chairs
        const cnt = Math.max(3, Math.min(10, Math.floor(ew / 18)));
        for (let c = 0; c < cnt; c++) {
          const cx = ex + (ew / cnt) * c + 3;
          const cw = Math.max(6, ew / cnt - 6);
          svgEl("rect", { x: cx, y: ey + 4, width: cw, height: eh * 0.55, rx: 2, fill: pal.accent, opacity: 0.42 }, g);
          svgEl("line", { x1: cx + 2, y1: ey + eh * 0.59, x2: cx + 2, y2: groundY, stroke: pal.stroke, "stroke-width": 1.2 }, g);
          svgEl("line", { x1: cx + cw - 2, y1: ey + eh * 0.59, x2: cx + cw - 2, y2: groundY, stroke: pal.stroke, "stroke-width": 1.2 }, g);
        }
      } else if (it.kind === "booth" || it.kind === "photo" || it.kind === "entrance") {
        // Fascia header board + columns
        const headH = Math.min(22, eh * 0.22);
        svgEl("rect", { x: ex + 2, y: ey + 2, width: Math.max(8, ew - 4), height: headH, fill: "rgba(255,255,255,0.14)", stroke: pal.accent, "stroke-width": 1.1 }, g);
        svgEl("line", { x1: ex + 6, y1: ey + headH + 2, x2: ex + 6, y2: groundY, stroke: pal.accent, "stroke-width": 2 }, g);
        svgEl("line", { x1: ex + ew - 6, y1: ey + headH + 2, x2: ex + ew - 6, y2: groundY, stroke: pal.accent, "stroke-width": 2 }, g);
      }

      if (state.showNames) {
        const ly = Math.max(ceilY + 14, ey + Math.min(eh / 2, 26));
        const bw = Math.min(Math.max(it.name.length * 11 + 36, 76), Math.max(ew + 18, 92));
        svgEl("rect", { x: ex + ew / 2 - bw / 2, y: ly - 10, width: bw, height: 20, rx: 4, fill: "rgba(7,14,28,0.88)", stroke: pal.stroke, "stroke-width": 1 }, g);
        const t = svgEl("text", { x: ex + ew / 2, y: ly + 4, "text-anchor": "middle", fill: "#f8fafc", "font-size": 10.5, "font-weight": 700 }, g);
        t.textContent = `${it.codeNum} ${it.name} (${it.height_m}m)`;
      }

      g.addEventListener("click", (ev) => {
        ev.stopPropagation();
        selectItem(it.point_id);
      });
    }

    return svg;
  }

  /* ==================== 4. ISOMETRIC 2.5D CAD VIEW (轴测蓝图) ==================== */
  function buildIsoSvg(uid, compact = false) {
    const { L, W, H } = getVenueDims();
    const aisle = getAisle();
    const vw = 960;
    const vh = compact ? 520 : 580;
    const cos = Math.cos(Math.PI / 6);
    const sin = Math.sin(Math.PI / 6) * 0.85;
    const rawW = (L + W) * cos;
    const rawH = (L + W) * sin + H * 1.15;
    const sc = Math.min((vw - 120) / rawW, (vh - 110) / rawH) * (compact ? 1 : state.zoom);
    const originX = vw / 2 - ((L - W) * cos * sc) / 2;
    const originY = vh - 68 - (L + W) * sin * sc * 0.04;

    const proj = (x, y, z = 0) => [
      originX + (x - y) * cos * sc,
      originY - ((L + W) - (x + y)) * sin * sc - z * sc * 0.92,
    ];
    const ptsStr = (arr) => arr.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");

    const svg = svgEl("svg", { viewBox: `0 0 ${vw} ${vh}`, preserveAspectRatio: "xMidYMid meet" });
    svgEl("rect", { x: 0, y: 0, width: vw, height: vh, fill: "#0b1a36" }, svg);

    // Isometric floor grid
    const floorPts = [proj(0, 0, 0), proj(L, 0, 0), proj(L, W, 0), proj(0, W, 0)];
    svgEl("polygon", { points: ptsStr(floorPts), fill: "#102750", stroke: "#f8fafc", "stroke-width": 2.2 }, svg);
    for (let x = 2; x < L; x += 2) {
      const a = proj(x, 0, 0), b = proj(x, W, 0);
      svgEl("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: `rgba(130,195,255,${(0.2 * state.gridOpacity).toFixed(2)})`, "stroke-width": 0.9 }, svg);
    }
    for (let y = 2; y < W; y += 2) {
      const a = proj(0, y, 0), b = proj(L, y, 0);
      svgEl("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: `rgba(130,195,255,${(0.2 * state.gridOpacity).toFixed(2)})`, "stroke-width": 0.9 }, svg);
    }

    // Back wireframe ceiling envelope
    for (const [x, y] of [[0, 0], [L, 0], [0, W]]) {
      const a = proj(x, y, 0), b = proj(x, y, H);
      svgEl("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: "rgba(148,163,184,0.32)", "stroke-dasharray": "4 4", "stroke-width": 1 }, svg);
    }
    const c0 = proj(0, 0, H), c1 = proj(L, 0, H), c2 = proj(0, W, H);
    svgEl("polyline", { points: ptsStr([c2, c0, c1]), fill: "none", stroke: "rgba(148,163,184,0.35)", "stroke-dasharray": "5 4", "stroke-width": 1.1 }, svg);

    // Fire aisle on floor
    if (aisle) {
      const ap = [
        proj(aisle.x, aisle.y, 0),
        proj(aisle.x + aisle.width, aisle.y, 0),
        proj(aisle.x + aisle.width, aisle.y + aisle.depth, 0),
        proj(aisle.x, aisle.y + aisle.depth, 0),
      ];
      svgEl("polygon", { points: ptsStr(ap), fill: "rgba(56,189,248,0.14)", stroke: "#38bdf8", "stroke-dasharray": "5 3", "stroke-width": 1.2 }, svg);
    }

    // Depth-sorted 2.5D architectural prisms (painter's order: smaller x+y in back)
    const sorted = [...state.items].sort((a, b) => (a.x + a.y) - (b.x + b.y));
    for (const it of sorted) {
      const pal = STYLE_PALETTE[it.kind] || STYLE_PALETTE.custom;
      const x1 = it.x, y1 = it.y, x2 = it.x + it.width, y2 = it.y + it.depth, z = it.height_m;
      const g = svgEl("g", {
        class: `cad-item ${it.point_id === state.selectedId ? "is-selected" : ""}`,
        "data-pid": it.point_id,
      }, svg);

      const b00 = proj(x1, y1, 0), b10 = proj(x2, y1, 0), b11 = proj(x2, y2, 0), b01 = proj(x1, y2, 0);
      const t00 = proj(x1, y1, z), t10 = proj(x2, y1, z), t11 = proj(x2, y2, z), t01 = proj(x1, y2, z);

      // Left-front face (y2)
      svgEl("polygon", { points: ptsStr([b01, b11, t11, t01]), fill: pal.fill, stroke: pal.stroke, "stroke-width": 1.4 }, g);
      // Right-front face (x2)
      svgEl("polygon", { points: ptsStr([b10, b11, t11, t10]), fill: pal.fill, opacity: 0.72, stroke: pal.stroke, "stroke-width": 1.4 }, g);
      // Top roof face
      svgEl("polygon", { class: "cad-outline", points: ptsStr([t00, t10, t11, t01]), fill: pal.fill, stroke: pal.accent, "stroke-width": 1.8 }, g);

      // Extra LED screen line for stage
      if (it.kind === "stage") {
        const l1 = proj(x1 + it.width * 0.12, y1 + 0.2, 0.4);
        const l2 = proj(x2 - it.width * 0.12, y1 + 0.2, 0.4);
        const l3 = proj(x2 - it.width * 0.12, y1 + 0.2, z * 0.86);
        const l4 = proj(x1 + it.width * 0.12, y1 + 0.2, z * 0.86);
        svgEl("polygon", { points: ptsStr([l1, l2, l3, l4]), fill: "rgba(56,189,248,0.45)", stroke: "#e0f2fe", "stroke-width": 1.4 }, g);
      }

      if (state.showNames) {
        const mid = proj(x1 + it.width / 2, y1 + it.depth / 2, z + 0.25);
        const bw = Math.max(66, it.name.length * 10 + 30);
        svgEl("rect", { x: mid[0] - bw / 2, y: mid[1] - 11, width: bw, height: 19, rx: 4, fill: "rgba(7,14,28,0.88)", stroke: pal.stroke, "stroke-width": 1 }, g);
        const t = svgEl("text", { x: mid[0], y: mid[1] + 2.5, "text-anchor": "middle", fill: "#f8fafc", "font-size": 10, "font-weight": 700 }, g);
        t.textContent = `${it.codeNum} ${it.name}`;
      }

      g.addEventListener("click", (ev) => {
        ev.stopPropagation();
        selectItem(it.point_id);
      });
    }

    return svg;
  }

  /* ==================== RENDER VIEWPORT ==================== */
  function renderCanvasOnly() {
    const vp = getEl("cadViewport");
    const alt = getEl("cadAltStage");
    if (!vp) return;

    const isCadMode = ["plan", "front", "side", "iso", "quad"].includes(state.viewMode);
    vp.hidden = !isCadMode;
    if (alt) alt.hidden = isCadMode;
    if (!isCadMode) return;

    vp.innerHTML = "";
    if (state.viewMode === "plan") {
      vp.appendChild(buildPlanSvg("plan", false));
    } else if (state.viewMode === "front") {
      vp.appendChild(buildElevationSvg("front", "front", false));
    } else if (state.viewMode === "side") {
      vp.appendChild(buildElevationSvg("side", "side", false));
    } else if (state.viewMode === "iso") {
      vp.appendChild(buildIsoSvg("iso", false));
    } else if (state.viewMode === "quad") {
      const grid = document.createElement("div");
      grid.className = "cad-quad-grid";
      const defs = [
        ["plan", "📐 ① 平面俯视图 (Plan)", () => buildPlanSvg("q_plan", true)],
        ["front", "🏛️ ② 正立面图 (Front X–Z)", () => buildElevationSvg("q_front", "front", true)],
        ["side", "📐 ③ 侧立面图 (Side Y–Z)", () => buildElevationSvg("q_side", "side", true)],
        ["iso", "🧊 ④ 轴测蓝图 (Iso 2.5D)", () => buildIsoSvg("q_iso", true)],
      ];
      for (const [mode, title, fn] of defs) {
        const cell = document.createElement("div");
        cell.className = "cad-quad-cell";
        const pill = document.createElement("button");
        pill.type = "button";
        pill.className = "cad-quad-label";
        pill.textContent = title + " ⤢";
        pill.onclick = () => setViewMode(mode);
        cell.appendChild(pill);
        cell.appendChild(fn());
        grid.appendChild(cell);
      }
      vp.appendChild(grid);
    }

    const zoomLbl = getEl("cadZoomVal");
    if (zoomLbl) zoomLbl.textContent = `${Math.round(state.zoom * 100)}%`;
  }

  /* ==================== RIGHT-HAND INSPECTOR (点位属性) ==================== */
  function renderInspector() {
    const sel = getEl("cadPointSelect");
    if (!sel) return;

    sel.innerHTML = state.items
      .map((it) => `<option value="${it.point_id}">${it.codeNum} · ${it.name}</option>`)
      .join("");

    let cur = state.items.find((x) => x.point_id === state.selectedId);
    if (!cur && state.items.length) {
      cur = state.items[0];
      state.selectedId = cur.point_id;
    }
    if (!cur) return;
    sel.value = cur.point_id;

    const bindVal = (id, v) => {
      const el = getEl(id);
      if (el && document.activeElement !== el) el.value = v;
    };
    bindVal("cadFName", cur.name);
    bindVal("cadFX", cur.x);
    bindVal("cadFY", cur.y);
    bindVal("cadFW", cur.width);
    bindVal("cadFD", cur.depth);
    bindVal("cadFH", cur.height_m);
    bindVal("cadFQty", cur.quantity);
    bindVal("cadFMat", cur.material);
    bindVal("cadFPrice", cur.unit_price);

    const sub = Number(cur.unit_price || 0) * Math.max(1, Number(cur.quantity || 1));
    const subEl = getEl("cadFSubtotal");
    if (subEl) subEl.textContent = fmtMoney(sub);

    // Highlight matching BOM table row
    const rowsEl = getEl("rows");
    if (rowsEl) {
      for (const tr of rowsEl.children) {
        tr.classList.toggle("hit", tr.dataset.id === cur.point_id);
      }
    }
    const selTxt = getEl("selection");
    if (selTxt) selTxt.textContent = `${cur.point_id} · ${cur.name}`;
  }

  function selectItem(pid) {
    if (!pid) return;
    state.selectedId = pid;
    renderInspector();
    renderCanvasOnly();
    // Keep Three.js selection synced if available
    if (typeof window.selected !== "undefined") {
      window.selected = pid;
    }
  }

  function setViewMode(mode) {
    state.viewMode = mode;
    document.querySelectorAll(".cad-view-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.cadView === mode);
    });
    if (mode === "render" && typeof window.view === "function") {
      renderCanvasOnly();
      window.view(1);
    } else if (mode === "three" && typeof window.view === "function") {
      renderCanvasOnly();
      window.view(0);
    } else {
      renderCanvasOnly();
    }
  }

  function exportBlueprintPng() {
    const svg = getEl("cadViewport")?.querySelector("svg");
    if (!svg) return;
    const xml = new XMLSerializer().serializeToString(svg);
    const blob = new Blob([xml], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = 1920;
      canvas.height = 1200;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#0b1a36";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const a = document.createElement("a");
      a.download = `蜂鸟创意_${state.viewMode}_点位蓝图.png`;
      a.href = canvas.toDataURL("image/png");
      a.click();
      URL.revokeObjectURL(url);
      if (typeof window.notice === "function") window.notice("已导出高清点位蓝图 PNG");
    };
    img.src = url;
  }

  async function saveCadLayoutToServer() {
    if (!state.plan) return;
    const btn = getEl("cadSaveDb");
    if (btn) { btn.disabled = true; btn.textContent = "保存中…"; }
    try {
      const payload = state.items.map((it) => ({
        point_id: it.point_id,
        name: it.name,
        x: Number(it.x),
        y: Number(it.y),
        width: Number(it.width),
        depth: Number(it.depth),
        height_m: Number(it.height_m),
        quantity: Math.max(1, parseInt(it.quantity, 10) || 1),
        material: it.material,
        unit_price: Number(it.unit_price || 0),
        category: it.category,
        kind: it.kind,
        rotation: Number(it.rotation || 0),
        required: !!it.required,
      }));
      const res = await fetch(`/api/plans/${state.plan.plan_id}/cad-layout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "保存失败");
      state.dirty = false;
      if (typeof window.show === "function") {
        window.show(data.plan);
      } else {
        window.CadBlueprint.loadPlan(data.plan);
      }
      if (typeof window.notice === "function") window.notice(`已保存 v${data.plan.version} 点位蓝图与报价到 SQLite 数据库`);
    } catch (err) {
      if (typeof window.notice === "function") window.notice("保存失败：" + err.message);
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = "💾 保存点位到库"; }
    }
  }

  function wireControls() {
    document.querySelectorAll(".cad-view-tab").forEach((b) => {
      b.onclick = () => setViewMode(b.dataset.cadView);
    });

    getEl("cadPointSelect")?.addEventListener("change", (e) => selectItem(e.target.value));

    const bindInput = (id, key, isNum = false) => {
      const el = getEl(id);
      if (!el) return;
      el.addEventListener("input", () => {
        const cur = state.items.find((x) => x.point_id === state.selectedId);
        if (!cur) return;
        if (!state.dirty) pushUndo();
        if (isNum) {
          const val = parseFloat(el.value);
          if (!Number.isFinite(val)) return;
          cur[key] = key === "quantity" ? Math.max(1, Math.round(val)) : val;
        } else {
          cur[key] = el.value;
          if (key === "name") cur.kind = inferKind(cur.name, state.items.indexOf(cur));
        }
        state.dirty = true;
        renderInspector();
        updateHeaderAndTotals();
        renderCanvasOnly();
      });
    };
    bindInput("cadFName", "name", false);
    bindInput("cadFX", "x", true);
    bindInput("cadFY", "y", true);
    bindInput("cadFW", "width", true);
    bindInput("cadFD", "depth", true);
    bindInput("cadFH", "height_m", true);
    bindInput("cadFQty", "quantity", true);
    bindInput("cadFMat", "material", false);
    bindInput("cadFPrice", "unit_price", true);

    getEl("cadAddPoint")?.addEventListener("click", () => {
      pushUndo();
      const { L, W } = getVenueDims();
      const nextNum = state.items.length + 1;
      const pid = `P${String(nextNum).padStart(2, "0")}`;
      const item = {
        point_id: pid,
        codeNum: String(nextNum).padStart(2, "0"),
        name: `新增点位 ${nextNum}`,
        x: roundStep(clamp(L * 0.35 + (nextNum % 3) * 0.8, 0.2, Math.max(0.2, L - 3)), state.snap01),
        y: roundStep(clamp(W * 0.35 + (nextNum % 2) * 0.8, 0.2, Math.max(0.2, W - 2.4)), state.snap01),
        width: 2.8,
        depth: 2.0,
        height_m: 2.6,
        quantity: 1,
        material: "铝合金桁架、哑光宝丽布及基础射灯",
        unit_price: 2800,
        category: "新增物料",
        kind: "booth",
        rotation: 0,
        required: false,
      };
      state.items.push(item);
      state.selectedId = pid;
      renderInspector();
      updateHeaderAndTotals();
      renderCanvasOnly();
      if (typeof window.notice === "function") window.notice(`已新增 ${pid}，可直接拖拽或修改右侧属性`);
    });

    getEl("cadDuplicate")?.addEventListener("click", () => {
      const cur = state.items.find((x) => x.point_id === state.selectedId);
      if (!cur) return;
      pushUndo();
      const { L, W } = getVenueDims();
      const nextNum = state.items.length + 1;
      const pid = `P${String(nextNum).padStart(2, "0")}`;
      const copy = {
        ...cur,
        point_id: pid,
        codeNum: String(nextNum).padStart(2, "0"),
        name: cur.name.replace(/·副本\d*$/, "") + "·副本",
        x: roundStep(clamp(cur.x + 0.8, 0, Math.max(0, L - cur.width)), state.snap01),
        y: roundStep(clamp(cur.y + 0.8, 0, Math.max(0, W - cur.depth)), state.snap01),
      };
      state.items.push(copy);
      state.selectedId = pid;
      renderInspector();
      updateHeaderAndTotals();
      renderCanvasOnly();
    });

    getEl("cadDelete")?.addEventListener("click", () => {
      if (state.items.length <= 1) {
        if (typeof window.notice === "function") window.notice("请至少保留 1 个点位");
        return;
      }
      pushUndo();
      state.items = state.items.filter((x) => x.point_id !== state.selectedId);
      state.items.forEach((it, i) => { it.codeNum = String(i + 1).padStart(2, "0"); });
      state.selectedId = state.items[0]?.point_id || "";
      renderInspector();
      updateHeaderAndTotals();
      renderCanvasOnly();
    });

    getEl("cadUndo")?.addEventListener("click", () => {
      if (!state.undoStack.length) return;
      state.redoStack.push(snapshotItems());
      state.items = state.undoStack.pop();
      if (!state.items.some((x) => x.point_id === state.selectedId)) {
        state.selectedId = state.items[0]?.point_id || "";
      }
      syncUndoButtons();
      renderInspector();
      updateHeaderAndTotals();
      renderCanvasOnly();
    });

    getEl("cadRedo")?.addEventListener("click", () => {
      if (!state.redoStack.length) return;
      state.undoStack.push(snapshotItems());
      state.items = state.redoStack.pop();
      syncUndoButtons();
      renderInspector();
      updateHeaderAndTotals();
      renderCanvasOnly();
    });

    getEl("cadZoomOut")?.addEventListener("click", () => { state.zoom = clamp(+(state.zoom - 0.1).toFixed(2), 0.7, 1.8); renderCanvasOnly(); });
    getEl("cadZoomIn")?.addEventListener("click", () => { state.zoom = clamp(+(state.zoom + 0.1).toFixed(2), 0.7, 1.8); renderCanvasOnly(); });
    getEl("cadZoomFit")?.addEventListener("click", () => { state.zoom = 1.0; renderCanvasOnly(); });

    getEl("cadToggleNames")?.addEventListener("change", (e) => { state.showNames = e.target.checked; renderCanvasOnly(); });
    getEl("cadGridOpacity")?.addEventListener("input", (e) => { state.gridOpacity = parseFloat(e.target.value); renderCanvasOnly(); });
    getEl("cadToggleSnap")?.addEventListener("change", (e) => { state.snap01 = e.target.checked; });

    getEl("cadExportPng")?.addEventListener("click", exportBlueprintPng);
    getEl("cadSaveDb")?.addEventListener("click", saveCadLayoutToServer);
    getEl("cadPreviewRender")?.addEventListener("click", () => setViewMode("render"));

    window.addEventListener("pointermove", (ev) => {
      if (!state.dragging) return;
      const svg = getEl("cadViewport")?.querySelector("svg[data-view-type='plan']");
      if (!svg) return;
      const ctm = svg.getScreenCTM();
      if (!ctm) return;
      const d = state.dragging;
      const pt = svg.createSVGPoint();
      pt.x = ev.clientX;
      pt.y = ev.clientY;
      const cur = pt.matrixTransform(ctm.inverse());
      const dxM = (cur.x - d.startSvgX) / d.scale;
      const dyM = (cur.y - d.startSvgY) / d.scale;
      if (!d.moved && Math.hypot(dxM, dyM) > 0.05) {
        pushUndo();
        d.moved = true;
      }
      if (!d.moved) return;
      const { L, W } = getVenueDims();
      const item = state.items.find((x) => x.point_id === d.pid);
      if (!item) return;
      item.x = roundStep(clamp(d.origX + dxM, 0, Math.max(0, L - item.width)), state.snap01);
      item.y = roundStep(clamp(d.origY + dyM, 0, Math.max(0, W - item.depth)), state.snap01);
      renderInspector();
      updateHeaderAndTotals();
      renderCanvasOnly();
    });
    window.addEventListener("pointerup", () => {
      state.dragging = null;
    });
  }

  window.CadBlueprint = {
    init() {
      wireControls();
    },
    loadPlan(p) {
      state.plan = p;
      state.items = buildItemsFromPlan(p);
      state.selectedId = state.items[0]?.point_id || "";
      state.undoStack = [];
      state.redoStack = [];
      state.dirty = false;
      syncUndoButtons();
      renderInspector();
      updateHeaderAndTotals();
      renderCanvasOnly();
    },
    selectPoint(pid) {
      if (pid && state.items.some((x) => x.point_id === pid)) {
        selectItem(pid);
      }
    },
    setViewMode,
  };
})();
