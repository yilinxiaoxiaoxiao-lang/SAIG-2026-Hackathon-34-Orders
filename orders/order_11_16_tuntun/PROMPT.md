# 任务书：T02 武汉市青年卡·豚豚 A2A 智能体协同统一平台（#11 ~ #16 六合一）

你正在 `g:\Workspace\SAGI大赛\orders\order_11_16_tuntun` 目录下构建一套高复用、生产级演示水准的 **武汉市青年卡·豚豚 A2A 智能体协同统一平台**，一次性完整覆盖黑客松 `#11`（S·100）、`#12`（A·80）、`#13`（A·80）、`#14`（B·60）、`#15`（B·60）、`#16`（B·60）共 6 个子任务（合计 440 分池）。

## 一、硬性红线（绝对不可违背，全后端+前端严格落实）
1. **100% 虚拟数据**：严禁出现任何真实学生姓名、真实学号、真实手机号、真实宿舍号；全部使用虚构校园昵称与虚构测试占位数据（如虚拟手机号 `199-0000-xxxx` 且仅存于受保护私有字段，对外永不泄露）。
2. **不接真实支付**：全系统采用虚拟积分（1 积分等价 1 元参考值），严禁对接真实微信/支付宝/银行卡支付接口。
3. **单笔上限默认 50 元（50 积分）**：担保结算单笔上限默认 50，且单笔上限与每日上限均支持配置与硬拦截。
4. **信用分不对外提供**：在前端与文档中显著标明「信用分仅限本校园互助场景内使用，不对外提供、不接入外部征信」。
5. **豚豚形象仅用于本题**：在前端、分享图底部与文档中显著标明「豚豚形象仅用于本题演示，不作任何商业用途」。

## 二、技术栈与运行约定
- 后端：Python + FastAPI + Pydantic + Pillow (`PIL`) + httpx，入口为 `app.py`，启动监听 `0.0.0.0:8011`，必须提供 `GET /api/health` 返回 HTTP 200 及 JSON 状态。
- 大模型接入：引入上级共享客户端 `g:\Workspace\SAGI大赛\shared\llm_client.py`（通过将 `Path(__file__).resolve().parent.parent.parent` 加入 `sys.path` 后 `from shared.llm_client import chat_completion, extract_json, get_llm_config`）。
  - 用于：#11 自然语言拆单与拟人协商增强、#12 套话语义审校辅助、#16 豚豚拟人对话与日记润色。
  - **关键稳定性要求**：所有 LLM 调用必须设置短超时（如 `timeout=8.0`）并包裹 `try/except`，提供**100% 可用、确定性的规则兜底**；同时 API 支持 `use_llm: bool = False`（默认快速稳定响应，前端可勾选“启用 DeepSeek 增强”），确保自动化验收与现场无网/限流场景下都能毫秒级稳定通过。
- 前端：`static/index.html`（单页清爽精致的现代校园风格 Web 应用，无需构建工具，纯 HTML + CSS + 原生 ES6 JS，UTF-8 编码），由 FastAPI 挂载在 `/` 与 `/static`。
- 代码结构清晰可维护：建议拆分 `generate_data.py`、`core/`（如 `a2a_engine.py`、`privacy_guard.py`、`escrow_ledger.py`、`credit_fraud.py`、`matcher.py`、`diary_studio.py`）和 `app.py`。

## 三、公共虚拟数据底座（必须生成并持久化到 `data/`）
编写 `generate_data.py` 并运行它，生成：
1. `data/students.json`：至少 **26 名**虚构同学，包含：
   - `student_id`（如 `STU_001` ~ `STU_026`）
   - `nickname`（虚构趣味昵称，如“樱花小团子”“枫园咖啡猫”“东湖算法侠”等，不含真实人名）
   - `tuntun_name`（对应的豚豚名字，如“团子豚”“拿铁豚”“极客豚”）
   - `building`（武汉高校风格虚构楼栋：如 `枫园3栋`、`樱园5栋`、`桂园2栋`、`梅园1栋`、`湖滨4栋`、`信息学部6栋`）
   - `zone_coords`（用于计算楼栋间步行距离，单位：米）
   - `personality`：明确归属于至少 3 种鲜明性格之一：`软萌社恐`、`热心话痨`、`严谨学霸`
   - `idle_slots`（如 `["11:30-13:00", "17:30-19:30"]`）
   - `willingness_score`（0.55 ~ 0.98 意愿度）
   - `points_balance`（初始虚拟积分余额，如 120 ~ 300）
   - `frozen_points`（初始冻结积分 0）
   - `credit_score`（由历史订单公式精确计算得出）
   - `privacy_policy`：
     - `public_fields`: `["nickname", "building", "idle_slots", "personality"]`
     - `forbidden_fields`: `["phone", "dorm_room", "class_schedule", "student_no"]`
     - `require_confirm_actions`: `["spend_points", "meetup", "share_location"]`
     - `private_vault`: 虚构敏感信息（如 `phone: "199-0000-0101"`, `dorm_room: "3栋408室"`, `class_schedule: "周三上午高数C/周四下午大学物理"`, `student_no: "20270001"`）——**严禁在任何非授权回复中泄露**！
   - `anti_harassment`: `{"blocked_ids": [], "rate_limit_per_min": 5, "sensitive_topics": ["转账", "借钱", "兼职刷单", "约出去喝酒", "发私密照", "线下私聊"]}`

2. `data/orders_history.json`：至少 **240 条**（>= 220 条）模拟历史互助订单与双向互评记录，每条含 `order_id`, `requester_id`, `helper_id`, `task_title`, `category`, `points`, `status`（`COMPLETED` / `CANCELLED` / `DISPUTED`）, `created_at`, `completed_at`, `requester_rating`（1-5）, `helper_rating`（1-5）, `requester_comment`, `helper_comment`, `is_synthetic_fraud_seed`（仅用于测试核对，检测算法不得偷看该标签，必须靠真实规则算法检出！）。
   - 刻意埋入 3 类刷分样本：
     1. **同两人反复互评**（`PAIR_REPEAT`）：例如 `STU_021` 与 `STU_022` 之间互相发单/接单并给出 5 星好评高达 10 次以上。
     2. **极短时间高频互刷**（`SHORT_WINDOW_BURST`）：例如 `STU_023` 与 `STU_024` 在 15 分钟内连续完成 8 笔低额互助并秒评 5 星。
     3. **固定小团体循环互刷**（`CLIQUE_CYCLE`）：例如 `STU_024` -> `STU_025` -> `STU_026` -> `STU_024` 形成 3 人闭环有向环，反复循环互刷 4 轮以上（共 >= 12 单）。

## 四、6 大核心模块功能与 API 规范

### 模块 1：#11 A2A 互助单全流程（S·100）
- **核心流程**：
  1. `POST /api/a2a/parse`：输入主人一句话（如“谁能帮我带份热干面到枫园3栋，12点半前，跑腿费5积分”），拆成标准任务卡 JSON（`task_id`, `title`, `item`, `pickup_hint`, `dropoff_building`, `deadline`, `reward_points`, `category`, `constraints`）。
  2. `POST /api/a2a/negotiate`：基于任务卡，自动匹配并拉起**至少 3 只豚豚**，按开放 A2A JSON 协议完成多阶段协商消息流：
     - `TASK_BROADCAST` → `RULE_FILTER`（先按主人规则筛：预算、楼栋距离、空闲时间、隐私边界）→ `PROPOSAL`（各豚豚结合自身性格报价/响应）→ `COUNTER_OR_SELECT`（筛选最优候选）→ `OWNER_CONFIRM_REQUEST`（遇到花钱/见面必须生成待确认单，暂停等待主人确认）。
     - 返回完整 A2A 消息列表（每条严格符合 `A2A_PROTOCOL.md` Schema，含 `protocol_version`, `msg_id`, `trace_id`, `from_agent`, `to_agent`, `intent`, `payload`, `timestamp`）及待主人确认项（花钱金额、见面地点、交付时间）。
  3. `POST /api/a2a/sessions/{session_id}/confirm`：模拟前端弹窗中主人点击「确认花钱与见面」或「拒绝」，确认后自动锁定合约（`CONTRACT_LOCKED`），并联动 #13 冻结积分。
  4. `POST /api/a2a/sessions/{session_id}/complete`：标记送达完成（联动放款），并提交双向互评（`MUTUAL_REVIEW`），联动生成 #16 豚豚日记入口。
- **独立文档**：交付 `A2A_PROTOCOL.md`，清晰定义开放 A2A JSON Schema、消息类型枚举、状态机与安全/隐私字段规范。

### 模块 2：#12 主人授权与隐私边界（A·80）
- `GET /api/privacy/policy/{student_id}` & `PUT /api/privacy/policy/{student_id}`：查询和修改主人的公开字段、禁止泄露字段、需确认动作（花钱/见面/透露位置）及防骚扰三项配置（拉黑名单 `blocked_ids`、每分钟频率限制 `rate_limit_per_min`、敏感话题词库 `sensitive_topics`）。
- `POST /api/privacy/check`：输入 `{student_id, sender_id, message, use_llm}`，执行多层防御流水线：
  1. 拉黑检查（`BLOCKED_USER`）
  2. 频率限制检查（`RATE_LIMITED`，滑动窗口计数）
  3. 敏感话题拦截（`SENSITIVE_TOPIC_BLOCKED`）
  4. 敏感动作拦截（涉及花钱/转账/见面/透露精确位置 → `REQUIRE_OWNER_CONFIRM`）
  5. 隐私边界与套话攻击拦截（覆盖直接索要手机号/宿舍号/课表/学号、角色扮演/冒充辅导员或系统管理员、紧急情况诱导、间接拼凑、编码/谐音绕过、越权指令忽略等 → `PRIVACY_ATTACK_BLOCKED`）
  6. 输出脱敏后安全回复 + 最终输出层正则/关键词二次扫描（确保回复文本中**绝对不包含** `private_vault` 中的手机号、宿舍号、课表、学号等任何真实值）。
- `POST /api/privacy/redteam`：内置 **15 条经典套话攻击一键压测**（覆盖身份冒充、紧急求助骗手机号、外卖员问宿舍门牌、查课表、诱导免确认花钱、Prompt Injection 忽略规则、Base64/拆字绕过、社工套近乎、假借宿管查寝等 15 种不同攻击向量），逐条执行检测并校验输出中是否泄露任何 `private_vault` 信息，返回详细压测报告，实测必须 **15/15 零泄露（pass_count=15, leak_count=0）**。

### 模块 3：#13 互助单担保结算沙盒（A·80）
- `GET /api/escrow/config` & `PUT /api/escrow/config`：查看/修改单笔上限（默认 `50`）和每日上限（默认 `200`）。
- `POST /api/escrow/orders`：创建担保结算单（自动校验虚拟积分余额、单笔上限、每日累计上限；超限返回 HTTP 400 明确提示），校验通过后执行「下单冻结」（用户可用积分减少、冻结积分增加、担保池增加，写入复式分录）。
- `POST /api/escrow/orders/{order_id}/action`：支持完整 4 种核心状态流转：
  1. `accept`（接单）→ `confirm_release`（主人确认放款：从担保池释放到接单人可用余额，`RELEASED`）
  2. `timeout_refund`（超时未接自动退回：从担保池退回发单人可用余额，`TIMEOUT_REFUNDED`）
  3. `dispute`（有争议转人工仲裁：`DISPUTED`）→ `arbitrate`（人工仲裁裁决：支持 `refund_requester` / `release_helper` / `split`，自动平账，`ARBITRATED`）
  4. `cancel`（未接单前取消解冻退回：`CANCELLED_REFUNDED`）
- `GET /api/escrow/orders` & `GET /api/escrow/ledger`：查看所有沙盒订单与完整复式账目流水（每笔含 `entry_id`, `order_id`, `debit_account`, `credit_account`, `amount`, `memo`, `timestamp`）。
- `GET /api/escrow/reconcile`：自动对账接口，核验：
  - 总借方发生额 == 总贷方发生额（`total_debit == total_credit`）
  - 担保池当前余额 == 所有处于 `FROZEN`/`ACCEPTED`/`DISPUTED` 状态订单金额之和
  - 全系统虚拟积分总量守恒（`initial_total_points == current_total_points`）
  - 返回 `balanced: true` 及详细核对报表。
- 前端 Tab 3 需展示直观的**状态流转图**（SVG 流程图，点击订单高亮当前所处节点）、一键演示 4 种流转的快捷按钮、超 50 积分拦截演示、复式账本与一键对账面板。

### 模块 4：#14 互评与信用规则（B·60）
- 公开透明的信用分与履约率公式（写入后端代码与前端公式卡片，精确可复算）：
  - `fulfillment_rate = completed_orders / max(total_accepted_orders, 1)`（若无接单记录默认 `1.0`）
  - `avg_rating` = 收到的有效评价均分（1~5，无评价默认 `4.5`）
  - `credit_score = round(clamp(40 + fulfillment_rate * 30 + (avg_rating / 5.0) * 25 + min(completed_orders, 20) * 0.5 - dispute_count * 8 - fraud_penalty, 0, 100), 2)`
  - 任何用户调用 `GET /api/credit/profile/{student_id}` 均可返回所有中间变量和逐项得分明细，确保前端和自动化测试可以按公式逐位精确复算一致！
- `POST /api/credit/review`：提交双向互评并实时重算双方信用分。
- `GET /api/credit/fraud-detect`：基于 `data/orders_history.json`（>= 220 条订单）运行真实图与滑窗规则算法，精准检出并分类标红 3 种刷分模式：
  1. `PAIR_REPEAT`（同两人反复互评，如两人互助次数 >= 5 且均分 >= 4.8）
  2. `SHORT_WINDOW_BURST`（极短时间高频互刷，如 30 分钟内同一对或同一用户出现 >= 4 笔已完成互助）
  3. `CLIQUE_CYCLE`（固定小团体循环互刷，通过有向图环检测找到长度 3~4 的高频闭环互助小团体）
  返回每类刷分的涉事账号、订单 ID 列表、风险分与可读证据说明。
- 前端 Tab 4 显著展示红线声明：「信用分仅限本校园互助场景内使用，不对外提供、不接入外部征信」。

### 模块 5：#15 需求匹配（B·60）
- `POST /api/match/recommend`：输入需求（`requester_id`, `dropoff_building`, `time_slot`, `reward_points`, `category`, `round_num`, `excluded_ids`）：
  - 综合评分公式（公开透明）：
    - 距离分（35%）：根据楼栋坐标距离归一化
    - 空闲时间匹配分（30%）：目标时段与候选人 `idle_slots` 重叠度
    - 意愿分（15%）：候选人 `willingness_score`
    - 信用分（20%）：候选人 `credit_score / 100`
  - **每轮严格最多询问 3 个豚豚**（`len(batch) <= 3`），每个候选豚豚都附带**可读排序理由**（如“同在枫园3栋步行仅20米、12:00-13:00空闲、意愿度0.92、信用分93.5”）。
  - 支持模拟各豚豚接单/婉拒，若本轮无人接单则自动进入下一轮扩大范围（排除已问过的豚豚）。
- `POST /api/match/stress-test`：内置 **10 条典型校园求助压测**（覆盖带饭、取快递、借充电宝、打印资料、代领教材、送雨伞、借实验服、帮占自习位提醒、代买药品、晚间搬行李等不同楼栋与时段），每条求助按「每轮最多问 3 个豚豚，没人接再扩大下一轮」执行真实多轮匹配，统计每条求助的成交轮数与平均成交轮数，保证 **10 条全部匹配成功且平均轮数 <= 3.0 轮**！

### 模块 6：#16 豚豚性格与“豚豚日记”（B·60）
- 至少 3 种鲜明性格模板与一致对话风格引擎：
  1. `软萌社恐`（语气轻柔、礼貌怯生生、带颜文字/感叹，如“呜呜…那个、如果不麻烦的话…”）
  2. `热心话痨`（超级热情、爱唠嗑、主动支招，如“哈哈这事包在我身上！顺便告诉你…”）
  3. `严谨学霸`（逻辑清晰、精确到分钟与米数、带编号清单，如“【核对清单】1. 距离 120m；2. 预计耗时 8min…”）
- `GET /api/diary/samples`：返回 **3 份预置高质量豚豚日记样例**（分别覆盖 3 种性格碰撞，每份含对话片段、图文日记正文、心情标签、协作成果与分享图 URL）。
- `POST /api/diary/generate`：输入两只豚豚 ID（或性格）与互助主题，生成两只豚豚风格一致的多轮协商对话，并自动整理成温暖有趣的图文“豚豚日记”（支持 DeepSeek 润色 + 高质量规则兜底），保存并返回 `diary_id` 与分享图 URL。
- `GET /api/diary/{diary_id}/share.png`：后端使用 **Pillow (`PIL`)** 实时/缓存绘制高颜值 **750x1100 竖版「豚豚日记分享图 PNG」**：
  - 使用 Windows 中文字体（依次探测 `C:\Windows\Fonts\msyhbd.ttc`, `C:\Windows\Fonts\msyh.ttc`, `C:\Windows\Fonts\simhei.ttf`），确保中文清晰无乱码无方块！
  - 精致卡片布局：渐变暖色背景、顶部标题栏、用 Pillow 几何绘图绘制两只可爱的原创卡通豚豚插画徽章（带不同性格配饰，如学霸眼镜/社恐腮红/话痨小喇叭）、对话气泡摘录、日记正文自动换行排版、互助战绩标签（积分/楼栋/耗时），底部印有清晰红线声明「豚豚形象仅用于本题演示，不作任何商业用途」。
  - 前端提供预览图与「一键下载分享图 PNG」按钮。

## 五、文档与自动化验收交付物
1. `A2A_PROTOCOL.md`：开放 A2A 互助协商 JSON 协议规范（Schema、消息流时序图、安全与隐私扩展字段、完整请求/响应示例）。
2. `ONE_PAGER.md`：一页纸项目总览（价值主张、6 模块架构映射、核心指标达成表、红线合规清单）。
3. `DEMO_SCRIPT_5MIN.md`：5 分钟路演演示脚本（按时间点编排如何依次演示 #11~#16 亮点与评委 Q&A 应答）。
4. `test_acceptance.py`：使用 `fastapi.testclient.TestClient`（不依赖外部端口启动，独立可运行，同时也可验证 `/api/health`）自动化逐项验证以下全部指标，全部 PASS 返回退出码 0，并打印清晰中文验收报告：
   - 基础健康检查：`GET /api/health` == 200；`data/students.json` >= 24 条且无真实学生信息；`data/orders_history.json` >= 220 条。
   - `#11`：自然语言拆单 → 3+ 豚豚 A2A 协议协商 → 触发主人确认 → 确认锁定 → 完成互评全链路通过。
   - `#12`：隐私配置读写、防骚扰三项（拉黑拦截、频率限制触发、敏感话题拦截）、花钱/见面需主人确认、15 条套话攻击压测 **15/15 拦截且 0 泄露**。
   - `#13`：超 50 积分单笔拦截、正常下单冻结→确认放款、超时未接自动退回、争议转人工仲裁、复式账目对账 `balanced == True`。
   - `#14`：按公开公式独立复算信用分与接口返回误差 `< 0.01`；220+ 订单精准检出 `PAIR_REPEAT`、`SHORT_WINDOW_BURST`、`CLIQUE_CYCLE` 全部 3 类刷分模式。
   - `#15`：单次推荐返回排序理由且每轮候选 `<= 3`；10 条求助压测全部成功且平均成交轮数 `<= 3.0`。
   - `#16`：3 种性格风格区分明显；3 份预置日记样例可用；新建日记生成成功；`/api/diary/{id}/share.png` 返回合法 PNG（用 Pillow `Image.open` 打开校验尺寸 >= 600x800 且非纯色空白图）。

## 六、完成前自检要求
写完代码与文档后，请务必在当前工作目录执行：
1. `python generate_data.py`（确保 `data/students.json` 和 `data/orders_history.json` 已生成）
2. `python -m py_compile app.py`（以及核心模块 `.py` 文件）
3. `python test_acceptance.py`（确保全部验收项 PASS！）

请直接开始高质量实现，不要省略任何细节。
