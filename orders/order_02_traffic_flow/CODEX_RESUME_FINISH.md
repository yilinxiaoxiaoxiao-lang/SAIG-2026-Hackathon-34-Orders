# Codex 6.3 Astra 续做工单：完成 `#02 车辆穿行步行区研判` (:8002) 前端 JS 结尾与实机截屏验收

上次任务因本地代理瞬断中断在写入 `static/index.html` 的最后一段 `<script>`，导致 `static/index.html` 末尾缺少 `</script></body></html>` 与加载初始化代码，**后端 `app.py` 与 `real_samples/real_01.png`、`real_samples/real_02.png` 已全部就绪且 `test_acceptance.py` 已 100% PASS**！

请直接：
1. 读取并检查 `static/index.html`（当前截断在 `function crop(el,o){...}` 附近）与 `app.py`；
2. 补全 `static/index.html` 剩余的完整交互逻辑并闭合法标签 `</script></body></html>`：
   - 页面打开后默认加载 `real_02`（或 `real_01`）模拟实景图并跑 `/api/analyze`，在画布中清晰渲染出实景街景 + YOLOv8s 真实检测框（机动车/非机动车/行人）+ 禁行区虚线框；
   - 支持切换「实景演示 · 红砖街区人车交汇 (`real_02`)」「实景演示 · 黎黄陂路电动车 (`real_01`)」与原有 10 组标准合成样本；
   - 支持 **「↑ 上传真实街景图片」**、拖拽图片到画布、**`Ctrl+V` 剪贴板粘贴图片**、以及「双帧估速」弹窗；
   - 支持「绘制禁行区」「恢复默认」「原图/标注框/禁行区图层切换」；
   - 右侧 AI 风险提示列表支持点击卡片高亮画布目标 + 显示局部放大画布 (`crop`) +「确认风险 / 排除误报」（持久化到 `/api/review` 并刷新计数）+ **「复制复核摘要」**；
   - **严格红线**：页面源码绝不出现 `http://` 或 `https://`，`test_acceptance.py` 100% PASS！
3. 重启 `127.0.0.1:8002`，运行 `python test_acceptance.py` + `real_01.png`/`real_02.png` 真实接口检查；
4. 用 Playwright（通过 `PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps` 的 Python Playwright + `channel="msedge"`）确认页面零 `pageerror`、画布与右侧风险卡片完整渲染，并保存 `screenshots/02-real-yolo-after.png`（1440×900），同步更新 `ONE_PAGER.md`。
