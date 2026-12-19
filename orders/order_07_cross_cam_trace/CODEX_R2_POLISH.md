# Codex 6.3 Astra 第二轮精修工单：补齐 `#07 跨镜轨迹` 顶部 `T01 专项切换` 下拉框并全量复测

Round-1 十端巡检发现 `#07` 顶栏尚缺 `T01 专项切换` 下拉框（`#02/#03/#04/#06/#09` 已配齐）。请在**100% 严守 `test_acceptance.py` 静态审计红线**的前提下补齐：
- **严格红线**：`static/index.html` 中严禁出现 `http://`、`https://`、`href="//`、`src="//`、`sendBeacon`、`WebSocket`；`app.py` 不做改动（严禁触碰 import 白名单与正则扫描！）；
- 在顶栏 `← #10 指挥舱` 左侧增加紧凑的 `<select id="switch" aria-label="T01 专项切换">`（与 `#02/#03/#04` 视觉风格完全一致），切换时通过 JS 动态拼 `location.protocol + '//' + location.hostname + ':' + port + '/'` 跳转（排除 `//` 出现在 `src=` / `href=` 属性里，确保正则 100% PASS）；
- 运行 `python test_acceptance.py`（静态审计 + 3 案例 100% PASS），重启 `127.0.0.1:8007` 验证 `/api/health` HTTP 200，用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）重截 `screenshots/07-real-trace-after.png` 并同步覆盖 `g:\Workspace\SAGI大赛\交付截图总库\01_07_annotated.png`。
