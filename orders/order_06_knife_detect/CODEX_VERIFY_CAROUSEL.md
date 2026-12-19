# Codex 6.3 Astra 工单：为 `#06 疑似道具/刀具智能复核` (:8006) 接入「10图正反例轮播验真」

当前目录已就位经过本机离线 YOLOv8s 实测 10/10 校准的公网真实照片包：`verify_pack/`（含 10 张公网实拍真图：6 正例真实剪刀与厨刀 + 4 反例雨伞/咖啡杯等日常物品，及 `manifest.json`）。**注意：`POST /api/detect` 的返回结构严格保持 `{"hint","width","height","elapsed_ms"}` 不可更改！**

请你为 `#06` 接入一个紧凑、专业的 **「🎬 10图真图轮播验真（6正例 + 4反例）」** 模块：
1. **后端 (`app.py`)**：
   - 新增两个只读本地路由：
     - `GET /api/verify-pack`：返回 `verify_pack/manifest.json`（每项带 `url: "/api/verify-pack/" + file`）；
     - `GET /api/verify-pack/{name}`：安全校验白名单返回 `verify_pack/{name}`。
2. **前端 (`static/index.html`)**：
   - 在图像复核台增加紧凑的 **「🎬 10图真图轮播验真（6正例 + 4反例）」** 区块（深海警务蓝，零冗余）：
     - 顶部：`🎬 10图真图轮播验真` + 实时准确率徽章（`已验 X/10 · 视觉准确率 XX%`）+ `◀ 上一张`、`▶ 自动轮播`（切换 `⏸ 暂停`，等前一张 `/api/detect` 返回后再延迟 2.8s 切下一张）、`下一张 ▶`；
     - 10 张紧凑缩略图条（角标 `01 正`/`03 反`，测完叠加 `✓`/`✕`；390px 手机端零横向溢出）；
     - 实测对比条：`预期：应检出疑似刀具/剪刀 vs 日常物品零误报 ｜ 实测：命中 疑似剪刀 90.1%（3×放大）/ 安全排除 → ✓ 判定一致`；
     - 点击缩略图或自动轮播时：拉取 `/api/verify-pack/{file}`，走现有 `POST /api/detect` 跑真实检测并渲染红框与 3× 局部放大图，判定规则 `hit = Boolean(data.hint)`，实时对比 `expected` 统计视觉准确率！
3. **验证与重启**：
   - 运行 `python -m py_compile app.py` 和 `python test_acceptance.py`（Recall 100% | FPR 0% PASS，绝不改断言！）；
   - 重启 `127.0.0.1:8006`，用 Edge Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`, `channel="msedge"`）在 1440×900 与 390×844 下实测点击正例+反例与轮播，确认零报错、零溢出、红框与 3× 放大图正常刷新！
