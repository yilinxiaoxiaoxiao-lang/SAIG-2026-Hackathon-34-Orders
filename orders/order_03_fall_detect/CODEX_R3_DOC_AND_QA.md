# Codex 6.3 Astra 第三轮精修工单：T01 `#03 晕倒/跌倒风险监测` (:8003) — 刷新 ONE_PAGER.md & DEMO_SCRIPT_5MIN.md + 实景样本对照复核闭环完善

Round-1 / Round-2 巡检中 `#03` 的 17 点人体骨架实景界面与检测（92ms–176ms，100% 召回 0 误报）非常亮眼，但发现两个收尾缺口：
1. **`ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md` 仍停留在昨天中午的旧版**（未写入新接入的 `YOLOv8n-Pose 17 点人体骨架离线 ONNX`、`POST /api/analyze-photo`、`real_samples/real_fall.png` & `real_walk.png`、上传/拖拽/`Ctrl+V` 粘贴、`加入人工复核` 闭环与 `T01 专项切换` + `← #10 指挥舱`）；
2. **补齐一处前端贴心小细节**：确认点击 `加入人工复核` 后下方「AI 风险提示与人工复核」列表立即刷新且能完成「确认需救助 / 排除误报」闭环 + 核对 `复制救助联动摘要` 可用，且确保 `03-real-pose-after.png` 同步至 `g:\Workspace\SAGI大赛\交付截图总库\01_03_annotated.png`（同时检查 `app.py` 与 `index.html` 在 390px 移动端下无横向溢出）。

请直接：
1. 读取 `app.py`、`index.html`、`ONE_PAGER.md`、`DEMO_SCRIPT_5MIN.md`；
2. 如有小瑕疵直接修复，并彻底更新 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`（写清真实实测指标、17 点骨架非生物原理与合规边界）；
3. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% PASS，绝不改断言），重启 `127.0.0.1:8003`；
4. 用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）验证 1440×900 与 390×844 均零 `pageerror`、零溢出，验证「实景骨架分析 → 加入人工复核 → 复制摘要」全闭环（测试用临时库或清理测试记录不污染正式展示库），刷新 `screenshots/03-real-pose-after.png` 并同步覆盖 `g:\Workspace\SAGI大赛\交付截图总库\01_03_annotated.png`（核对 SHA-256）。
