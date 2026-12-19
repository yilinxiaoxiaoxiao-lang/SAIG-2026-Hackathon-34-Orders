# Codex 6.3 Astra 紧急体验升级工单：#25《AIGC 作品标识与版权自查》(:8025) — 傻瓜式零填写识别 + 疑似生成模型推断 + 全面兼容 WebP

## 用户现场痛点（必须逐条根治）
1. **用户点进 Tab ②「隐式标识写入与核验」看到 10 个冷门字段（生成主体、标识值、传播编号、预留码一/二…）直接懵了**；用户实际想要的是 **傻瓜式体验：把图片拖进去，啥也不用填，直接告诉我是不是 AIGC、最可能是哪个模型生成的**！
2. **用户拖入了一张 `.webp` 图片（`OIP (1).webp`）直接报错**「图片或元数据无效，请检查格式、尺寸和字段长度」。

## 必须落地的 4 项硬改造（严禁破坏 `test_acceptance.py` 现有断言）

### 1. 全面无缝兼容 `.webp` / `.bmp` / `.png` / `.jpg` / `.jpeg`
- 在 `app.py` 及所有检测/隐式读写/相似度接口中：只要 Pillow 能打开的图片（包括 **WebP**、BMP、RGBA PNG），**自动在内存中规范化处理（如写入隐式标识时若原图是 WebP 则自动无损转为 PNG 输出并在界面提示“已自动将 WebP 转为 PNG 并写入合规隐式标识”）**，绝不再对 `.webp` 报 422 无效错误！

### 2. 在 `forensics_engine.py` 新增「🤖 疑似生成模型识别（`model_attribution`）」
在 `analyze_image_forensics(...)` 返回的 JSON 中新增 `model_attribution` 对象（保留原有 `predicted_class`、`scores`、`evidences`、`disclaimer` 不变）：
```json
{
  "suspected_model": "Midjourney v5/v6（疑似）",
  "confidence": 82,
  "method": "元数据指纹 / 分辨率与画幅特征 / 频域纹理 + 联网反查线索",
  "reasons": [
    "检测到典型 Midjourney 构图与 1024×1024 扩散模型标准分辨率",
    "无相机 EXIF 光学参数，2D FFT 高频衰减符合扩散模型特征"
  ]
}
```
实现多层次真实可解释的模型归因规则（按优先级命中，绝不乱编）：
- **Level 1（确定性元数据直接命中，置信度 95–99%）**：
  - PNG `parameters` / `Negative prompt` / `Steps:` / `Sampler:` → `Stable Diffusion (WebUI / Forge)`（如有 `Model:` 字段直接提取具体模型名！）
  - PNG `prompt` + `workflow` JSON 节点结构 → `ComfyUI (Stable Diffusion / Flux)`（可提取 `ckpt_name` / `unet_name`）
  - XMP / EXIF / C2PA / `Software` / `Description` 含关键词：
    - `Midjourney` / `mj` → `Midjourney`
    - `DALL-E` / `OpenAI` / `ChatGPT` / `gpt-image` → `OpenAI DALL·E / GPT-Image`
    - `Firefly` / `Adobe` (with C2PA AI) → `Adobe Firefly`
    - `Wan` / `Qwen` / `Tongyi` / `DashScope` → `阿里通义万相 (Wan / Qwen-Image)`
    - `Jimeng` / `Doubao` / `Seedream` / `ByteDance` → `字节豆包 / 即梦 (Seedream)`
    - `Kling` / `Kolors` → `快手可灵 / 可图`
    - `Flux` / `Black Forest` → `FLUX.1 / Black Forest Labs`
    - `NovelAI` → `NovelAI Diffusion`
    - `Google` / `Imagen` / `Gemini` / `SynthID` → `Google Imagen / Nano Banana`
  - 如有真实相机 EXIF（`Make` + `Model`，如 `Apple iPhone 15 Pro` / `Canon EOS R5` / `Sony ILCE-7M4`）→ `非 AI 生成（相机实拍：{Make} {Model}）`
  - 如命中工程软件（`AutoCAD` / `Revit` / `Illustrator` / `Visio` / `Figma`）或高置信度判定为工程图 → `非 AI 生成（工程制图 / 矢量设计软件导出）`
- **Level 2（无显式元数据时，结合视觉/分辨率/频域特征 + 可选 SerpAPI 反查文本线索智能推断，标注“疑似/初筛参考”）**：
  - 若 `predicted_class == "AIGC 生成图"`：
    - 检查常见扩散模型分辨率（如 `1024x1024`, `896x1152`, `1152x896`, `1344x768`, `1024x1792`, `2048x2048` 等）与色彩饱和度/高频平滑度/频谱峰特征，给出最可能的模型家族（如 `扩散模型家族（疑似 Midjourney / Flux / SDXL 风格）`），并在联网反查命中来源标题（例如含 `Midjourney` / `Stable Diffusion` / `DALL-E` / `即梦`）时，在前端或接口中**实时融合反查结果提升模型归因精准度**！
  - 若 `predicted_class == "相机实拍图"` → `疑似相机/手机实拍（元数据已被社媒压缩清除）`
  - 若 `predicted_class == "工程图/平面设计图"` → `疑似 CAD 工程图 / 平面矢量设计稿`

### 3. 主工作台（Tab ①「① 一站式全检与全网查重」）做成极致傻瓜式体验
- 顶部或结果卡片最显眼处，直接用**大字视觉结论条**展示两句大白话：
  - **「判定结论：大概率为 AIGC 生成图（86%）」**（或相机实拍 / 工程图）
  - **「🤖 疑似生成模型：Midjourney v5/v6（82% · 依据：...）」**
- 拖入 1 张或 5 张图（含 `.webp`），**完全不需要填任何字段**，自动立刻出结果！
- 当用户点进 Tab ① 时，把上传区文案改为更直白的大白话：「**把图片拖进来（支持 PNG / JPG / WebP，单张或批量均可）→ 自动识别是不是 AI 图、疑似哪个模型生成、是否全网撞图**」。

### 4. 把 Tab ②「隐式标识写入与核验」也改造成傻瓜式（0 学习成本）
- 左侧提示清楚：**「如果只是想识别图片是不是 AI 生成，请直接用左侧 ① 一站式全检（拖图即测，什么都不用填）。本页用于给自家要发布的 AI 作品写入国标隐式标识。」**
- 右侧表单默认**一键预填好常用默认值**：
  - `生成主体*` 默认填 `墨以文化创作中心`（并提供 3 个一键快捷模板按钮：`墨以文化标准发布` / `即梦·豆包作品` / `Midjourney 商业图`）；
  - `模型` 默认给出下拉/快捷选项（如 `通义万相 Wan 2.7` / `Midjourney v6` / `即梦 Seedream` / `Stable Diffusion`）；
  - 把 `标识值`、`传播主体`、`传播编号`、`预留码一`、`预留码二` 这类让人懵逼的国标冷门字段收进一个折叠区 **`▸ 高级国标扩展字段（可选，默认已自动填好）`**！
  - 上传图片（含 `.webp`）后点击「一键写入合规隐式标识并下载」即可零配置直接成功下载，不再报格式错误！

## 验证要求
1. `python -m py_compile app.py forensics_engine.py web_audit.py`
2. 运行原有 `test_acceptance.py` 全部 PASS；
3. 专项实测：用一张真实 `.webp` 图（可现场用 Pillow 生成带模拟 Midjourney/SD 特征的 `.webp` 测试图）测试 `/api/detect/single`、`/api/similarity/check`、隐式标识写入接口，确认全部 `HTTP 200` 且返回 `forensics.model_attribution`；
4. 重启 `:8025` 服务，用 Playwright 截取新版 Tab ①（展示 AI 判定 + 疑似模型卡片）与 Tab ②（展示傻瓜式简洁表单）保存到 `screenshots/25-foolproof-tab1.png` 和 `screenshots/25-foolproof-tab2.png`。
