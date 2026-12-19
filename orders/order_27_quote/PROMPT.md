# 任务书：SAIG 订单 #27《物料清单和报价自动核算》（T05 蜂鸟创意）

你正在 `g:\Workspace\SAGI大赛\orders\order_27_quote` 目录中开发一套可直接用于黑客松现场演示与 100 分验收的完整 Web 应用。

## 必须遵守的硬性红线与约束
1. **数据隐私红线（碰了 0 分）**：
   - 历史报价单绝对不外传！系统必须以本地离线/私有存储方式运行，不得将用户上传的报价单发送到任何外部云端存储或第三方图床/网盘。
   - 前端页面顶部和底部必须显著标注：「🔒 本地离线/私有存储 · 历史报价单不外传」。
   - 「一键 AI 审单摘要」仅调用本地共享客户端 `g:\Workspace\SAGI大赛\shared\llm_client.py`（DeepSeek 1214，本地网关），且只发送脱敏后的统计与稽核摘要，同时提供「纯离线规则兜底」（当 LLM 不可达或用户选择纯离线模式时，依然输出专业结构化审单报告）。
2. **服务端口与健康检查**：
   - `app.py` 使用 FastAPI + Uvicorn 监听 `0.0.0.0:8027`。
   - 必须提供 `GET /api/health` 返回 HTTP 200 JSON（例如 `{"status": "ok", "service": "order_27_quote", "port": 8027, "privacy_mode": "local_offline_only"}`）。
3. **零外部 CDN 依赖**：
   - 前端 `static/index.html` 必须是纯原生 HTML/CSS/JS（不引用外部 CDN 的 CSS/JS/字体），确保完全离线可稳定打开、界面美观专业。
4. **Windows UTF-8 兼容**：
   - 所有 Python 文件读写、JSON、Markdown 均显式指定 `encoding="utf-8"`。

## 核心功能与 100 分验收标准

### 1. 自动核算引擎（35 分）— 建议独立模块 `quote_engine.py`
- 使用 `decimal.Decimal`（`ROUND_HALF_UP`）进行财务级精确核算，杜绝浮点数精度误差。
- 每条物料支持字段：
  - `row_id`、`point_code`（点位编号，如 P01）、`point_name`（点位名称）、`item_name`（物料名称）、`spec`（规格描述）、`pricing_mode`（`area` 按面积 / `unit` 按件项套米）、`length`（长，米）、`width`（宽，米）、`reported_area`（报价单填报面积，可为空）、`quantity`（数量）、`unit`（单位，如 ㎡/套/块/面/项）、`unit_price`（单价，元）、`reported_subtotal`（报价单手填小计，可为空）、`remark`（备注）。
- 核算逻辑：
  - 当 `pricing_mode == "area"`（或单位包含 `㎡`/`m2`/`平米`/`平方` 且有长宽）：`computed_area = round(length * width, 4)`，`billable_qty = computed_area * quantity`，`computed_subtotal = round(billable_qty * unit_price, 2)`。
  - 当 `pricing_mode == "unit"`：`computed_area = None`，`billable_qty = quantity`，`computed_subtotal = round(quantity * unit_price, 2)`。
- 汇总与税点：
  - 支持可配置税率（预设 `0% / 3% / 6% / 9% / 13%`，以及自定义小数/百分比，如 `0.06` 或 `6` 均能容错识别）。
  - 自动计算：`subtotal_excl_tax`（未税合计）、`tax_amount`（税额）、`total_incl_tax`（含税合计）。
  - 同时支持与报价单原表手填的 `reported_subtotal_excl_tax`、`reported_tax_amount`、`reported_total_incl_tax`、`reported_tax_rate` 进行逐项比对。

### 2. 人民币中文大写自动生成与双向核对（20 分）
- 实现 `amount_to_rmb_upper(amount: Decimal) -> str`：
  - 严格符合中国财务大写规范（`零壹贰叁肆伍陆柒捌玖`、`拾佰仟万亿`、`元角分整`）。
  - 示例验证：`12345.67` -> `人民币壹万贰仟叁佰肆拾伍元陆角柒分`；`10000.00` -> `人民币壹万元整`；`10050.05` -> `人民币壹万零伍拾元零伍分`；`100000.00` -> `人民币壹拾万元整`；`0.00` -> `人民币零元整`。
- 实现反向解析 `rmb_upper_to_amount(text: str) -> Decimal | None`：
  - 将手填中文大写还原为精确数值（支持带或不带 `人民币` 前缀，支持 `圆/元`、`正/整`）。
- 双向核对逻辑：
  - 比对 `reported_rmb_upper`（手填大写）与 `computed_rmb_upper`（系统按含税合计生成的标准大写）。
  - 任何不一致（金额偏差、少字漏字、错别字、单位错误、无法解析）立即触发 `RMB_UPPER_MISMATCH` 严重标红告警，返回标准大写、手填大写、解析差额，并支持前端「一键修正为标准大写」。

### 3. 对照点位清单 & 价格表的全维度错漏稽核（25 分 — 保证任意 5 处错漏 5/5 检出！）
实现结构化稽核器，检出以下所有错漏类型（每条包含 `code`, `severity`, `category`, `row_index`, `point_code`, `item_name`, `message`, `expected`, `actual`, `suggestion`, `auto_fixable`）：
1. **`MISSING_POINT`（点位漏项）**：对照点位清单，检查每个必配点位是否出现在报价单中，以及该点位要求的数量/尺寸是否被遗漏。
2. **`DUPLICATE_ITEM`（重复项）**：同一 `point_code + item_name`（或完全相同的点位+物料+规格）重复出现计费。
3. **`AREA_MISMATCH`（面积算错）**：`reported_area` 与 `length * width` 偏差 > 0.01 ㎡；或按面积计价但 `length <= 0` 或 `width <= 0`；或与点位清单约定尺寸不符（`DIM_MISMATCH`）。
4. **`SUBTOTAL_MISMATCH` / `TOTAL_MISMATCH`（小计/合计/税额算错）**：单行 `reported_subtotal` 与重算小计偏差 > 0.01 元，或表尾填报未税/税额/含税合计与汇总值不符。
5. **`PRICE_ANOMALY`（单价异常）**：对照价格表（支持精确名称匹配 + 关键词模糊匹配），单价偏离标准价超过允许阈值（默认 ±15%），或单价 ≤ 0。
6. **`QUANTITY_INVALID`（数量异常）**：数量 ≤ 0，或与点位清单约定数量不一致。
7. **`TAX_RATE_MISMATCH`（税率不符）**：报价单手填税率与当前约定税率不一致，或反推税率 `(reported_total - reported_excl) / reported_excl` 与声明税率不符。
8. **`RMB_UPPER_MISMATCH`（大写不符）**：手填人民币中文大写与含税合计标准大写不一致。

并额外提供：
- `POST /api/audit`：传入报价单 + 点位清单 + 价格表 + 税率，返回完整重算结果 + 大小写核对结果 + 全部错漏清单 + 风险评分。
- `POST /api/autofix`：一键修复所有可自动修正的数值/面积/小计/合计/大写错误，返回修复后的报价单与修复前后对比。
- `POST /api/inject-errors`：「导师出题模拟器」——在当前干净报价单上按需注入 5 处典型错漏（漏项、重复项、面积算错、单价异常、大写/税率不符），方便现场互动验收。

### 4. 示例数据、Excel (.xlsx) 导入导出、AI 审单摘要
- 创建 `sample_data/generate_samples.py` 并运行生成以下真实逼真的「蜂鸟创意」活动布置样例文件（JSON + XLSX 双格式）：
  1. `fengniao_price_book.json` & `.xlsx`：15 项活动布置标准物料价格表（桁架喷绘、P2.6高清LED屏、异形KT板立体打卡墙、亚克力发光字、主舞台拉绒地毯、签到背景板、户外注水道旗、立式指引牌、展品陈列台、氛围灯带、音响灯光套组、现场搭建与拆撤物流等）。
  2. `fengniao_point_list.json` & `.xlsx`：10 个点位的「2026 蜂鸟创意品牌盛典」活动点位清单（P01~P10）。
  3. `fengniao_quote_with_5_errors.json` & `.xlsx`：恰好包含 5 处清晰典型错漏的测试报价单：
     - 错漏1（漏项）：遗漏点位清单中的 `P08 户外注水道旗`
     - 错漏2（重复项）：`P02 签到打卡墙` 的「异形KT板立体打卡墙」重复列项
     - 错漏3（面积算错）：`P03 主舞台背景桁架` 长 `12m` × 宽 `4.5m` 应为 `54.00 ㎡`，错填为 `45.00 ㎡`（连带小计错）
     - 错漏4（单价异常）：`P04 主舞台P2.6高清LED屏` 标准价 `480 元/㎡`，错报为 `780 元/㎡`（超标 +62.5%）
     - 错漏5（大写不符）：手填人民币大写与实际含税合计不一致
  4. `fengniao_quote_clean.json` & `.xlsx`：完全无错漏的标准报价单（稽核应返回 0 条 error/warning）。
- Excel 上传与导出（使用 `openpyxl`）：
  - `POST /api/upload/quote`：上传报价单 `.xlsx` 自动解析（兼容常见中文表头别名，能自动读取表尾的税率、手填合计、手填大写金额）并立即执行核算与稽核。
  - `POST /api/upload/points` 和 `POST /api/upload/price-book`：支持上传自定义点位清单 `.xlsx` 和价格表 `.xlsx`。
  - `POST /api/export/excel`：导出正式报价单 `.xlsx`（含 Sheet1「正式报价单」带样式表头、千分位格式、Excel 公式、未税/税额/含税/中文大写；Sheet2「错漏稽核报告」）。
- 一键 AI 审单摘要：
  - `POST /api/ai-review`：接入 `g:\Workspace\SAGI大赛\shared\llm_client.py`（通过将 `g:\Workspace\SAGI大赛\shared` 加入 `sys.path` 导入 `async_chat_completion`），调用 DeepSeek 1214 生成中文财务审单摘要（含总体结论、金额核对、高危错漏、议价/修正建议）。
  - 支持请求参数 `offline_only: bool = False`，且在 LLM 调用失败/超时时自动捕获异常并无缝返回离线规则生成的结构化审单摘要，返回字段中标明 `mode: "deepseek_1214"` 或 `mode: "offline_rule_fallback"`。

### 5. 前端工作台 (`static/index.html`)
打造高颜值、商务专业的单页离线 Web 工作台：
- 顶部导航栏：品牌标题 + 醒目红色/深色隐私红线徽章「🔒 本地离线/私有存储 · 历史报价单不外传」+ 快捷操作（加载5错漏样例、加载标准无错样例、导师随机改5处错漏、一键自动修正、导出正式Excel）。
- 顶部 KPI 汇总区：未税合计、税点切换（0%/3%/6%/9%/13% + 自定义）与税额、含税合计、**人民币中文大写双向核对卡片**（含手填大写输入框，不一致立刻标红高亮告警并提供「一键修正大写」按钮）。
- 中部主工作区：
  - 左侧/主表：可在线编辑的「物料报价清单」（支持新增行、删除行、直接编辑点位/物料/计价方式/长/宽/数量/单价/手填面积/手填小计，任何改动立即触发 `/api/audit` 实时重算并高亮问题行），顶部集成 `.xlsx` 上传按钮（报价单 / 点位清单 / 价格表）。
  - 右侧面板：
    1. 「错漏稽核雷达」：实时展示检出问题数、按严重度标红/标黄卡片、显示预期值 vs 实际值与修复建议。
    2. 「一键 AI 审单摘要」：支持勾选「纯离线模式」或点击调用 DeepSeek 1214，展示专业审单结论。
- 底部标签页：可查看和在线编辑「点位清单对照表（显示已覆盖/漏项状态）」与「蜂鸟创意标准价格表」。

### 6. 自动化验收脚本与交付文档
1. `test_acceptance.py`：使用 FastAPI `TestClient` 端到端实跑验证：
   - `GET /api/health` 返回 200
   - 面积、数量、单价、小计、6%/9%/13% 税点、未税/含税合计精确核算
   - 人民币中文大写生成 + 反向解析 + 多种金额边界 + 错字/不符标红
   - `fengniao_quote_with_5_errors` 精准检出全部 5 类错漏（5/5）
   - `fengniao_quote_clean` 0 错漏（0 误报）
   - 模拟导师现场任意修改 5 处错漏，验证 5/5 全部精准检出
   - Excel 上传解析（上传生成的 `fengniao_quote_with_5_errors.xlsx`）与 Excel 导出（验证导出 `.xlsx` 含双 Sheet 与正确金额/大写）
   - AI 审单摘要（离线模式与默认模式均可正常返回非空报告）
2. `ONE_PAGER.md`：一页纸产品介绍与验收对齐文档（中文，结构清晰）。
3. `DEMO_SCRIPT_5MIN.md`：5 分钟现场路演与导师互动演示脚本（含逐分钟话术、操作步骤与红线展示）。

## 执行与自检要求
请在 `g:\Workspace\SAGI大赛\orders\order_27_quote` 内完成所有代码、样例数据和文档生成，然后自己运行：
1. `python sample_data/generate_samples.py`
2. `python -m py_compile app.py quote_engine.py excel_io.py test_acceptance.py`（根据你创建的模块名）
3. `python test_acceptance.py`
确保全部测试 PASS 且无任何报错后结束。
