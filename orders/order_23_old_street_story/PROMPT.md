你是 SAIG 黑客松高级全栈工程师，负责完成订单 #23《江岸老街故事讲解智能体》（T04 江岸区墨以文化，B级 60分）。

工作目录：`g:\Workspace\SAGI大赛\orders\order_23_old_street_story`
服务端口：`8023`（必须提供 `GET /api/health` 返回 200）。

### 定制视觉设计规范（必须严格执行）
- 面向**江岸区墨以文化 · 汉口百年老街文旅导览**，采用「宣纸米白(`#faf6ef`) + 百年红砖朱砂(`#9e3a2b`) + 汉口石青墨绿(`#1f4d4a`) + 典雅衬线标题」的博物馆级人文策展界面，左侧为 10 栋江岸老建筑精美卡片与年代时间轴，右侧为沉浸式中英文双语语音讲解对话框与史实出处侧栏，零外部 CDN 依赖。

### 100 分验收标准
1. **覆盖 10 栋武汉江岸区真实历史老建筑**（`data/buildings_kb.json`，中英文双语）：巴公房子、八七会议会址、宋庆龄汉口旧居、汉口中共中央机关旧址、汉口平和打包厂旧址、汉口江汉关大楼、汉口新泰大楼、黎黄陂路街头博物馆（俄国巡捕房旧址）、汉口惠罗公司旧址、汉口盐业银行大楼；每栋含建成年份、建筑风格、保护级别、中英文导览词与严格公开出处。
2. **中英文双语语音讲解与问答**（35分）：支持中/英/自动切换、浏览器 `speechSynthesis` 中英文双语朗读、语音提问（`Web Speech Recognition` + 快捷提问兜底），接入 `g:\Workspace\SAGI大赛\shared\llm_client.py`（DeepSeek 1214 RAG + 本地知识库精准检索兜底），20 道中英文测试问准确率 ≥ 19/20（标准 ≥ 17/20）。
3. **每条史实标出处 + 独立《史实出处清单》**（30分）：所有回答必附带公开文献/文保公告出处徽章，提供 `/api/sources` 与 `SOURCES_LIST.md` 一键查看下载。
4. **零编造防幻觉红线**（20分）：遇到知识库无确切依据的问题（如虚构建筑、野史秘闻、未公开私人八卦），系统强制回答“暂无确切资料”（英文 “No verified historical record is available.”），严禁编造史实或戏说历史人物！
5. 完整 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`（15分）。

### 交付物与验证
- `app.py`（FastAPI + `static/index.html`，监听 `0.0.0.0:8023`）
- `data/buildings_kb.json`、`SOURCES_LIST.md`
- `test_acceptance.py`（实跑 20 道中英文问答 ≥ 19/20 + 5 道野史/无资料题 100% 返“暂无确切资料” + 每条回答必含出处校验）
- 务必执行 `python -m py_compile app.py test_acceptance.py`、`python test_acceptance.py` 确保全部 PASS。
