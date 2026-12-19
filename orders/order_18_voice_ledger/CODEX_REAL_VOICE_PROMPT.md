# Codex 6.3 Astra 紧急修复工单：#18《陶仙居语音记账与原料看板》(:8018) — 真麦克风录音 + 本地 Whisper / 云端多引擎中文语音转文字（根治“浏览器缺少本机中文语音识别”报错）

## 现场问题
用户在 `http://127.0.0.1:8018` 点击「语音记账 → 语音输入」时，页面报橙色提示：**「浏览器缺少本机中文语音识别，请安装离线中文语音包，或使用文字和示例。」**，导致无法直接对着电脑麦克风说话记账！

## 根治方案（必须真能录音、真能转文字、不依赖 Windows 离线语音包）
1. **后端新增真实中文语音转文字接口 `POST /api/voice/transcribe`**：
   - 接收前端录制的麦克风音频文件（`multipart/form-data`，字段 `file`，支持 `.webm` / `.ogg` / `.wav` / `.mp3` / `.m4a`）；
   - 使用本机已安装的 `ffmpeg`（`shutil.which("ffmpeg")`）将任意上传音频转为 `16kHz 单声道 WAV`；
   - **多引擎自动路由（保证 100% 稳定可用）**：
     - **首选（免费本机离线，零欠费风险）**：先在本机 Python 环境安装并缓存 `faster-whisper`（如已安装则直接复用，使用 `base` 模型 + `language="zh"` + `initial_prompt="陶仙居热干面、鱼籽炸酱面、牛肉面、碱面、芝麻酱、葱花、豆皮、面窝、卖了、进了、花了、块钱、斤"`，专门提高餐饮记账词准确率！首次加载可惰性初始化并打印日志）；
     - **备选（若 `.env` 已配 OpenAI Key 或百炼可用）**：调用 `g:\Workspace\SAGI大赛\shared\openai_media_client.py` 的 `transcribe_audio_openai`；
   - 返回：`{"ok": true, "text": "识别出的中文句子", "engine": "faster-whisper-base", "duration_sec": 3.2}`。
   - **绝不破坏原有接口和 `test_acceptance.py` 任何断言**！

2. **前端「语音记账」弹窗彻底重构语音输入交互**：
   - **删除/替换原先依赖 `window.SpeechRecognition` 导致的“缺少离线中文语音包”报错拦截**！
   - 只要浏览器支持 `navigator.mediaDevices.getUserMedia` + `MediaRecorder`（在 `http://127.0.0.1:8018` 下 Edge / Chrome 100% 原生支持！）：
     - 点击 **「🎙️ 开始语音记账」** → 立刻请求麦克风并开始真实录音，按钮变为红色脉冲状态 **「⏹ 正在录音 (00:03)… 点击结束并识别」**；
     - 点击结束 → 自动上传音频到 `POST /api/voice/transcribe`（显示“正在转写中文语音…”）→ 识别出的文字自动填入文本框，并**自动触发「识别流水」**弹出结构化记账确认卡片！
   - 在弹窗底部顺手增加一个 **「📁 上传语音文件 (.wav/.mp3/.m4a)」** 快捷按钮（万一黑客松现场太吵没法用麦克风，可以直接拖一段录音文件演示真语音转文字！）；
   - 同时保留「试试示例」按钮，并在页面说明中清晰标注当前使用的语音识别引擎（例如 `本地离线 Whisper 中文语音引擎就绪`）。

3. **端到端实测验证**：
   - `python -m py_compile` 所有改动文件；
   - 运行原有 `test_acceptance.py` 确认 **ALL PASS**；
   - **真音频端到端实测**：用 Python 合成一段真实的中文语音 WAV（可用 Windows SAPI `System.Speech.Synthesis` 或 `pyttsx3` 或现有音频，朗读“卖了八碗热干面，每碗八块，进了五斤葱花花了十八元”），真实 `POST http://127.0.0.1:8018/api/voice/transcribe`，验证返回 `HTTP 200` 且识别文本准确包含核心菜品/金额，再送入解析流水接口验证出账成功！
   - 重启 `:8018` 服务，用 Playwright 截取新版「语音记账」弹窗截图保存到 `screenshots/18-real-voice.png`，确认页面上**不再出现**「缺少本机中文语音识别」报错！
   - 同步更新 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`。
