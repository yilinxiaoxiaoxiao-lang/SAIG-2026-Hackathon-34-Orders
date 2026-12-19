# Codex 6.3 Astra 升级工单：#23《江岸老街故事》(:8023) — 接入阿里云百炼 `qwen3-tts-flash` 真人双语讲解员语音

## 核心需求
用户希望 `#23` 江岸老街故事的「▶ 播放讲解」和「老街讲解员」每条回答的朗读按钮，不再使用生硬的浏览器机械音，而是直接接入已实测可用的 **阿里云百炼 `qwen3-tts-flash`（Cherry 温暖真人讲解员女声，中英文双语均支持）**！

## 具体改造要求
1. **后端 `app.py` 新增百炼实时导览语音接口 `POST /api/tts`**：
   - 复用 `g:\Workspace\SAGI大赛\shared\openai_media_client.py` 中的 `generate_tts_bailian(text, voice="Cherry")`；
   - 接收 `{"text": "...", "lang": "zh" | "en"}`（自动清理多余换行，限 400 字内；若超长可智能按句号截断或分段拼接）；
   - 加入 **本地磁盘/内存 SHA-256 音频缓存**（存在 `data/tts_cache/`）：同一栋老建筑的导览词首次合成后永久秒播，0 延迟且省额度；
   - 返回 `Response(content=audio_bytes, media_type="audio/wav", headers={"X-TTS-Engine": "bailian-qwen3-tts-flash"})`；
   - 若百炼临时不可用则返回 `503` 让前端优雅回退浏览器 `speechSynthesis`，绝不卡死。
2. **前端接入百炼真人语音播放（支持 1.0x / 1.25x / 1.5x 倍速与随时暂停）**：
   - 点击顶部主按钮 **「▶ 播放讲解」** 以及讲解员每条回答下方的朗读按钮时，优先调用 `POST /api/tts` 获取百炼真人音频并用 HTML5 `Audio` 播放；
   - 完美联动页面现有的倍速按钮（`audio.playbackRate = speed`）、停止/切换建筑自动打断上一条音频、以及播放中动画状态；
   - 播放时在按钮旁轻标 `🎙️ 百炼真人讲解`，仅在接口异常时自动回退浏览器语音；
   - **保留页面已注入的 `saig_voice_polyfill.js` 与 `<!-- SAIG_GLOBAL_PROGRESS_HUD -->`，不要误删！**
3. **验证与重启**：
   - `python -m py_compile app.py`
   - 运行原有 `test_acceptance.py` 确认 **ALL PASS**；
   - 重启 `:8023` 服务，真机实测 `POST http://127.0.0.1:8023/api/tts` 合成巴公房子中文讲解词与英文讲解词，验证均返回 `HTTP 200` 且音频字节数 > 10000，二次请求命中缓存耗时 < 50ms；
   - 同步更新 `ONE_PAGER.md` 记录百炼真人双语讲解语音亮点。
