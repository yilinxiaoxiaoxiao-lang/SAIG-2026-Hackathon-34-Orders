# Codex 6.3 Astra 文档同步工单：刷新 T01 `#01/#02/#04/#05/#06/#07/#08` 的 `DEMO_SCRIPT_5MIN.md` 与实战衔接

目前 `#03`、`#09`、`#10` 的 `DEMO_SCRIPT_5MIN.md` 已同步为最新实战版，但 `#01/#02/#04/#05/#06/#07/#08` 的 `DEMO_SCRIPT_5MIN.md` 还停留在昨天上午的初版（仍写着旧合成几何图，未写进新升级的 **离线 YOLO11n / YOLOv8s / YOLOv8n-Pose 17点骨架 / 模拟实景样本 / 上传拖拽 `Ctrl+V` 粘贴 / T01 专项切换 / 返回 `#10` 指挥舱**，也未提现场可从 `g:\Workspace\SAGI大赛\T01_现场实测图库\` 现场盲测拖图演示！）。

请你逐一读取并精准刷新以下 **7 份 `DEMO_SCRIPT_5MIN.md`**（仅改这 7 份 Markdown，**绝不改动任何 `.py` / `.html` 代码**！）：
1. `orders/order_01_crowd_risk/DEMO_SCRIPT_5MIN.md`
2. `orders/order_02_traffic_flow/DEMO_SCRIPT_5MIN.md`
3. `orders/order_04_fight_detect/DEMO_SCRIPT_5MIN.md`
4. `orders/order_05_gathering/DEMO_SCRIPT_5MIN.md`
5. `orders/order_06_knife_detect/DEMO_SCRIPT_5MIN.md`
6. `orders/order_07_cross_cam_trace/DEMO_SCRIPT_5MIN.md`
7. `orders/order_08_mask_package/DEMO_SCRIPT_5MIN.md`

### 编写与合规硬红线（每份 5 分钟路演脚本均须严格遵守！）
1. **数据必须与各自目录最新 `ONE_PAGER.md` 100% 实证一致**：先读每个订单的 `ONE_PAGER.md` 和现有 `DEMO_SCRIPT_5MIN.md`，只引用真实跑通的实测数据（绝不编造数字，严禁把合成基准 100% 召回夸大成真实监控准确率！）；
2. **用语红线**：每份都必须显著包含「AI 风险提示 · 仅供值班人员人工复核」「100% 本地离线 · 不做人脸识别与身份比对 · 不自动定性处置」；全仓库**绝对禁止出现违禁四字词** `\u5947\u88c5\u5f02\u670d`！
3. **实战 5 分钟节奏统一且接地气**：
   - `0:00–1:00` 开场亮出本地离线与合规红线 + 默认模拟实景图（实时 ONNX / 非生物视觉推理，毫秒级出结果）；
   - `1:00–2:30` 核心功能演练（如划区/禁行区/17点骨骼/白名单豁免/3×局部放大/4镜跨镜轨迹/时段授权豁免）；
   - `2:30–3:30` 现场拖入或 `Ctrl+V` 粘贴外部新图（可提示从 `T01_现场实测图库/` 现场盲测，证明绝非硬编码内置图！）；
   - `3:30–4:30` 人工复核闭环（确认/排除误报 + 复制规范复核摘要）+ 切换回原版标准基准样本展示误差/召回率/零误报；
   - `4:30–5:00` 顶部 `T01 专项切换` 与 `← #10 统一指挥舱` 十端联动收尾 + 2–3 条评委高频 Q&A（诚实交代验证边界）。
4. 全部改完后，请运行这 7 个订单的 `test_acceptance.py` 确认全部依然 **100% PASS**（因为部分脚本会扫描 `DEMO_SCRIPT_5MIN.md` 的合规词与违禁词！）。
