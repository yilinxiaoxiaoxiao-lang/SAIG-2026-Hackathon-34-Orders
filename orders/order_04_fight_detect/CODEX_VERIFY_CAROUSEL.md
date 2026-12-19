# Codex 6.3 Astra 工单：为 `#04 肢体冲突异常复核` (:8004) 接入「10图正反例轮播验真」

当前目录已就位经过本机离线 YOLOv8n-Pose 实测 10/10 校准的真实照片包：`verify_pack/`（含 10 张真图：6 正例拳击/推搡冲突 + 4 反例正常行人对话，及 `manifest.json`）。

请你为 `#04` 接入一个紧凑、专业的 **「🎬 10图真图轮播验真（6正例 + 4反例）」** 模块：
1. **后端 (`app.py`)**：
   - 新增两个只读本地路由：
     - `GET /api/verify-pack`：返回 `verify_pack/manifest.json`（每项带 `url: "/api/verify-pack/" + file`）；
     - `GET /api/verify-pack/{name}`：安全校验白名单返回 `verify_pack/{name}`。
2. **前端 (`static/index.html` 及对应样式/脚本)**：
   - 在实图研判区增加紧凑的 **「🎬 10图真图轮播验真（6正例 + 4反例）」** 区块（深海警务蓝，零冗余）：
     - 顶部：`🎬 10图真图轮播验真` + 实时准确率徽章（`已验 X/10 · 视觉准确率 XX%`）+ `◀ 上一张`、`▶ 自动轮播`（切换 `⏸ 暂停`，等前一张 `/api/analyze-photo` 返回后再延迟 2.8s 切下一张）、`下一张 ▶`；
     - 10 张紧凑缩略图条（角标 `01 正`/`03 反`，测完叠加 `✓`/`✕`；390px 手机端零横向溢出）；
     - 实测对比条：`预期：应触发肢体冲突提示 / 正常行人零误报 ｜ 实测：检出 N 人 · 接触 C 对 · 抬臂强度 A → ✓ 判定一致`；
     - 点击缩略图或自动轮播时：拉取 `/api/verify-pack/{file}`，走现有 `POST /api/analyze-photo` 跑真实双人姿态骨架与局部放大，判定规则 `hit = Boolean(data.alert)`，对比 `expected` 实时统计视觉准确率！
3. **验证与重启**：
   - 运行 `python -m py_compile app.py` 和 `python test_acceptance.py`（100% PASS，绝不改断言！）；
   - 重启 `127.0.0.1:8004`，用 Edge Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`, `channel="msedge"`）在 1440×900 与 390×844 下实测点击正例+反例与轮播，确认零报错、零溢出、骨架与准确率正常刷新！
