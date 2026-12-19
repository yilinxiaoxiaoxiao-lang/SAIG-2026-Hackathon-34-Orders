# Codex 6.3 Astra 工单：为 `#07 跨镜目标轨迹关联` (:8007) 接入「10图正反例轮播验真」

当前目录已就位经过本机离线非生物外观匹配实测 10/10 校准的真实/跨镜验证照片包：`verify_pack/`（含 10 张图：6 正例应关联 ≥2 路点位且最高相似度 ≥75% + 4 反例无关目标不误关，及 `manifest.json`）。
**极其严格红线**：`test_acceptance.py` 严格审查 `app.py` 仅允许白名单 import（`pathlib,random,json,PIL,io,time,fastapi,numpy,cv2,uvicorn`），并严禁源码出现 `face|dlib|cascade|\.dnn|\.onnx|\.pt\b|https?://|imwrite`！切勿引入新库或违禁正则字符！

请你为 `#07` 接入紧凑、专业的 **「🎬 10图跨镜轮播验真（6正例 + 4反例）」** 模块：
1. **后端 (`app.py`)**：
   - 新增两个只读本地路由（使用已有 `BASE`, `json`, `FileResponse`, `HTTPException`）：
     - `GET /api/verify-pack`：读取 `BASE/"verify_pack"/"manifest.json"` 返回 10 项（每项加 `url: "/api/verify-pack/" + file`）；
     - `GET /api/verify-pack/{name}`：校验白名单返回 `FileResponse(BASE/"verify_pack"/name)`。
2. **前端 (`static/index.html`)**：
   - 在左侧栏下方或右侧主区底部增加紧凑的 **「🎬 10图跨镜轮播验真（6正例 + 4反例）」** 模块（深海警务蓝，零冗余）：
     - 顶部：`🎬 10图轮播验真` + 实时准确率徽章（`已验 X/10 · 视觉准确率 XX%`）+ `◀ 上一张`、`▶ 自动轮播`（切换 `⏸ 暂停`，等前一张 `/api/search` 返回后再延迟 2.8s 切下一张）、`下一张 ▶`；
     - 10 张紧凑缩略图条（角标 `01 正`/`03 反`，测完叠加 `✓`/`✕`；390px 手机端零横向溢出）；
     - 实测对比条：`预期：关联多路镜头（≥75%）/ 无关目标不误关 ｜ 实测：关联 K 路 · 最高相似度 XX% → ✓ 判定一致`；
     - 点击缩略图或自动轮播时：从 `/api/verify-pack/{file}` 拉取原始二进制 `ArrayBuffer/Blob`，**直接 POST 到现有 `/api/search`（原始二进制 body，保持与原上传检索完全一致！）**，同时更新左侧目标预览图与右侧跨镜轨迹地图/时间线，判定规则 `hit = matches.length >= 2 && matches[0].score >= 75`，对比 `expected` 实时统计视觉准确率！
3. **验证与重启**：
   - 运行 `python -m py_compile app.py` 和 `python test_acceptance.py`（100% PASS，严禁触发任何静态正则红线！）；
   - 重启 `127.0.0.1:8007`，用 Edge Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`, `channel="msedge"`）在 1440×900 与 390×844 下实测点击正例+反例与轮播，确认零报错、零溢出！
