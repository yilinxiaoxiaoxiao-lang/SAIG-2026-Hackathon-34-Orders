# 订单 #22《老街文创图案设计助手》完整开发任务书

你是负责 SAIG 黑客松订单 #22（T04 江岸区墨以文化，A级）的全栈工程与视觉程序化艺术开发专家。请在当前工作目录 `g:\Workspace\SAGI大赛\orders\order_22_cultural_merch` 内独立完成所有代码、预生成样例、脚本、自动化测试和文档，并亲自执行验证，确保全部通过。

## 一、核心业务目标与 100 分验收标准

### 1. 江岸老街文创主题与 3 套不同美学风格原创图案生成（35 分）
- 预置 3 个武汉江岸区核心历史文化主题（且支持用户输入自定义江岸老街文化主题与补充建筑要素）：
  1. **巴公房子**（`bagong_house`）：1910 年建成俄国砖木结构红砖公寓，必须尊重原貌——**三角形街角转角立面、清水红砖砌筑（带灰白石砌转角隅石与线脚）、标志性绿色铜锈穹顶塔楼、对称拱形窗与连续廊柱阳台**，绝不可魔改戏说。
  2. **黎黄陂路**（`lihuangpi_road`）：汉口俄租界历史风貌街区（街头博物馆），必须尊重原貌——**红砖/米黄欧式洋楼立面、巴洛克山花与券柱外廊、拱形木百叶窗、法桐林荫与老式青石板路**，绝不可魔改戏说。
  3. **汉口江滩老码头**（`hankou_wharf`）：近代汉口开埠商埠与江汉关/老码头风貌，必须尊重原貌——**江汉关式钟楼远景与欧式码头货栈、石砌防洪驳岸与老式系缆桩、长江水波与复古江轮轮廓**，绝不可魔改戏说。
- 一键产出 **3 套不同美学风格的原创老街文创图案**（不依赖外部第三方版权素材，全部使用**高精程序化矢量/艺术渲染**（Pillow + 数学几何建筑立面绘制 + 纹理合成 + SVG 原稿导出）；同时保留可选 `APINEBULA_API_KEY` 环境变量扩展接口，但在离线/无 Key 环境下默认使用高精程序化艺术引擎稳定出图且画质极具设计感与建筑辨识度）：
  - 风格 1：**红砖版画风**（`woodblock_redbrick`）：套色木刻/铜版画美学，陶土红砖 `#A63A2B`、宣纸米白 `#F5EFE4`、焦墨深褐 `#231915`、铜绿点缀 `#3D6B59`，刀刻排线纹理、高对比建筑剪影与立体砖缝肌理、印章落款。
  - 风格 2：**民国烫金插画风**（`republic_goldfoil`）：Art Deco 民国海派/汉口商埠海报美学，黛青墨蓝 `#162636` 底色、香槟烫金 `#D9B46A` / `#F2D89B` 精细线稿、暗红点缀 `#8F2D22`，回字纹/几何放射边框、精致建筑正面透视线稿与典雅竖排印章排版。
  - 风格 3：**水彩手绘风**（`watercolor_sketch`）：清透水彩速写美学，冷压水彩纸肌理 `#FAF6EE`，柔和赭石红 `#C65D47`、松石青绿 `#5B8A7E`、暖阳淡黄 `#E8C688`、铅笔/钢笔淡彩建筑勾线与水彩晕染层次、手写感印记。
- **合规硬红线（必须严格落实）**：
  1. **只用自有程序化绘制与公有领域/开源安全素材**（绝对零第三方版权图；字体注明系统/公有开源替代说明，且确保中文正常渲染——Windows 下优先检测 `C:\Windows\Fonts\msyh.ttc`、`simhei.ttf`、`simsun.ttc`、`STSONG.TTF`、`STKAITI.TTF`，绝不出现方框乱码）。
  2. **显式 + 元数据双重「AI 生成」标识**：
     - **显式标识**：每张主图、印刷稿成品区（非裁切区）角落或底栏必须带有清晰可读的显式标识文字，例如 `AI 生成 · 墨以文化原创`（含生成引擎标识与编号）。
     - **元数据标识**：每张导出的 PNG 必须写入 `PngInfo` 文本块元数据（`Software`, `AI_Generated="true"`, `AI_Disclosure="AI 生成 / 程序化原创图案（无第三方版权素材）"`, `Theme`, `Style`, `Architecture_Check`）；每份导出的 PDF 必须写入 PDF Info Metadata（`Title`, `Author`, `Subject`, `Keywords` 含 `AI生成, 原创无版权风险, 3mm出血, 300DPI`）。
  3. **历史建筑原貌核对说明**：每套图案附带结构化的建筑原貌核对清单（`architecture_fidelity_notes`），明确列出所保留的真实历史构件与“零魔改戏说”核对结论。

### 2. 自动套用到 3 种文创产品 + 带出血 300 DPI 印刷稿 PDF/PNG + 3D 实物样机 & Blender 脚本（25 分）
- 必须精确支持以下 **3 种文创产品**（精确毫米换算：300 DPI 下 `px = round(mm / 25.4 * 300)`，同时 PDF 页面尺寸严格以 `mm * reportlab.lib.units.mm` 设置为含出血总尺寸）：
  1. **明信片** (`postcard`)：
     - 净尺寸（Trim）：`148 × 100 mm`
     - 出血（Bleed）：四边各 `3 mm`
     - 含出血总尺寸（Bleed Box）：`154 × 106 mm`（300 DPI 像素：`1819 × 1252 px`）
     - 含四角裁切线（Crop Marks）、出血辅助信息栏（位于安全印刷规则内或外框标注，确保成品尺寸精确、出血延展不断层）。
  2. **帆布袋印刷面** (`tote_bag`)：
     - 净尺寸（Trim）：`240 × 280 mm`
     - 出血（Bleed）：四边各 `3 mm`
     - 含出血总尺寸（Bleed Box）：`246 × 286 mm`（300 DPI 像素：`2906 × 3378 px`）
     - 含四角裁切线与印刷规格标注（CMYK 提示、300 DPI、3mm 出血、AI 生成标识）。
  3. **冰箱贴** (`fridge_magnet`)：
     - 净尺寸（Trim）：`70 × 50 mm`
     - 出血（Bleed）：四边各 `3 mm`
     - 含出血总尺寸（Bleed Box）：`76 × 56 mm`（300 DPI 像素：`898 × 661 px`）
     - 含四角裁切线与印刷规格标注。
- 每套风格 × 3 种产品，均一键生成：
  - **带出血 300 DPI 印刷稿 PNG**（带 PNG DPI metadata `(300, 300)` 及 `AI_Generated` PngInfo）
  - **带出血 300 DPI 印刷稿 PDF**（ReportLab 生成，页面精确为 `154×106mm` / `246×286mm` / `76×56mm`，带精确矢量四角裁切线、出血线参考信息、嵌入 300 DPI 图像与完整 PDF 元数据）
  - **2.5D/3D 实物样机预览图 PNG**（同时前端提供**交互式 3D 样机展示组件**，使用 CSS 3D 透视变换 / Canvas 实时旋转展示明信片、帆布袋、冰箱贴三种实物立体效果，支持拖拽旋转角度、切换材质光影、切换 3 套风格即时贴图预览）。
- **Blender `bpy` 文创样机渲染脚本**（`blender_merch_mockup.py`）：
  - 独立完整、语法无误（通过 `python -m py_compile`），支持命令行参数（`blender --background --python blender_merch_mockup.py -- --artwork <path> --output-dir <dir> --product all`）；
  - 自动搭建 Cycles 摄影棚三点布光 + 地面柔和阴影、创建 3 个真实物理尺寸（米制：`0.148×0.100m` 明信片、`0.34×0.38m` 带提手帆布袋+`0.24×0.28m` 印花 UV 面、`0.070×0.050×0.004m` 亚克力/珐琅质感圆角冰箱贴）模型、自动绑定 Principled BSDF 材质贴图并设置机位渲染输出；
  - 前端提供“一键下载 Blender 3D 样机脚本（`blender_merch_mockup.py`）”与参数预览。

### 3. 完整素材来源表（20 分）
- 自动生成并持续维护完整素材来源表（支持 `asset_provenance.csv` 与 `asset_provenance.xlsx` 双格式导出，且在 Web 页面以清晰表格展示）：
- 必填列：
  - `资产编号` (`asset_id`)
  - `资产名称` (`asset_name`)
  - `所属主题` (`theme`)
  - `美学风格` (`style`)
  - `素材类别` (`category`：原创图案 / 字体资源 / 建筑历史参考 / 纸张肌理与程序化笔刷 / 3D 样机几何)
  - `来源类型` (`source_type`：仅限 `AI生成`、`自有原创`、`公有领域` 三类，严禁第三方受版权保护图库)
  - `生成或获取方式` (`generation_method`)
  - `授权依据与合规说明` (`license_basis`)
  - `AI显式与元数据标识状态` (`ai_disclosure_status`)
  - `历史建筑原貌核对说明` (`architecture_fidelity_check`)
  - `文件路径` (`file_path`)
- 后端提供 `/api/provenance/export?format=csv|xlsx&job_id=...` 接口一键下载。

### 4. Web 应用架构与美学体验（`app.py` + `static/index.html`）
- `app.py`：基于 FastAPI + Uvicorn，监听 `0.0.0.0:8022`。
- 必须提供以下接口：
  - `GET /api/health` -> 返回 HTTP 200 JSON：`{"status": "ok", "service": "order_22_cultural_merch", "port": 8022, "version": "1.0.0"}`
  - `GET /` -> 返回 `static/index.html`
  - `GET /api/themes` -> 返回预置 3 大江岸老街主题、建筑原貌核对要点、3 种风格定义、3 种文创产品精确印刷规格
  - `POST /api/generate` -> 接收 `{theme_id, custom_theme_name?, custom_landmarks?, use_external_ai?}`，生成 3 套不同风格图案 + 9 份（3 风格 × 3 产品）带出血 300 DPI PNG & PDF + 9 份样机预览图 + `asset_provenance.csv` / `.xlsx`，返回完整任务 JSON（含所有下载与预览 URL）
  - `GET /api/sample` -> 返回预生成在 `sample_outputs/` 中的默认完整样例结果（确保打开网页瞬间即可完整浏览所有图案、3D 样机、印刷稿与来源表，无需空等）
  - `GET /api/files/{subpath:path}` -> 安全提供生成文件预览与下载
  - `GET /api/provenance/export` -> 一键导出 `asset_provenance.csv` 或 `asset_provenance.xlsx`
  - `GET /api/blender-script` -> 下载 `blender_merch_mockup.py`
  - `GET /api/download-pack/{job_id}` -> 可选，一键打包 ZIP 下载整套印刷稿 + 来源表 + Blender 脚本
- 前端 `static/index.html`：
  - 视觉风格契合“武汉江岸区墨以文化 · 老街文创美学工作台”——温润宣纸米白底色 + 红砖陶土主色 + 黛青墨金点缀，现代画廊/出版物排版，零廉价感，无需外部 CDN 即可完全离线正常运行（内联优雅 CSS + 原生 ES6 JS）。
  - 页面核心板块：
    1. **顶部品牌栏与合规状态徽章**（“自有/公有素材 100%”、“AI 双重标识已启用”、“历史建筑原貌核对通过”）
    2. **老街主题配置台**（巴公房子 / 黎黄陂路 / 汉口江滩老码头一键切换 + 自定义江岸老街主题输入 + 一键生成 3 套原创方案）
    3. **3 套美学风格原创图案对比画廊**（红砖版画风 / 民国烫金插画风 / 水彩手绘风，展示高清预览、配色卡、显式 AI 标识核验、历史建筑原貌核对说明）
    4. **3D 文创实物样机交互展示台**（支持鼠标拖拽旋转 3D 视角的明信片、帆布袋、冰箱贴样机，即时切换 3 套风格贴图，附“下载 Blender `bpy` 3D 样机渲染脚本”按钮）
    5. **带出血 300 DPI 印刷打样稿交付矩阵**（3 风格 × 3 产品 = 9 份，清晰标注净尺寸、3mm 出血总尺寸、300 DPI、四角裁切线，提供 PNG / PDF 一键下载与整包 ZIP 下载）
    6. **完整素材来源与版权合规核对表**（页面内可筛选表格 + 一键导出 CSV / Excel `.xlsx`）

### 5. 预生成样例目录 `sample_outputs/`
- 必须提前运行生成脚本，在 `sample_outputs/` 中真实生成完整可验收的成品文件（默认以「巴公房子」作为主展示样例，也可包含说明）：
  - 3 套风格主图案 PNG（含显式 `AI 生成` 水印与 PNG 元数据）
  - 9 份对应 3 种产品（明信片 / 帆布袋 / 冰箱贴）的带出血 300 DPI 印刷稿 PNG **以及** 9 份对应 PDF（共 18 个印刷稿文件，尺寸与 3mm 出血精确）
  - 3 套 × 3 产品实物样机合成图（或对应样机预览图）
  - `asset_provenance.csv` 与 `asset_provenance.xlsx`
  - `manifest.json`（记录所有路径、规格、元数据与校验摘要）

### 6. 自动化验收脚本 `test_acceptance.py`
- 编写完整的自动化测试脚本 `test_acceptance.py`，运行后逐项校验并打印清晰的 PASS/FAIL 报告（全部通过返回退出码 0）：
  1. 校验 `sample_outputs/` 中 3 套不同风格图案 PNG 全部存在且分辨率高清；
  2. 校验每张图案与印刷稿 PNG 的 `PngInfo` 元数据包含 `AI_Generated=true` 与 `AI 生成` 披露字段，且 DPI 为 300；
  3. 校验 3 种产品 × 3 种风格共 9 份 PNG 和 9 份 PDF 全部存在；
  4. 精确校验 3 种产品 PNG 像素尺寸（在 ±1 px 容差内精确匹配 `154×106mm` = `1819×1252`、`246×286mm` = `2906×3378`、`76×56mm` = `898×661`）以及 PDF MediaBox 物理尺寸（换算为 mm 后与 `154×106mm`、`246×286mm`、`76×56mm` 误差 `< 0.2mm`，并检查 PDF 内包含 `AI` 标识元数据）；
  5. 校验 `asset_provenance.csv` 与 `asset_provenance.xlsx` 存在、行数完整、包含所有必需字段、来源类型全部属于合规白名单（`AI生成` / `自有原创` / `公有领域`），且包含历史建筑原貌核对说明；
  6. 校验 `blender_merch_mockup.py` 存在且通过 Python 语法编译，包含明信片/帆布袋/冰箱贴真实尺寸建模与贴图逻辑；
  7. 使用 FastAPI `TestClient` 校验 `GET /api/health` 返回 200、`GET /api/themes`、`GET /api/sample`、`GET /api/provenance/export?format=csv`、`GET /api/provenance/export?format=xlsx`、`GET /api/blender-script`、`POST /api/generate`（测试自定义或另一预置主题如黎黄陂路）全部返回 200 且数据完整；
  8. 校验 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md` 存在且内容完整。

### 7. 文档交付（20 分）
- `ONE_PAGER.md`：面向客户（江岸区墨以文化）与评委的一页式方案总览（项目背景、痛点解决、核心功能矩阵、印刷规格参数表、合规与版权红线保障机制、商业化落地价值、技术架构与部署说明）。
- `DEMO_SCRIPT_5MIN.md`：精确到分钟与秒的 5 分钟现场路演演示脚本（含开场钩子、实时操作步骤、3D 样机交互亮点、印刷稿尺寸与出血核验展示、素材来源表与红线合规拆解、Q&A 预案）。

## 二、目录结构与模块化设计建议

请在 `g:\Workspace\SAGI大赛\orders\order_22_cultural_merch` 中按清晰模块组织：
- `merch_engine.py`：核心引擎（建筑立面程序化艺术绘制、3 套美学风格渲染、显式+元数据 AI 标识、3 种文创产品带出血 300 DPI PNG & ReportLab PDF 生成、裁切线绘制、实物样机图生成、素材来源表 CSV/XLSX 导出）
- `app.py`：FastAPI 服务（监听 `0.0.0.0:8022`）
- `static/index.html`：高颜值、可交互的完整单页前端应用（含 3D 样机拖拽旋转）
- `blender_merch_mockup.py`：独立可运行的 Blender `bpy` 文创样机渲染脚本
- `generate_samples.py`：一键生成 `sample_outputs/` 样例资产的脚本
- `sample_outputs/`：预生成完整样例文件
- `test_acceptance.py`：自动化验收测试脚本
- `ONE_PAGER.md`：项目一页式说明文档
- `DEMO_SCRIPT_5MIN.md`：5 分钟路演演示脚本

## 三、开发与验证要求

1. 所有 Python 文件使用 UTF-8 编码，避免 Windows 编码问题；
2. 图像绘制要真正体现**建筑辨识度与美学差异**——巴公房子的红砖转角立面+绿穹顶+拱窗、黎黄陂路的欧式洋楼山花+法桐、汉口江滩的钟楼+码头驳岸+江波都要有清晰、精美、对称规整的几何建筑立面结构，三种风格（红砖版画 / 民国烫金 / 水彩手绘）的配色、笔触肌理、边框版式必须一眼可区分；
3. 写完所有文件后，务必亲自运行：
   - `python -m py_compile app.py merch_engine.py blender_merch_mockup.py generate_samples.py test_acceptance.py`
   - `python generate_samples.py`
   - `python test_acceptance.py`
4. 确保所有命令退出码为 0，没有任何报错或警告遗留。
