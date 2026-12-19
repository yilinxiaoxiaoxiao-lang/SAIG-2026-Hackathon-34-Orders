# Codex 6.3 Astra 工单：为 `#03 晕倒/跌倒风险监测` (:8003) 接入「10图正反例轮播验真」

当前目录已就位经过本机离线 YOLOv8n-Pose 实测 10/10 校准的真实照片包：`verify_pack/`（含 10 张真图：4 正例倒地/低姿态 + 6 反例正常站立行走，及 `manifest.json`；注意既有 `.jpg` 也有 `.png`，读取时请按 `manifest.json` 里的 `file` 字段原样加载）。

请你为 `#03` 接入一个紧凑、专业的 **「🎬 10图真图轮播验真（正例+反例）」** 模块：
1. **后端 (`app.py`)**：
   - 新增两个只读本地路由：
     - `GET /api/verify-pack`：返回 `verify_pack/manifest.json`（每项带 `url: "/api/verify-pack/" + file`）；
     - `GET /api/verify-pack/{name}`：校验白名单返回 `verify_pack/{name}`（根据扩展名返回 `image/png` 或 `image/jpeg`）。
2. **前端 (`index.html`)**：
   - 在实图研判区增加紧凑的 **「🎬 10图真图轮播验真（4正例 + 6反例）」** 模块（深海警务蓝，零冗余）：
     - 顶部：`🎬 10图真图轮播验真` + 实时准确率徽章（`已验 X/10 · 视觉准确率 XX%`）+ `◀ 上一张`、`▶ 自动轮播`（切换 `⏸ 暂停`，等前一张 `/api/analyze-photo` 返回后再延迟 2.8s 切下一张）、`下一张 ▶`；
     - 10 张紧凑缩略图条（角标 `01 正`/`02 反`，测完叠加 `✓`/`✕`；390px 手机端零横向溢出）；
     - 实测对比条：`预期：应检出低姿态提示 / 正常行走不误报 ｜ 实测：检出 N 人 · 低姿态 M 人 (XX ms) → ✓ 判定一致`；
     - 点击缩略图或自动轮播时：拉取 `/api/verify-pack/{file}` 真实文件，走现有 `POST /api/analyze-photo` 跑真实 17 点骨骼推理并展示带骨骼标注图，判定规则 `hit = low_posture_count >= 1`，实时对比 `expected` 累计准确率！
3. **验证与重启**：
   - 运行 `python -m py_compile app.py` 和 `python test_acceptance.py`（100% PASS，绝不改断言！）；
   - 重启 `127.0.0.1:8003`，用 Edge Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`, `channel="msedge"`）在 1440×900 与 390×844 下实测点击正例+反例与轮播，确认零报错、零溢出、17 点骨架标注与准确率正常刷新！
