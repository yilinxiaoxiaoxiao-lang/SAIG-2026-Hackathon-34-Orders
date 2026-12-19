# Codex 6.3 Astra 全场排查与系统性升级工单：统一语音识别底座（覆盖全部 9 个语音项目）+ 全部图片上传项目兼容 WebP/BMP

## 背景
用户在现场实测发现两类跨项目共性痛点，要求把**所有存在同样问题的项目一次性全部优化掉**：
1. **语音输入共性痛点**：Windows Edge/Chrome 原生 `SpeechRecognition` 因缺少本机离线中文语音包而普遍报错。全盘扫描发现共有 9 个项目使用了 `SpeechRecognition`：`#17, #18, #23, #24, #26, #30, #31, #33, #34`。（**注意：`order_18_voice_ledger` 和 `order_33_capsule` 当前另有并行任务在施工，本次严禁修改这两个目录内的文件，等它们完成后可一键接入统一底座！**）
2. **图片上传格式共性痛点**：用户从网上随手保存的 `.webp` 图片在部分接口报格式无效。全盘扫描发现 9 个待检查项目：`order_01_crowd_risk`, `order_02_traffic_flow`, `order_04_fight_detect`, `order_06_knife_detect`, `order_07_cross_cam_trace`, `order_08_mask_package`, `order_26_event_3d`, `order_28_site_checkin`, `order_29_print`。

## 任务 1：建设全赛场统一的「真麦克风 + 本地离线中文 Whisper」语音底座（零欠费、零系统语音包依赖）
1. **新建 `shared/local_asr.py`**：
   - 使用本机 `ffmpeg`（`shutil.which("ffmpeg")`）把前端录制的 `.webm / .ogg / .wav / .mp3 / .m4a` 转为 `16kHz 单声道 WAV`；
   - 优先调用本机免费离线 `faster-whisper`（`base` 模型，`language="zh"`；如果尚未安装则先用当前 Python `pip install faster-whisper` 安装）；若环境变量配了 OpenAI Key 也可自动回退 `shared.openai_media_client.transcribe_audio_openai`；
   - 提供 `transcribe_audio_bytes(data: bytes, filename: str, prompt: str = "") -> dict` 返回 `{"ok": True, "text": "...", "engine": "..."}`。
2. **升级总控门户 `portal/server.py`（`:8000`）**：
   - 允许 CORS（`CORSMiddleware` 允许 `http://127.0.0.1:*` / `http://localhost:*` 访问 `/api/media/stt`）；
   - 升级 `POST /api/media/stt` 优先走 `shared.local_asr.transcribe_audio_bytes`（这样即使没配 OpenAI Key、百炼欠费，也能 100% 免费本机离线中文识别！）；
   - 新增静态路由 `GET /api/voice-polyfill.js`（带 `application/javascript` 与 CORS 头），下发全局通用语音 Polyfill 脚本 `shared/saig_voice_polyfill.js`。
3. **编写 `shared/saig_voice_polyfill.js`**：
   - 优雅接管 `window.SpeechRecognition` 与 `window.webkitSpeechRecognition`（保留标准 `lang / interimResults / continuous / start() / stop() / abort() / onstart / onresult / onerror / onend` 全部接口）；
   - 当任何项目点击语音按钮调用 `rec.start()` 时：
     - 使用浏览器原生 `navigator.mediaDevices.getUserMedia({audio:true})` + `MediaRecorder` 进行真实麦克风录音；
     - 在页面底部中央弹出一个精致的深色悬浮录音胶囊：**「🎙️ 正在录音 00:02 · 点击「完成识别」转中文」**（含「完成识别」「取消」按钮，并支持 15 秒自动防忘停）；
     - 停止后把音频 POST 到 `http://127.0.0.1:8000/api/media/stt`；
     - 收到识别中文文本后，按标准 `SpeechRecognitionEvent` 结构回调 `onresult` 并触发 `onend` —— **无需改写各个项目原有的业务监听代码，所有语音按钮立刻变成真麦克风 + 本地离线中文识别**！
4. **接入以下 7 个语音项目**（跳过正在施工的 `#18` 和 `#33`）：
   - `order_17_noodle_order`（含 `static/index.html` 与 `mobile_order.html`）
   - `order_23_old_street_story`
   - `order_24_event_plan`
   - `order_26_event_3d`
   - `order_30_opc_shop`
   - `order_31_ai_diag`
   - `order_34_cafe_shift`
   - 在它们的入口 HTML `<head>` 中幂等注入 `<script src="http://127.0.0.1:8000/api/voice-polyfill.js"></script>`（放在业务脚本之前执行，保证页面初始化时就能拿到升级版 `SpeechRecognition`）。

## 任务 2：全盘排查并放开 9 个图片上传项目的 `.webp` / `.bmp` 兼容
逐一检查以下 9 个项目：`order_01_crowd_risk`, `order_02_traffic_flow`, `order_04_fight_detect`, `order_06_knife_detect`, `order_07_cross_cam_trace`, `order_08_mask_package`, `order_26_event_3d`, `order_28_site_checkin`, `order_29_print`：
1. 检查后端 `Image.open(..., formats=...)`、后缀名白名单（`.png/.jpg/.jpeg`）与 `content_type` 校验：若有排斥 `.webp` 或 `.bmp` 的，全部放开兼容（使用 Pillow 自动转为 RGB 处理，不破坏任何原有逻辑）；
2. 检查前端 `<input type="file" accept="...">`，确保允许选择 `.webp`（如 `image/png,image/jpeg,image/webp,image/bmp` 或 `image/*`）；
3. **严守 T01 红线**：`order_01/02/04/06/07/08` 严禁引入任何联网外调，保持 100% 离线！

## 验证与重启要求
1. 对所有修改过的 `.py` 文件执行 `python -m py_compile` 全部通过；
2. 重启总控门户 `:8000` 及所有后端被修改过的项目端口，确认 `/api/health` 全部 `HTTP 200`；
3. 端到端实测 `POST http://127.0.0.1:8000/api/media/stt`（用一段真实中文语音 WAV 实测转写成功，返回非空中文文本）；
4. 用真实 `.webp` 测试图抽检至少 3 个放开兼容的图片上传接口（如 `#26`、 `#29`、 `#01`），全部返回 `HTTP 200`；
5. 输出清晰的改动清单与验证结果表。
