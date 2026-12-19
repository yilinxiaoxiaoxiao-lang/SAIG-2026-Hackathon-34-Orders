# Codex 6.3 Astra 第二轮精修工单：补齐 `#08 特殊装束与遮面` 顶部 `T01 专项切换` 下拉框并全量复测

Round-1 十端巡检发现 `#08` 顶栏尚缺 `T01 专项切换` 下拉框（`#02/#03/#04/#06/#09` 已配齐）。请在**100% 严守 `test_acceptance.py` 红线（默认关闭 `enabled=False`、零 `http://`/`https://`、零违禁词 `\u5947\u88c5\u5f02\u670d`）**的前提下补齐：
- 在 `index.html` 顶栏 `← #10 指挥舱` 左侧加入紧凑的 `T01 专项切换` 下拉框（`#01`–`#10`，JS 动态拼 `location.protocol + '//' + location.hostname + ':' + port + '/'`）；
- 运行 `python test_acceptance.py`（5/5 PASS）与 `python test_real.py`（3/3 PASS），重启 `127.0.0.1:8008` 验证 `/api/health` 返回 HTTP 200 且默认 `enabled=false`；
- 用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）重截 `screenshots/08-real-after.png` 并同步覆盖 `g:\Workspace\SAGI大赛\交付截图总库\01_08_annotated.png`（截完后保持服务端恢复默认关闭状态！）。
