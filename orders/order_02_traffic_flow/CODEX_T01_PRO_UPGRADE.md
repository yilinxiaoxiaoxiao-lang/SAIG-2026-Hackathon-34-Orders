# Codex 6.3 Astra 实战升维工单：T01《#02 车辆穿行步行区识别与研判》(:8002)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py` 及前端文件。

## 一、绝对红线（严禁破坏 `test_acceptance.py` 任何一条断言！）
1. **严格核对响应 Schema**：`test_acceptance.py` 断言 `set(result) == {'points','objects','counts','ms'}` 且每个 object 严格 `set(o) == {'kind','box','center','reasons','speed','nearby'}`！**绝对不要往 `/api/analyze` 的返回顶层或 object 里随意加多余字段！**
2. **严格核对 `data/` 目录**：`test_acceptance.py` 断言 `{p.name for p in app.DATA.iterdir()} == {'zone.json','reviews.json'}`！**严禁往 `data/` 写入其他文件！**
3. **严格核对离线与无链接红线**：`assert 'https://' not in page and 'http://' not in page`、`socket.socket.connect` 被 patch 拦截！返回 `#10` 指挥舱的链接必须用 JS 动态拼 `location.protocol + '//' + location.hostname + ':8010/'`，页面源码绝不出现 `http://` 或 `https://`！
4. **保持原有 10 组合成样本 IoU ≥ 0.90、事件命中 ≥ 90%、误报 0、单帧 ≤ 1s 全部 PASS！**

## 二、核心能力升级（离线 YOLOv8s/YOLO11n 真车/真非机动车/真行人检测 + 实景演练）
1. **双引擎无缝切换（零改 Schema！）**：
   - 在 `app.py` 的 `detect(im)` 中：先判断是否为真实/模拟实景照片（利用 `t01_vision_core.is_realistic_photo(bgr)`，且确认不会误判 `sample_images/` 下原有 10 组合成俯视图——刚才已实测 `sample_images/01..03.jpg` 全部 `realistic=False`，而 `scenes_raw/*.png` 全部 `realistic=True`！可再加 `min_dim` 或色板双保险确认原有 10 组 100% 走原精确规则）。
   - 对真实上传照片 / 模拟实景抓拍图：调用 `t01_vision_core.detect_objects(bgr, model="yolov8s.onnx", conf=0.22, classes={0, 1, 2, 3, 5, 7})`：
     - `class_id == 0` → `kind = '行人'`
     - `class_id in (1, 3)`（bicycle / motorcycle）→ `kind = '非机动车'`
     - `class_id in (2, 5, 7)`（car / bus / truck）→ `kind = '机动车'`
     - 自动复用原有禁行区多边形判定、附近行人密度 (`nearby`)、双帧匹配估速 (`speed`) 与风险原因 (`车辆进入禁行区` / `密集人车交汇` / `高速穿行风险`)，**单帧实测 ~250ms，直接能识别导师现场上传的任意真实街景电动车/汽车/行人！**
2. **内置 2 组高质感模拟实景街景演示（存在 `real_samples/`，不污染 `sample_images/` 和 `data/`）**：
   - 复用 `orders/order_10_police_board/static/scenes_raw/02_vehicle_intrusion.png` 并用 Codex 内置 `image_gen`（严禁百炼！）再生成 1 张「汉口黎黄陂路步行街白天/黄昏：汽车与电动车闯入红砖步行区、远景行人俯拍无正脸无文字」的高清模拟实景图（保存为 `real_samples/real_02.png`，连同复制的 `real_samples/real_01.png`）；
   - 提供 `GET /api/real-samples/{name}` 读取实景图，前端下拉框增加「📷 实景演示 · 黎黄陂路电动车」「📷 实景演示 · 红砖街区人车交汇」选项，并且支持 **「📤 上传真实街景图片（支持单帧或双帧估速）+ 拖拽/Ctrl+V 粘贴即测」**！
3. **UI 与警务细节全面升级（对齐 T01 深海战术风格）**：
   - 顶部栏对齐 T01 统一规范：盾牌标 + `#02 车辆穿行步行区研判` + 引擎状态胶囊 `YOLOv8s ONNX · 离线` + 合规红线声明 + **`← #10 指挥舱`** 快捷返回；
   - 画布增加 **「原图 / 标注框 / 禁行区半透明高亮」** 清晰视觉层次，点击右侧任意 AI 风险提示卡片可高亮画布对应目标并显示局部放大；
   - 右侧支持 **「📋 复制复核摘要」** 与 **「确认风险 / 排除误报」持久化计数**，保留简洁无冗余布局。

## 三、验收与重启
1. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% ALL PASS！）；
2. 额外测试把 `real_samples/real_01.png` 与 `real_samples/real_02.png` POST 到 `/api/analyze`，确认检出真实 `非机动车`/`机动车`/`行人` 且耗时 < 1000ms；
3. 重启 `127.0.0.1:8002` 服务（验证 `/api/health` HTTP 200），Playwright 截 `screenshots/02-real-yolo-after.png`（1440×900，展示模拟实景图 + 真实 YOLOv8s 检测框与禁行区风险提示），更新 `ONE_PAGER.md`。
