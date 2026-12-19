# Codex 6.3 Astra 工单：为 `#01 大客流风险识别` (:8001) 接入「10图正反例轮播验真」

当前目录已就位经过本机离线 YOLO11n 实测 10/10 校准的真实照片包：`verify_pack/`（含 `01_pos.jpg` ~ `10_neg.jpg` 共 10 张公网实拍真图，6 正例密集客流 + 4 反例常规稀疏街景，及 `manifest.json`）。

请你为 `#01` 接入一个克制、专业、零冗余的 **「🎬 10图真图轮播验真（正例+反例）」** 模块：
1. **后端 (`app.py`)**：
   - 新增两个只读本地路由（严禁引入任何网络库或 `http://` 字面量！）：
     - `GET /api/verify-pack`：读取 `verify_pack/manifest.json` 返回 10 张图清单（每项含 `index, file, expected, expected_label, origin, url` 其中 `url = "/api/verify-pack/" + file`）；
     - `GET /api/verify-pack/{name}`：安全校验文件名白名单后返回 `verify_pack/{name}` 图片（加 `Cache-Control: public, max-age=3600`）。
2. **前端 (`static/index.html`, `static/style.css`, `static/dashboard.js`)**：
   - 在主画布下方（或实景样本切换区）增加一个紧凑的 **「🎬 10图真图轮播验真」** 面板（深海警务蓝，零冗余）：
     - 顶部一行：`🎬 10图真图轮播验真（6正例 + 4反例）` + 实时准确率徽章（初始 `待验 0/10`，每测完一张实时更新 `已验 X/10 · 视觉准确率 XX%`）+ 按钮 `◀ 上一张`、`▶ 自动轮播`（点击切换为 `⏸ 暂停`，每张等待 `/api/analyze` 返回后再延迟 2.8s 切下一张，绝不并发堆叠请求！）、`下一张 ▶`；
     - 下方 **10 张紧凑缩略图条**（桌面一行 10 列或 5×2，390px 手机端横向平滑滚动零溢出），每张带角标 `01 正`（琥珀色）或 `03 反`（翠绿色）；测完后角标叠加 `✓`（判定一致）或 `✕`（偏差）；
     - 底部一行紧凑对比条：`当前 #XX [正例/反例] ｜ 预期：≥20人密集客流 / ≤8人常规通行 ｜ 实测：检出 N 人 (XXX ms) → ✓ 判定一致`；
     - 点击任意缩略图或轮播切换时：从 `/api/verify-pack/{file}` 拉取真实图片 `Blob`，**真实上传到现有 `POST /api/analyze`**（走真实 YOLO11n 2×2 切块推理 + 热力图绘制，绝不写死假数据！），判定规则 `hit = count >= 20`，对比 `item.expected` 更新实时准确率！
     - 注意 `test_acceptance.py` 要求所有 `fetch(...)` 必须以 `'/api/'` 开头，且页面无 `http://`/`https://`。
3. **验证与重启**：
   - 运行 `python -m py_compile app.py` 和 `python test_acceptance.py`（必须 100% PASS，严禁改写断言！）；
   - 重启 `127.0.0.1:8001` 验证 `/api/health` 与 `/api/verify-pack` 返回 10 项；
   - 用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`, `channel="msedge"`）在 1440×900 与 390×844 下点击轮播验证至少 3 张（含正例+反例），确认零 `console error`、零 `pageerror`、零横向溢出，且实测检测框/热力图与准确徽章真实更新！
