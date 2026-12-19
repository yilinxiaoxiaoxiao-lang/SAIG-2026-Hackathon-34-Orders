/* SAIG Universal Light / Dark Theme Switcher & Mobile Guard (100% Offline, Zero CDN) */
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
      #sagiThemeToggle {
        position: fixed;
        right: 16px;
        bottom: 16px;
        z-index: 9985;
        display: inline-flex;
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
        transition: transform 0.15s ease, background 0.15s ease;
      }
      #sagiThemeToggle:hover {
        transform: translateY(-1px);
      }
      @media (max-width: 768px) {
        html, body { max-width: 100vw; overflow-x: hidden; }
        #sagiThemeToggle { right: 10px; bottom: 10px; padding: 6px 10px; font-size: 11.5px; }
      }
    `;
    document.head.appendChild(s);
  }

  function init() {
    injectStyle();
    const nativeDark = detectNativeDark();
    const nativeMode = nativeDark ? "dark" : "light";
    let mode = localStorage.getItem(KEY) || nativeMode;
    if (mode !== "light" && mode !== "dark") mode = nativeMode;

    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "sagiThemeToggle";
    btn.className = "no-theme-invert";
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
    document.body.appendChild(btn);
    apply(mode);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
