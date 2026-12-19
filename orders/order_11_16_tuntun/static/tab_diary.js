// #16 豚豚性格与日记工坊（B·60）独立高颜值工作台
(function () {
  const TONES = ["治愈手账", "校园微报", "暖心明信片"];
  const TONE_ICONS = ["🌿 ", "📰 ", "💌 "];
  const VOICES = [
    { id: "Cherry", label: "Cherry · 软萌女声" },
    { id: "Serena", label: "Serena · 知性女声" },
    { id: "Ethan", label: "Ethan · 阳光男声" },
  ];
  const DEFAULT_ZONES = [
    "枫园3栋",
    "樱园5栋",
    "桂园2栋",
    "梅园1栋",
    "湖滨4栋",
    "信息学部6栋",
  ];
  const ROUND_LABELS = ["R1 发起", "R2 应答", "R3 接头", "R4 道别"];
  const QUICK_TOPICS = [
    { icon: "🍵", text: "雨夜送姜茶" },
    { icon: "📐", text: "借高数笔记" },
    { icon: "🍜", text: "带一碗热干面" },
    { icon: "☂️", text: "樱园借雨伞" },
    { icon: "🔋", text: "借充电宝救急" },
  ];

  const PERSONA_CARDS = [
    {
      key: "shy",
      style: "软萌社恐",
      icon: "🫧",
      alias: "团子豚 / 章鱼豚",
      avatar: "shy",
      voice: "Cherry",
      defaultRole: "A",
      traits: ["轻柔客气", "软萌真诚", "替社恐鼓起勇气"],
      preview:
        "那个…如果不麻烦的话，能顺路帮我捎一份热干面吗？谢谢你呀，我会提前在楼下等你！",
      cardClass: "persona-shy",
    },
    {
      key: "social",
      style: "热心话痨",
      icon: "🎧",
      alias: "月牙豚 / 拿铁豚",
      avatar: "social",
      voice: "Ethan",
      defaultRole: "B",
      traits: ["元气社牛", "主动支招", "江城烟火气"],
      preview:
        "哈哈这事包在我身上！我正好路过食堂，顺手给你多带双筷子，路上慢点别淋着雨呀！",
      cardClass: "persona-social",
    },
    {
      key: "scholar",
      style: "严谨学霸",
      icon: "👓",
      alias: "可可豚 / 极客豚",
      avatar: "scholar",
      voice: "Serena",
      defaultRole: "B",
      traits: ["编号核对", "精确到分钟", "高效靠谱"],
      preview:
        "核对清单第一项，路线顺路步行约三分钟；第二项，十二分钟内送达公共区并当面清点。",
      cardClass: "persona-scholar",
    },
  ];

  function avatarForLine(line) {
    if (!line) return "default";
    if (line.avatar) return line.avatar;
    const byName = {
      团子豚: "default",
      可可豚: "scholar",
      月牙豚: "social",
      章鱼豚: "shy",
    };
    if (byName[line.name]) return byName[line.name];
    const byStyle = {
      软萌社恐: "shy",
      热心话痨: "social",
      严谨学霸: "scholar",
    };
    return byStyle[line.personality] || "default";
  }

  function voiceForPersonality(personality) {
    if (personality === "热心话痨") return "Ethan";
    if (personality === "严谨学霸") return "Serena";
    return "Cherry";
  }

  function waitCardReady(img, srcUrl) {
    return new Promise((resolve) => {
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        img.removeEventListener("load", onEvent);
        img.removeEventListener("error", onEvent);
        resolve();
      };
      const timer = setTimeout(done, 3000);
      const onEvent = () => {
        clearTimeout(timer);
        done();
      };
      img.addEventListener("load", onEvent, { once: true });
      img.addEventListener("error", onEvent, { once: true });
      img.src = srcUrl;
      if (img.complete && img.naturalWidth > 0) {
        clearTimeout(timer);
        done();
      }
    });
  }

  let activePreviewAudio = null;
  let activePreviewUrl = null;
  let navStopBound = false;

  function stopGlobalPreview() {
    if (activePreviewAudio) {
      activePreviewAudio.pause();
      activePreviewAudio.onended = activePreviewAudio.onerror = null;
      activePreviewAudio = null;
    }
    if (activePreviewUrl) {
      URL.revokeObjectURL(activePreviewUrl);
      activePreviewUrl = null;
    }
  }

  window.tabDiary = async function (p) {
    stopGlobalPreview();
    if (!navStopBound) {
      navStopBound = true;
      document.addEventListener("click", (e) => {
        if (e.target.closest("nav a")) stopGlobalPreview();
      });
    }
    const [samples, listRes, studentsRes] = await Promise.all([
      api("diary/samples"),
      api("diary/list").catch(() => ({ items: [], tones: TONES })),
      api("students").catch(() => ({ students: [], zones: {} })),
    ]);
    if (!p.isConnected) return;

    const sampleIds = new Set((samples || []).map((x) => x.diary_id));
    const studentRows = Array.isArray(studentsRes?.students)
      ? studentsRes.students
      : [];
    const zoneNames = Object.keys(studentsRes?.zones || {});
    const zones = zoneNames.length ? zoneNames : DEFAULT_ZONES;

    let sources = [];
    function mergeSources(extraBooks = [], listItems = listRes?.items || []) {
      const seen = new Set();
      const next = [];
      const push = (item, origin) => {
        if (!item || !item.diary_id || seen.has(item.diary_id)) return;
        seen.add(item.diary_id);
        next.push({ ...item, _origin: origin });
      };
      if (last) push(last, "recent");
      for (const item of extraBooks) {
        push(item, item._origin || "created");
      }
      for (const item of listItems) {
        if (sampleIds.has(item.diary_id)) continue;
        push(item, item._origin || (item.order_id ? "order" : "saved"));
      }
      for (const item of samples || []) {
        push(item, "sample");
      }
      sources = next;
    }
    mergeSources();

    let tone = 0;
    let src = sources[0];
    let currentBook = src;
    let mainAudioUrl = null;

    function stopPreviewAudio() {
      stopGlobalPreview();
      p.querySelectorAll(".pro-persona-card.playing").forEach((el) =>
        el.classList.remove("playing"),
      );
    }

    function storyOptionLabel(x) {
      if (x._origin === "recent" && x.order_id) {
        return `🌟 刚完成的订单 ${x.order_id.slice(0, 8)} · ${x.theme}`;
      }
      if (x._origin === "order" && x.order_id) {
        return `🤝 互助订单 ${x.order_id.slice(0, 8)} · ${x.theme}`;
      }
      if (x._origin === "sample") {
        return `📚 官方精选样例 · ${x.theme}`;
      }
      if (x._origin === "restyle") {
        return `🎨 改写手账 · ${x.theme}（${x.mood || "手账"}）`;
      }
      return `✨ 已创作日记 · ${x.theme}（${x.mood || "日记"}）`;
    }

    function buildAgentOptions(defaultVal) {
      const presetGroup = `<optgroup label="🎭 按 3 大性格模板直选">${PERSONA_CARDS.map(
        (c) =>
          `<option value="${esc(c.style)}" ${defaultVal === c.style ? "selected" : ""}>${c.icon} ${esc(c.style)}（${esc(c.alias)}）</option>`,
      ).join("")}</optgroup>`;
      const studentGroup = studentRows.length
        ? `<optgroup label="🏫 26 位校园虚拟豚豚">${studentRows
            .map(
              (st) =>
                `<option value="${esc(st.student_id)}" ${defaultVal === st.student_id ? "selected" : ""}>${esc(st.tuntun_name)} · ${esc(st.personality)}（${esc(st.building)} / ${esc(st.student_id)}）</option>`,
            )
            .join("")}</optgroup>`
        : "";
      return presetGroup + studentGroup;
    }

    const defaultVoice =
      VOICES.find((v) => v.id === me?.voice)?.id || "Cherry";
    const defaultAgentA = studentRows.length ? "STU_001" : "软萌社恐";
    const defaultAgentB = studentRows.length ? "STU_002" : "热心话痨";

    p.innerHTML = `
      <div class="story-bridge">
        <div class="story-bridge-main">
          ${portrait("default", 46)}
          <div class="story-bridge-copy">
            <div class="story-bridge-head">
              <span class="story-bridge-badge">✦ 第五幕 · 江汉关夕阳尾声</span>
              <strong>把今天的江城顺路，酿成 750×1100 纪念卡</strong>
            </div>
            <p>试听三大鲜明性格原声、用 DeepSeek 从 0 创作四轮对话与全新日记，或一键传送回 3D 校园观看夕阳尾声。</p>
          </div>
        </div>
        <div class="story-bridge-actions">
          <button type="button" id="jumpEpilogue">🌅 传送进第五幕剧情：江汉关夕阳尾声 →</button>
        </div>
      </div>

      <div class="pro-compliance-bar">
        <strong>🎨 豚豚形象仅用于本题演示，不作任何商业用途</strong>
        <span class="meta">100% 虚拟校园账号 · 严守隐私零泄露 · 日记与卡片实时写入 SQLite 持久化库</span>
      </div>

      <div class="pro-persona-trio" id="personaTrio">
        ${PERSONA_CARDS.map(
          (c) => `
          <article class="pro-persona-card ${c.cardClass}" data-persona="${c.key}">
            <div class="pro-persona-head">
              ${portrait(c.avatar, 58)}
              <div class="pro-persona-head-meta">
                <div class="pro-persona-title">
                  <strong>${c.icon} ${esc(c.style)}</strong>
                  <span class="pro-voice-pill">${esc(c.voice)}</span>
                </div>
                <div class="pro-persona-alias">${esc(c.alias)}</div>
              </div>
            </div>
            <div class="pro-persona-traits">${c.traits.map((t) => `<span>${esc(t)}</span>`).join("")}</div>
            <p class="pro-persona-quote">“${esc(c.preview)}”</p>
            <div class="pro-persona-foot">
              <button type="button" id="audition_${c.key}" class="on">🔊 试听性格原声</button>
              <button type="button" id="pickRole_${c.key}">设为${c.defaultRole === "A" ? "发起豚" : "接单豚"} ↓</button>
            </div>
          </article>
        `,
        ).join("")}
      </div>

      <div class="diary-studio-grid">
        <div class="diary-col">
          <section>
            <div class="diary-card-head">
              <div class="row">
                ${portrait("default", 46)}
                <div>
                  <h2>把今天的顺路，留在纸上</h2>
                  <small>3 种语气改写 · 真人朗读 · SQLite 历史日记画廊</small>
                </div>
              </div>
              <span class="chip" id="diaryCountChip">${sources.length} 篇已收录</span>
            </div>

            <span class="diary-section-label">选择互助故事（订单日记 / 已创作日记 / 官方样例）</span>
            <select id="story" class="diary-select-full" aria-label="选择互助故事"></select>

            <div class="diary-gallery" id="diaryGallery" aria-label="历史日记画廊"></div>

            <div class="panel" id="info"></div>

            <span class="diary-section-label">选择日记语气</span>
            <div class="flow">
              ${TONES.map((x, i) => btn("tone" + i, TONE_ICONS[i] + x, i ? "" : "on")).join("")}
            </div>

            ${btn("make", "✨ 按所选语气改写并生成日记卡 →", "wide primary")}

            <div class="diary-voice-bar">
              <label>
                百炼声线
                <select id="voice" aria-label="百炼声线">
                  ${VOICES.map((v) => `<option value="${v.id}" ${defaultVoice === v.id ? "selected" : ""}>${esc(v.label)}</option>`).join("")}
                </select>
              </label>
              ${btn("listen", "🔊 真人朗读日记")}
              <a id="download" download="豚豚日记.png" class="on">↓ 下载 750×1100 PNG</a>
            </div>
            <audio controls hidden></audio>
            <p class="pro-muted-note">选好声线后点击「真人朗读日记」即可合成播放，已缓存语音支持离线秒播。</p>
          </section>

          <section id="creatorPanel">
            <div class="diary-card-head">
              <div>
                <h2>✨ 从 0 创作自定义互助日记</h2>
                <small>自由碰撞两只豚豚性格，AI 生成四轮对话与 750×1100 纪念卡</small>
              </div>
              <span class="chip">POST /api/diary/generate</span>
            </div>

            <div class="diary-topic-chips" aria-label="热门互助灵感">
              ${QUICK_TOPICS.map(
                (t, i) =>
                  `<button type="button" id="topicChip_${i}">${t.icon} ${esc(t.text)}</button>`,
              ).join("")}
            </div>

            <div class="diary-form-grid">
              <div class="pro-field">
                <span class="pro-field-label">发起豚（甲方）</span>
                <select id="genAgentA" aria-label="发起豚">${buildAgentOptions(defaultAgentA)}</select>
              </div>
              <div class="pro-field">
                <span class="pro-field-label">接单豚（乙方）</span>
                <select id="genAgentB" aria-label="接单豚">${buildAgentOptions(defaultAgentB)}</select>
              </div>
              <div class="pro-field span-2">
                <span class="pro-field-label">自定义互助主题（1–24 字，请勿填写真实隐私）</span>
                <input id="genTheme" type="text" maxlength="24" value="雨夜送姜茶" placeholder="例如：雨夜送姜茶、借高数笔记、带一碗热干面" />
              </div>
              <div class="pro-field">
                <span class="pro-field-label">交接楼栋（公共区）</span>
                <select id="genBuilding" aria-label="交接楼栋">
                  ${zones.map((z) => `<option value="${esc(z)}">${esc(z)}</option>`).join("")}
                </select>
              </div>
              <div class="pro-field">
                <span class="pro-field-label">奖励积分（1–50 虚拟积分）</span>
                <input id="genPoints" type="number" min="1" max="50" value="6" />
              </div>
              <div class="pro-field span-2">
                <span class="pro-field-label">互助耗时（分钟）</span>
                <input id="genMinutes" type="number" min="1" max="120" value="10" />
              </div>
            </div>

            ${btn("genBtn", "✨ AI 创作四轮对话与全新日记卡", "wide primary")}
            <p class="pro-muted-note">勾选顶部「DeepSeek 增强」时由 DeepSeek-1214 润色四轮性格对话与日记正文，关闭时毫秒级走本地高质感模板，均自动存入 SQLite 日记库。</p>
          </section>
        </div>

        <div class="diary-col">
          <section>
            <div class="diary-card-head">
              <div>
                <h2 id="scriptTitle">💬 四轮双豚对话剧本与日记正文</h2>
                <small id="scriptSub">每句对话均体现性格特征，点击气泡右侧 🔊 可单句试听</small>
              </div>
              <span class="chip" id="moodBadge">#心情</span>
            </div>

            <div class="pro-dialogue-bubbles" id="dialogueBubbles"></div>

            <div class="diary-body-card">
              <div class="diary-body-head">
                <strong id="diaryBodyHeading">日记正文</strong>
                <span class="chip" id="diaryLenBadge">0 字</span>
              </div>
              <p class="diary-body-text" id="diaryBodyText"></p>
            </div>
          </section>

          <div class="diary-card-stage">
            <div class="diary-card-meta">
              <strong>🖼️ 750×1100 竖版纪念卡实时预览</strong>
              <span class="chip">Pillow 高清渲染 · 可直接下载</span>
            </div>
            <div class="preview">
              <img id="card" alt="豚豚日记卡预览" />
            </div>
            <small class="muted">底部已印制合规声明：豚豚形象仅用于本题演示，不作任何商业用途</small>
          </div>
        </div>
      </div>
    `;

    const audio = p.querySelector("audio");

    function updateAside() {
      const aside = $("#aside");
      if (!aside) return;
      aside.innerHTML = `<div class="row">${chip("3 大鲜明性格")}${chip(`日记库 ${sources.length} 篇`)}${chip("750×1100 PNG")}</div>`;
      const countChip = $("#diaryCountChip");
      if (countChip) countChip.textContent = `${sources.length} 篇已收录`;
    }

    function renderStorySelector(selectedId) {
      const select = $("#story");
      select.innerHTML = sources
        .map(
          (x, i) =>
            `<option value="${i}">${esc(storyOptionLabel(x))}</option>`,
        )
        .join("");
      const idx = Math.max(
        0,
        sources.findIndex((x) => x.diary_id === selectedId),
      );
      select.value = String(idx);

      const gallery = $("#diaryGallery");
      gallery.innerHTML = sources
        .slice(0, 10)
        .map((x, i) => {
          const isCurrent =
            x.diary_id === (currentBook?.diary_id || selectedId);
          const tag =
            x._origin === "sample"
              ? "样例"
              : x._origin === "recent" || x._origin === "order"
                ? "订单"
                : x._origin === "restyle"
                  ? "改写"
                  : "创作";
          return `<button type="button" class="diary-gallery-chip ${isCurrent ? "on" : ""}" data-idx="${i}"><span>${tag}</span><b>${esc(x.theme)}</b></button>`;
        })
        .join("");

      gallery.querySelectorAll("[data-idx]").forEach((el) => {
        el.onclick = () => {
          const i = Number(el.dataset.idx);
          if (!sources[i]) return;
          src = sources[i];
          tone = Math.max(0, TONES.indexOf(src.mood));
          highlight();
          show(src);
        };
      });
    }

    function renderScript(b) {
      const bubbles = $("#dialogueBubbles");
      const lines = Array.isArray(b.dialogue) ? b.dialogue : [];
      $("#scriptTitle").textContent = `💬 「${b.theme}」四轮双豚互动剧场`;
      $("#scriptSub").textContent = b.achievement || "";
      $("#moodBadge").textContent = `#${b.mood || "治愈手账"}`;
      $("#diaryBodyHeading").textContent = `${b.theme} · 日记全文`;
      $("#diaryBodyText").textContent = b.body || "";
      $("#diaryLenBadge").textContent = `${(b.body || "").length} 字`;

      bubbles.innerHTML = lines
        .map((line, i) => {
          const side = i % 2 === 0 ? "left" : "right";
          const av = avatarForLine(line);
          const round = ROUND_LABELS[i] || `R${i + 1}`;
          return `
            <div class="pro-bubble-row ${side}">
              ${portrait(av, 38)}
              <div class="pro-bubble-body">
                <div class="pro-bubble-meta">
                  <span class="pro-round-tag">${round}</span>
                  <strong>${esc(line.name)}</strong>
                  <span>· ${esc(line.personality)}</span>
                  <button type="button" class="pro-bubble-hear" data-line-idx="${i}" title="试听这句台词">🔊</button>
                </div>
                <p class="pro-bubble-text">${esc(line.text)}</p>
              </div>
            </div>
          `;
        })
        .join("");

      bubbles.querySelectorAll("[data-line-idx]").forEach((btnEl) => {
        btnEl.onclick = () =>
          run(async () => {
            const line = lines[Number(btnEl.dataset.lineIdx)];
            if (!line) return;
            await speakPreview(
              line.text,
              voiceForPersonality(line.personality),
              null,
            );
          }, btnEl);
      });
    }

    async function speakPreview(text, voice, cardEl) {
      if (typeof storySfx !== "undefined" && storySfx.stop) storySfx.stop();
      audio.pause();
      stopPreviewAudio();
      const blob = await api("tuntun/speak", { text, voice }, true);
      if (!p.isConnected) return;
      activePreviewUrl = URL.createObjectURL(blob);
      activePreviewAudio = new Audio(activePreviewUrl);
      if (cardEl) cardEl.classList.add("playing");
      activePreviewAudio.onended = activePreviewAudio.onerror = () => {
        if (cardEl) cardEl.classList.remove("playing");
      };
      await activePreviewAudio.play();
    }

    function show(b, waitLoad = false) {
      book = currentBook = b;
      audio.pause();
      audio.hidden = true;
      stopPreviewAudio();
      if (mainAudioUrl) {
        URL.revokeObjectURL(mainAudioUrl);
        mainAudioUrl = null;
      }
      const img = $("#card");
      $("#download").href = b.share_url;
      $("#download").setAttribute("download", "豚豚日记.png");
      const pair = (b.dialogue || [])
        .slice(0, 2)
        .map((x) => `${x.name}(${x.personality})`)
        .join(" × ");
      $("#info").innerHTML = `<strong>${esc(pair || "双豚互助")}</strong>　·　${esc(b.achievement || "")}　${chip("#" + esc(b.mood || "日记"))}`;
      renderScript(b);
      renderStorySelector(src?.diary_id || b.diary_id);
      updateAside();
      if (waitLoad) {
        return waitCardReady(img, b.share_url);
      }
      img.src = b.share_url;
      return Promise.resolve();
    }

    function highlight() {
      TONES.forEach(
        (_, i) => ($("#tone" + i).className = i === tone ? "on" : ""),
      );
    }

    await show(src, false);

    click("jumpEpilogue", () => {
      stopPreviewAudio();
      audio.pause();
      if (window.campus && typeof window.campus.jumpToAct === "function") {
        window.campus.jumpToAct("epilogue");
      } else {
        go(11);
      }
    });

    PERSONA_CARDS.forEach((c) => {
      click("audition_" + c.key, async () => {
        const cardEl = p.querySelector(`[data-persona="${c.key}"]`);
        await speakPreview(c.preview, c.voice, cardEl);
      });
      click("pickRole_" + c.key, () => {
        const targetSelect =
          c.defaultRole === "A" ? $("#genAgentA") : $("#genAgentB");
        if (targetSelect) targetSelect.value = c.style;
        const voiceSel = $("#voice");
        if (voiceSel) voiceSel.value = c.voice;
        $("#creatorPanel")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
        notify(`已将「${c.style}」设为${c.defaultRole === "A" ? "发起豚" : "接单豚"}，并切换声线为 ${c.voice}`);
      });
    });

    QUICK_TOPICS.forEach((t, i) => {
      click("topicChip_" + i, () => {
        const input = $("#genTheme");
        if (input) {
          input.value = t.text;
          input.focus();
        }
      });
    });

    $("#story").onchange = (e) => {
      const picked = sources[Number(e.target.value)];
      if (!picked) return;
      src = picked;
      tone = Math.max(0, TONES.indexOf(src.mood));
      highlight();
      show(src);
    };

    TONES.forEach((_, i) =>
      click("tone" + i, () => {
        tone = i;
        highlight();
      }),
    );

    click("make", async () => {
      const source = src;
      const idx = tone;
      const b = await api("diary/restyle", {
        diary_id: source.diary_id,
        tone: TONES[idx],
        use_llm: ai(),
      });
      if (!p.isConnected || source !== src || tone !== idx) return;
      mergeSources([{ ...b, _origin: "restyle" }], sources);
      await show(b, true);
      if (typeof memory === "function") memory(b);
      try {
        me = await api("persona");
      } catch {
        // Keep current persona snapshot if refresh fails transiently.
      }
    });

    click("genBtn", async () => {
      const theme = ($("#genTheme")?.value || "").trim();
      if (!theme) throw Error("请先输入 1–24 字的互助主题");
      const points = Math.max(1, Math.min(50, Number($("#genPoints")?.value) || 6));
      const minutes = Math.max(1, Math.min(120, Number($("#genMinutes")?.value) || 10));
      const payload = {
        agent_a: $("#genAgentA").value,
        agent_b: $("#genAgentB").value,
        theme,
        building: $("#genBuilding").value,
        points,
        minutes,
        use_llm: ai(),
      };
      const created = await api("diary/generate", payload);
      if (!p.isConnected) return;
      const freshList = await api("diary/list").catch(() => ({ items: sources }));
      mergeSources([{ ...created, _origin: "created" }], freshList.items || []);
      src = sources.find((x) => x.diary_id === created.diary_id) || created;
      tone = 0;
      highlight();
      await show(src, true);
      if (typeof memory === "function") memory(created);
      try {
        me = await api("persona");
      } catch {
        // Non-blocking persona refresh.
      }
      notify(`✨ 新日记「${created.theme}」已创作并存入 SQLite 日记库！`);
    });

    click("listen", async () => {
      const id = book.diary_id;
      if (typeof storySfx !== "undefined" && storySfx.stop) storySfx.stop();
      stopPreviewAudio();
      const blob = await api(
        "tuntun/speak",
        { text: book.body, voice: $("#voice").value },
        true,
      );
      if (!p.isConnected || book.diary_id !== id) return;
      if (mainAudioUrl) URL.revokeObjectURL(mainAudioUrl);
      audio.src = mainAudioUrl = URL.createObjectURL(blob);
      audio.hidden = false;
      await audio.play();
    });
  };
})();
