# Codex 6.3 Astra 终极精修工单：T01 `#10 统一预警看板` (:8010) 交班日报弹窗可视化升级

我们在 50 张交付截图总检中发现：`#10` 其余 4 张图都非常出色，唯独第 4 张 `04_10_annotated.png`（点击「↓ 交班日报」弹出的弹窗）目前是纯 `<pre>` 展示裸 Markdown 文本（`## 分类统计`、`— | —`），视觉质感明显逊色于主看板。

请你用最小、最优雅、零风险的纯前端改动（不改动任何后端 API 契约、不破坏任何 `test_acceptance.py` 静态/动态断言、严禁引入外部 CDN 或违禁词 `\u5947\u88c5\u5f02\u670d`），把 `#report` 弹窗升级为 **警务指挥室级可视化交班日报**：

### 具体要求
1. 修改 `static/app.js` 的 `$('#report').onclick`：
   - 并行拉取 `api('report/daily?format=json')` 与 `api('report/daily?format=markdown')`（保留 `md` 供「复制 Markdown」和「Markdown 原文」视图使用）；
   - 弹窗添加 `.report` 类（宽度 `min(920px, 95vw)`），并在 `modal.addEventListener('close', ...)` 中清除 `'report'` 类；
   - 顶部工具条保留全部现有操作：`复制 Markdown`、`导出 .json / .md / .html / .txt`，右侧增加紧凑切换按钮组 **`可视化看板`（默认激活） / `Markdown 原文`**；
   - **默认「可视化看板」视图**展示：
     - 日期标题（如 `2026-12-19 江岸区街区值班交班日报`）+ 紧凑合规声明胶囊（直接使用 `data.notice`，经 `safe()` 转义）；
     - **6 格 KPI 卡片条**：提示总数、待复核、已确认、标注误报、已处置闭环、闭环率（带 `data.kpi.closure_rate + '%'`，清晰对齐与状态色标）；
     - **双栏核心统计区**（宽屏 2 列，移动端 `<800px` 自动单列）：
       - 左栏 **「九类专项提示分布」**：遍历 `Object.entries(data.categories)`，每行展示类别名、青蓝色渐变横向比例条（相对最大值或总数）、右侧数字对齐；
       - 右栏 **「复核状态分布」**（4 行带颜色小圆点 + 数量 + `data.percent` 百分比迷你进度条）+ **「高发点位 Top 5」**（带 `#1 ~ #5` 序号徽章、点位名称、提示数量）；
     - **底部「本班次人工复核留痕」**：若 `data.audit_logs.length > 0`，展示紧凑记录列表（时间、操作人、状态变更、备注）；若为 0，展示克制提示「当前班次暂无人工复核记录 · 提交复核后将自动计入闭环与日报」。
   - **「Markdown 原文」视图**：点击切换按钮显示原本 `<pre>`（带深色代码块圆角边框，清晰可读）。
2. 修改 `static/styles.css` 添加 `.report` 弹窗的紧凑样式（深海警务蓝 `#0b1a2d` 卡片、细边 `#23415c`、无滚动溢出、390px 手机端不爆屏），并在 `static/index.html` 中把 `styles.css?v=hub4` 和 `app.js?v=hub4` 升级为 `?v=hub5`。
3. 完整验证与截图同步：
   - 运行 `python test_acceptance.py`（必须 100% PASS，含全部静态红线扫描！）；
   - 运行 `python qa_hub.py`（如存在）或用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`）针对已运行的 `http://127.0.0.1:8010/` 验证：
     - 1440×900 桌面端点击「↓ 交班日报」，确认默认呈现可视化看板、无 `console error` / `pageerror`、点击切换「Markdown 原文」正常、再切回「可视化看板」后截取清晰新图保存到：
       - `g:\Workspace\SAGI大赛\orders\order_10_police_board\screenshots\04_10_annotated.png`
       - `g:\Workspace\SAGI大赛\交付截图总库\Order_10_10_police_board\04_10_annotated.png`
     - 390×844 手机端打开交班日报确认零横向溢出；
   - 重新拼接 `g:\Workspace\SAGI大赛\.qa\t01_sheet_bot_06_10.jpg`（可选，或交回给我们核验）。
   - 注意：全程不要往 `police_board.db` 写入脏数据，保持 24 条初始待复核状态干净。
