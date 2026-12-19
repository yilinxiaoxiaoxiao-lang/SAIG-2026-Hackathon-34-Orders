# Codex 6.3 Astra 工单：升级 #24 墨以文化《文化活动策划与报名助手》(:8024) 为实时活引擎策展工作台

## 核心目标
借鉴同发单方（T04 墨以文化）的 `#22`《江岸街景录》（`orders/order_22_cultural_merch/static/index.html`）高级博物馆策展美学与“真 API 实时驱动”思路，把 `#24` 从静态模板展示彻底升级为 **Tavily + DeepSeek 1214 + 阿里云百炼 `wan2.7-image` 实时驱动的文化活动策划与海报生成工作台**。

## 必须遵守的硬约束
1. **100% 兼容原有所有接口与验收测试**：执行 `python test_acceptance.py` 必须全部 PASS（保留报名、签到、二维码、自动提醒、一页复盘、PII 脱敏、广告极限词检查）。
2. **复用项目已验证的公共 API 客户端**（位于 `g:\Workspace\SAGI大赛\shared\`）：
   - `shared.web_search_client.tavily_search`（全网实时检索文化地标与活动灵感）
   - `shared.llm_client.chat_completion`（主办方 DeepSeek 1214 实时生成策划案与三渠道文案）
   - `shared.openai_media_client.generate_image_bailian`（阿里云百炼 `wan2.7-image` 实时生成商业级活动主视觉海报，已实测 20 秒出 2MB 大图）

## 具体升级需求
1. **后端新增实时 AI 驱动接口（在 `app.py` / `poster_engine.py`）**：
   - 升级创建活动 / 策划生成流程，并新增以下实时接口：
     - `POST /api/events/{event_id}/ai-poster`：接收 `style`（如 `红砖木刻版画风` / `民国烫金沙龙风` / `宣纸水彩手作风` / `暖金胶片实拍风`）和可选 `custom_prompt`，调用 `generate_image_bailian` 生成高颜值商业活动主视觉背景图，用 Pillow 优雅叠印活动标题、时间、地点、报名二维码及底部 `AI 生成示意 · 墨以文化` 合规角标，保存到磁盘并立刻返回最新海报 URL（覆盖/更新当前活动海报，刷新不丢）。
     - `POST /api/events/{event_id}/ai-copy`：接收 `channel`（`wechat_mp` / `xiaohongshu` / `moments`）和 `tone`（`文艺策展风` / `小红书高互动种草` / `朋友圈极简邀约`），调用 **Tavily + DeepSeek 1214** 实时改写该渠道文案，并通过原有广告法极限词过滤函数净化后写回数据库并返回。
   - **预先为默认示例活动调用一次 `generate_image_bailian` 生成一张高颜值商业海报**（保存为默认示例活动海报，让首屏打开就惊艳，告别简陋程序色块！）。
2. **前端 `static/index.html` 借鉴 `#22` 策展美学全面升级**：
   - **顶部策展级双栏工作台（仿 `#22`）**：左侧大标题 + 墨以朱砂印章 + 活动实时状态；右侧「⚡ 一句话 AI 策划活动」快捷创建区（输入活动主题、地点、人数、预算，支持 🎤 中文语音输入，一键触发 Tavily + DeepSeek 1214 + 百炼生图全流程！）。
   - **新增「📚 已策划活动图库（带海报缩略图 · 独立切换）」横向卡片栏**（仿 `#22` 的 `SAVED LIBRARY`），点击任意活动卡片 0 秒切换整套策划、文案、海报、报名与复盘。
   - **「多渠道文案」标签页动起来**：每个渠道（公众号/小红书/朋友圈）顶部增加 **「✨ DeepSeek 1214 实时重写」** + 3 种口吻切换按钮，点击实时刷新文案并展示极限词过滤结果。
   - **「活动海报」标签页动起来**：增加 **4 种美学画风按钮**（红砖木刻版画 / 民国烫金沙龙 / 宣纸水彩手作 / 暖金胶片实拍）+ 自定义画面描述输入框 + **「🎨 百炼 AI 实时重绘活动海报」** 按钮，当场生成带二维码的高清印刷级活动海报并支持一键下载。
   - 保留 `<!-- SAIG_GLOBAL_PROGRESS_HUD -->` 全局实时进度条。
3. **验证与重启**：
   - 运行 `python -m py_compile` 校验全部改动文件；
   - 运行 `python test_acceptance.py` 确认原有全部验收测试 100% PASS；
   - 重启 `:8024` 端口服务，实测 `GET /api/health`、`POST /api/events/{id}/ai-copy` 与海报访问均返回 `HTTP 200`；
   - 最后更新 `orders/order_24_event_plan/ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md` 记录本次升级亮点。
