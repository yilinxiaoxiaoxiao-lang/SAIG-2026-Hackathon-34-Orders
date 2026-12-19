# Codex 6.3 Astra 盲测驱动调优工单：T01 `#05 异常聚集滞留监测` (:8005) — 切块 YOLO11n 解决密集围观遮挡漏检！

在刚刚的 6 张独立盲测实景验真（`T01_现场实测图库/test_05_tour_group_gather.png`，16 位游客紧密围成一圈聚集）中，我们发现了一个典型的真实场景漏检问题：
- `#01 大客流` 使用 `detect_crowd_tiled(bgr, model="yolo11n.onnx")`（全图 + 2×2 重叠切块）在同一张图上检出了 **23 人**；
- `#05 异常聚集` 目前只调用了单帧无切块的 `detect_objects(bgr, model="yolo11n.onnx", conf=0.22, classes={0})`，在严重互相遮挡的紧密围观圈上只检出了 **5 人**（差 1 人未触发 `>= 6 人` 异常聚集提示！）。

请你做一次精准算法升级（**绝对不破坏 `test_acceptance.py` 5/5 + 3600s 零误报断言！**）：
1. 在 `app.py` 的 `POST /api/analyze-photo` 中，将单帧 `detect_objects(...)` 升级为 `t01_vision_core.detect_crowd_tiled(bgr, model="yolo11n.onnx", conf=0.20, iou=0.45)`（并在框体过滤后适当合并明显重叠的极高 IoU 伪重框，保证密集围观既高召回又干净不重框，单张耗时仍在 `~450ms < 600ms` 内！）；
2. 实测验证三张照片的效果：
   - 原内置 `real_samples/real_gather.png`（预期检出 ≥ 14 人、白名单豁免生效、最大聚集簇 ≥ 7 人触发异常聚集提示）；
   - 原内置 `real_samples/real_crowd.png`；
   - **独立盲测图 `g:\Workspace\SAGI大赛\T01_现场实测图库\test_05_tour_group_gather.png`**（升级后预期检出 **≥ 12 人**、**最大聚集簇 ≥ 10 人**，**精准触发异常聚集提示！**）；
   - 同时对照测试 `g:\Workspace\SAGI大赛\T01_现场实测图库\test_03_elder_fall_bench.png`（5 人分散站立/倒地，**确认最大聚集簇 < 6 人，绝不误报异常聚集！**）。
3. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（5/5 PASS），重启 `127.0.0.1:8005` 验证 `/api/health` HTTP 200；
4. 用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`，1440×900）刷新 `screenshots/05-real-yolo-after.png` 并同步至 `g:\Workspace\SAGI大赛\交付截图总库\01_05_annotated.png`，并更新 `ONE_PAGER.md` 记录切块召回提升实测。
