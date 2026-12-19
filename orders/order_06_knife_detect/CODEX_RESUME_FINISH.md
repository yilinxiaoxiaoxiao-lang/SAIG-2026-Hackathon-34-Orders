# Codex 6.3 Astra 续做工单：完成 `#06 疑似道具/刀具智能复核` (:8006) 前端实景与 T01 顶栏升级与截屏验收

上次任务已完成后端 `app.py`（YOLOv8s ONNX + 手腕邻域金属高光双引擎）与 `real_samples/real_prop.png`、`real_samples/real_kitchen_knife.png`（Codex 内置生图，实测 YOLOv8s 0.8587 检出刀具 + 手腕高光 0.4317 定位反光狭长物！），且 `test_acceptance.py` **Recall 100%, FPR 0%, ALL PASS**！
仅剩前端 HTML 页面尚未升级，且注意：**请将 `app.py` 最后一行监听地址保持 `0.0.0.0`（上次改成了 `127.0.0.1`，改回 `0.0.0.0` 更通用）**。

请直接：
1. 读取 `app.py`、`test_acceptance.py` 与前端 `static/index.html`（或模板）；
2. 升级前端页面（严格遵守 `test_acceptance.py`：`default-src 'self'` CSP、源码绝不出现 `http://` 或 `https://`、`/api/detect` 响应 Schema 一字不改！）：
   - 统一顶部栏：盾牌标 + `江岸区公共安全视觉 AI · #06 疑似道具/刀具智能复核` + `YOLOv8s + 几何高光双检 · 离线` 胶囊 + 合规红线声明 + T01 专项切换下拉 + **`← #10 指挥舱`**（JS 动态拼 `:8010`）；
   - 底部图片队列顶部增加清晰的 **「📷 模拟实景样本（2 张，默认优先展示 `real_prop.png` 或 `real_kitchen_knife.png`）」** 与 **「20 组标准合成样本」** 两个标签切换，支持一键点击走 `/api/detect` 展示 3× 局部放大复核窗；
   - 支持 **「↑ 导入真实照片 / 拖拽到画面 / Ctrl+V 剪贴板粘贴」** 即刻跑离线双检；
   - 右侧人工复核卡保留震撼的 3× 局部放大窗、长宽比/反光/来源读数、`确认提示 / 误报归档（排除日常用品）` + **`📋 复制复核摘要`**；
3. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% PASS）；
4. 重启 `127.0.0.1:8006`（验证 `/api/health` HTTP 200），用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）确认零 `pageerror`、截取 `screenshots/06-real-yolo-after.png`（1440×900，展示模拟实景 + 3× 局部放大复核窗），更新 `ONE_PAGER.md`。
