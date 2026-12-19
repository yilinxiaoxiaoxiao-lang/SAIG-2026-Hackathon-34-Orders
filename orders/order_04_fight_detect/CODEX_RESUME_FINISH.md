# Codex 6.3 Astra 续做工单：完成 `#04 肢体冲突异常识别与复核` (:8004) 前端实景骨骼研判 UI 与截屏验收

上次任务已完成后端 `photo.py`、`real_samples/real_conflict.png` & `real_normal.png`、`app.py` 路由接入，且实测：
- `test_acceptance.py` 120 组合成序列 **recall=100.0%, FPR=0.0%, PASS**；
- `POST /api/analyze-photo` 在 `real_conflict.png` 上 **185ms 检出近距离拉扯对 `[7, 8]`（`contact: True, max_arm_intensity: 0.583`）**，在 `real_normal.png` 上 **92ms 零误报 (`[]`)**！
仅剩前端 `index.html` 尚未升级。

请直接：
1. 读取 `photo.py`、`app.py` 与 `index.html`；
2. 升级 `index.html`（对齐 `shared/T01_DESIGN_AND_CV_SPEC.md` 深海警务战术视觉，**零 `http://` / `https://` 字面量、零外部 CDN**）：
   - 统一顶部栏：盾牌标 + `江岸区公共安全视觉 AI · #04 肢体冲突复核台` + `YOLOv8n-Pose 17点骨骼 · 离线` 胶囊 + 合规声明 `AI 风险提示 · 仅供值班人员人工复核 · 100% 本地离线 · 无人脸识别` + T01 专项切换下拉 + **`← #10 指挥舱`**（JS 动态拼 `:8010`）；
   - 顶部紧凑双模式标签（默认进 **`📷 实景单图骨骼研判`**，一键切 **`▶ 连续帧冲突序列（6 组正负对照 + 前后 5 帧时间轴）`**）：
     - 实景模式默认加载 `real_conflict.png` 并调用 `/api/analyze-photo` 渲染：大画布（支持 **骨骼标注图 / 原图** 切换）、右侧研判卡片（AI 提示、检出人数、接触对数、最大抬臂强度、耗时 ms、接触目标局部放大对比图、`需进一步核查 / 正常互动排除` 持久化按钮提交 `/api/photo-review` + **`📋 复制复核摘要`**）、底部 2 张模拟实景快捷样本卡 + **「↑ 上传真实街景照片 / 拖拽 / Ctrl+V 粘贴截图」**；
     - 序列模式完整保留原有 6 组正负对照、回放、上一帧/下一帧、前后 5 帧关键帧时间轴与键盘 `←` `→`；
3. 运行 `python -m py_compile app.py photo.py` 与 `python test_acceptance.py`（100% PASS）；
4. 重启 `127.0.0.1:8004`（验证 `/api/health` HTTP 200），用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）确认零 `pageerror`、截取 `screenshots/04-real-pose-after.png`（1440×900，展示模拟实景 17 点骨骼与接触对高亮），更新 `ONE_PAGER.md`。
