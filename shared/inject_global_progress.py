"""Inject a unified, non-intrusive live task progress bar HUD into all SAIG order frontends + Portal."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

MARKER = "<!-- SAIG_GLOBAL_PROGRESS_HUD -->"

SNIPPET = r"""<!-- SAIG_GLOBAL_PROGRESS_HUD -->
<script>
(function(){
  if (window.__saigProgressInstalled) return;
  window.__saigProgressInstalled = true;

  const style = document.createElement('style');
  style.textContent = `
    #saig-top-bar{position:fixed;top:0;left:0;height:4px;width:0%;z-index:2147483647;background:linear-gradient(90deg,#06b6d4,#3b82f6,#f59e0b);box-shadow:0 0 12px rgba(56,189,248,.75);transition:width .25s ease,opacity .35s ease;opacity:0;pointer-events:none;}
    #saig-hud{position:fixed;right:20px;bottom:20px;z-index:2147483646;min-width:300px;max-width:420px;background:rgba(15,23,42,.95);color:#f8fafc;border:1px solid rgba(56,189,248,.45);border-radius:14px;padding:13px 16px;box-shadow:0 16px 38px rgba(2,6,23,.45);font:13px/1.45 "Microsoft YaHei",system-ui,sans-serif;backdrop-filter:blur(10px);display:none;}
    #saig-hud.show{display:block;animation:saigPop .18s ease;}
    @keyframes saigPop{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
    #saig-hud .sh-top{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:8px;}
    #saig-hud .sh-title{font-weight:700;color:#e0f2fe;display:flex;align-items:center;gap:7px;}
    #saig-hud .sh-spin{width:13px;height:13px;border:2px solid rgba(56,189,248,.3);border-top-color:#38bdf8;border-radius:50%;animation:saigSpin .75s linear infinite;display:inline-block;}
    @keyframes saigSpin{to{transform:rotate(360deg)}}
    #saig-hud .sh-pct{font:700 13px Consolas,monospace;color:#38bdf8;}
    #saig-hud .sh-track{width:100%;height:7px;background:rgba(148,163,184,.2);border-radius:999px;overflow:hidden;margin-bottom:7px;}
    #saig-hud .sh-fill{height:100%;width:0%;border-radius:999px;background:linear-gradient(90deg,#0284c7,#38bdf8,#fbbf24);transition:width .25s ease;}
    #saig-hud .sh-stage{font-size:12px;color:#cbd5e1;display:flex;justify-content:space-between;gap:8px;}
  `;
  document.head.appendChild(style);

  const bar = document.createElement('div');
  bar.id = 'saig-top-bar';
  const hud = document.createElement('div');
  hud.id = 'saig-hud';
  hud.innerHTML = `<div class="sh-top"><span class="sh-title"><span class="sh-spin" id="saig-spin"></span><span id="saig-title">正在处理任务...</span></span><span class="sh-pct" id="saig-pct">0%</span></div><div class="sh-track"><div class="sh-fill" id="saig-fill"></div></div><div class="sh-stage"><span id="saig-stage">已提交请求，处理中...</span><span id="saig-time">0.0s</span></div>`;

  function mount() {
    if (!bar.parentNode && document.body) document.body.appendChild(bar);
    if (!hud.parentNode && document.body) document.body.appendChild(hud);
  }
  if (document.body) mount(); else document.addEventListener('DOMContentLoaded', mount);

  function getStages(url) {
    const u = String(url || '').toLowerCase();
    if (u.includes('web-audit')) return [
      '1/4 Codex 6.3 视觉识图提取主题与画风词...',
      '2/4 Tavily 中英双语全网实时搜图...',
      '3/4 下载同类公开图并执行 OpenCV ORB 像素比对...',
      '4/4 DeepSeek 1214 撰写版权核查结论...'
    ];
    if (u.includes('generate-single-ai') || u.includes('/api/media/image')) return [
      '1/3 正在构建商业视觉提示词...',
      '2/3 调用阿里云百炼 wan2.7-image 实时生图...',
      '3/3 合成 300 DPI 出血、裁切线与成品印刷 PDF...'
    ];
    if (u.includes('/api/generate') && location.port === '8022') return [
      '1/4 Tavily 全网抓取景点建筑资料与实景图...',
      '2/4 DeepSeek 1214 提炼建筑构件与三套画风词...',
      '3/4 百炼 wan2.7-image 并发绘制三种文创画风...',
      '4/4 自动套明信片/帆布袋/冰箱贴并出 300 DPI PDF...'
    ];
    if (u.includes('/api/media/tts')) return ['正在调用阿里云百炼 qwen3-tts-flash 合成语音...'];
    if (u.includes('batch') || u.includes('generate') || u.includes('detect') || u.includes('analyze') || u.includes('audit') || u.includes('plan')) {
      return ['1/3 正在校验输入数据与参数...', '2/3 AI 模型与引擎正在运算处理...', '3/3 正在封装可视化结果与交付文件...'];
    }
    return ['正在处理请求，请稍候...'];
  }

  let active = 0, pct = 0, t0 = 0, timer = null, hideTimer = null, stages = ['正在处理任务...'];

  function updateUI(p, stageText, done, err) {
    mount();
    pct = p;
    bar.style.opacity = '1';
    bar.style.width = p + '%';
    hud.classList.add('show');
    document.getElementById('saig-fill').style.width = p + '%';
    document.getElementById('saig-pct').textContent = Math.round(p) + '%';
    document.getElementById('saig-stage').textContent = stageText;
    const elapsed = ((Date.now() - t0) / 1000).toFixed(1) + 's';
    document.getElementById('saig-time').textContent = elapsed;
    const spin = document.getElementById('saig-spin');
    const title = document.getElementById('saig-title');
    if (done) {
      spin.style.display = 'none';
      title.textContent = err ? '处理结束（存在提示）' : '✓ 任务处理完成';
      document.getElementById('saig-pct').style.color = err ? '#fbbf24' : '#34d399';
    } else {
      spin.style.display = 'inline-block';
      title.textContent = 'AI 任务处理中';
      document.getElementById('saig-pct').style.color = '#38bdf8';
    }
  }

  function startTask(url) {
    clearTimeout(hideTimer);
    active++;
    if (active === 1) {
      t0 = Date.now();
      stages = getStages(url);
      pct = 8;
      updateUI(pct, stages[0], false, false);
      clearInterval(timer);
      timer = setInterval(() => {
        const sec = (Date.now() - t0) / 1000;
        const target = Math.min(95, 10 + (1 - Math.exp(-sec / 12)) * 86);
        const idx = Math.min(stages.length - 1, Math.floor((target / 96) * stages.length));
        updateUI(target, stages[idx], false, false);
      }, 180);
    }
  }

  function endTask(ok) {
    active = Math.max(0, active - 1);
    if (active === 0) {
      clearInterval(timer);
      updateUI(100, ok ? '全部结果已就绪' : '请查看页面返回提示', true, !ok);
      hideTimer = setTimeout(() => {
        bar.style.opacity = '0';
        hud.classList.remove('show');
        setTimeout(() => { bar.style.width = '0%'; }, 350);
      }, 1100);
    }
  }

  const origFetch = window.fetch.bind(window);
  window.fetch = async function(input, init) {
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    const method = ((init && init.method) || (input && input.method) || 'GET').toUpperCase();
    const isPolling = /\/api\/(orders|health|config\/status|tavily-status|sample|themes|corpus|stats)/i.test(url) && method === 'GET';
    const track = !isPolling && (method !== 'GET' || /generate|detect|analyze|audit|export|download|search/i.test(url));
    if (!track) return origFetch(input, init);
    startTask(url);
    try {
      const resp = await origFetch(input, init);
      endTask(resp.ok);
      return resp;
    } catch (e) {
      endTask(false);
      throw e;
    }
  };
})();
</script>
"""


def inject_file(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        # Replace existing snippet cleanly if updated
        start = text.index(MARKER)
        end = text.find("</script>", start)
        if end != -1:
            text = text[:start] + SNIPPET.strip() + text[end + len("</script>"):]
            path.write_text(text, encoding="utf-8")
            return True
        return False
    if "</body>" in text:
        text = text.replace("</body>", SNIPPET + "\n</body>", 1)
    elif "</html>" in text:
        text = text.replace("</html>", SNIPPET + "\n</html>", 1)
    else:
        text = text + "\n" + SNIPPET
    path.write_text(text, encoding="utf-8")
    return True


def main() -> None:
    targets = [ROOT_DIR / "portal" / "index.html"]
    for p in sorted((ROOT_DIR / "orders").glob("*/static/index.html")):
        targets.append(p)
    for p in sorted((ROOT_DIR / "orders").glob("*/index.html")):
        if p not in targets:
            targets.append(p)
    updated = 0
    for t in targets:
        if t.is_file() and inject_file(t):
            updated += 1
    print(f"Injected global live progress HUD into {updated}/{len(targets)} HTML pages.")


if __name__ == "__main__":
    main()
