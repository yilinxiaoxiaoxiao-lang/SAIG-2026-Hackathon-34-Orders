# 江岸老街故事｜把汉口的街角读给你听

**SAIG #23 · T04 江岸区墨以文化 · B 级**　[打开导览](http://127.0.0.1:8023/)　[核对出处](SOURCES_LIST.md)　[五分钟演示](DEMO_SCRIPT_5MIN.md)

“你猜，兄弟俩谁是‘巴公’？”在巴公房子这一站，点“我猜两兄弟都叫巴公”，领队会说起“大巴公”和“小巴公”的来历，再问你有没有注意到红砖墙上的拱券。[查看实测界面](screenshots/23-humanized-tour.png)

## 手机漫游

[打开手机导览端](http://127.0.0.1:8023/mobile) · [投屏预览](screenshots/23-mobile-frame.png) · [手机实景](screenshots/23-mobile-390.png) · [地图选站](screenshots/23-mobile-map.png)

宽度超过 640px 时，右侧的 390×844 手机框可以直接操作。点左侧「切换纯手机全屏」隐藏外框，点右上角箭头返回。窄屏自动铺满。桌面首页顶部也有「手机导览端」入口。

点「10站建筑」按照片和年代选站。在「实景历史」里左右滑动换照片，点大图查看完整原图和来源。切到「高德地图」点编号换站，虚线和步行距离为估算，实际路线请打开高德导航。底图加载失败时显示街区示意。点「自动领读」可连续听讲解和新回复，点回答下方的出处可查看依据和原文链接。

手机访问电脑上的服务时，请将链接中的 127.0.0.1 换成电脑可达的局域网地址。语音提问按本机演示配置连接到访问设备的 `127.0.0.1:8000`。普通手机通过局域网 HTTP 访问时，无法直接使用电脑的离线 Whisper，可使用文字或快捷回复。

## 游客怎么用

1. **找楼**　按中英文名称、旧称、街道或年份筛选。手机点顶部的目录图标打开图录。
2. **接着聊**　每站从眼前的细节问起，聊到人物和往事，再看修缮、保护或今天的街址。点三个选项中的一个，也可以打字，或用麦克风说完、核对文字后发送。三轮有效问答后可点下一站，也可留在原地继续问。换站或重置会清空本站对话。
3. **边走边听**　“🔊 自动语音领读”默认关闭。点开就读当前讲解，接下来自动读新回复和新站开场。可暂停、继续、调速，或单点小喇叭。自动模式按问题语言作答。
4. **查证**　点回答下的编号查看出处。点“史实出处”查当前建筑，顶部书本可查看全部 23 条资料并下载清单。

## 十站与资料口径

江岸区九站包括巴公房子、八七会议会址、宋庆龄汉口旧居、汉口中共中央机关旧址、平和打包厂、新泰大楼、黎黄陂路街头博物馆的源泰洋行旧址、惠罗公司旧址和盐业银行大楼。指定名单中的江汉关大楼位于**江汉区**，作为跨区延伸点保留。[江岸区名录](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml) · [江汉区名录](https://www.jianghan.gov.cn/zfxxgk/fdzdgknr/gysyjs/ggwhfw/ggwhtyfw/202304/t20230427_2192808.shtml)

- 「俄国巡捕房」保留作旧称，当前名录采用源泰洋行旧址。惠罗公司采用市政府目录的 1920 年，同时列出报道中的 1915 年。新泰大楼以现楼落成年为准。机关旧址保留「约」字，盐业银行只确认兴建年代。
- 问答先匹配站点、支持的问法和事实字段。没有证据、涉及私生活或混入未收录内容时，固定回复「暂无确切资料」或“No verified historical record is available.”。此时徽章仅说明核查范围。系统会保守拒答部分没覆盖的句式。
- DeepSeek 1214 根据本站对话选择已核对的回答和追问。服务端逐字检查候选内容，按知识库匹配出处。模型超时或输出不合规时，直接用本站预设讲解。插画为 AI 示意。

## 运行与复验

在项目目录运行以下命令。当前环境已有依赖。新环境先执行 `python -m pip install -r requirements.txt`。

```powershell
python -m py_compile app.py test_acceptance.py
python test_acceptance.py
python test_tour.py
python app.py
```

服务监听 `0.0.0.0:8023`。另开终端执行 `python test_acceptance.py --live` 检查运行中的服务和模型路径。默认验收使用 FastAPI 测试客户端，独立检查本地检索，并用模拟响应测试模型越界与故障。两种模式均校验中英各 10 题、5 道拒答题、10 道追加反例、出处对应和下载内容。[本次本地验收](verification/tour-local.txt) · [三轮浏览器实测](verification/tour-browser.txt)

**接口**　[健康状态](http://127.0.0.1:8023/api/health) · [建筑库](http://127.0.0.1:8023/api/buildings) · [出处与字段映射](http://127.0.0.1:8023/api/sources) · [下载](http://127.0.0.1:8023/SOURCES_LIST.md) · [接口定义](http://127.0.0.1:8023/openapi.json)

`POST /api/ask` 与 `POST /api/chat` 均接受下列请求。省略 `building_id` 时请在问题里写出建筑名。`lang` 支持 `zh`、`en`、`auto`。设 `use_llm` 为 `false` 可只查本地。

```json
{"building_id":"bagong","question":"Who built it?","lang":"auto","use_llm":true}
```

**互动接口**　`/api/buildings` 提供 `opener_options` 和 `opener_options_en`。`/api/chat` 的 `history` 按时间排列，每项含 `role`（user 或 assistant）和 `content`，本轮问题单独放在 `question`。成功时 `answer` 含领队追问，`passages` 保留依据原文，`followups` 给出三个回复。第三轮起返回 `next_stop` 和 `next_stop_id`。拒答时 `refused` 为 true，不计入轮数。只需史料原文可用 `/api/ask`。

**双语语音**　`POST /api/tts` 接收 `{"text":"这里是巴公房子。","lang":"zh"}`，语言可选 `zh` 或 `en`。服务清理空白后取前 400 字符以内的完整句，未命中缓存时通过 `shared/openai_media_client.py` 将朗读文本发送至百炼。Cherry 为 AI 合成声。WAV 按模型、音色、语言和文本的 SHA-256 保存到 `data/tts_cache/`，重复播放优先读取内存或磁盘。服务不可用时返回 503，页面尝试浏览器朗读。

**部署边界**　导览前端不引用外部 CDN。模型配置由项目上两级的 `shared/llm_client.py` 读取，缺少共享模块时可独立运行本地问答。原文跳转、模型和部分浏览器的语音识别需要联网。语音输入请使用 localhost、127.0.0.1 或 HTTPS，并允许麦克风。语音输入依赖本机 8000 端口的语音识别服务。互动模式会将本站聊天历史、当前问题和候选讲解发送给模型，请避免输入私人信息。
