# 任务书：订单 #25《AIGC 作品标识和版权自查工具》（T04 墨以文化）

> **续跑说明**：当前目录下已经生成了 `metadata_io.py`、`generate_test_dataset.py` 以及 `sample_images/`（20张测试图与 `ground_truth.json`）。请先快速查看已存在的文件确认接口，然后继续完成剩余全部文件（`detector.py`、`registry_db.py`、`app.py`、`static/index.html`、`test_acceptance.py`、`ONE_PAGER.md`、`DEMO_SCRIPT_5MIN.md`），并执行完整自检，确保 20 张图准确率 ≥ 19/20 且所有验收测试 100% PASS。

你需要在当前工作目录 `g:\Workspace\SAGI大赛\orders\order_25_aigc_mark` 中，从零构建一套完整、可立即运行、通过全部自动化验收测试的 **AIGC 作品标识和版权自查工具**。

## 0. 环境与硬性约束
- 运行环境：Windows + Python 3.14，已安装 `fastapi`, `uvicorn`, `Pillow (PIL)`, `piexif`, `opencv-python (cv2)`, `numpy`, `openpyxl`, `python-multipart`, `httpx`。
- **注意**：系统未安装 `pytesseract` / `easyocr` / `rapidocr`，请勿依赖外部 OCR 库！显式标识检测必须使用 `opencv-python (cv2)` + `numpy` + `Pillow` 实现高准确率的本地计算机视觉检测（角标区域视觉特征 + 笔画连通域聚类 + 颜色对比度 + 局部徽章/胶囊底框特征 + 可选 DeepSeek 合规辅助说明）。
- 服务端口：`0.0.0.0:8025`，必须提供 `GET /api/health` 返回 HTTP 200 JSON（如 `{"status": "ok", "service": "aigc-mark-compliance", "port": 8025}`）。
- **绝对合规红线（触碰即 0 分）**：
  1. 工具**绝对不得**包含任何“去除/擦除/剥离/清理他人 AI 标识或水印”的功能、API 接口、按钮或代码逻辑。
  2. 写入隐式标识时采用**合规增补原则**（如原图已有 `AIGC` 元数据，保留原生成者信息到 `PreviousAIGC` 或作为传播者追加，绝不抹除他人已有标识）。
  3. 前端界面（顶部显眼横幅 + 隐式标识页 + 页脚）必须明确声明合规边界：依据 2025 年 9 月 1 日施行的《人工智能生成合成内容标识办法》，本工具仅用于显式/隐式标识合规自查、合规标识写入及版权素材台账登记，**严禁且绝不提供任何去除或擦除他人标识的功能**。

## 1. 核心功能与 100 分验收标准

### 模块 A：显式 AI 标识检测（40分）
- 支持单张上传（`POST /api/detect/single`）与批量上传（`POST /api/detect/batch`，支持一次上传 20 张及以上图片）。
- 提供一键验收端点 `POST /api/detect/sample-batch`，直接读取 `sample_images/` 下的 20 张测试图及 `ground_truth.json`，返回逐张检测结果及整体准确率统计（方便现场演示）。
- **检测算法设计要求（确保对 20 张测试图准确率 ≥ 19/20，力争 20/20 = 100%）**：
  - 将视觉显式标识检测（`explicit_mark_detected`）与隐式元数据检测（`implicit_mark_detected`）**严格分离**，绝不能用隐式元数据去“作弊”替代显式标识判断！
  - 对图片四角区域（左上 `top_left`、右上 `top_right`、左下 `bottom_left`、右下 `bottom_right`，例如宽 32% × 高 15%）以及底部居中条幅区（`bottom_center`）进行多维度视觉特征分析：
    1. **文字笔画连通域与水平排版聚类**：利用灰度局部对比、形态学梯度 / 自适应二值化 / Canny 边缘提取高度在合理像素范围（如 8px–42px）的紧凑类字符连通域，检测是否在同一水平基线上形成连续多字符簇（≥ 3 个紧凑字符组件，且纵横比、行高一致性符合文字特征）。
    2. **前景-背景局部对比度**：计算候选文字区域内笔画像素与紧邻背景像素的亮度对比度与清晰梯度边缘强度（区分锐利叠加文字与柔和自然场景纹理）。
    3. **角标底框 / 半透明胶囊特征**：检测候选区是否存在规则矩形/圆角胶囊底框（低内部方差背景 + 锐利文字高对比前景，或清晰外框边界）。
    4. **防误报过滤（关键）**：对无标识自然图中的天空云层、建筑轮廓、渐变纹理、散景圆斑、网格线条等进行过滤——例如要求字符簇具有紧凑的边界框高度（占图高 < 10%）、适中的文字区密度（不能是整块大色块或杂乱全区域高频噪声）、清晰的水平文本行结构。
  - 返回字段需包含：`filename`, `explicit_mark_detected` (bool), `confidence` (float 0~1), `detected_corner` (str), `bbox` (`[x, y, w, h]` 或 null), `feature_scores` (dict), `implicit_mark_detected` (bool), `implicit_metadata` (dict 或 null), `compliance_status` (`完全合规` / `待补显式标识` / `待补隐式标识` / `未标识-高风险`), `annotated_preview` (带绿色检测框标记的 base64 PNG/JPEG 缩略图，便于前端直观展示)。
  - 可选 DeepSeek 辅助合规建议接口 `POST /api/detect/advice`：尝试调用 `../../shared/llm_client.py` 中的 `chat_completion`（设置较短 timeout=15s，若本地 LLM 不可用则自动降级为内置《标识办法》规则引擎生成专业合规整改建议，绝不报错崩溃）。

### 模块 B：隐式标识元数据写入与读取（25分）
- 严格参照 2025 年 9 月施行的《人工智能生成合成内容标识办法》及配套标准结构，元数据 JSON 格式：
  ```json
  {
    "AIGC": {
      "Label": "1",
      "ContentProducer": "墨以文化AIGC工作室",
      "ProduceID": "MYWH-2026-0001",
      "ReservedCode1": "SAGI-25",
      "ContentPropagator": "墨以文化内容发布部",
      "PropagateID": "PROP-2026-0001",
      "ReservedCode2": ""
    },
    "Standard": "人工智能生成合成内容标识办法(2025年9月施行)",
    "Author": "创作者姓名",
    "Model": "模型名称",
    "LicenseType": "原创商用授权",
    "Timestamp": "2026-12-18T00:00:00Z"
  }
  ```
- **PNG 支持**：
  - 写入：通过 Pillow `PngImagePlugin.PngInfo()` 写入 `iTXt` chunk（key=`AIGC`，完整 UTF-8 JSON）以及 `tEXt` chunk（key=`AIGC_META`，ASCII escape JSON，双保险兼容）。
  - 读取：解析 `img.info` 中的 `AIGC` / `AIGC_META` / `Description` 等字段，完整还原 JSON。
- **JPEG 支持**：
  - 写入：通过 `piexif` 写入 EXIF：
    - `ExifIFD.UserComment`（使用 `piexif.helper.UserComment.dump(json_str, encoding="unicode")` 或 UTF-8 明确前缀编码，确保中文 100% 无损读回！）
    - `ImageIFD.ImageDescription`（写入 ASCII escape JSON 或摘要）
    - `ImageIFD.Software`（写入 `AIGC-Mark-Tool/1.0`）
  - 读取：优先从 `ExifIFD.UserComment` 解码完整 JSON，辅以 `ImageDescription` / `Software` 校验，确保写入→下载→重新上传 100% 字节/字段一致！
- API 接口：
  - `POST /api/metadata/read`：上传图片，返回 `has_implicit_mark`, `format` (`PNG`/`JPEG`), `parsed_metadata`, `raw_fields`。
  - `POST /api/metadata/write`：上传图片 + 表单参数（`content_producer`, `produce_id`, `label`, `content_propagator`, `propagate_id`, `reserved_code1`, `reserved_code2`, `author`, `model_name`, `license_type`），写入隐式标识后直接返回带隐式标识的新图片文件流（`Content-Disposition: attachment`），并在响应头附带 `X-Produce-ID` 和 `X-Output-Format`。

### 模块 C：版权与素材来源登记表 + 一键导出 CSV / Excel（20分）
- 使用 SQLite（`data/registry.db`）持久化存储作品版权与素材登记台账。
- 首次启动若数据库为空，自动预置 5 条符合“墨以文化”业务的真实感示范数据，确保评委打开即有丰富内容可看、可导出。
- 每条记录包含字段：`id`, `work_title`（作品名称）, `filename`（文件名）, `author`（作者/责任人）, `model_used`（生成模型）, `prompt_summary`（提示词摘要）, `material_source`（素材来源说明）, `license_type`（授权类型：原创自制 / 商业正版授权 / CC0公有领域 / 企业自有版权 / 待核实）, `explicit_mark_status`（已加显式 / 未加显式 / 待核验）, `implicit_mark_status`（已写隐式 / 未写隐式 / 待核验）, `produce_id`（隐式标识编号）, `compliance_status`（完全合规 / 待补显式标识 / 待补隐式标识 / 风险待核查）, `notes`（备注）, `created_at`。
- API 接口：
  - `GET /api/registry`（支持关键词搜索 `q` 与合规状态筛选 `status`）
  - `POST /api/registry`（新增登记）
  - `PUT /api/registry/{item_id}`（更新登记信息）
  - `GET /api/registry/export/csv`（导出 UTF-8-SIG 带 BOM 的 CSV，Excel 打开中文不乱码）
  - `GET /api/registry/export/xlsx`（使用 `openpyxl` 导出带表头样式、自动列宽、合规状态配色标注、汇总统计行的精美 `.xlsx` 文件）

### 模块 D：前端交互界面（`static/index.html`）
- 单文件零外部 CDN 依赖（纯原生 HTML + CSS + JS），离线/内网 100% 秒开。
- 视觉风格：专业出版/文化科技合规工作台（浅色精致宣纸/石板灰卡片体系 + 墨青/翡翠绿/琥珀黄合规标签，排版清晰大气，适配墨以文化品牌调性）。
- 顶部显著位置展示**合规红线声明横幅**。
- 4 个核心标签页：
  1. **显式标识批量检测**：支持拖拽/多选上传 1~20+ 张图片 + 一键点击“加载内置 20 张验收测试集”按钮 + 顶部统计卡片（检测总数、显式检出、隐式检出、完全合规、测试集准确率）+ 结果卡片列表（含标注检测框缩略图、角标位置、置信度、一键“入库版权台账”、一键“获取合规建议”）。
  2. **隐式标识写入与核验**：左右分栏——左侧“读取与核验隐式标识”（上传图片即展示结构化 `《标识办法》` 元数据卡片与原始 JSON）；右侧“写入合规隐式标识”（填写主体、模型、编号等，点击“写入并下载”，并支持一键“自动回传核验”验证 100% 读回一致）。
  3. **版权与素材来源台账**：搜索筛选栏 + 新增作品登记表单 + 完整台账表格 + 醒目的“一键导出 CSV”与“一键导出 Excel (.xlsx)”按钮。
  4. **《标识办法》合规清单**：简明呈现 2025 年 9 月《人工智能生成合成内容标识办法》核心条款对照与工具边界声明。

### 模块 E：20 张测试集生成脚本与自动化验收脚本
1. `generate_test_dataset.py`：
   - 在 `sample_images/` 生成 20 张高质量、场景多样的测试图（宽 800×高 600，混合 PNG 和 JPEG）：
     - **10 张带显式 AI 标识**（`marked_01.png` ~ `marked_10.jpg`）：覆盖多种自然/艺术/商业风格背景，显式标识分布在右下角、左下角、左上角、右上角及底部居中，包含不同常见样式（深色半透明胶囊白字“AI生成”、浅色磨砂底黑字“AIGC · AI合成”、高对比角标“本图由AI生成”、简洁白字带阴影“AI Generated”、红/蓝徽章“AI创作”等），同时写入合法隐式元数据。
     - **10 张不带显式 AI 标识**（`unmarked_01.png` ~ `unmarked_10.jpg`）：覆盖多种真实感画面与干扰元素（渐变晚霞、几何建筑剪影、柔和云层、光斑散景、水墨山水线条、产品展台纯色背景等），其中 2 张仅写入隐式元数据但不加显式角标，用于严格验证工具不会把隐式元数据误判为显式标识！
   - 使用 Windows 系统字体（优先 `C:/Windows/Fonts/msyh.ttc` / `simhei.ttf` / `arial.ttf`）清晰绘制中文及英文标识。
   - 生成 `sample_images/ground_truth.json`，记录每张图的 `filename`, `has_explicit_mark`, `expected_corner`, `has_implicit_mark`, `description`。
2. `test_acceptance.py`：
   - 使用 FastAPI `TestClient` 端到端自动化验收：
     - 验证 `GET /api/health` 返回 200。
     - 批量上传 `sample_images/` 全部 20 张图调用 `/api/detect/batch`，对照 `ground_truth.json` 打印逐张检测结果与总准确率，断言准确率 **≥ 19/20**（最好达到 20/20）。
     - 验证 PNG 隐式标识写入 → 重新读取 100% 一致。
     - 验证 JPEG 隐式标识写入 → 重新读取 100% 一致（含中文内容）。
     - 验证版权登记表新增 → 查询 → 导出 CSV（验证 UTF-8-SIG 且行数/字段正确）→ 导出 `.xlsx`（用 `openpyxl` 打开验证工作表与数据完整）。
     - 验证红线安全审计：扫描 `app.py` 所有路由与源码、`static/index.html` 文本，确保不存在任何去除/擦除标识的路由或按钮，且包含明确的合规边界声明。
     - 验证 `ONE_PAGER.md` 和 `DEMO_SCRIPT_5MIN.md` 存在且内容充实。

### 模块 F：完整说明文档（15分）
1. `ONE_PAGER.md`：一页纸项目介绍（政策背景与痛点、核心功能与技术亮点、实测准确率与验收数据、合规红线声明、对墨以文化等文化传媒企业的落地价值、快速启动命令）。
2. `DEMO_SCRIPT_5MIN.md`：5 分钟路演演示脚本（按时间段划分 0:00–5:00，包含精确口播词、界面操作步骤、20 张图现场批量验证演示、隐式标识写入→下载→回传核验演示、Excel 导出演示、评委常见问答 Q&A）。

## 2. 建议文件结构
```
g:\Workspace\SAGI大赛\orders\order_25_aigc_mark\
├── app.py                     # FastAPI 主程序（监听 0.0.0.0:8025）
├── detector.py                # 显式 AI 标识视觉检测引擎（OpenCV + NumPy）
├── metadata_io.py             # PNG/JPEG 隐式标识读写模块（符合《标识办法》）
├── registry_db.py             # SQLite 版权与素材登记 + CSV/XLSX 导出
├── generate_test_dataset.py   # 20 张测试图及 ground_truth.json 生成器
├── test_acceptance.py         # 全自动端到端验收测试脚本
├── static/
│   └── index.html             # 零外部依赖的单页前端工作台
├── sample_images/             # 生成的 20 张测试图 + ground_truth.json
├── data/                      # 运行时 SQLite 数据库目录
├── ONE_PAGER.md               # 一页纸产品说明
└── DEMO_SCRIPT_5MIN.md        # 5 分钟现场演示脚本
```

## 3. 完成前必须执行的自检
请在写完所有代码后，在当前目录执行以下命令并确保全部成功通过：
1. `python generate_test_dataset.py`
2. `python -m py_compile app.py detector.py metadata_io.py registry_db.py generate_test_dataset.py test_acceptance.py`
3. `python test_acceptance.py`

如果 `test_acceptance.py` 中 20 张图准确率低于 19/20 或有任何断言失败，请直接调优 `detector.py` 直到达到 ≥ 19/20（目标 20/20）且所有测试 100% PASS。
