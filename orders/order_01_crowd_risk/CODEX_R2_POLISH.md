# Codex 6.3 Astra 第二轮精修工单：T01 `#01 大客流` (:8001) — 增加多组实景样本 + 补齐 T01 专项切换下拉 + 同步总库截图

当前 `#01` 已经非常好，但在全十端 Round-1 巡检中发现了 2 个极易锦上添花的细节，请你精准精修（**绝对不破坏原版 `test_acceptance.py` 任何一条静态扫描或基准断言！**）：
1. **顶部栏补齐 `T01 专项切换` 下拉框**：与 `#02/#03/#04/#06/#09` 完全对齐，方便导师在十个端口之间丝滑横跳（放在 `← #10 指挥舱` 左侧，包含 `#01`–`#10`，用 JS 动态设置 `location.protocol + '//' + location.hostname + ':' + port + '/'`，**源码严禁出现 `http://` 或 `https://` 或 `//` 静态属性！**）；
2. **扩充「模拟实景图 · YOLO11n 实测」到 3 组不同密度对比实景**（当前 `real_demos/` 只有 1 张晚高峰 71 人，底部缩略图栏略显单薄）：
   - 已有 `01_crowd_surge.png`（`巴公房子红砖广场 · 晚高峰 71 人`）；
   - 复制 `../order_10_police_board/static/scenes_raw/05_abnormal_gathering.png` 到 `real_demos/02_square_gathering.png`（`街头博物馆北广场 · 局部围聚`）；
   - 再用 Codex 内置 `image_gen`（严禁百炼！）生成 1 张 **`real_demos/03_festival_peak.png`**（`黎黄陂路步行街 · 节假日极高密度客流`，傍晚武汉汉口红砖历史步行街高机位航拍俯视、石板路全幅挤满密集游客人群、远景俯拍无正脸无文字，用于演示 YOLO11n 2×2 切块触发 **橙色/红色高危预警**！）；
   - 更新 `GET /api/real-demos` 返回这 3 组模拟实景（**绝不影响 `GET /api/samples` 的 6 组基准样本！**）。
3. 验收与同步：
   - 运行 `python -m py_compile app.py vision.py analytics_local.py`、`python test_acceptance.py`（100% PASS）、`python test_real_demo.py`；
   - 重启 `127.0.0.1:8001`，验证 3 张实景图均 < 1000ms 且零 `pageerror`；
   - 用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`，1440×900）重截 `screenshots/01-real-yolo-after.png`，并同步覆盖 `g:\Workspace\SAGI大赛\交付截图总库\01_01_annotated.png`（核对 SHA-256），更新 `ONE_PAGER.md`。
