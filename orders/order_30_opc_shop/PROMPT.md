# 任务书：SAIG 黑客松订单 #30《OPC 市集摊主一句话开店》

你正在目录 `g:\Workspace\SAGI大赛\orders\order_30_opc_shop` 中工作。
请完整、高质量地开发并验证订单 #30《OPC 市集摊主一句话开店》（T06 数命 SPU 社区，A级 80分，目标冲刺 100 分）。

## 一、核心技术与架构要求
1. **服务框架与端口**：
   - 使用 Python FastAPI + Uvicorn，入口文件 `app.py`，监听 `0.0.0.0:8030`。
   - 必须提供 `GET /api/health`，返回 HTTP 200 与 JSON（包含 `status: "ok"`, `service`, `shop_count`, `llm_model`, `lan_base_url`）。
   - 前端采用精致的现代市集杂志感设计（暖米纸张底色 `#FAF6F0`、砖红 `#B84A39`、松烟墨 `#1F2421`、温润卡片阴影、清晰排版），纯 HTML/CSS/JS（无需构建工具，直接由 FastAPI 提供静态与模板路由），拒绝廉价紫蓝渐变。
2. **共享 LLM 客户端接入**：
   - 必须导入并调用 `g:\Workspace\SAGI大赛\shared\llm_client.py`（通过将 `Path(__file__).resolve().parent.parent.parent / "shared"` 加入 `sys.path`）中的 `async_chat_completion` 与 `extract_json`。
   - 为保证三句话开店在 **10 秒内完成**，调用 LLM 时设置合理超时（例如 `timeout=7.5`），并在 API 异常、超时或输出不可解析时无缝回退到**高质量中文规则解析兜底引擎**，保证 100% 可用且始终在 10 秒内返回。

## 二、100 分完整功能验收标准
### 1. 三句话 10 秒开店（35 分）
- 首页 `static/index.html` 提供直观的「三句话开店工作台」：
  - 支持输入三句口语描述（或点击一键填充演示样例 / 浏览器语音输入按钮）：
    - 第 1 句（卖什么）：如“我做手工桂花米酒和糯米糍，都是当天现做的小份装”
    - 第 2 句（价格/规格）：如“桂花米酒 28 元一瓶 350ml，红糖糯米糍 15 元一盒 4 颗”
    - 第 3 句（特色/取货方式）：如“在黎黄陂路 B 区 08 号摊位，每天 14:00-21:00 现场自提，微甜不腻”
  - 同时也兼容在单文本框中一次输入一段话。
- 后端 `POST /api/shops/generate`：
  - 返回完整结构化店铺对象：
    - `shop_id`, `name`, `tagline`, `category`, `booth_location`, `pickup_hours`, `pickup_method`, `story`, `theme_color`, `accent_color`, `badge_text`
    - `products`: 至少 2 个商品卡片（如果摊主只提了 1 个商品，也允许 1~3 个，尽量准确拆分口语中的每一款商品），每个商品含 `id`, `name`, `price`, `unit`, `spec`, `ingredients_or_material`, `description`, `tags`, `stock_note`, `icon_type`
    - `faq`: 3~4 条常见问答
    - `compliance_report`: `{ "passed": true, "rewritten_count": int, "hits": [{"original": "...", "replacement": "...", "field": "..."}] }`
    - `generation_ms`, `generation_mode` (`"llm"` 或 `"rule_fallback"`)
    - `share_url`, `lan_url`, `qrcode_url`
  - 自动持久化保存到 `data/generated_shops.json`，重启后仍可访问。

### 2. 红线防线（碰了 0 分）：商品描述绝不夸大
- 创建独立合规模块 `compliance.py`（并在 `app.py` 中对所有生成结果、样例校验、客服回复强制调用）：
  - 定义完整的广告法极限词与夸大词词库及合规改写映射表，至少覆盖：
    - `最正宗` -> `传统风味`
    - `全网最低` -> `亲民定价`
    - `全网第一` / `销量第一` / `全城第一` / `第一` -> `人气口碑款` / `精选款`
    - `绝对` -> `注重`
    - `包治百病` / `包治` / `根治` -> `日常舒缓体验（非医疗用途）`
    - `顶级` -> `优选`
    - `极致` -> `细腻`
    - `独一无二` -> `各具手作纹理`
    - `史无前例` -> `诚意新作`
    - `百分百` / `100%` -> `用心挑选`
    - `最好喝` / `最好吃` / `最好用` / `全城最好` -> `口碑推荐`
    - `无敌` / `秒杀一切` -> `高性价比`
    - `万能` -> `多场景适用`
    - `特效` / `神效` / `药到病除` / `防癌` / `抗癌` / `立竿见影` -> `日常风味/生活体验（不涉及医疗功效）`
    - `永不褪色` / `永久` -> `日常耐用`
    - `绝不过敏` -> `温和配方（敏感肌请先局部试用）`
    - `国家级` / `世界级` -> `匠心品质`
  - 提供 `sanitize_text(text, field_name)`、`sanitize_shop_data(shop_dict)` 和 `contains_banned_terms(text)` 函数。
  - 确保经 `sanitize_shop_data` 处理后的店铺所有字段（含店名、标语、故事、所有商品名称/描述/规格/材质/标签、FAQ）中**绝对不包含任何违禁夸大词**，且在前端店铺页和开店结果页醒目展示「合规护盾：0 夸大描述」状态及改写明细。

### 3. 专属店铺客服智能体（25 分）
- 后端 `POST /api/shops/{shop_id}/chat`，请求体 `{"question": "...", "history": [...]}`。
- 返回 `{"answer": "...", "mode": "llm" | "rule_fallback", "compliance_checked": true, "matched_fields": [...]}`。
- 严格基于当前店铺 JSON 档案回答，禁止编造不存在的商品、价格、折扣、优惠或医疗功效：
  - 能准确回答：商品价格、成分/材质、规格、摊位位置、取货时间与方式、保存/使用建议。
  - 面对“有没有隐藏优惠/能不能打五折/买一送一”等问题：明确告知按标价明码实价，无未公示的额外优惠（严禁编造优惠）。
  - 面对“能治失眠/包治皮肤病/神奇功效”等问题：明确告知为日常手作/文创/饮品体验，不具备医疗功效。
  - 无论 LLM 回复还是规则兜底回复，最终输出前必须通过 `compliance.sanitize_text` 过滤。

### 4. 扫码分享 + 独立移动优先店铺页（20 分）
- 独立店铺页路由：`GET /shop/{shop_id}`（返回 `static/shop.html`，由页面通过 `/api/shops/{shop_id}` 加载渲染；如店铺不存在返回清晰 404 页）。
- 二维码接口：`GET /api/shops/{shop_id}/qrcode`，使用 `qrcode` + `Pillow` 动态生成高对比度 PNG 二维码，编码内容为真实可访问的局域网/当前主机 URL（如 `http://<LAN_IP>:8030/shop/{shop_id}`，支持 `?base_url=...` 覆盖）。
- 移动优先独立店铺页 `static/shop.html` 需美观精致，包含：
  - 顶部市集风格店铺头图卡片（店名、副标题、品类标签、合规护盾徽章、返回市集大厅按钮）
  - 摊位信息条（位置、取货时间、取货方式）
  - 精致商品卡片列表（每个商品带专属 SVG 视觉图标、价格、规格、成分/材质说明、无夸大描述、点击“问客服这款”一键带入客服提问）
  - 扫码分享模块（直接展示真实 PNG 二维码图片、可复制的店铺链接、局域网扫码提示）
  - 专属店铺 AI 客服互动区（支持快捷提问胶囊 + 对话流 + 输入发送）

### 5. 预置 5 个黎黄陂路 OPC 市集样例店铺
- 写入 `data/sample_shops.json`，包含 5 个高质量、真实感强、细节完备、0 夸大词的黎黄陂路 OPC 市集样例店铺：
  1. `lihuangpi-leather`：手作皮具（如「坡上植鞣·手作皮具工坊」）
  2. `hankou-postcards`：汉口老街明信片（如「旧租界印记·汉口老街明信片铺」）
  3. `yulan-aroma`：手作香薰（如「檐下浮香·天然大豆蜡香薰」）
  4. `jianghan-coffee`：独立咖啡挂耳（如「巴公房角·独立烘焙咖啡挂耳」）
  5. `retro-film-lab`：复古胶片冲印（如「老街暗房·复古胶片冲印社」）
- 每个样例店铺至少包含 3 款商品，每款商品都有清晰的价格、规格、成分/材质、无夸大描述、摊位位置、取货时间与 FAQ。

### 6. 交付文档与自动化验收测试（20 分）
- `ONE_PAGER.md`：项目一页纸说明（背景痛点、三句话10秒开店方案、防夸大合规护盾技术设计、专属客服防幻觉机制、黎黄陂路OPC市集落地价值、技术架构与扩展计划）。
- `DEMO_SCRIPT_5MIN.md`：5 分钟路演演示脚本（分时间段 0:00-5:00，含操作步骤、解说词、故意输入夸大词触发红线拦截的高光演示、扫码与客服实测演示、评委高频 Q&A 预案）。
- `test_acceptance.py`：使用 `fastapi.testclient.TestClient` 编写完整自动化验收测试（可独立直接运行 `python test_acceptance.py`），逐项断言并打印清晰 PASS 报告：
  1. `GET /api/health` 返回 200 且 `status == "ok"`
  2. `GET /api/shops` 返回至少 5 个预置黎黄陂路样例店铺，逐一访问 `GET /shop/{shop_id}` 和 `GET /api/shops/{shop_id}` 均返回 200，且所有样例店铺字段 0 夸大词
  3. 三句话开店测试（正常输入 + 含“最正宗、全网最低、第一、包治、绝对”的红线对抗输入）：验证耗时 < 10 秒、返回完整店铺与商品列表、生成结果与持久化数据中 **0 夸大词残留**、`compliance_report.rewritten_count >= 4`
  4. 专属店铺客服智能体测试：分别提问价格、成分/材质、摊位位置与取货时间、以及“有没有隐藏五折优惠”“能不能包治失眠”，验证回答准确命中关键事实、不编造优惠、不残留夸大词
  5. 扫码分享二维码测试：`GET /api/shops/{shop_id}/qrcode` 返回 200、`image/png`、可被 `PIL.Image` 打开且尺寸正常

## 三、执行与自检要求
- 所有文件使用 UTF-8 编码写入。
- 完成后务必在工作目录下执行：
  1. `python -m py_compile app.py compliance.py test_acceptance.py`
  2. `python test_acceptance.py`
- 确保全部测试 PASS 且无报错。
