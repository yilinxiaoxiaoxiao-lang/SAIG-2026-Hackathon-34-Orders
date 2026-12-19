# Codex 6.3 Astra 精准升级工单：#23《江岸老街故事》(:8023) — 接入 Tavily 实时公开史料联网核查 + DeepSeek 1214 回答（不再动辄“暂无确切资料”）+ 统一语音转写简体化

## 现场痛点
用户在手机端逛到「汉口平和打包厂旧址」时，语音问了一句很正常的地理/历史问题：**「怎麼這樣,是在隔壁的漢江嗎?」**（问它是不是在汉江边），结果系统因为本地静态知识库没写“汉江”这两个字，直接冷冰冰回了 **「暂无确切资料」**！
用户要求：**“难道我人工输入后就不能自动核查内容进行输出了么？”**

## 必须落地的 3 项硬改造（严禁破坏原版 `test_acceptance.py` 5/5 防幻觉拒答与 20/20 问答断言！）

### 1. 接入「本地知识库 → Tavily 实时联网核查公开史料 → DeepSeek 1214 有据回答」三层智能核查链路
- 修改 `orders/order_23_old_street_story/app.py` 的 `POST /api/chat`：
  1. **防幻觉红线前置拦截（保证 `test_acceptance.py` 100% ALL PASS）**：
     - 对明显虚构/鬼怪/外星人/秘道宝藏/无关闲聊/穿越等反例问题，以及 `use_llm=False` 纯离线模式，保持原样严格拒答（`暂无确切资料` / `No verified historical record is available.`）；
  2. **本地知识库优先命中**：命中本地 10 栋建筑事实直接走原有 Humanizer + DeepSeek 互动回答；
  3. **本地未命中但属于真实历史/地理/建筑/周边问题时（`use_llm=True`）**：
     - **不再直接丢出「暂无确切资料」**！而是自动调用 `g:\Workspace\SAGI大赛\shared\web_search_client.tavily_search(query=f"武汉 {building_name} {question}", max_results=3)` 实时检索公开资料；
     - 将检索到的真实摘要 + URL 标题连同当前建筑基础信息交给 **DeepSeek 1214**（带 Humanizer 真人领队口语 Prompt）：
       - 仅依据检索到的真实事实与已知地理常识给出自然口语回答（例如准确纠偏：平和打包厂在青岛路 10 号，紧邻的是**长江**汉口江滩而非汉江，距江滩步行几分钟），并在结尾附 1 句自然追问与 3 个动态 `followups`；
       - 把 Tavily 检索命中的真实公开来源作为带链接的 `sources` 返回（如 `{"id": "W1", "title": "实时联网核查 · ...", "url": "https://..."}`），前端原有出处胶囊自动展示并可点击查原文！
       - 若联网也完全查无实据，才诚实拒答「暂无确切资料」。

### 2. 简繁自动规范化（顺手根治语音识别出繁体字导致匹配失败）
- 在 `#23` 后端收到用户输入问题时，对常见繁体字做轻量简体归一化（或直接让 DeepSeek/Tavily 理解简繁体，绝不因繁体字 `漢江/怎麼` 误判拒答！）；
- 同时更新 `g:\Workspace\SAGI大赛\shared\local_asr.py`：给 `faster-whisper` 加上简体中文 `initial_prompt`（`"以下是普通话简体中文语音，涉及武汉汉口老街、巴公房子、平和打包厂、江汉关、陶仙居热干面。"`），让全赛场 `:8000/api/media/stt` 默认输出规范**简体中文**！

### 3. 验收与重启
1. `python -m py_compile app.py heritage.py ../../shared/local_asr.py`
2. 运行原有 `test_acceptance.py`、`test_tour.py`、`test_heritage.py` 确认 **100% ALL PASS**（特别是 5/5 防幻觉鬼怪/虚构拒答 + 10 题反例依然 100% 拦截！）；
3. **真机实测用户截图原句**：向 `POST http://127.0.0.1:8023/api/chat` 发送 `{"building_id": "pinghe", "question": "怎麼這樣,是在隔壁的漢江嗎?", "use_llm": true}`，验证**不再返回「暂无确切资料」**，而是真实调用 Tavily + DeepSeek 1214 准确回答（指出靠近长江汉口江滩、非汉江）并带真实联网核查出处！
4. 重启 `:8023` 与 `:8000`（让简体 `local_asr.py` 生效），确认两个服务 `/api/health` 均返回 `HTTP 200`。
