# Codex 6.3 Astra 实战升维工单：T01《#05 异常聚集滞留监测》(:8005)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py`、`index.html`。

## 一、绝对红线（严禁破坏 `test_acceptance.py` 任何一条断言！）
1. 保持原有 `Rules`、`Monitor.step`、`/api/config`、`/api/frame`、队列白名单豁免、时段豁免、突增/滞留冷却防刷屏全部断言 **100% PASS**；
2. 严禁外部 CDN、严禁网络请求、严禁人脸识别、HTML 中严禁出现 `https://` 或 `http://`；
3. **排查并顺手修复 `:8005` 首屏加载慢/networkidle 卡顿问题**（确保首页 1 秒内迅速渲染且不在前端死循环高频阻塞网络请求导致 Playwright `networkidle` 超时——可以用合理的定时步进间隔或手动暂停控制，保证体验流畅！）。

## 二、核心能力升级（离线 YOLO11n 真实人群聚集簇聚类 + 白名单区域实测！）
1. **新增真实实景照片人群聚集分析端点 `POST /api/analyze-photo`**：
   - 调用 `t01_vision_core.detect_objects(bgr, model="yolo11n.onnx", conf=0.22, classes={0})`（高分辨率宽广场可切块或直接跑，耗时 < 500ms）；
   - 读取当前生效的 **`Rules` 队列/表演白名单矩形框（`rect`）和活动时段豁免开关**，把真实检出的行人自动分成：
     - **「白名单豁免人数」**（落在排队/表演白名单框内，标灰/绿虚线，不计入异常聚集！）；
     - **「参与研判人数」**，并基于归一化空间距离做连通聚类（DBSCAN/邻近图），找出最大聚集簇人数与聚集中心框，按规则给出「疑似异常聚集滞留提示」或「常规通行状态」；
   - 返回真实检测框列表、聚类簇边界框、豁免人数、参与研判人数、耗时 `ms` 与叠加了白名单区+聚集红框的高清预览图！
2. **准备 2 张高质感模拟实景演示图（存 `real_samples/`）**：
   - `real_gather.png`（复用 `orders/order_10_police_board/static/scenes_raw/05_abnormal_gathering.png`，刚刚实测 YOLO11n **74ms 检出 14 人**！）；
   - `real_crowd.png`（复用 `orders/order_10_police_board/static/scenes_raw/01_crowd_surge.png`）；
   - 提供 `GET /api/real-samples` 与 `GET /api/real-samples/{name}`。
3. **UI 与警务小细节打磨（对齐 T01 深海战术风格）**：
   - 顶部栏统一风格：盾牌标 + `#05 异常聚集滞留监测` + `YOLO11n 聚类 · 离线` 胶囊 + 合规红线声明 + **`← #10 指挥舱`**（JS 动态拼 `:8010`，不含 `http://`）；
   - 支持 **「📷 实景照片聚集研判（上传 / 拖拽 / Ctrl+V 粘贴 + 实时在实景图上框选排队白名单区域！）」** 与 **「▶ 连续动态广场模拟（突增/滞留/白名单对照）」** 两模式丝滑切换；
   - 贴心细节：一键 **「📋 复制聚集研判摘要」**，清理右下角之前截图里遮挡判定条件的任何浮层提示。

## 三、验收与重启
1. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% PASS）；
2. 额外测试 `POST /api/analyze-photo` 上传 `real_gather.png`，验证返回 `total_persons >= 8`、白名单过滤生效、耗时 < 600ms；
3. 重启 `127.0.0.1:8005`（验证 `/api/health` HTTP 200），Playwright 截 `screenshots/05-real-yolo-after.png`（1440×900，展示模拟实景 + YOLO11n 聚集簇高亮 + 白名单框选），更新 `ONE_PAGER.md`。
