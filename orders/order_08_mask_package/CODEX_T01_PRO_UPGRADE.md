# Codex 6.3 Astra 实战升维工单：T01《#08 特殊装束与遮面提示》(:8008)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py`、`vision.py`、`index.html`。

## 一、绝对红线（严禁破坏 `test_acceptance.py` 任何一条断言！）
1. **用语绝对红线**：全仓库任何文本、代码、JSON、文档中**绝对禁止出现违禁四字词** `\u5947\u88c5\u5f02\u670d`，统一使用「特殊装束与遮面提示」；
2. **默认关闭 & 时段授权红线**：服务默认 `enabled=False, active=False`，未开启时调用分析必须返回 `{'status':'inactive','reasons':[]}`；开启后仅在设定值班时段内生效，汉服 / cosplay / 普通帽子 / 普通口罩 / 经过不停留 / 地面静置大件等排除情形零误报！
3. HTML 中严禁出现 `http://` 或 `https://`，保持原 `test_acceptance.py` 全部单元测试 100% PASS！

## 二、核心能力升级（离线 YOLOv8s 真实人体+大件行李/背包携行 + 头部遮挡实景研判！）
1. **升级 `vision.py` 与新增真实实景照片分析能力**：
   - 保持原 12 组合成动态片段（`hood`、`large_bag`、`mask`、`hanfu`、`cosplay` 等）全部 100% PASS；
   - 当值班员在开启时段内上传**真实静态图 / 多帧实景图**（`is_realistic_photo(bgr)` 为 True）时，接入 `shared/t01_vision_core.detect_objects(bgr, model="yolov8s.onnx", conf=0.22, classes={0, 24, 26, 28})`：
     - 检出真实行人 (`person`) 与随身大件 (`suitcase / backpack / handbag`)，测算「大件相对人体高度比（`obj_h / person_h`）」以及是否与行人空间紧邻伴随移动（排除无人静置行李与普通随身小包）；
     - 结合行人头部区域的暗色/单色包覆比例与帽檐形态特征给出客观的「全脸遮挡风险提示 / 疑似大件携行提示」，若勾选「属于排除情形（汉服/cosplay/常规遮阳）」则立即跳过并记录豁免！
2. **内置 2 张模拟实景演示样本（放 `real_samples/`）**：
   - `real_attire.png`（复用 `orders/order_10_police_board/static/scenes_raw/08_special_attire_mask.png`，宽檐帽+披风街拍对照，演示开启时段内可人工勾选「街拍/遮阳排除」）；
   - `real_luggage.png`（复用 `orders/order_10_police_board/static/scenes_raw/10_left_luggage.png`，路边明黄色拉杆行李箱对照，演示「地面静置大件 vs 随身大件携行」精准区分！）；
   - 提供 `GET /api/real-samples` 与 `GET /api/real-samples/{name}`。
3. **UI 与警务小细节打磨（对齐 T01 深海战术风格）**：
   - 顶部栏统一风格：盾牌标 + `#08 特殊装束与遮面复核台` + `YOLOv8s + 规则豁免 · 离线` + 合规红线声明 + **`← #10 指挥舱`**（JS 动态拼 `:8010`，不含 `http://`）；
   - 一键快捷演示按钮 **「⚡ 一键开启当前 1 小时演示时段」**（方便现场导师验收，但默认启动仍严格保持关闭！），并支持 **上传 / 拖拽 / `Ctrl+V` 粘贴真实照片** + 展示两张模拟实景样本对照 + **「📋 复制复核豁免摘要」**。

## 三、验收与重启
1. 运行 `python -m py_compile app.py vision.py` 与 `python test_acceptance.py`（100% PASS）；
2. 重启 `127.0.0.1:8008`（验证 `/api/health` HTTP 200 且默认 `enabled=false`），Playwright 截 `screenshots/08-real-after.png`（1440×900，展示模拟实景 + 人工复核与排除豁免对照），更新 `ONE_PAGER.md`。
