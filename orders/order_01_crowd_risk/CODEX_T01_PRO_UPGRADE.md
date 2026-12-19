# Codex 6.3 Astra 实战升维工单：T01《#01 大客流风险识别与预警》(:8001)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`vision.py`、`app.py` 及前端文件。

## 一、绝对红线（严禁触碰 `test_acceptance.py` 任何一条断言！）
1. **静态扫描零违禁**：`app.py` / `vision.py` / `analytics_local.py` 严禁 `import` 任何网络库（`requests/urllib/httpx/aiohttp/http/socket`），严禁出现 `http://`、`https://`、`FaceDetector`、`FaceRecognizer`、`CascadeClassifier`；前端静态文件中所有 `fetch(...)` 若有静态检查限制（`test_acceptance.py` 检查 `dest.startswith("'/api/'")`！请务必核实其正则！），**绝不可破坏 `fetch('/api/...')` 静态检查！** 如需“返回 `#10` 统一指挥舱”按钮，用普通 `<a>` 链接并在 JS 里用 `location.protocol + '//' + location.hostname + ':8010/'` 设置 `.href`（不含字面 `http://` 和 `//`）；如需向 `#10` 上报事件，不要在 JS 里对外部 URL 直接 `fetch`，而是提供「📋 复制警情复核摘要」+「↗ 打开 #10 统一指挥舱（带 `#ingest` 或 localStorage/URL 传参）」或用动态链接跳转，确保 `test_acceptance.py` 的每一条静态扫描 **100% PASS**！
2. **保留原有 6 张内置标准样本 100% 精度与速度**：`test_acceptance.py` 中 `18/45/82/135` 真值误差 ≤ 10%、坐标定位 ≥ 90%、耗时 ≤ 1000ms、热力图 PNG RGBA 格式、6 个样本列表长度等断言必须 100% 保持通过！

## 二、核心能力升级（真正能对真实街景/监控上传图做深度学习检测！）
1. **接入离线 ONNX 深度学习模型 (`shared/t01_vision_core.py` -> `detect_crowd_tiled`, `yolo11n.onnx`)**：
   - 在 `vision.py` 中：对于原有的合成样本图（可用图像特征/背景色板或 `detect_people` 双路融合判断：当传统模板/合成检测器命中合成小人特征且非高纹理真实摄影图时走原合成精确算法；当用户上传**真实街景照片 / 模拟实景图**时自动路由至 **`t01_vision_core.detect_crowd_tiled(bgr, model="yolo11n.onnx")`** 真实 2×2 切块 YOLO11n 离线推理，实测在 `1664×936` 密集广场实景图上 **~460ms 检出 75 人**，单张 < 1 秒！）。
   - 同时把 `orders/order_10_police_board/static/scenes_raw/01_crowd_surge.png` 复制（或生成 2 张不同密集度的实景图）到本目录 `real_demos/`（独立目录，**严禁影响原有 `GET /api/samples` 的 6 个基准样本数量！**），新增专用接口：
     - `GET /api/real-demos`：列出本机离线模拟实景演示图（如 `巴公房子红砖广场·晚高峰实景`、`黎黄陂路步行街·节假日实景`）；
     - `GET /api/real-demos/{key}/image`：返回对应实景 PNG；
     - 在 `/api/analyze` 返回结果中保持原有全部字段完整不变，仅可按需兼容增加引擎说明（或经前端识别模式显示 `YOLO11n ONNX 离线实时引擎 · <500ms`），确保 `test_acceptance.py` 不因字段校验报错！
2. **UI 与警务贴心小细节打磨（保留本页优秀深海警务蓝视觉，做减法与提质）**：
   - **顶部导航增强**：右上角增加清晰的 **`← #10 指挥舱`** 按钮（动态跳转 `:8010`）+ **`引擎：YOLO11n ONNX 离线`** 状态胶囊；
   - **底部样本栏新增「📷 模拟实景图（YOLO11n 实测）」切换标签**：默认打开即可一键体验「巴公房子晚高峰实景 75 人实时热力图 + 真实人数点位框选 + 10 分钟趋势预测」，也可一键切回「6 组标准基准图」做误差对比；
   - **贴心小细节 1：剪贴板 `Ctrl+V` 直接粘贴任意街景截图 / 拖拽文件到画布即刻研判**，画布下方显示极简提示 `支持拖入真实照片或 Ctrl+V 粘贴截图离线研判`；
   - **贴心小细节 2：原图 / 热力图 / 目标点位 / 隐私顶栏虚化 轻量切换**；
   - **贴心小细节 3：复核记录弹窗新增「📋 一键复制规范警情摘要」**，并支持点击「↗ 携带摘要前往 #10 指挥舱」。

## 三、验收与重启
1. 运行 `python -m py_compile app.py vision.py analytics_local.py`；
2. 运行 `python test_acceptance.py`，确保 **100% ALL PASS**；
3. 额外跑一条真实实景图端到端校验：用 `TestClient` 把 `orders/order_10_police_board/static/scenes_raw/01_crowd_surge.png` 通过 `POST /api/analyze` 上传，验证 `count >= 35`、`elapsed_ms <= 1000`、热力图 PNG 有效；
4. 重启 `127.0.0.1:8001` 服务（验证 `GET /api/health` HTTP 200），用 Playwright 截取 `screenshots/01-real-yolo-after.png`（展示巴公房子晚高峰模拟实景 + YOLO11n 热力图叠加，1440×900），同步更新 `ONE_PAGER.md`（写明新增 YOLO11n 离线 ONNX 2×2 切块引擎与实测指标）。
