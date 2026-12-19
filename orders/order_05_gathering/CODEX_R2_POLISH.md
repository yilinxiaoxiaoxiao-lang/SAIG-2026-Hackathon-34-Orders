# Codex 6.3 Astra 第二轮精修工单：补齐 `#05 / #07 / #08` 顶部 `T01 专项切换` 下拉框并全量复测

Round-1 十端巡检中发现 `#02/#03/#04/#06/#09` 顶栏均已配齐 **`T01 专项切换` 下拉框**，而 `#05` 尚未补齐。请为本模块（`order_05_gathering`）精准补上这枚与 `#02/#03/#04` 风格完全一致的紧凑 `T01 专项切换` 下拉框（放在 `← #10 指挥舱` 左侧），实现十端完全一体的横跳体验：
- 选项：`T01 专项切换`（占位）+ `#01 大客流 (:8001)` ~ `#09 一句话查图 (:8009)` + `#10 统一指挥舱 (:8010)`（当前项 `#05` 标注当前或禁用）；
- 选中时用 `location.href = location.protocol + '//' + location.hostname + ':' + port + '/'`（**页面源码严禁出现 `http://` 或 `https://`！**）；
- 不破坏桌面 1440×900 单行 52px 顶栏高度，手机端 390px 无横向溢出；
- 运行 `python test_acceptance.py`（5/5 PASS），重启 `127.0.0.1:8005` 验证 `/api/health` HTTP 200，用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）重截 `screenshots/05-real-yolo-after.png` 并同步覆盖 `g:\Workspace\SAGI大赛\交付截图总库\01_05_annotated.png`。
