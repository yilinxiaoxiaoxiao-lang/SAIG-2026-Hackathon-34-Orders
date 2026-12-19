# Codex 6.3 Astra 第二轮精修工单：T01 `#10 指挥舱` (:8010) — 实图协同快检扩展至 #01–#06 + 演练 A/B/C 实景截图全套 + 移动端按钮不折行

Round-1 十端巡检中 `#10` 已实现 9/9 在线、9 路真实回环复算、五路实图快检与 0 溢出，但有 3 个高价值精修点可以让它真正达到「评委现场挑不出毛病」的交付水准：
1. **实图协同快检升级为 6 路并发（新增 `#06 道具/刀具` 勾选）+ 弹窗内支持一键「载入预设实景测试图」**：
   - 在 `POST /api/quick-inspect` 与弹窗中增加 `#06 刀具/道具`（`:8006`）选项，并发检查 `#01–#06` 共 6 路离线深度学习引擎；
   - 在实图快检弹窗图片区下方增加一行极简快捷测试胶囊（例如 `试试：广场晚高峰` / `试试：步行街电动车` / `试试：路口疑似倒地`），这样现场万一导师手里没现成照片，一点就能立刻把本地干净实景图喂给 6 大引擎现场并发出结果，也依然完整保留上传 / 拖拽 / `Ctrl+V` 粘贴任意真实照片！
2. **手机端（390px）工具栏按钮单行紧凑对齐**：
   - Round-1 390px 截图中 `📷 实图协同快检` 按钮文字换行成了两行（`实图协同快 / 检`），请调整窄屏 CSS（`white-space: nowrap; font-size: 12px; padding: 6px 8px`），让 390px 手机端工具栏干净利落、绝不折行！
3. **验证演练 A / B / C 实景路径与全套 5 张交付截图刷新**：
   - 保持 `test_acceptance.py` **100% ALL PASS**（严禁引入 `http://`、`https://`、`requests/httpx/urllib/socket`）；
   - 保持 `qa_hub.py` 全过（扩展覆盖 6 路实图并发快检）；
   - 重启 `127.0.0.1:8010`，用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）重截 `screenshots/10-noc-reverify-after.png`、`screenshots/10-noc-quick-inspect.png`、`screenshots/10-noc-drill-a.png`（点击演练 A 后展示街区脉冲路线 + 3 步联动实景）与 `screenshots/10-mobile-390.png`（确认无折行）；
   - 同步主图至 `g:\Workspace\SAGI大赛\交付截图总库\01_10_annotated.png`。
