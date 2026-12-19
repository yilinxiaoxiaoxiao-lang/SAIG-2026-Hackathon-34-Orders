# Codex 6.3 Astra 续做工单：完成 `#05 异常聚集滞留监测` (:8005) 前端实景模式脚本与实机截屏验收

上次任务因本地代理瞬断在写入 `index.html` 实景模式脚本前中断，目前 `app.py` 后端、`real_samples/real_gather.png` & `real_crowd.png`、以及 `test_acceptance.py`（5 组全通过 + 3600s 零误报）均已就绪！页面顶栏与骨架已写好，但实景模式 JS 逻辑尚未补齐（打开后停在“正在加载实景… / 连接中”）。

请直接：
1. 读取 `app.py` 与 `index.html`，确认实景接口（`/api/real-samples`、`/api/real-samples/{name}`、`/api/analyze-photo`）与动态接口（`/api/frame`、`/api/config`）；
2. 补齐 `index.html` 的完整 JS 交互并修复任何未绑定元素：
   - 右上角动态拼接 `#10` 指挥舱地址（`location.protocol + '//' + location.hostname + ':8010/'`，页面源码绝不出现 `http://` 或 `https://`），右上角状态正确显示 `● 本机在线` + 实时时钟；
   - 实景模式打开后自动拉取 `/api/real-samples` 渲染下方缩略图库并默认分析 `real_gather.png`（巴公房子/街区聚集实景），在画布上清晰呈现：实景大图 + 绿虚线「白名单豁免人」+ 青框「参与研判人」+ 红粗框「异常聚集簇 ≥ 6 人」+ 半透明黄色可框选「排队/表演白名单区」；
   - 支持「查看原图 / 框选白名单 / 上传照片 / 拖拽 / Ctrl+V 粘贴 / 复制聚集研判摘要」；
   - 切换到「▶ 连续动态广场模拟」时完整兼容原版所有播放、倍率、白名单、时段、折线图、AI 风险提示；
   - 保持合理轮询频率，避免无休止高频请求阻塞 `networkidle`。
3. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% PASS），验证 `POST /api/analyze-photo` 上传 `real_gather.png` 返回 `total_persons >= 8`；
4. 重启 `127.0.0.1:8005`，用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）确认零 `pageerror`、实景画面与聚类指标完整渲染，保存 `screenshots/05-real-yolo-after.png`（1440×900），同步更新 `ONE_PAGER.md`。
