# Codex 6.3 Astra 终极联动工单：T01《#10 江岸区多路视觉 AI 联动指挥舱》(:8010) — 九路真实引擎现场复算 + 战术小细节 + 双向闭环

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md`、`g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读本目录 `app.py`、`test_acceptance.py`、`static/index.html`、`static/app.js`、`static/styles.css`。

## 一、绝对红线（严禁破坏 `test_acceptance.py` 任何一条断言！）
1. **静态扫描铁律（务必要逐字核对 `test_acceptance.py` 第 99–102 行！）**：
   - `app.py` 和 `generate_mock_frames.py` 中 **严禁出现 `requests`、`httpx`、`aiohttp`、`urllib`、`socket` 词根，也严禁出现 `http://` 或 `https://`！**（注意：本目录原有的 `probe(port)` 是用标准库 `asyncio.open_connection('127.0.0.1', port)` 纯异步 TCP 手写 HTTP/1.1 请求实现的，所以完全通过了静态扫描！**任何发往本机 `127.0.0.1:8001–:8009` 的回环通信必须沿用 `asyncio.open_connection('127.0.0.1', port)`，绝不要 import `httpx/urllib/requests/socket`！**）
   - 前端 `static/` 非 `.png` 文件与所有 API 返回 JSON/日报中 **严禁出现 `http://` 或 `https://`**（保留 `//${location.hostname}:${port}/` 动态相对协议链接！）
   - 严禁出现违禁词 `\u5947\u88c5\u5f02\u670d`、身份证号/真实姓名/人脸识别接口；
   - `GET /api/health` 返回结构、`24` 条默认告警、`9` 类、`9` 点位、SQLite `audit_logs` 只追加触发器、日报 4 格式下载、归档重置必须 **100% ALL PASS**！

## 二、核心实战升维（实现用户选定的 **方案 B：深度双向联动 + 警务实用小细节**）

### 1. 「⚡ 送入 #0X 专项引擎实测复算」真实本地闭环（`POST /api/alerts/{alert_id}/reverify`）
- 后端新增接口 `POST /api/alerts/{alert_id}/reverify`：
  - 根据告警的 `category` 定位对应的干净无文字模拟实景原图（`static/scenes_raw/01_crowd_surge.png` ~ `11_blue_coat_yellow_bag.png`，不带 OSD 边框，让深度学习模型直接看原汁原味的监控实景！）和对应的本机专项引擎端口（`:8001`–`:8009`）；
  - 使用**纯 `asyncio.open_connection('127.0.0.1', port)` 构造 multipart/form-data 或 GET 查询**（零 `httpx/urllib/requests/socket` import，100% 离线本机回环！）真实调用对应的在线专项引擎：
    - `#01` (`:8001`) → `POST /api/analyze`（multipart `file`）→ 返回真实 YOLO11n 切块检出人数、密度、预警等级、耗时 ms；
    - `#02` (`:8002`) → `POST /api/analyze`（multipart `image`）→ 返回真实 YOLOv8s 机动车/非机动车/行人数量、待复核风险数、耗时 ms；
    - `#03` (`:8003`) → `POST /api/analyze-photo`（multipart `file`）→ 返回真实 YOLOv8n-Pose 检出人数、低姿态倒地数、最大躯干倾角/宽高比、耗时 ms；
    - `#04` (`:8004`) → `POST /api/analyze-photo`（multipart `file`）→ 返回真实 YOLOv8n-Pose 人数、近距离接触对数、最大抬臂强度、耗时 ms；
    - `#05` (`:8005`) → `POST /api/analyze-photo`（multipart `file`）→ 返回真实 YOLO11n 总人数、白名单豁免数、最大聚集簇、耗时 ms；
    - `#06` (`:8006`) → `POST /api/detect`（multipart `file`）→ 返回真实 YOLOv8s / 手腕高光提示、置信度、放大倍率、耗时 ms；
    - `#07` (`:8007`) → `GET /api/real-demo` 或 `POST /api/search`（multipart 上传干净实景图，按 `:8007` 实际接口适配！）→ 返回真实跨镜非生物外观匹配镜头数、最高相似度、耗时 ms；
    - `#08` (`:8008`) → `GET /api/health` + `POST /api/analyze`（或读取时段开关状态，明确提示当前值班时段是否开启 + 实景研判结果，绝不越权开启未授权时段！）；
    - `#09` (`:8009`) → `GET /api/search?q=...`（用当前告警非生物描述关键词，如 `红衣 黄色` / `蓝色` 等）→ 返回真实命中候选抓拍数、最高置信度、耗时 ms；
  - 若目标专项引擎离线或超时（设定单次 `4.0s` 保护），优雅返回 `{"online": false, "summary": "专项引擎离线，请先启动对应端口"}`，绝不 500 崩溃；
  - **关键合规**：复算结果明确标注 `AI 专项引擎辅助复算 · 仅作参考，请值班员人工决定`，**绝不自动修改告警状态**！

### 2. 新增「📤 现场传入任意实景照片 · 多引擎协同快检」抽屉/弹窗（`POST /api/quick-inspect`）
- 响应用户需求：**「能够真实输入图片去得到公安局想要做出的项目的水平」**！
- 在顶部工具栏增加一枚简洁的 **`📷 实图协同快检`** 按钮（打开清爽弹窗，支持上传 / 拖拽 / `Ctrl+V` 粘贴任意一张真实街景照片，并选择要联动检测的专项引擎，如「大客流 `#01` + 车辆 `#02` + 倒地 `#03` + 冲突 `#04` + 聚集 `#05`」并发跑一遍，**毫秒级汇总真实离线 ONNX 多维研判卡片**，并可选择由值班员**人工一键创建一条新的待复核风险提示写入 `#10` 队列**！）：
  - 注意：新创建的告警 `id` 仅在人工点击「加入指挥舱待复核队列」时才写入 SQLite（不破坏默认启动 24 条断言，且重置演练会 cleanly 归档！）；
  - 全程 100% 本机离线，不落盘原始照片到外网，绝不做人脸识别。

### 3. 右侧人工复核栏的 4 个极实用警务微细节（紧凑清爽、零冗余！）
1. **「⚡ 调用 #0X 专项引擎实测复算」按钮 + 紧凑实测结果卡片**：
   - 点击后实时调用 `POST /api/alerts/{id}/reverify`，在右侧展示真实引擎名称（如 `YOLO11n ONNX · :8001`）、真实实测数据（如 `检出 71 人 · 460ms`）与 **`↘ 填入处置备注`** 一键按钮，省去手打记录；
2. **「高清原图 / AI 标注框」对比切换 + 放大查看**：放大弹窗支持看高清实景细节；
3. **快捷规范处置短语胶囊（3 枚，零违禁词！）**：例如 `现场核查属实，已派巡逻跟进`、`确认为游客街拍/正常通行（误报）`、`已到场疏导恢复通行`，值班员一点即填备注，极大幅提升演示流畅度；
4. **顶部快捷切换**：在总控台顶部增加轻量「`⊞ 总控门户 (:8000)`」返回入口（动态 `//${location.hostname}:8000/`），与 `#01–#09` 形成完整的十端闭环！

## 三、全量验证、重启与审图截图
1. 运行 `python -m py_compile app.py generate_mock_frames.py` 与 `python test_acceptance.py`（必须 **100% ALL PASS**，包括零 `http://`、零 `httpx/urllib/requests/socket`、24 条初始告警、SQLite 触发器、4 格式日报等全部红线！）；
2. 确认 `:8001–:8009` 均在线后，重启 `127.0.0.1:8010`，用 Python 测试脚本逐个调用 `POST /api/alerts/{id}/reverify` 验证全部 **9 类（#01–#09）真实回环复算均返回 `HTTP 200` + 真实引擎指标**；
3. 用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`，1440×900）实机验证：
   - 首页零 `pageerror`，点右侧 **`⚡ 调用 #01 专项引擎实测复算`** 得到真实 `71 人` 复算卡片并截图 `screenshots/10-noc-reverify-after.png`；
   - 同步截 `screenshots/10-noc-map.png`、`screenshots/10-noc-matrix.png`、`screenshots/10-noc-quick-inspect.png`（打开实图协同快检弹窗用真实实景图跑多引擎并发结果！）；
   - 将最新主图同步到 `g:\Workspace\SAGI大赛\交付截图总库\01_10_annotated.png` 并更新 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`！
