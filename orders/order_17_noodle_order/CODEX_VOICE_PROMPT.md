# Codex 6.3 Astra 工单：为 #17 陶仙居扫码点单智能体(:8017) 接入阿里云百炼实时语音助手（适老化桌面端 + 手机扫码端）

## 核心目标
让老人也能零门槛语音点单：将已实测打通的 **阿里云百炼 `qwen3-tts-flash`（Cherry 温暖真人女声）** 接入 `#17` 后端与前端（同时覆盖桌面端 `static/index.html` + `static/order.js` 与手机扫码端 `mobile_order.html`）。

## 必须遵守的约束
1. 复用公共模块 `g:\Workspace\SAGI大赛\shared\openai_media_client.py` 中的 `generate_tts_bailian(text, voice="Cherry")`。
2. 严守广告法红线：所有送去合成语音的文本必须先经过 `app.py` 的 `safe(text)` 检查，绝不含极限词或养生疗效词。
3. 绝不破坏原有 `test_acceptance.py`（必须全部 PASS）与现有订单/后厨功能。

## 具体落地任务
1. **后端 `orders/order_17_noodle_order/app.py` 新增百炼实时语音接口**：
   - `POST /api/voice/speak`：接收 `{"text": "..."}`（限 240 字），先做 `safe(text)` 检查；使用内存/磁盘按 SHA-256 哈希缓存生成的音频（避免重复朗读菜单耗费时间与额度），未命中时调用 `generate_tts_bailian(text)`，返回 `Response(content=audio_bytes, media_type="audio/wav")`（若百炼临时异常则优雅返回 503 让前端无缝回退浏览器 `speechSynthesis`，绝不报错卡死）。
2. **桌面端（`static/index.html` + `static/order.js`）升级**：
   - 将现有的「🔊 听菜单」按钮改为优先调用 `POST /api/voice/speak` 用百炼真人女声朗读今日热卖菜单与价格；
   - 在顶部工具栏和页面显眼处增加 **「🎙️ 语音点单助手」** 适老化大按钮（带播报开关「🔊 自动语音播报」默认开启）：
     - 点击可直接用中文语音说想吃什么（调用 Web Speech API 识别），自动提交 `/api/chat` 获取推荐，并用百炼 `qwen3-tts-flash` 温暖真人女声朗读推荐回复；
     - 确认下单成功后，自动用百炼真人女声播报取餐号与总价（如“下单成功，您的取餐号是 XXX，一共 XX 元，请稍候”）。
3. **手机扫码端（`mobile_order.html`）同步接入**：
   - 手机端顶部新增 **「🔊 听菜单」** 按钮；
   - 手机端「帮我选」与「下单成功」后同样调用 `/api/voice/speak` 自动用百炼真人女声播报（在线走百炼真人语音，纯离线双击时无缝回退浏览器语音）。
4. **验证与重启**：
   - `python -m py_compile app.py`
   - 重启 `:8017` 服务，实测 `POST http://127.0.0.1:8017/api/voice/speak` 返回 `HTTP 200` 且音频字节数 > 10000；
   - 更新 `orders/order_17_noodle_order/ONE_PAGER.md` 记录适老化百炼实时语音助手升级亮点。
