# SAIG 黑客松 S 级订单 #26《活动布置方案智能体》开发任务书

你是顶级全栈架构师、计算几何工程师与 3D 视觉工程专家。请在当前工作目录 `g:\Workspace\SAGI大赛\orders\order_26_event_3d` 中，从零构建并自测通过 SAIG 黑客松 S 级王牌订单 **#26《活动布置方案智能体》（T05 江岸区蜂鸟创意，100 分）** 的完整可运行系统与全部交付物。

---

## 一、核心业务目标与 100 分评分标准

1. **输入能力**：
   - 场地照片（支持前端上传图片，或一键选择内置 2 个预置场地的场地实景示意图）。
   - 场地平面图尺寸（长 `length_m`、宽 `width_m`、层高 `height_m`、主入口方位、立柱/限高备注）与活动需求（活动名称、主题风格、预计人数、预算金额、活动类型、必选点位列表）。
   - **可在系统内实时编辑的「蜂鸟创意价格表」**（支持增改单价、单位、计价方式按面积/按项/按件、税率，并支持恢复默认价格表）。

2. **30 秒内四件套一键出齐（30 分）**：
   - **交付 1：布置方案与精准带比例尺的 SVG/PNG 平面点位图（25 分）**
     - 参数化空间布局引擎，自动生成 `P01..P10` 点位坐标 `(x, y, width, depth, rotation)`。
     - **严格数学对齐（零越界、零重叠）**：每个点位必须满足 `0 <= x`, `0 <= y`, `x + width <= length_m`, `y + depth <= width_m`，任意两个实体点位之间不允许发生矩形重叠，且保留主消防/人流动线安全通道（宽度 ≥ 1.8m）。
     - 同时生成高清矢量 **SVG** 与 **PNG** 平面点位图：包含精确比例尺（如 `0 — 2m — 4m`）、1m 坐标网格、外墙总尺寸标注（如 `20.0m × 12.0m`）、主入口与应急出口标识、虚线人流动线箭头、分区色块、点位编号 `P01..P10`、点位名称及精确尺寸（`W×D m`）。
   - **交付 2：高颜值活动效果图 + 实时 3D 预览 + 可一键执行的 Blender `bpy` 3D 建模渲染脚本（15 分 + 绝对红线）**
     - **绝对红线（碰了 0 分）**：所有生成与预置的效果图 PNG，必须在图片**顶部横幅**和**右下角显著位置**同时清晰绘制中文水印文字：**`示意 · 仅供参考，非现场实景`**！务必加载 Windows 系统真实中文字体（按优先级探测 `C:\Windows\Fonts\msyh.ttc`, `msyhbd.ttc`, `simhei.ttf`, `simsun.ttc`），严禁出现乱码或方框；同时在 PNG `PngInfo` 文本元数据中写入 `watermark=示意 · 仅供参考，非现场实景` 和 `is_concept_only=true`。
     - **高颜值活动效果图 PNG 渲染器**：使用 Pillow 编写精致的轴测/透视 3D 建筑投影渲染器（非简陋色块），包含真实透视地板网格、场地特色墙体/建筑元素（如巴公房子红砖拱窗+暖光壁灯、黎黄陂路梧桐树荫+复古街灯+咖啡市集遮阳棚）、舞台地台与 LED 主屏视觉画面、桁架射灯光束光晕、展位立面、签到墙、桌椅与人物剪影，以及清晰的 `P01..P10` 悬浮气泡标注。
     - **前端实时交互 3D 预览**：在 `static/index.html` 中内置纯 HTML5 Canvas 3D 透视/轴测渲染器（零外部 CDN 依赖，离线 100% 秒开），支持鼠标拖拽 360° 旋转、滚轮缩放、切换视角（鸟瞰/人视/正面）、点击点位高亮联动下方物料清单与报价行，并在 3D 视口顶部与右下角常驻半透明水印角标 **`示意 · 仅供参考，非现场实景`**。
     - **Blender `bpy` 3D 建模渲染脚本（`blender_scene_builder.py`）**：
       - 可独立在 Blender 3.x/4.x 或 Blender MCP 中运行的参数化脚本，读取方案 JSON（或内置默认参数），自动创建场地地面、墙体、舞台、LED 发光大屏、桁架灯光、各点位 3D 展具模型、摄像机与 Cycles/EEVEE 渲染设置，并在渲染输出图像上自动叠加 `示意 · 仅供参考，非现场实景` 水印。
       - 后端提供 `GET /api/blender/status` 与 `POST /api/blender/render`：自动探测本地 Blender MCP TCP 端口 `127.0.0.1:9876` 及常见 `blender.exe` 路径；若探测到可用则可触发真 3D 渲染，若未运行则返回友好状态、一键下载该方案专属 `blender_scene.py` 及命令行执行指引。
   - **交付 3：结构化物料清单（BOM）**
     - 包含：`point_id`（`P01..P10`）、`item_code`、`name`、`category`、`spec_size`（长×宽×高）、`material`、`unit`、`quantity`、`billable_qty`、`remark`。
     - **100% 一一对应**：平面图上出现的每一个点位号 `P01..P10` 在物料清单中都有对应条目，物料清单中的每一个 `point_id` 也全部存在于平面图点位中。
   - **交付 4：按系统可编辑价格表自动核算的报价单（20 分）**
     - 每一行单价严格从当前系统生效的「蜂鸟创意价格表」读取，使用 `Decimal` 精确计算 `subtotal = round(unit_price * billable_qty, 2)`、`pre_tax_total`、`tax_rate`（默认 6% 增值税，可配置）、`tax_amount`、`grand_total` 及标准**人民币大写**（如 `壹拾壹万捌仟伍佰陆拾元整`），算术 100% 无错。
     - 支持一键导出专业排版的 **Excel `.xlsx`**（使用 `openpyxl`，包含 `方案概览`、`物料清单`、`正式报价单`、`蜂鸟创意价格表` 四个工作表，带表头配色、边框、千分位货币格式、Excel `SUM` 公式与人民币大写）以及一键导出**整套方案 ZIP 压缩包**（含 SVG/PNG 平面图、带「示意」水印的效果图 PNG、物料清单 JSON/CSV、报价 Excel、专属 Blender `.py` 脚本与方案说明 Markdown）。

3. **预置 2 个不同场地的完整跑通成品（放入 `sample_deliverables/`，前端一键切换预览）**：
   - **成品 1（`sample_deliverables/01_bagong_house_opening/`）**：「SAIG 武汉巴公房子开幕式主会场布置方案」（`20.0m × 12.0m`，层高 `5.5m`，150 人，预算 120,000 元，红砖历史建筑室内主会场风格）。
   - **成品 2（`sample_deliverables/02_lihuangpi_coffee_market/`）**：「黎黄陂路户外咖啡文创快闪市集布置方案」（`18.0m × 8.0m`，层高 `4.0m`，300 人，预算 85,000 元，历史风貌街区户外快闪市集风格）。
   - 每个成品目录必须包含完整落地文件：`plan.json`、`floorplan.svg`、`floorplan.png`、`concept_render.png`、`bom.json`、`bom.csv`、`quotation.xlsx`、`blender_scene.py`、`README_方案说明.md`。
   - 提供脚本或模块函数在启动/构建时即可完整生成并落盘这 2 个成品包。

4. **接入共享 LLM 客户端**：
   - 接入 `g:\Workspace\SAGI大赛\shared\llm_client.py`（通过将 `Path(__file__).resolve().parents[2] / "shared"` 加入 `sys.path` 导入 `chat_completion` / `get_llm_config`），辅助生成专业空间动线分析、视觉氛围建议与施工执行提醒。
   - **必须带快速超时（如 `timeout=8.0`）和确定性规则兜底**：当本地 LLM 服务不可用或超时时无缝降级为高质量规则引擎文案，保证 30 秒内（通常 2~5 秒）100% 稳定出齐四件套，绝不阻塞或报错。

5. **文档与演示脚本（10 分）**：
   - `ONE_PAGER.md`：面向大赛评委与江岸区蜂鸟创意业务负责人的单页方案书（痛点对比 30 分钟→10 秒、技术架构、数学对齐+Blender 3D 闭环、红线合规机制、商业落地方案）。
   - `DEMO_SCRIPT_5MIN.md`：5 分钟路演实操脚本（按分钟拆解演示动作、讲解词、2 个武汉本土场地切换、现场改价格表实时重算报价、导出 Excel 与 Blender 脚本、评委高频 Q&A）。

---

## 二、技术栈与文件结构要求

- Python 环境已安装 `fastapi`, `uvicorn`, `openpyxl`, `Pillow`, `httpx`, `pydantic`。
- 禁止依赖外部 CDN（前端 `static/index.html` 必须是完全自包含的现代中文 UI，使用原生 CSS + JS + Canvas 3D，离线即可惊艳呈现）。
- 建议清晰模块化结构（放在 `g:\Workspace\SAGI大赛\orders\order_26_event_3d\`）：
  - `app.py`：FastAPI 主服务（监听 `0.0.0.0:8026`，必须包含 `GET /api/health` 返回 200 及所有 API 路由，挂载 `static/` 与导出下载路由）。
  - `engine.py`：核心计算引擎（参数化平面布局与零越界/零重叠校验、物料清单生成、价格表管理、Decimal 精确报价与人民币大写、LLM 动线说明+兜底、Excel `.xlsx` 生成、ZIP 打包、预置 2 个场地数据与成品生成）。
  - `renderer.py`：高质量平面图 SVG + PNG 渲染器 & 3D 透视/轴测活动效果图 PNG 渲染器（强制绘制顶部与右下角 `示意 · 仅供参考，非现场实景` 水印并写入 PNG metadata）。
  - `blender_scene_builder.py`：可独立运行的 Blender `bpy` 参数化 3D 会场建模与渲染脚本 + Blender MCP (`localhost:9876`) / 本地 `blender.exe` 探测与触发模块。
  - `static/index.html`：高颜值、交互流畅的工作台前端（支持上传场地照片、切换 2 个预置场地、编辑蜂鸟创意价格表、一键生成四件套、实时 3D Canvas 交互预览、SVG/PNG 平面图查看、物料清单与报价单联动、一键导出 Excel 与 ZIP、Blender 脚本预览与探测）。
  - `sample_deliverables/`：包含 `01_bagong_house_opening/` 和 `02_lihuangpi_coffee_market/` 两个完整跑通的方案成品包。
  - `test_acceptance.py`：全面自动化验收测试脚本。
  - `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`。

---

## 三、API 设计参考

- `GET /api/health` → `200 OK` `{"status": "ok", "service": "order_26_event_3d", "port": 8026, ...}`
- `GET /` → 返回 `static/index.html`
- `GET /api/presets` → 返回 2 个预置场地的摘要与完整成品数据
- `GET /api/presets/{preset_id}` → 返回指定预置场地的完整方案（含图片 URL 与下载链接）
- `GET /api/price-catalog` → 返回当前蜂鸟创意价格表
- `PUT /api/price-catalog` → 更新价格表并持久化到 `data/price_catalog.json`
- `POST /api/price-catalog/reset` → 恢复默认蜂鸟创意价格表
- `POST /api/upload-photo` → 上传场地照片，返回可访问的 URL 与基础尺寸信息
- `POST /api/generate` → 核心一键生成接口：接收场地尺寸、活动需求、可选场地照片与自定义价格表覆盖，30 秒内产出并持久化完整四件套，返回方案 ID、耗时、平面图 SVG/PNG URL、效果图 PNG URL、3D 场景数据、物料清单、报价单、动线说明与全部下载链接
- `GET /api/plans/{plan_id}/download/{artifact}` → 下载 `floorplan.svg` / `floorplan.png` / `concept_render.png` / `quotation.xlsx` / `blender_scene.py` / `package.zip`
- `GET /api/blender/status` → 探测 Blender MCP `127.0.0.1:9876` 与本地 `blender.exe` 状态
- `POST /api/blender/render` → 尝试调用 Blender MCP 或本地 Blender 执行渲染（不可用时优雅返回脚本路径、命令行及说明）

---

## 四、自动化验收要求（`test_acceptance.py` 必须全部校验并 PASS）

编写 `test_acceptance.py`，使用 `fastapi.testclient.TestClient`（不依赖外部进程）执行以下全部断言：
1. `GET /api/health` 返回 200 且状态正常。
2. 校验 `sample_deliverables/01_bagong_house_opening/` 与 `sample_deliverables/02_lihuangpi_coffee_market/` 两个场地的所有成品文件齐全且非空。
3. 调用 `POST /api/generate` 生成新方案，验证耗时 `< 30` 秒，且四件套全部生成成功。
4. **空间数学对齐校验**（对 2 个预置场地 + 新生成方案均执行）：
   - 所有点位 `P01..P10` 均满足 `0 <= x`, `0 <= y`, `x + width <= length_m`, `y + depth <= width_m`（零越界）。
   - 任意两个实体点位无矩形重叠。
   - 安全通道宽度 `>= 1.8m`。
5. **物料与点位 100% 一一对应校验**：平面图点位 ID 集合与物料清单 `point_id` 集合完全一致。
6. **报价算术 100% 精准校验**：
   - 逐项按当前价格表重算 `unit_price * billable_qty == subtotal`，校验 `pre_tax_total`、`tax_amount`、`grand_total` 及人民币大写非空且正确。
   - 通过 `PUT /api/price-catalog` 修改某项单价后重新生成，验证报价单金额精准同步变化，测试后恢复默认价格表。
   - 使用 `openpyxl.load_workbook` 打开生成的 `quotation.xlsx`，验证工作表齐全且合计金额一致。
7. **红线水印必检**：
   - 检查所有预置及新生成的 `concept_render.png`：文件可被 Pillow 正常打开，PNG metadata 中包含 `示意 · 仅供参考，非现场实景`，且顶部横幅区域与右下角区域像素非纯色（已真实渲染水印文字），同时校验 JSON/SVG/HTML 中均显式包含 `示意 · 仅供参考，非现场实景`。
8. **Blender 脚本校验**：对 `blender_scene_builder.py` 及两个预置 `blender_scene.py` 做 `ast.parse` / `py_compile` 语法通过校验，并验证 `GET /api/blender/status` 返回 200。
9. **文档校验**：`ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md` 存在且内容完整。

---

## 五、执行与自检清单

在结束前，请务必亲自运行并确保全部通过：
1. 生成/刷新 `sample_deliverables/` 两个预置场地的全部成品文件。
2. 运行 `python -m py_compile app.py engine.py renderer.py blender_scene_builder.py test_acceptance.py` 全部零错误。
3. 运行 `python test_acceptance.py` 全部断言 PASS。
4. 确保所有中文文件使用 UTF-8 编码，代码中无未处理异常。
