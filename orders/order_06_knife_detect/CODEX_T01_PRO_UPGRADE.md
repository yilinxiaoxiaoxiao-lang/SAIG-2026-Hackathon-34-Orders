# Codex 6.3 Astra 实战升维工单：T01《#06 疑似道具/刀具携带提示与复核》(:8006)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py` 及前端文件。

## 一、绝对红线（严禁破坏 `test_acceptance.py` 任何一条断言！）
1. **严格核对 `/api/detect` 响应 Schema**：
   - `assert set(payload) == {"hint","width","height","elapsed_ms"}`
   - 当 `hint` 非空时，`assert set(hint) == {"id","bbox","features","confidence","zoom","crop"}`
   - `assert crop.shape[0] >= 2*h and crop.shape[1] >= 2*w and hint["zoom"] >= 2`
   - **绝对不能修改 `/api/detect` 的返回键集合！**
2. **严格核对内置 20 张标准样本**：`sample_images/` 下 20 张 `.jpg` 保持 `tp >= 9`、`fp == 0`、单帧 `<= 1s`、IoU `>= 0.5`、`reviews.sqlite3` 表结构 `["id","status","updated"]`、CSP `default-src 'self'`、无 `http://` / `https://`、零网络请求全部 **100% PASS**！

## 二、核心能力升级（离线 YOLOv8s 真实刀具/剪刀/长条手持物检测 + 3× 局部放大复核！）
1. **双引擎无缝融合（零改 Schema！）**：
   - 在 `detect(image)` 中：先判断是否为真实/模拟实景摄影图（利用 `t01_vision_core.is_realistic_photo(bgr)`，刚才实测原有 `sample_images/scene_01..20.jpg` 的 `uniq <= 105`，全部 `realistic=False` 稳走原精确规则保证 `tp>=9, fp=0`！）。
   - 当导师上传**真实街景/物品照片**或测试内置**模拟实景样本**（`realistic=True`）时，自动启用 **「YOLOv8s ONNX 离线检测 (`knife=43, scissors=76, baseball bat=34`) + 金属高光狭长手持物视觉补检（定位行人手部附近细长反光物，如摄影支架/长伞/长刀供人工甄别）」** 双重离线研判：
     - 若 YOLOv8s 直接命中 `knife / scissors / baseball bat`，以 YOLO 真实边界框与置信度构造标准 `hint` 并切出 **≥ 2.5× 高清局部放大图 `crop`**；
     - 若未命中明显刀具但检出「行人手持高反光狭长物体」（如 `06_prop_blade.png` 中手提反光金属长杆），精准定位该长条区域，给出低-中置信度提示（`features` 客观注明长宽比/反光特征，提醒值班员人工放大排除摄影三脚架/雨伞！），绝不漏报也不乱定性！
2. **内置 2 张模拟实景演示样本（放 `real_samples/`，绝不污染 `sample_images/`！）**：
   - `real_prop.png`（复用 `orders/order_10_police_board/static/scenes_raw/06_prop_blade.png`）；
   - `real_kitchen_knife.png`（用 Codex 内置 `image_gen` 生成 1 张「深色桌面/街角视角下常见易混淆物品：一把不锈钢水果刀与一把折叠雨伞/自拍杆的俯拍静物模拟实景图，无文字无水印、无血腥」或「高角度俯拍街角路人手持折叠雨伞对照图」，方便现场对比真提示与误报排除！）；
   - 提供 `GET /api/real-samples` 与 `GET /api/real-samples/{name}`。
3. **UI 与警务小细节升级（对齐 T01 深海战术风格）**：
   - 顶部栏统一风格：盾牌标 + `#06 疑似道具/刀具智能复核` + `YOLOv8s + 几何高光双检 · 离线` 胶囊 + 合规红线声明 + **`← #10 指挥舱`**（JS 动态拼 `:8010`，不含 `http://`）；
   - 支持 **「📷 模拟实景样本」一键切换 + 「📤 拖入/Ctrl+V 粘贴任意实拍图」**，右侧保留震撼的 **3× 局部放大复核窗** + 特征读数 +「确认提示 / 排除为日常用品（雨伞/支架）」+ **「📋 复制复核摘要」**。

## 三、验收与重启
1. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% PASS）；
2. 额外测试 `POST /api/detect` 上传 `real_samples/real_prop.png`，验证返回合规 `hint` + 2× 以上放大 `crop` + 耗时 < 1000ms；
3. 重启 `127.0.0.1:8006`（验证 `/api/health` HTTP 200），Playwright 截 `screenshots/06-real-yolo-after.png`（1440×900，展示模拟实景 + 3× 局部放大复核窗），更新 `ONE_PAGER.md`。
