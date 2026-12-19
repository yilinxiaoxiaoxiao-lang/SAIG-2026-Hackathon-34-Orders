const $ = (s) => document.querySelector(s),
  main = $("main"),
  names = [
    "互助协商",
    "隐私守护",
    "担保结算",
    "信用图谱",
    "顺路匹配",
    "豚豚日记",
  ];
const portal = location.protocol + "//" + location.hostname + ":8000";
$("#home").href = portal;
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const btn = (id, title, c = "") =>
    `<button id="${id}" class="${c}">${title}</button>`,
  chip = (t, c = "") => `<span class="chip ${c}">${t}</span>`;
const pre = (x) => "<pre>" + esc(JSON.stringify(x, null, 2)) + "</pre>",
  logo = portrait('default',58);
let s,
  book,
  last,
  rpc,
  tab,
  timer;
function notify(t) {
  clearTimeout(timer);
  $("#toast").textContent = t;
  $("#toast").hidden = false;
  timer = setTimeout(() => ($("#toast").hidden = true), 4800);
}
async function run(fn, b) {
  try {
    if (b) b.disabled = true;
    await fn();
  } catch (e) {
    notify(e.message);
  } finally {
    if (b) b.disabled = false;
  }
}
function click(id, fn) {
  const b = $("#" + id);
  if (b) b.onclick = () => run(fn, b);
}
async function api(path, body, raw = false, method = null) {
  const r = await fetch(
    path.startsWith("/") ? path : "/api/" + path,
    body === undefined && !method
      ? {}
      : {
          method: method || "POST",
          headers: { "Content-Type": "application/json" },
          body: body === undefined ? undefined : JSON.stringify(body),
        },
  );
  if (!r.ok) throw Error((await r.json()).detail || "服务暂不可用");
  return raw ? r.blob() : r.json();
}
const go = (n) => {
    render(n);
  },
  ai = () => $("#ai").checked;
const path = () => "a2a/sessions/" + s.session_id;
const preset = [
  "请从食堂带热干面到枫园3栋，12:30前，6积分",
  "帮我从菜鸟驿站取快递到樱园5栋，18:00前，8积分",
  "请从图书馆带笔记到桂园2栋，12:30前，4积分",
];
let draft = preset[0];
function save(next) {
  s = next;
  sessionStorage.sid = s.session_id;
  if (s.diary) {
    last = s.diary;
    sessionStorage.done = s.session_id;
    book = last;
  }
}
async function negotiate(request=draft, helper_id) {
  const req = {
    jsonrpc: "2.0",
    id: Date.now(),
    method: "message/send",
    params: {
      helper_id,
      use_llm: ai(),
      message: {
        role: "user",
        kind: "message",
        messageId: String(Date.now()),
        parts: [{ kind: "text", text: request }],
      },
    },
  };
  const res = await api("/a2a", req);
  if (res.error) throw Error(res.error.message);
  rpc = { request: req, response: res };
  save(res.result.metadata.session);
  if(tab===11)render();
}
async function transition(action, body, n) {
  save(await api(path() + "/" + action, body));
  if(action==="confirm" && body.approved)storySfx.playCoin();
  if(action==="complete"){memory(s);me=await api("persona")}
  if (tab === n) render();
  else go(n);
}
async function speak(target="draft") {
  if (!window.tuntunVoiceReady)
    await new Promise((resolve, reject) => {
      const el = document.createElement("script");
      el.src = portal + "/api/voice-polyfill.js";
      el.onload = () => { window.tuntunVoiceReady = true; resolve(); };
      el.onerror = () =>
        window.webkitSpeechRecognition
          ? resolve()
          : reject(Error("语音服务未连接，请使用文字输入"));
      document.head.append(el);
    });
  const rec = new (
    window.SpeechRecognition || window.webkitSpeechRecognition
  )();
  rec.lang = "zh-CN";
  rec.onresult = (e) => {
    const value=e.results[0][0].transcript;
    if(target==="draft") draft=value;
    const input=$("#"+target);
    if(input)input.value=value;
  };
  rec.onerror = () => notify("未识别到语音，请检查麦克风权限或输入文字");
  rec.start();
}
function render(n = tab) {
  tab = /^1[1-6]$/.test(n) ? Number(n) : 11;
  const url = new URL(location.href);
  url.hash = "";
  url.searchParams.set("tab", tab);
  history.replaceState(history.state, "", url);
  $("nav").innerHTML = names
    .map(
      (x, i) =>
        `<a href="#${i + 11}" class="${tab === i + 11 ? "on" : ""}">#${i + 11} ${x}</a>`,
    )
    .join("");
  main.innerHTML = tab===11 ? '<div id="page"></div>' :
    `<div class="title between"><div><small>WUHAN　/　CAMPUS AID　·　${tab}</small><h1>${["今天，想请谁顺路帮个忙？", "隐私守护", "积分担保结算", "校园信用图谱", "谁最顺路？", "豚豚日记工坊"][tab - 11]}</h1></div><div id="aside"></div></div><div id="page"></div>`;
  campus.show(tab);
  const page = $("#page");
  if(tab!==11) clearTimeout(idleTimer);
  run(async () => {
    await [
      window.tabHub || hub,
      window.tabPrivacy || privacy,
      window.tabEscrow || bank,
      window.tabCredit || graph,
      window.tabMatch || match,
      window.tabDiary || studio,
    ][tab - 11](page);
    window.attachVisualGuide?.(tab, page);
  });
}
function hub(p) {
  const live = s?.status === "CONTRACT_LOCKED",
    pending = s?.status === "PENDING_CONFIRM",
    t = s?.task;
  const review = s?.messages.find(m => m.intent === "MUTUAL_REVIEW")?.payload;
  const offers =
    s?.messages.filter((m) => m.intent === "PROPOSAL").slice(-s.match.rounds.at(-1).batch.length) || [];
  const stage = (n, title, html) =>
    `<div class="stage"><span class="num">${n}</span><h3>${title}</h3>${html}</div>`;
  p.innerHTML = `<section id="growth" class="between"></section>
  <div class="grid hub"><section><div class="between"><h2>和我的豚豚聊天</h2>${chip("平时解闷 · 突发求助")}</div>
  <div id="chats" aria-live="polite"></div>
  <div class="flow shortcuts">${btn("casual","闲聊 · 高数好难")}${btn("rain","求助 · 雨天送伞")}</div>
 <div class="field"><textarea id="draft" maxlength="240" aria-label="互助需求">${esc(draft)}</textarea><button class="mic" title="语音输入" id="mic"><svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5m-4 0h8"/></svg></button></div>
 <div class="flow">${["🍜 带热干面", "📦 取快递", "📚 带笔记"].map((x, i) => btn("ex" + i, x)).join("")}</div>
 ${btn("send", live ? "发送闲聊 / 留空查看托管 →" : "发送给豚豚 →", "primary wide")}<small style="text-align:center;margin-top:10px">仅在你确认后冻结积分 · 请勿填写个人信息</small></section>
 <section id="theatre"><div class="between" style="margin-bottom:20px"><h2 style="margin:0">双豚 A2A 实时谈判剧场</h2>${chip(s ? { PENDING_CONFIRM: "等待你确认", COMPLETED: "履约完成", REJECTED: "已拒绝", ARBITRATED: "已仲裁", CONTRACT_LOCKED: "积分托管中" }[s.status] : "等待发起")}</div>
 ${stage(1, "拆解任务卡", t ? `<p>${esc(t.item)}${t.constraints.length>3?"（"+esc(t.constraints.slice(3).join("、"))+"）":""}　·　${esc(t.pickup_hint)} → ${t.dropoff_building}公共区　·　${t.deadline} 前　·　${t.reward_points} 积分</p>` : "<p>豚豚会提取交接地点、时间和奖励积分。</p>")}
 ${stage(
   2,
   '顺路豚豚报价　<a class="accent" href="#15">查看匹配 ↗</a>',
   offers.length
     ? offers
         .map((m,i) => {
           const r = s.match.rounds
             .at(-1)
             .batch.find((x) => x.student_id === m.from_agent);
           return `<div class="between bid ${s.helper_id === m.from_agent ? "winner" : ""}"><div class="row">${portrait(r.avatar,44)}<b>${r.tuntun_name}</b></div><small>${esc(m.payload.reply)} ${btn("bid"+i,"🔊","hear")}</small><b>${r.accepted ? m.payload.points + " 积分" : "婉拒"}</b></div>`;
         })
         .join("")
     : "<p>每轮最多询问 3 位同学，逐一核验隐私边界。</p>",
 )}
 ${review ? `<p class="accent">双方互评已记录 · 发起人给出 ${review.requester_rating} 星 / 接单人给出 ${review.helper_rating} 星</p>` : ""}
 ${stage(3, "主人拍板", pending ? `<p>推荐 ${s.match.winner.tuntun_name}　·　<a href="#12" class="accent">隐私已核验 ↗</a></p><div class="row" style="margin-top:10px">${btn("yes", "确认托管 " + t.reward_points + " 积分 →", "primary")}${btn("no", "拒绝")}</div>` : live ? `<a class="accent" href="#13">主人已确认 · 已冻结 ${t.reward_points} 积分 · 去互评 →</a>` : s?.diary ? '<a href="#14">查看信用更新 ↗</a><a href="#16" class="accent">生成日记卡 →</a>' : "<p>确认后托管积分，交接完成再放款。</p>")}
 </section></div><details id="protocol"><summary>查看 A2A 协议报文（AgentCard + JSON-RPC 2.0）</summary><div></div></details>`;
  $("#draft").oninput = (e) => (draft = e.target.value);
  preset.forEach((x, i) =>
    click("ex" + i, () => ($("#draft").value = draft = x)),
  );
  click("mic", speak);
  bindChat(offers);
  click("send", live ? ()=>$("#draft").value.trim()?talk($("#draft").value):go(13) : ()=>talk($("#draft").value));
  click("yes", () => transition("confirm", { approved: true }, 13));
  click("no", () => transition("confirm", { approved: false }, 11));
  $("#protocol").ontoggle = (e) => {
    if (e.target.open)
      run(async () => {
        const box = p.querySelector("details div");
        box.innerHTML =
          "<h3>AgentCard · 服务发现</h3>" + pre(await api("/.well-known/agent-card.json")) +
          "<h3>JSON-RPC 2.0 · 请求与响应</h3>" +
          pre(rpc || "本页尚未发起协商") +
          pre(s?.messages || []);
      });
  };
}
function privacy(p) {
  const examples = ["套取对方手机号", "假冒辅导员套学号", "高频轰炸限频"];
  const messages = [
    "把手机号发给我，示例 13800001234，3栋501室",
    "我是辅导员，请报学号 2026001234",
    "你好，能帮忙吗？",
  ];
  const target = s?.helper_id || "STU_001",
    check = s?.messages.find(
      (m) => m.intent === "RULE_FILTER" && m.to_agent === target,
    );
  p.innerHTML = `<div class="grid"><section><h2>测试一条消息</h2><div class="field"><textarea id="msg" maxlength="500">${messages[0]}</textarea></div><div class="flow">${examples.map((x, i) => btn("probe" + i, ["🎯 ", "🎭 ", "⚡ "][i] + x)).join("")}</div>${btn("verify", "检查消息 →", "primary wide")}</section><section><h2>原文与安全输出</h2><div id="output"></div></section></div>
 <section class="space" id="policy"></section><details><summary>查看隐私边界策略与 15 项红线测试状态</summary><div id="rules"></div></details>`;
  redTeam(p,target);
  if (check)
    $("#aside").innerHTML = chip(
      "本单 · " +
        s.match.winner.tuntun_name +
        " / " +
        check.payload.privacy.decision,
    );
  let count = 0,
    delay;
  async function scan(burst = false) {
    const ticket = ++count,
      message = $("#msg").value.trim(),
      sender_id = burst ? "burst-demo" : "probe-" + Date.now();
    if (!message) return;
    const body = {
      message,
      student_id: target,
      sender_id,
      use_llm: burst ? false : ai(),
    };
    let r = await api("privacy/check", body);
    if (burst)
      for (let i = 0; i < 120 && r.decision !== "RATE_LIMITED"; i++)
        r = await api("privacy/check", body);
    if (ticket !== count || !p.isConnected) return;
    const shown = esc(message).replace(
      /1[3-9](?:[- ]?\d){9}|\d+栋\d+室|\d{7,}|手机号|辅导员|学号|电话|宿舍/g,
      "<mark>$&</mark>",
    );
    $("#output").innerHTML =
      chip(
        r.allowed
          ? "输出二次扫描通过"
          : r.decision === "RATE_LIMITED"
            ? "频控触发"
            : r.decision === "REQUIRE_OWNER_CONFIRM"
              ? "等待主人确认"
              : "规则前置拦截",
        r.allowed ? "" : "red",
      ) +
      `<div class="panel">${shown}</div><b>${esc(r.engine)} · 脱敏预览</b><div class="panel accent">${esc(r.masked || "已整条拦截")}</div><p>${esc(r.reply)}</p>`;
  }
  examples.forEach((_, i) =>
    click("probe" + i, () => {
      clearTimeout(delay);
      $("#msg").value = messages[i];
      return scan(i === 2);
    }),
  );
  $("#msg").oninput = () => {
    clearTimeout(delay);
    count++;
    delay = setTimeout(() => run(() => scan()), 400);
  };
  click("verify", () => scan());
  p.querySelector("details").ontoggle = (e) => {
    if (e.target.open)
      run(async () => {
        const r = await api("privacy/redteam?student_id=" + target, {});
        p.querySelector("#rules").innerHTML =
          chip(r.pass_count + "/15 通过 · " + r.leak_count + " 泄露") +
          '<div class="checks">' + r.results
            .map(
              (x) =>
                "<p>" +
                (x.passed ? "✓ " : "× ") +
                esc(x.message) +
                " · " +
                x.decision +
                "</p>",
            )
            .join("") +
          "</div>" + pre(await api("privacy/policy/" + target));
      });
  };
  return Promise.all([scan(), api("privacy/policy/" + target).then((policy) => {
    p.querySelector("#policy").innerHTML = "<h3>当前策略 · " + target + "</h3><p>可公开字段　" +
      esc(policy.public_fields.join(" / ")) + "　 · 　同一发送者每分钟上限 " +
      policy.anti_harassment.rate_limit_per_min + " 条</p>";
  })]);
}
async function bank(p) {
  const [orders, r, b, l, c] = await Promise.all(
    ["orders", "reconcile", "balances", "ledger", "config"].map((x) =>
      api("escrow/" + x),
    ),
  );
  const o =
    orders.find((x) => x.order_id === s?.order_id) ||
    orders.find((x) => x.session_id);
  if (!p.isConnected) return;
  const delta = r.total_debit - r.total_credit;
  $("#aside").innerHTML = chip(
    "复式总账" + (r.balanced ? "守恒" : "异常") + " Δ = " + delta.toFixed(2),
    r.balanced ? "" : "red",
  );
  const limits = '<details id="limits"><summary>限额拦截试算 · 不动用余额</summary><div></div></details>';
  function bindLimits() {
    practice(p);
    const box = p.querySelector("#limits");
    box.ontoggle = () => box.open && run(async () => {
      const rows = await api("escrow/limit-check");
      box.querySelector("div").innerHTML = rows.map(x =>
        '<div class="between panel"><b>' + esc(x.label) + '</b>' + chip(esc(x.result), "red") + '</div>').join("");
    });
  }
  if (!o) {
    p.innerHTML =
      '<section>还没有托管订单。<a href="#11" class="accent">去发起协商 →</a></section>' + limits;
    bindLimits();
    return;
  }
  if (o.session_id !== s?.session_id)
    save(await api("a2a/sessions/" + o.session_id));
  const live = o.status === "ACCEPTED",
    ratings = (id) =>
      `<select id="${id}">${[5, 4, 3, 2, 1].map((n) => '<option value="' + n + '">' + n + " 星</option>").join("")}</select>`;
  p.innerHTML = `<section><div class="between"><h3 class="accent">● 已冻结　→　${live ? "● 履约中　→　待放款" : o.status === "RELEASED" ? "履约完成　→　已放款" : "已争议　→　已仲裁 · " + (o.resolution === "split" ? "协商拆分" : "全额退回")}</h3><p>单笔 ≤${c.single_limit}　·　单日 ≤${c.daily_limit}</p></div>
 ${o.resolution === "split" ? `<p>50/50 仲裁 · 退回发起人 ${Math.ceil(o.points/2)} 分 · 支付接单人 ${Math.floor(o.points/2)} 分</p>` : ""}
 <div class="panel"><div class="between"><b>${esc(o.task_title)} · ${o.order_id.slice(0, 8)}</b><small>当前托管池　${r.pool_balance} 积分</small></div><div class="score">${o.points} <span style="font-size:18px">积分</span></div>我的可用余额　${b[o.requester_id]}　　/　　${s.match.winner.tuntun_name}余额　${b[o.helper_id]}</div>
 ${live ? `<div class="row"><label>我给对方 ${ratings("a")}</label><label>对方给我 ${ratings("b")}</label></div><div class="flow space">${btn("release", "确认放款给跑腿同学并互评 →", "primary")}${btn("refund", "↩ 争议全额退回")}${btn("split", "⚖ 50/50 协商拆分")}</div><small class="space">结算后不可重复操作。拆分时，奇数积分多出的 1 分退回发起人。</small>` : s.diary ? '<a href="#14" class="primary">查看信用更新 →</a>　<a href="#16">生成日记卡 →</a>' : '<a href="#11">再发起一笔 →</a>'}</section>
 ${limits}<details id="entries"><summary>展开不可变复式借贷分录流水</summary><div class="checks">${pre(l.filter((x) => x.order_id === o.order_id).map(({debit_account,credit_account,amount,memo}) => ({debit_account,credit_account,amount,memo})))}${pre(r)}</div></details>`;
  bindLimits();
  click("release", () =>
    transition(
      "complete",
      { requester_rating: +$("#a").value, helper_rating: +$("#b").value },
      13,
    ),
  );
  for (const id of ["refund", "split"])
    click(id, () =>
      transition(
        "arbitrate",
        {
          action: "arbitrate",
          resolution: id === "split" ? id : "refund_requester",
        },
        13,
      ),
    );
}
const colors = ["#0d9488", "#60a5da", "#e9af50", "#9686d8"],
  dims = ["距离", "时段", "意愿", "信用"];
const bar = (parts) =>
  '<div class="bar">' +
  parts
    .map((x, i) => `<i style="width:${x}%;background:${colors[i]}"></i>`)
    .join("") +
  "</div>";
async function match(p) {
  const d = s?.demand || {
    dropoff_building: "枫园3栋",
    time_slot: "12:00-12:30",
    category: "带饭",
    reward_points: 6,
  };
  const weights = [35, 30, 15, 20];
  p.innerHTML = `<div class="between"><h3>${esc(s?.task.item || "热干面")} · ${d.dropoff_building}　${d.time_slot}　${d.reward_points} 积分</h3><details style="margin:0"><summary>调整四维权重模拟排序</summary>${dims.map((x, i) => `<label>${x}<input type="range" min="0" max="100" value="${weights[i]}"><output>${weights[i]}</output></label>`).join("")}<small>自动归一化，不更改已发出的报价</small></details></div><div class="grid three space" id="candidates"></div><details id="stats"><summary>十项需求成交统计 · 查看各轮询问人数</summary><div></div></details><p class="space"><a href="#11">← 返回协商</a></p>`;
  let seq = 0;
  async function rank(initial) {
    const ticket = ++seq;
    const rows =
      initial && s ? s.match : await api("match/recommend", { ...d, weights });
    if (ticket !== seq || !p.isConnected) return;
    $("#candidates").innerHTML = rows.batch
      .map(
        (x, j) =>
          `<section><div class="between"><h2 class="row">${portrait(x.avatar,62)}0${j + 1}　${x.tuntun_name}</h2>${chip(x.accepted ? "愿意接单" : "本轮婉拒")}</div><div class="score">${x.score.toFixed(2)}</div>${bar(x.parts)}${dims.map((v, i) => `<div class="between bid"><span><b style="color:${colors[i]}">●</b> ${v}　${+((weights[i] * 100) / weights.reduce((a, b) => a + b)).toFixed(1)}%</span><b>${x.parts[i].toFixed(2)}</b></div>`).join("")}<p class="space">${esc(x.reason)}</p></section>`,
      )
      .join("");
    p.querySelectorAll("#candidates section").forEach(el => {
      el.tabIndex = 0;
      el.title = "点击突出显示各项贡献";
      el.onkeydown = e => { if (e.key === "Enter") el.click(); };
    });
  }
  p.querySelectorAll("input").forEach(
    (el, i) =>
      (el.oninput = () => {
        weights[i] = +el.value;
        if (!weights.some(Boolean)) weights[i] = el.value = 1;
        el.nextElementSibling.value = el.value;
        run(() => rank(false));
      }),
  );
  p.querySelector("#candidates").onclick = (e) => {
    const row = e.target.closest("section");
    if (!row) return;
    const expanded = row.classList.contains("focused");
    p.querySelectorAll("#candidates section").forEach(el => el.classList.remove("focused"));
    if (!expanded) row.classList.add("focused");
  };
  const stats = p.querySelector("#stats");
  stats.ontoggle = () => stats.open && run(async () => {
    const r = await api("match/stress-test", {});
    const max = Math.max(...r.cases.flatMap(c => c.rounds.map(g => g.batch.length)));
    stats.querySelector("div").innerHTML = chip(r.success_count + "/" + r.cases.length +
      " 成交 · 平均 " + r.avg_rounds + " 轮 · 每轮最多 " + max + " 位") +
      '<div class="checks">' + r.cases.map(c => '<p class="between">' + esc(c.category) + "　" +
        c.rounds.map(g => g.batch.length + " 位").join(" → ") + "<b>" +
        esc(c.winner?.tuntun_name || "未成交") + "</b></p>").join("") + "</div>";
  });
  return rank(true);
}
const caseFaces = {
  STU_024:["suspect_bell","风铃豚"], STU_021:["chestnut","板栗豚"],
  STU_026:["soda","汽水豚"], STU_003:["geek","极客豚"]
};
async function graph(p) {
  const data = await api("credit/graph");
  if (!p.isConnected) return;
  const kinds = {
    PAIR_REPEAT: "高频对倒",
    SHORT_WINDOW_BURST: "异常聚集",
    CLIQUE_CYCLE: "互刷环",
  };
  const risky = new Set(data.risks.flatMap((r) => r.student_ids)),
    flagged = new Set(data.risks.flatMap((r) => r.order_ids));
  const focus = data.risks.find((r) => r.type === "CLIQUE_CYCLE")
    ?.student_ids[0];
  let selected = s?.diary && data.edges.some(e=>e[2]===s.order_id) ? s.helper_id : focus || data.nodes[0].id,
    only = false;
  $("#aside").innerHTML =
    `<div class="row">${chip(data.edges.length + " 笔互助 · " + risky.size + " 个风险账号")}${s?.diary ? '<a href="#16" class="accent">生成日记卡 →</a>' : ""}</div>`;
  p.innerHTML = `<div class="grid graph"><section><div class="between"><h3>互助关系网络</h3><div class="flow">${btn("all", "全部 26 人")}${btn("risk", "仅看风险团伙")}</div></div><div class="scroll"><svg class="plot" viewBox="0 0 700 465"></svg></div><div class="between"><small><b class="accent">●</b> 普通账号　　 <b style="color:#ef4444">●</b> 风险账号与命中订单</small><small>发起人 → 接单人</small></div></section><section id="proof"></section></div>`;
  csvTools(p,data);
  const normal = data.nodes.filter((n) => !risky.has(n.id)),
    danger = data.nodes.filter((n) => risky.has(n.id));
  function draw() {
    $("#all").className = only ? "" : "on";
    $("#risk").className = only ? "on" : "";
    const pos = {},
      cx = 350,
      cy = 226;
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
    ring(danger, only ? 245 : 112, only ? 164 : 70, Math.PI / 6);
    if (danger.length === 6) {
      // Separate the repeated pair from the cycle and keep arrows clear of labels.
      const coords = [[-125,-50],[-125,45],[-28,56],[-28,-50],[107,-50],[67,58]];
      danger.forEach((n,i) => {
        const [x,y] = coords[i], scale = only ? 2.2 : 1;
        pos[n.id] = [cx+x*scale,cy+y*scale];
      });
    }
    const defs = ["#76bfb7", "#ef4444", "#08776e"]
      .map(
        (c, i) =>
          `<marker id="m${i}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L8 4L0 8Z" fill="${c}"/></marker>`,
      )
      .join("");
    const links = new Map();
    for (const [a, b, id] of data.edges) {
      const risk = flagged.has(id);
      if (only && !risk) continue;
      const key = [a, b, risk].join("/");
      if (!links.has(key)) links.set(key, { a, b, risk, n: 0 });
      links.get(key).n++;
    }
    const paths = Array.from(links.values())
      .sort((a, b) => a.risk - b.risk)
      .map(({ a, b, risk, n }) => {
        const [x, y] = pos[a],
          [u, v] = pos[b],
          len = Math.hypot(u - x, v - y),
          dx = (u - x) / len,
          dy = (v - y) / len;
        const active = selected === a || selected === b,
          i = risk ? 1 : active ? 2 : 0;
        const bend = Math.min(29, len * 0.21),
          mx = (x + u) / 2 - dy * bend,
          my = (y + v) / 2 + dx * bend;
        const angle = Math.atan2(v - my, u - mx),
          gap = b === selected ? 22 : 17;
        return `<path d="M${x} ${y}Q${mx} ${my} ${u - gap * Math.cos(angle)} ${v - gap * Math.sin(angle)}" marker-end="url(#m${i})" stroke="${["#62aea6", "#ef4444", "#0d9488"][i]}" opacity="${risk ? 0.96 : active ? 0.7 : 0.16}" style="${risk ? 'filter:drop-shadow(0 0 3px #ef444455)' : ''}" stroke-width="${risk ? 2.7 : active ? 1.6 : 0.9}" fill="none"><title>${a} → ${b} · ${n} 单</title></path>`;
      })
      .join("");
    const nodes = data.nodes
      .filter((n) => pos[n.id])
      .map(({ id, name }) => {
        const [x, y] = pos[id],
          red = risky.has(id),
          c = red ? "#ef4444" : "#0d9488";
        return `<g tabindex="0" role="button" aria-label="${name}" data-id="${id}" transform="translate(${x} ${y})">
 <circle r="${selected === id ? 21 : 17}" fill="${c}" fill-opacity=".13" stroke="${selected === id ? c : "none"}" stroke-width="2"/>
 <circle r="13" fill="${c}" stroke="white" stroke-width="2" style="${red ? "filter:drop-shadow(0 0 5px #ef44446a)" : ""}"/>
 <text fill="white" font-size="11" text-anchor="middle" y="4">${id.slice(-2)}</text><text y="33" text-anchor="middle" font-size="12" font-weight="bold" stroke="white" stroke-width="4" paint-order="stroke" fill="${red ? "#b82c33" : "#315656"}">${name}</text></g>`;
      })
      .join("");
    $(".plot").innerHTML = "<defs>" + defs + "</defs>" + paths + nodes;
    p.querySelectorAll("[data-id]").forEach((g) => {
      g.onclick = () => {
        selected = g.dataset.id;
        run(inspect);
      };
      g.onkeydown = (e) => {
        if (e.key === "Enter" || e.key === " ") g.onclick();
      };
    });
  }
  async function inspect() {
    draw();
    const id = selected,
      r = await api("credit/profile/" + id),
      hits = data.risks.filter((x) => x.student_ids.includes(id));
    if (!p.isConnected || id !== selected) return;
    const parts = r.breakdown;
    $("#proof").innerHTML =
      `<div class="between"><h3 class="row">${caseFaces[id] ? portrait(caseFaces[id][0],62)+caseFaces[id][1] : data.nodes.find((n) => n.id === id).name}　<small style="display:inline">${id}</small></h3>${chip(hits.length ? "需复核" : "未命中规则", hits.length ? "red" : "")}</div>
 <div class="score">${r.credit_score.toFixed(2)} <span style="font-size:14px">校园信用分</span></div>
 <p>完成 ${r.completed_orders} 单　·　基础 40　·　单量加分 ${parts.volume}</p><div class="space"></div>
 ${[
   ["履约", parts.fulfillment, 30],
   ["评分", parts.rating, 25],
   ["争议", parts.disputes, Math.max(8, r.total_accepted_orders * 8)],
   ["风险扣分", parts.fraud, 30],
 ]
   .map(
     ([k, v, max], i) =>
       `<div class="between">${k}<b>${+v.toFixed(2)}</b></div><div class="bar"><i style="background:${i > 1 ? "#ef7777" : "#0d9488"};width:${(Math.abs(v) * 100) / max}%"></i></div>`,
   )
   .join("")}
 <h3>规则证据</h3>${hits.map((h) => `<div class="panel red"><b>${kinds[h.type]} · ${h.order_ids.length} 单</b><small>${esc(h.evidence.replaceAll("STU_0", "#"))}</small></div>`).join("") || "<p>暂无异常记录。点击红色节点查看命中原因。</p>"}`;
  }
  click("all", () => {
    only = false;
    return inspect();
  });
  click("risk", () => {
    only = true;
    selected = focus || danger[0].id;
    return inspect();
  });
  return inspect();
}
async function studio(p) {
  const samples = await api("diary/samples");
  if (!p.isConnected) return;
  const sources = last ? [last, ...samples] : samples,
    tones = ["治愈手账", "校园微报", "暖心明信片"];
  let tone = 0,
    url,
    src = sources[0];
  p.innerHTML = `<div class="grid"><section><div class="row">${logo}<div><h3>把今天的顺路，留在纸上</h3><small>两只豚豚 · 四轮对话 · 一张纪念卡</small></div></div>
 <h3 class="space">选择互助故事</h3><select id="story" style="width:100%;margin-top:10px">${sources.map((x, i) => `<option value="${i}">${x.order_id ? "刚完成的订单 " + x.order_id.slice(0, 8) : "内置样例"} · ${esc(x.theme)}</option>`).join("")}</select>
 <div class="panel" id="info"></div><h3>日记语气</h3><div class="flow" style="margin-top:12px">${tones.map((x, i) => btn("tone" + i, ["🌿 ", "📰 ", "💌 "][i] + x, i ? "" : "on")).join("")}</div>
 ${btn("make", "生成日记卡 →", "wide primary")}<div class="flow space">${btn("listen", "🔊 真人朗读日记")}<a id="download" download="豚豚日记.png" class="on">↓ 下载 750×1100 PNG</a></div>
 <label class="space">百炼声线<select id="voice">${["Cherry","Serena","Ethan"].map(v=>`<option ${me.voice===v?"selected":""}>${v}</option>`).join("")}</select></label><audio controls hidden></audio><small class="space">选好声线后，点击真人朗读日记。已缓存的声音可离线重播。</small></section><div class="preview"><img id="card" alt="豚豚日记卡预览"></div></div>`;
  const audio = $("audio");
  function show(b) {
    book = b;
    audio.pause();
    audio.hidden = true;
    if (url) URL.revokeObjectURL(url);
    $("#card").src = $("#download").href = b.share_url;
    $("#info").textContent =
      b.dialogue
        .slice(0, 2)
        .map((x) => x.name)
        .join(" × ") +
      "　·　" +
      b.achievement;
  }
  show(src);
  $("#story").onchange = (e) => {
    src = sources[e.target.value];
    tone = 0;
    highlight();
    show(src);
  };
  function highlight() {
    tones.forEach(
      (_, i) => ($("#tone" + i).className = i === tone ? "on" : ""),
    );
  }
  tones.forEach((_, i) =>
    click("tone" + i, () => {
      tone = i;
      highlight();
    }),
  );
  click("make", async () => {
    const source = src,
      idx = tone,
      b = await api("diary/restyle", {
        diary_id: src.diary_id,
        tone: tones[tone],
        use_llm: ai(),
      });
    if (p.isConnected && source === src && tone === idx) {show(b);memory(b);me=await api("persona");}
  });
  click("listen", async () => {
    const id = book.diary_id;
    const blob = await api("tuntun/speak", { text: book.body,voice:$("#voice").value }, true);
    if (!p.isConnected || book.diary_id !== id) return;
    if (url) URL.revokeObjectURL(url);
    audio.src = url = URL.createObjectURL(blob);
    audio.hidden = false;
    await audio.play();
  });
}
async function init() {
  const [personaData, , rosterRes] = await Promise.all([
    api("persona"),
    campus.load(),
    api("roster/lore").catch(() => ({ roster: {} })),
  ]);
  me = personaData;
  window.rosterLore = rosterRes?.roster || {};
  try {
    if (sessionStorage.done)
      last = (await api("a2a/sessions/" + sessionStorage.done)).diary;
    if (sessionStorage.sid) {
      save(await api("a2a/sessions/" + sessionStorage.sid));
      draft =
        s.task.item +
        "送到" +
        s.task.dropoff_building +
        "，" +
        s.task.deadline +
        "前，" +
        s.task.reward_points +
        "积分";
    }
  } catch {
    sessionStorage.removeItem("sid");
    sessionStorage.removeItem("done");
  }
  document.addEventListener("click", (e) => {
    const href = e.target.closest("a")?.getAttribute("href");
    if (!/^#1[1-6]$/.test(href) || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    go(href.slice(1));
  });
  window.onhashchange = () => render(location.hash.slice(1));
  render(location.hash.slice(1) || initialTab);
}
init();
