/* SAIG Universal Light/Dark Theme Switcher, Mobile Guard & Reviewer API Config (Zero CDN) */
(function () {
  if (window.__SAGI_THEME_LOADED__) return;
  window.__SAGI_THEME_LOADED__ = true;

  const KEY = "sagi_theme_mode";

  function detectNativeDark() {
    try {
      const bg = getComputedStyle(document.body).backgroundColor || "";
      const m = bg.match(/\d+/g);
      if (!m || m.length < 3) return false;
      const lum = (0.299 * +m[0] + 0.587 * +m[1] + 0.114 * +m[2]) / 255;
      return lum < 0.45;
    } catch (_) {
      return false;
    }
  }

  function injectStyle() {
    if (document.getElementById("sagi-theme-css")) return;
    const s = document.createElement("style");
    s.id = "sagi-theme-css";
    s.textContent = `
      html[data-sagi-invert="1"] {
        filter: invert(0.92) hue-rotate(180deg) !important;
        background: #111827 !important;
      }
      html[data-sagi-invert="1"] img,
      html[data-sagi-invert="1"] video,
      html[data-sagi-invert="1"] canvas,
      html[data-sagi-invert="1"] iframe,
      html[data-sagi-invert="1"] picture,
      html[data-sagi-invert="1"] .no-theme-invert {
        filter: invert(1) hue-rotate(180deg) !important;
      }
      #sagiDock {
        position: fixed;
        right: 16px;
        bottom: 16px;
        z-index: 9985;
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }
      .sagi-dock-btn {
        display: inline-flex !important;
        width: auto !important;
        min-width: 0 !important;
        flex: 0 0 auto !important;
        align-items: center;
        gap: 6px;
        padding: 7px 13px;
        border-radius: 999px;
        border: 1px solid rgba(148, 163, 184, 0.45);
        background: rgba(15, 23, 42, 0.88);
        color: #f8fafc;
        font-family: system-ui, -apple-system, "Microsoft YaHei", sans-serif;
        font-size: 12px;
        font-weight: 700;
        cursor: pointer;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.28);
        backdrop-filter: blur(8px);
        transition: transform 0.15s ease;
      }
      .sagi-dock-btn:hover { transform: translateY(-1px); }
      #sagiApiModal {
        position: fixed; inset: 0; z-index: 9999;
        background: rgba(2, 6, 23, 0.72); backdrop-filter: blur(6px);
        display: none; align-items: center; justify-content: center; padding: 16px;
        font-family: system-ui, -apple-system, "Microsoft YaHei", sans-serif;
      }
      #sagiApiModal.open { display: flex; }
      .sagi-api-card {
        width: min(520px, 100%); background: #0f172a; color: #f1f5f9;
        border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 16px;
        padding: 20px 22px; box-shadow: 0 24px 60px rgba(0, 0, 0, 0.5);
      }
      .sagi-api-card h3 { margin: 0 0 6px; font-size: 16px; color: #38bdf8; }
      .sagi-api-card p { margin: 0 0 14px; font-size: 12px; color: #94a3b8; line-height: 1.5; }
      .sagi-api-field { display: flex; flex-direction: column; gap: 4px; margin-bottom: 10px; }
      .sagi-api-field label { font-size: 12px; font-weight: 700; color: #cbd5e1; }
      .sagi-api-field input {
        padding: 8px 10px; border-radius: 9px; border: 1px solid #334155;
        background: #1e293b; color: #f8fafc; font-size: 13px; font-family: Consolas, monospace;
      }
      .sagi-api-foot { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 14px; }
      .sagi-api-msg { font-size: 12px; color: #4ade80; flex: 1; }
      @media (max-width: 768px) {
        html, body { max-width: 100vw; overflow-x: hidden; }
        #sagiDock { right: 10px; bottom: 10px; gap: 6px; }
        .sagi-dock-btn { padding: 6px 10px; font-size: 11.5px; }
      }
    `;
    document.head.appendChild(s);
  }

  function buildApiModal() {
    let m = document.getElementById("sagiApiModal");
    if (m) return m;
    m = document.createElement("div");
    m.id = "sagiApiModal";
    m.className = "no-theme-invert";
    m.innerHTML = `
      <div class="sagi-api-card" role="dialog" aria-label="评委自有 API 配置">
        <h3>⚙️ 评委自有 API 密钥配置（本地热生效）</h3>
        <p>克隆 GitHub 仓库后可在此直接填入您自己的 DeepSeek / OpenAI 兼容模型与阿里云百炼 Key（写入本地 <code>.env</code>，绝不上传 GitHub）。</p>
        <div class="sagi-api-field"><label>DeepSeek / OpenAI 兼容 API Key (DEEPSEEK_API_KEY)</label><input id="sagiInDsKey" type="password" placeholder="sk-...（留空保持不变）" /></div>
        <div class="sagi-api-field"><label>大模型接口地址 (DEEPSEEK_BASE_URL)</label><input id="sagiInDsUrl" type="text" placeholder="https://api.deepseek.com/v1" /></div>
        <div class="sagi-api-field"><label>模型名称 (DEEPSEEK_MODEL)</label><input id="sagiInDsModel" type="text" placeholder="deepseek-chat" /></div>
        <div class="sagi-api-field"><label>阿里云百炼语音/图像 Key (DASHSCOPE_API_KEY，可选)</label><input id="sagiInDashKey" type="password" placeholder="sk-...（留空保持不变）" /></div>
        <div class="sagi-api-field"><label>Tavily 联网核验 Key (TAVILY_API_KEY，可选)</label><input id="sagiInTavKey" type="password" placeholder="tvly-...（留空保持不变）" /></div>
        <div class="sagi-api-foot">
          <span class="sagi-api-msg" id="sagiApiMsg"></span>
          <button type="button" class="sagi-dock-btn" id="sagiApiClose">关闭</button>
          <button type="button" class="sagi-dock-btn" id="sagiApiSave" style="background:#0284c7;border-color:#38bdf8;color:#fff;">保存并热生效</button>
        </div>
      </div>`;
    document.body.appendChild(m);
    m.querySelector("#sagiApiClose").onclick = () => m.classList.remove("open");
    m.addEventListener("click", (e) => { if (e.target === m) m.classList.remove("open"); });
    m.querySelector("#sagiApiSave").onclick = async () => {
      const payload = {};
      const map = [
        ["sagiInDsKey", "DEEPSEEK_API_KEY"],
        ["sagiInDsUrl", "DEEPSEEK_BASE_URL"],
        ["sagiInDsModel", "DEEPSEEK_MODEL"],
        ["sagiInDashKey", "DASHSCOPE_API_KEY"],
        ["sagiInTavKey", "TAVILY_API_KEY"],
      ];
      map.forEach(([id, k]) => {
        const v = (m.querySelector("#" + id)?.value || "").trim();
        if (v) payload[k] = v;
      });
      const msgEl = m.querySelector("#sagiApiMsg");
      try {
        const r = await fetch("/api/config/keys", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail || "保存失败");
        msgEl.style.color = "#4ade80";
        msgEl.textContent = "✅ " + (d.message || "已保存热生效");
      } catch (err) {
        msgEl.style.color = "#f87171";
        msgEl.textContent = "❌ " + err.message;
      }
    };
    return m;
  }

  function init() {
    injectStyle();
    const nativeDark = detectNativeDark();
    const nativeMode = nativeDark ? "dark" : "light";
    let mode = localStorage.getItem(KEY) || nativeMode;
    if (mode !== "light" && mode !== "dark") mode = nativeMode;

    const dock = document.createElement("div");
    dock.id = "sagiDock";
    dock.className = "no-theme-invert";

    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "sagiThemeToggle";
    btn.className = "sagi-dock-btn";
    btn.setAttribute("aria-label", "切换浅色/深色主题");

    function apply(m) {
      mode = m;
      localStorage.setItem(KEY, m);
      const shouldInvert = m !== nativeMode;
      document.documentElement.setAttribute("data-theme", m);
      document.documentElement.setAttribute("data-sagi-invert", shouldInvert ? "1" : "0");
      btn.textContent = m === "dark" ? "🌙 深色模式 · 切浅色" : "☀️ 浅色模式 · 切深色";
      btn.style.background = m === "dark" ? "rgba(15, 23, 42, 0.9)" : "rgba(255, 255, 255, 0.94)";
      btn.style.color = m === "dark" ? "#f8fafc" : "#0f172a";
      btn.style.borderColor = m === "dark" ? "rgba(148, 163, 184, 0.45)" : "rgba(15, 23, 42, 0.22)";
    }

    btn.onclick = () => apply(mode === "dark" ? "light" : "dark");
    dock.appendChild(btn);
    document.body.appendChild(dock);
    apply(mode);

    // Probe /api/config/keys (present on T02-T06 & Portal; skip on 100% offline T01 ports 8001-8010 to keep zero 404s)
    const _curPort = Number(window.location.port || 0);
    if (_curPort >= 8001 && _curPort <= 8010) return;
    fetch("/api/config/keys")
      .then((r) => (r.ok ? r.json() : null))
      .then((st) => {
        if (!st || !st.ok) return;
        const apiBtn = document.createElement("button");
        apiBtn.type = "button";
        apiBtn.id = "sagiApiCfgBtn";
        apiBtn.className = "sagi-dock-btn";
        apiBtn.textContent = "⚙️ API 配置";
        apiBtn.onclick = () => {
          const modal = buildApiModal();
          modal.querySelector("#sagiInDsUrl").value = st.deepseek_base_url || "https://api.deepseek.com/v1";
          modal.querySelector("#sagiInDsModel").value = st.deepseek_model || "deepseek-chat";
          modal.querySelector("#sagiApiMsg").textContent =
            `当前：LLM ${st.deepseek_configured ? "已配(" + st.deepseek_key_masked + ")" : "未填/兜底"} ｜ 百炼 ${st.dashscope_configured ? "已配" : "未填"}`;
          modal.classList.add("open");
        };
        dock.prepend(apiBtn);
      })
      .catch(() => {});
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
