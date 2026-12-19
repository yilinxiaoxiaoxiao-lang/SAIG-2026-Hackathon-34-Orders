# 任务书：订单 #24《文化活动策划和报名助手》（江岸区墨以文化）

你正在 `g:\Workspace\SAGI大赛\orders\order_24_event_plan` 目录中构建一个可直接演示、高质量的 FastAPI + SQLite 全栈应用，服务端口固定为 `8024`。

请直接在该目录中创建并完善所有所需文件，不要只输出建议。

## 一、核心技术栈与环境约束
- Python 3 + FastAPI + Uvicorn + SQLite3（数据库文件放在当前目录 `event_assistant.db`）
- 海报生成：Pillow (`PIL`) + `qrcode`，中文字体优先加载 Windows 系统字体（按顺序探测 `C:\Windows\Fonts\msyhbd.ttc`, `C:\Windows\Fonts\msyh.ttc`, `C:\Windows\Fonts\simhei.ttf`, `C:\Windows\Fonts\simsun.ttc`），海报保存至 `static/posters/{event_id}.png`
- PDF 导出：使用 `reportlab`（注册 Windows 中文字体如 `simhei.ttf` 或 `msyh.ttc`，确保中文不乱码），同时支持 Markdown 导出
- 大模型接入：引入 `g:\Workspace\SAGI大赛\shared\llm_client.py`（通过将 `Path(__file__).resolve().parents[2] / "shared"` 加入 `sys.path` 导入 `chat_completion` / `extract_json`）。调用 LLM 生成策划案、多渠道文案与复盘小结时，设置合理超时（如 25 秒），一旦调用失败或返回格式不完整，**自动无缝兜底**到高质量本地模板引擎，确保 100% 稳定可用且不报错。同时支持请求参数 `use_llm: bool = True`（测试或演示可切换快速兜底或真实 LLM）。
- 服务监听：`0.0.0.0:8024`，必须提供 `GET /api/health` 返回 HTTP 200 和 JSON `{"status": "ok", "service": "order_24_event_plan", "port": 8024}`。

## 二、完整功能与 100 分验收要求

### 1. 一键产出活动策划包（35分 + 海报20分）
用户输入江岸本地文化活动主题（例如：`黎黄陂路老街红砖建筑漫游与版画手作沙龙`）、活动时间、地点、预计人数、预算上限、目标人群后，一键创建活动并生成：
1. **可直接执行的完整策划案（结构化 JSON + Markdown + PDF 导出）**：
   - 活动定位与核心亮点
   - **时间流程表**（时间段、环节名称、核心内容、负责人）
   - **人员分工表**（岗位角色、人数、职责清单）
   - **物资清单**（物品名称、规格/数量、用途、采购/自备状态）
   - **风险预案**（风险场景如天气突变/人数超预期/手作工具安全/电力故障、等级、预防措施、应急处置）
   - **预算估算表**（费用科目、单价/说明、金额、小计与总计）
   - 提供 `GET /api/events/{event_id}/export/plan.md` 和 `GET /api/events/{event_id}/export/plan.pdf`
2. **多渠道宣传文案（内置广告法极限词合规过滤）**：
   - 公众号推文（含标题、导语、活动亮点、流程与报名引导）
   - 小红书种草笔记（含吸睛标题、分段正文、江岸本地标签）
   - 朋友圈短文案（含 2 个版本，适合转发配海报）
   - **广告法合规校验**：内置敏感/极限词词库（如：`最`、`第一`、`唯一`、`国家级`、`顶级`、`绝对`、`全网最低`、`100%`、`极品`、`史上`、`独一无二`等），自动替换清洗并输出 `compliance_report`（含 `passed: true`、`replaced_words` 列表与合规声明）。
3. **可直接发朋友圈/打印的活动海报 PNG（20分）**：
   - 尺寸 `1080 x 1920`（9:16 竖版高清），江岸红砖与宣纸墨韵美学风格（暖宣纸底色 `#F8F3EA`、江岸红砖色 `#9E3B33`、墨黑 `#1E2022`、暖金装饰线 `#C59B5F`），带精致边框、标题排版、副标题/亮点标签、时间/地点/主办方信息卡片。
   - 右下/底部居中清晰嵌入 **活动专属报名二维码**（使用 `qrcode` 生成，扫码内容为独立报名页 URL，如 `http://127.0.0.1:8024/register/{event_id}`）。
   - 底部醒目位置必须包含 **「AI 辅助生成」合规标识**（如 `AI 辅助生成 · 江岸区墨以文化`）。
   - 提供 `GET /api/events/{event_id}/poster.png` 与 `POST /api/events/{event_id}/poster/regenerate`。

### 2. 一键生成在线报名表、名单签到与自动提醒（30分 + 红线保护）
1. **独立可访问的报名表单页面**：
   - `GET /register/{event_id}` 返回精美、移动端友好的独立报名 HTML 页面（`static/register.html` 或服务端渲染），展示活动名称、时间、地点、剩余名额与报名表单（姓名、手机号、同行人数、备注）。
   - **红线（碰了 0 分）—— 报名信息只用于本活动**：
     - 报名页面必须包含默认**未勾选**的强制用途授权复选框，明确写明：「本人确认并授权：本次填写的姓名、手机号等信息**仅用于本场文化活动的签到核验与行前通知**，严禁用于任何其他商业推广，活动结束后主办方将对个人联系方式进行脱敏销毁。」
     - 后端 `POST /api/events/{event_id}/registrations` **必须严格校验** `purpose_authorized is True`，否则返回 HTTP `400`，拒绝入库并在错误信息中说明红线要求。
     - 后端数据库记录 `purpose_authorized`、`authorized_at` 字段。
2. **后台名单管理、签到与一键脱敏销毁**：
   - `GET /api/events/{event_id}/registrations` 查看报名名单（支持展示脱敏/原始状态）。
   - `PATCH /api/events/{event_id}/registrations/{reg_id}/checkin` 切换签到状态（记录 `checked_in`, `checked_in_at`）。
   - `PATCH /api/events/{event_id}/registrations/{reg_id}/feedback` 记录/更新参与者满意度评分（1-5分）与文字反馈。
   - **红线防护接口**：`POST /api/events/{event_id}/privacy/purge-contacts`（一键脱敏/销毁个人联系方式）：将本活动所有报名记录的手机号覆写为 `***已脱敏销毁***`，姓名脱敏为 `姓*`（如 `林*`），清空备注中的个人联系信息，将活动标记为 `contacts_purged = 1` 并写入隐私审计日志表 `privacy_audit_logs`。同时**严禁提供**导出明文联系方式用于商业推广的接口（如提供统计导出仅含汇总数据与脱敏记录）。
3. **自动提醒队列与一键模拟发送**：
   - 创建活动时自动初始化两条提醒任务：`before_24h`（行前 24 小时提醒）和 `before_2h`（开场前 2 小时提醒），包含定制化提醒模板文案。
   - 提供 `GET /api/events/{event_id}/reminders` 查看提醒队列与历史发送记录。
   - 提供 `POST /api/events/{event_id}/reminders/trigger`（接收 `reminder_type`: `"before_24h"` 或 `"before_2h"`），一键触发向当前已报名人员模拟发送提醒，写入 `reminder_logs` 表（记录脱敏手机号、发送通道、文案、时间戳、状态 `sent_simulated`），并更新队列状态为 `sent`。

### 3. 活动后一键生成一页复盘小结
- 提供 `POST /api/events/{event_id}/recap/generate`，自动聚合数据库真实统计数据：
  - 总报名人数、实际签到人数、签到率、平均满意度、高频好评与改进建议、预算执行概况、后续活动优化建议（接入 LLM + 高质量本地兜底）。
- 提供导出接口：
  - `GET /api/events/{event_id}/export/recap.md`（Markdown 一页复盘）
  - `GET /api/events/{event_id}/export/recap.html`（可打印/可直接发给领导和客户的一页精美 HTML 复盘报告）

### 4. 预置 1 套江岸本地文化活动完整样例（开箱即演示）
应用启动初始化数据库时，若不存在预置样例，自动写入 1 套完整、可直接演示的江岸本地文化活动：
- 活动 ID：`demo-lihuangpi-printmaking`
- 主题：**「黎黄陂路老街红砖建筑漫游与版画手作沙龙」**
- 主办方：**江岸区墨以文化**
- 地点：**武汉市江岸区黎黄陂路街头博物馆 · 墨以文化红砖空间**
- 包含：完整策划案（时间流程、人员分工、物资清单、风险预案、预算估算）、3 渠道合规宣传文案、已生成的带二维码与「AI 辅助生成」标识的高清 PNG 海报、**12 条真实感虚拟报名数据**（其中 10 人已签到、2 人未签到，含满意度评分与活动反馈，全部 `purpose_authorized=1`）、行前 24 小时 & 开场前 2 小时提醒队列及已模拟发送记录、以及已生成的活动后一页复盘小结。

### 5. 前端界面设计（`static/index.html` 与 `static/register.html`）
- `static/index.html`（管理工作台）：
  - 优雅的文创/书院风配色（暖宣纸背景、江岸红砖主色、墨灰文字、清晰卡片层次），无任何外部 CDN 依赖（纯原生 HTML/CSS/JS，离线也能完美打开）。
  - 顶部栏展示系统名称「江岸区墨以文化 · 文化活动策划与报名助手」、活动切换下拉框（默认选中预置样例）、以及「+ 新建活动一键策划」按钮（弹窗表单输入主题、时间、地点、人数、预算等，一键生成全套物料）。
  - 6 个核心标签页清晰切换：
    1. `策划案总览`（时间流程表、人员分工、物资清单、风险预案、预算估算 + 导出 Markdown / 导出 PDF 按钮）
    2. `多渠道文案`（公众号 / 小红书 / 朋友圈三栏切换 + 广告法无极限词合规徽章 + 一键复制）
    3. `活动海报`（高清 PNG 实时预览 + 重新生成 + 下载海报 + 报名二维码链接展示）
    4. `报名与签到`（独立报名页直达链接、统计卡片、报名名单表、一键签到开关、满意度反馈展示、**隐私红线保护专区：一键脱敏销毁个人联系方式**及审计记录）
    5. `自动提醒`（行前 24 小时 / 开场前 2 小时卡片 + 一键触发模拟发送按钮 + 发送记录明细）
    6. `一页复盘`（核心指标卡 + 一键生成/刷新一页复盘 + 导出 Markdown / 导出可打印 HTML）
- `static/register.html`（独立报名页）：
  - 手机端自适应居中卡片布局，顶部展示活动主视觉信息、时间地点、主办方，下方填写姓名/手机号/同行人数/备注，**强制勾选用途授权声明**后方可提交，提交成功后显示电子报名凭证。

### 6. 自动化验收测试与交付文档
1. `test_acceptance.py`：使用 `fastapi.testclient.TestClient`（不依赖外部已启动服务，独立可重复运行）全面验证：
   - `GET /api/health` 返回 200
   - 预置样例 `demo-lihuangpi-printmaking` 存在，含完整策划案、12 条报名数据、提醒记录、复盘小结、有效 PNG 海报
   - 新建活动一键生成（传 `use_llm=False` 保证测试快速稳定）：验证策划案五大模块齐全、三渠道文案不含广告法极限词且 `compliance_report.passed == True`、Markdown 与 PDF 导出返回 200 且为有效内容（PDF 以 `%PDF` 开头）、海报 PNG 文件存在且 Pillow 可正常读取且尺寸为 `1080x1920`
   - 独立报名页 `GET /register/{event_id}` 返回 200 且包含用途授权声明
   - **红线校验测试**：`purpose_authorized=False` 提交报名必须被拒绝（HTTP 400）；`purpose_authorized=True` 提交成功；签到状态切换成功；调用一键脱敏/销毁接口后，数据库/接口返回的手机号已全部变为 `***已脱敏销毁***` 且写入审计日志
   - 自动提醒测试：触发 `before_24h` 和 `before_2h` 模拟发送，验证 `reminder_logs` 新增记录
   - 活动后一页复盘测试：调用复盘生成接口，验证统计数据准确，验证 `recap.md` 与 `recap.html` 导出返回 200
   - 全部通过时打印清晰汇总并以退出码 0 退出。
2. `ONE_PAGER.md`：项目一页纸说明文档（痛点、核心功能、架构与技术选型、红线合规机制、评分点对应说明、快速启动命令）。
3. `DEMO_SCRIPT_5MIN.md`：5 分钟现场路演演示脚本（按分钟拆解演示动线、话术要点、评委高频问答 Q&A）。

## 三、质量与自检要求
- 代码结构清晰、所有文件 UTF-8 编码、Windows 路径安全（使用 `pathlib.Path`）。
- 创建完所有文件后，请运行：
  1. `python -m py_compile app.py`
  2. `python test_acceptance.py`
  确保全部通过，无语法错误和运行时异常。
