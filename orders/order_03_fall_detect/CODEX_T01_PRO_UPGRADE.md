# Codex 6.3 Astra 实战升维工单：T01《#03 晕倒/跌倒倒地风险监测》(:8003)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py`、`index.html`。

## 一、绝对红线（严禁破坏 `test_acceptance.py` 任何一条断言！）
1. 保持原有 36 组序列样本、召回 ≥ 90%、误报 ≤ 5%、响应延迟 ≤ 15s、单帧耗时 < 200ms、阈值防抖/中断/去重、SQLite 持久化复核记录全部 **100% PASS**！
2. 严禁外部 CDN、严禁网络请求、严禁人脸识别、页面源码绝不出现 `http://` 或 `https://`。

## 二、核心能力升级（接入真实离线 17 点人体骨架模型 `yolov8n-pose.onnx`！）
1. **真实图片 / 模拟实景单图与序列姿态研判（基于 `shared/t01_vision_core.detect_poses`）**：
   - 我们刚刚已经实测过：`yolov8n-pose.onnx` 在 `orders/order_10_police_board/static/scenes_raw/03_fall_down.png` 上 **92.9ms 检出 5 人并精准判定 `low_posture=1`（倒地蓝衣行人）**，而且完全不涉及人脸识别（仅输出 17 节点骨架几何角度与宽高比）！
   - 保留原有合成序列检测路径（`step()` 在原有 36 组合成样本上毫秒级零漂移通过）；
   - 新增真实图片离线姿态分析端点 **`POST /api/analyze-photo`**（接收上传的真实街景/室内单张或多张图片，调用 `t01_vision_core.detect_poses(bgr)`，返回每个目标的 17 点骨架坐标、躯干倾角 `torso_angle_deg`、宽高比 `aspect_wh`、是否低姿态倒地风险 `low_posture`、耗时 `ms`，以及在图片上绘制了青色/红色 17 点骨架连线与边界框的标注预览图 base64，**同时可选择一键写入人工复核记录表进入处置闭环！**）；
   - 准备 2 张离线模拟实景演示图放到 `real_samples/`：
     - `real_fall.png`（复用 `orders/order_10_police_board/static/scenes_raw/03_fall_down.png`）；
     - `real_walk.png`（复用 `orders/order_10_police_board/static/scenes_raw/05_abnormal_gathering.png` 或用 Codex 内置 `image_gen` 生成 1 张「汉口历史街区路口行人正常站立步行与弯腰系鞋带对比俯拍实景图，无正脸无文字」作为负样本对照，演示绝不误报！）；
   - 提供 `GET /api/real-samples` 与 `GET /api/real-samples/{name}`。
2. **UI 与警务贴心小细节升级（对齐 T01 统一风格）**：
   - 顶部栏统一风格：盾牌标 + `#03 晕倒/跌倒风险监测` + `YOLOv8n-Pose 17点骨架 · 离线` 胶囊 + 合规红线声明 + **`← #10 指挥舱`** 快捷返回；
   - 主监测区支持清晰的两模式切换（无冗余按钮！）：
     - **`📷 实景上传 & 17点骨架实测`（默认高亮展示实景倒地检测或一键切入）**：支持 **上传任意真实照片 / 拖拽 / `Ctrl+V` 粘贴截图** + 内置「路口疑似倒地实景」「正常行走对照实景」一键实测，画布直观叠加 17 点骨骼连线、躯干倾角读数（如 `72.4°`）、姿态宽高比与推理耗时；
     - **`▶ 连续帧序列防抖演示（36组基准）`**：完整保留原 16s 连续帧播放、持续时间阈值调节（默认 10s 防短暂弯腰误报）与自动抓拍；
   - 下方「AI 风险提示与人工复核」列表保留一键「确认需救助」「排除误报」+ **「📋 复制救助联动摘要（含点位/时间/姿态指标）」**。

## 三、验收与重启
1. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% ALL PASS！）；
2. 额外测试 `POST /api/analyze-photo` 上传 `real_fall.png`，验证返回 `low_posture_count >= 1`、`poses >= 1`、`elapsed_ms < 500`；
3. 重启 `127.0.0.1:8003` 服务（验证 `/api/health` HTTP 200），Playwright 截 `screenshots/03-real-pose-after.png`（1440×900，展示路口倒地实景 + 17 点骨架连线与倒地风险红框），更新 `ONE_PAGER.md`。
