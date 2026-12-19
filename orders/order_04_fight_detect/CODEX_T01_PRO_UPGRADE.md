# Codex 6.3 Astra 实战升维工单：T01《#04 肢体冲突异常识别与复核》(:8004)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py`、`index.html`。

## 一、绝对红线（严禁破坏 `test_acceptance.py` 任何一条断言！）
1. 保持原版 `/api/demo/{kind}`、`/api/analyze`（11 帧以上序列、非 11 帧返 422、坏图返 422、前后 5 帧共 11 帧 JPEG timeline `/9j/`、召回 ≥ 90%、误报 ≤ 5%、单帧 ≤ 1000ms）全部 **100% PASS**；
2. 严禁外部 CDN、严禁网络请求、严禁人脸识别、HTML 中严禁出现 `https://` 或 `http://`。

## 二、核心能力升级（离线 `yolov8n-pose.onnx` 真实多人肢体接触/挥臂姿态研判！）
1. **新增真实单图/实景肢体交互研判端点 `POST /api/analyze-photo`**（同时不影响原 `/api/analyze` 序列端点！）：
   - 当值班员上传任意真实街景抓拍图（或点击内置模拟实景图）时，调用 `t01_vision_core.detect_poses(bgr, conf=0.22)`：
     - 检出所有行人的 17 点人体骨架（绝不触碰人脸身份）；
     - 计算任意两人之间的**近距离躯干接触度（边界框 IoU / 质心相对距离）**与**上肢抬举/挥臂幅度（手腕-肩部夹角、双臂伸展度）**；
     - 给出客观可读的「AI 肢体交互提示」（如 `疑似近距离肢体拉扯/挥臂` vs `正常通行/远距站立`）、接触对数、最大抬臂强度、耗时 `ms`，并返回叠加了 17 点彩色骨骼与接触红/橙高亮框的标注预览图（base64 JPEG）；
     - 同时支持本地持久化人工复核决策（`POST /api/photo-review` 写入本地 SQLite 或 JSON，留存「需进一步核查 / 正常互动排除」记录）。
2. **准备 2 组高质感模拟实景演示图（存 `real_samples/`，不污染 `samples/`）**：
   - `real_conflict.png`（复用 `orders/order_10_police_board/static/scenes_raw/04_physical_conflict.png`，刚刚已验证 `yolov8n-pose` 86ms 检出 10 人骨架！）；
   - `real_normal.png`（复用 `orders/order_10_police_board/static/scenes_raw/05_abnormal_gathering.png`，正常围观/站立对照）。
   - 提供 `GET /api/real-samples` 与 `GET /api/real-samples/{name}`。
3. **UI 与警务小细节打磨（对齐 T01 深海战术风格）**：
   - 顶部栏统一风格：盾牌标 + `#04 肢体冲突复核台` + `YOLOv8n-Pose 骨骼互动 · 离线` 胶囊 + 合规红线声明 + **`← #10 指挥舱`**（动态 JS 拼 `:8010`，不含 `http://`）；
   - 主工作区清晰支持 **「📷 实景单图骨骼研判（支持上传 / 拖拽 / Ctrl+V 粘贴）」** 与 **「▶ 连续帧冲突序列回放（含 6 组正负对照 + 前后 5 帧时间轴）」** 无缝切换；
   - 贴心细节：一键 **「📋 复制复核摘要」**、一键切换 **「原图 / 骨骼标注图」**、键盘 `←` `→` 逐帧回看保留。

## 三、验收与重启
1. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% PASS）；
2. 额外测试 `POST /api/analyze-photo` 上传 `real_conflict.png`，验证返回 `poses_count >= 2`、有标注图、耗时 < 500ms；
3. 重启 `127.0.0.1:8004`（验证 `/api/health` HTTP 200），Playwright 截 `screenshots/04-real-pose-after.png`（1440×900，展示模拟实景 + 17 点骨骼交互高亮），更新 `ONE_PAGER.md`。
