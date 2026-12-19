# Codex 6.3 Astra 工单：为 `#02 车辆穿行步行区` (:8002) 接入「10图正反例轮播验真」

当前目录已就位经过本机离线 YOLOv8s 实测 10/10 校准的真实照片包：`verify_pack/`（含 `01_pos.jpg` ~ `10_neg.jpg` 共 10 张公网实拍真图，6 正例人车混行/电瓶车 + 4 反例纯行人街区，及 `manifest.json`）。**注意：`test_acceptance.py` 严格检查 `data/` 目录只有 `{'zone.json','reviews.json'}`，且 `/api/analyze` 返回键严格为 `{'points','objects','counts','ms'}`，绝对不要改动 `data/` 或 `/api/analyze` 的返回结构！**

请你为 `#02` 接入一个紧凑、专业的 **「🎬 10图真图轮播验真（正例+反例）」** 模块：
1. **后端 (`app.py`)**：
   - 新增两个只读本地路由：
     - `GET /api/verify-pack`：读取 `verify_pack/manifest.json` 返回 10 张图清单（每项带 `url: "/api/verify-pack/" + file`）；
     - `GET /api/verify-pack/{name}`：安全校验白名单后返回 `verify_pack/{name}`。
2. **前端 (`static/index.html` 及对应样式/脚本)**：
   - 新增紧凑的 **「🎬 10图真图轮播验真（6正例 + 4反例）」** 区块（深海警务蓝，零冗余）：
     - 顶部：`🎬 10图真图轮播验真` + 实时准确率徽章（`已验 X/10 · 视觉准确率 XX%`）+ `◀ 上一张`、`▶ 自动轮播`（切换 `⏸ 暂停`，等前一张 `/api/analyze` 返回后再等 2.8s 切下一张）、`下一张 ▶`；
     - 10 张紧凑缩略图条（角标 `01 正`/`03 反`，测完叠加 `✓`/`✕`；390px 手机端零横向溢出）；
     - 实测对比条：`预期：检出机动车/非机动车 vs 纯行人无车 ｜ 实测：机动车 X · 非机动车 Y · 行人 Z → ✓ 判定一致`；
     - 点击缩略图或自动轮播时：从 `/api/verify-pack/{file}` 拉取真实图片，走现有 `POST /api/analyze`（表单字段 `image`）跑真实 YOLOv8s 推理并在主画布渲染红/橙/青检测框，判定规则 `hit = (counts['机动车'] + counts['非机动车']) >= 1`，实时对比 `expected` 累计准确率！
3. **验证与重启**：
   - 运行 `python -m py_compile app.py` 和 `python test_acceptance.py`（100% PASS，绝不改断言！）；
   - 重启 `127.0.0.1:8002`，用 Edge Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`, `channel="msedge"`）在 1440×900 与 390×844 下实测点击正例+反例与自动轮播，确认零报错、零溢出、检测框与准确率正常刷新！
