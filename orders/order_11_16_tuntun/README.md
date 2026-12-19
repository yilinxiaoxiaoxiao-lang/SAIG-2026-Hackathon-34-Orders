# #11 / #12 / #13 / #14 / #15 / #16 · 豚豚 A2A 互助协商引擎（A厅 · T02 武汉青年卡·豚豚）

> **在线访问（华为云服务器）**：http://150.40.181.51:8011/  
> **GitHub 仓库子目录**：https://github.com/yilinxiaoxiaoxiao-lang/SAIG-2026-Hackathon-34-Orders/tree/main/orders/order_11_16_tuntun  
> **独立演示视频**：[#11](https://pcnwtz7f285l.feishu.cn/file/UoeZb24pxo4lcIxilrtcO77OnSf) / [#12](https://pcnwtz7f285l.feishu.cn/file/VrizbyR6Yo515Xx6DuOcmKbLnsd) / [#13](https://pcnwtz7f285l.feishu.cn/file/BKRgbETTSoWRa2xAtehcaoOtn4d) / [#14](https://pcnwtz7f285l.feishu.cn/file/K2vRb5dSXofwpWxL33Bc5MBnnMg) / [#15](https://pcnwtz7f285l.feishu.cn/file/HLnqbWTbDoE4UDxSrMpcuEDMnxf) / [#16](https://pcnwtz7f285l.feishu.cn/file/PZS6b7hesojslJxBOiIc7ItInzf)  

---

## 一、 题目一一对应完成结果与红线自查

| 题号 | 题目名称 | 难度与分值 | 完成情况 | 红线触发情况 |
|---|---|---|---|---|
| **#11** | 豚豚 A2A 互助协商引擎 | S · 100分 | ✅ 已完成前后端联调、真实 SQLite 持久化、手机端适配、明暗主题切换与云端部署 | **0 触发** |
| **#12** | 豚豚隐私边界与防套话护盾 | A · 80分 | ✅ 已完成前后端联调、真实 SQLite 持久化、手机端适配、明暗主题切换与云端部署 | **0 触发** |
| **#13** | 豚豚虚拟积分担保与复式账本 | A · 80分 | ✅ 已完成前后端联调、真实 SQLite 持久化、手机端适配、明暗主题切换与云端部署 | **0 触发** |
| **#14** | 互评与校园信用规则（反刷分） | B · 60分 | ✅ 已完成前后端联调、真实 SQLite 持久化、手机端适配、明暗主题切换与云端部署 | **0 触发** |
| **#15** | 豚豚顺路多维需求匹配 | B · 60分 | ✅ 已完成前后端联调、真实 SQLite 持久化、手机端适配、明暗主题切换与云端部署 | **0 触发** |
| **#16** | 豚豚互助日记卡生成工坊 | B · 60分 | ✅ 已完成前后端联调、真实 SQLite 持久化、手机端适配、明暗主题切换与云端部署 | **0 触发** |

- **交付红线逐项核验**：
  - ✅ **完整前后端与数据库仓库**：非单 HTML 静态预览，包含独立 Python 后端（`app.py`）、前端静态资源与真实 SQLite 持久化数据库；
  - ✅ **真实数据库持久化**：所有业务记录、配置与文件资产均写入本地 SQLite WAL 数据库；
  - ✅ **手机端响应式适配**：支持 `390×844` 移动端视口自适应排版；
  - ✅ **明暗主题一键切换**：页面内置 `☀️ 浅色 / 🌙 深色` 切换开关（`sagi_theme.js`，状态持久化至 `localStorage`）；
  - ✅ **隐私与合规红线**：零违禁词、无人脸识别/比对、T02 豚豚互助合规红线：不接入外部征信、信用分仅限校园互助演示、纯虚拟积分零真实资金支付、豚豚形象仅用于本题演示严禁商用、private_vault 敏感隐私零落库。。

---

## 二、 前后端代码技术说明

- **前端架构**：原生 HTML5 + CSS3（响应式 `@media` + `sagi_theme.js` 明暗主题引擎）+ 模块化 ES6 JavaScript，与后端通过 RESTful JSON API 解耦通信。
- **后端架构**：Python 3.11+ / FastAPI + Uvicorn（或轻量 stdlib HTTPServer），提供健康检查、业务 CRUD、AI 推理与静态资源服务。
- **真实数据库与持久化设计（SQLite WAL）**：
- `data/tuntun.db`：15 张表，当前持久化 **793** 条记录（核心表：`file_assets, audit_events, persona_profiles, a2a_sessions, privacy_audits, privacy_policies, escrow_config, escrow_orders`）

---

## 三、 模型来源、引用说明与许可证

| 模型 / 引擎 | 来源与许可证 | 官方引用链接 | 用途说明 |
|---|---|---|---|
| **DeepSeek 1214 大语言模型** | DeepSeek OpenAI-Compatible API（赛事授权） | https://www.deepseek.com/ | 智能多轮对话、语义解析、文案生成与策略解读（内置离线兜底） |
| **阿里云百炼 DashScope 语音合成 (CosyVoice / Qwen-TTS)** | Alibaba Cloud DashScope API | https://help.aliyun.com/zh/model-studio/ | 真人音色语音播报与交互配音（本地缓存复用） |
| **AIGC 视觉生成（本地持久化素材）** | OpenAI / Nano Banana / 本地 Canvas & SVG | https://openai.com/ | 品牌视觉、场景原画、角色立绘与高清纪念卡片渲染 |
| **FastAPI / Uvicorn / SQLite WAL** | **MIT** / **BSD-3** / **Public Domain** | https://fastapi.tiangolo.com/ ｜ https://www.sqlite.org/ | 前后端分离架构与真实持久化数据库 |

---

## 四、 一键启动、云端部署与运行日志（LOG）

### 1. 本地一键启动
- **Windows**：双击运行 `start.bat`（或在终端执行 `.\start.bat`）
- **Linux / macOS**：执行 `bash start.sh`
- 启动后访问：`http://127.0.0.1:8011/`
- 本地启动与核验日志已保存在：`logs/local_run.log`

### 2. 云端部署（华为云 2 核 2G · `150.40.181.51`）
- 已通过 `systemd`（`saig-full.service`）+ `saig_full_manager.py` 托管部署，端口 `:8011` 公网独立可达；
- 独立访问地址：http://150.40.181.51:8011/
- 总控门户与全局数据管理中心：http://150.40.181.51:8000/

### 3. 项目管理说明
- 使用 Git 进行多阶段版本管理，保留真实功能迭代、红线整改、数据库持久化与云端部署提交记录；
- 每个项目目录内均附带 `README.md`、`ONE_PAGER.md`、`start.bat`、`start.sh`、`logs/local_run.log` 与 `screenshots/` 最新实机截图。
---

## 五、 评委 GitHub 克隆核验：API 密钥配置端口说明（热生效）

> 出于安全规范，仓库内 `.env` 已被 `.gitignore` 屏蔽，不含作者私人密钥。评委从 GitHub 克隆本地核验时，可通过以下**任意一种方式**接入您自己的 API Key（支持 DeepSeek 官方 / OpenAI 兼容接口 / 阿里云百炼语音图像 / Tavily 搜索）：

### 方式 A：前端页面一键可视化配置（推荐 · 无需重启）
1. 启动本项目后，在页面右下角点击 **`⚙️ API 配置`** 按钮（或访问总控门户 `:8000` 顶部 **`⚙️ API 密钥配置`**）；
2. 填入您自己的 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`（如 `https://api.deepseek.com/v1`）、`DEEPSEEK_MODEL`（如 `deepseek-chat`）以及可选的 `DASHSCOPE_API_KEY`；
3. 点击 **「保存并热生效」**，后端自动写入本地 `.env` 并立即刷新内存配置，无需重启服务。

### 方式 B：直接调用配置 API 端口
- 查询配置状态：`GET /api/config/keys`
- 写入并热加载密钥：`POST /api/config/keys`
  ```json
  {
    "DEEPSEEK_API_KEY": "sk-your-key",
    "DEEPSEEK_BASE_URL": "https://api.deepseek.com/v1",
    "DEEPSEEK_MODEL": "deepseek-chat",
    "DASHSCOPE_API_KEY": "sk-your-dashscope-key"
  }
  ```

### 方式 C：复制 `.env.example` 本地配置
```bash
cp .env.example .env
# 编辑 .env 填入您的 API Key 后启动 start.bat / start.sh
```

> **离线兜底保障**：即使暂不填写外部 API Key，本项目的核心业务流程、本地 SQLite 数据库读写、规则引擎、知识库检索与前端交互仍可 100% 正常运行；填入自有 Key 后立即解锁实时大模型深度对话与真人语音合成。
---

## Codex 自动化机审证据矩阵（需求 ⇄ 代码 ⇄ 真库 ⇄ 验收命令）

| 机审维度 | 实盘文件 / 接口 / 真库证据（基于本目录真实文件自动核验） |
|---|---|
| **题号 / 赛道 / 端口** | **#11/#12/#13/#14/#15/#16** · 豚豚 A2A 互助协商六合一平台（T02 武汉青年卡·豚豚） · 独立端口 `:8011` · 目录 `orders/order_11_16_tuntun` |
| **后端入口与真实路由** | `app.py`（AST 语法通过）：`GET /`、`GET /api/health`、`GET /.well-known/agent-card.json`、`POST /a2a`、`POST /api/diary/tts`、`POST /api/tuntun/speak`、`POST /api/companion/chat`、`POST /api/credit/import-csv`、`GET /api/diary/{diary_id}/share.png`、`GET /api/persona` 等共 **59** 条路由；辅助模块：`blender_campus_game.py`、`build_demo.py`、`core/a2a_engine.py`、`core/companion.py`、`core/credit_fraud.py` 等 15 个 |
| **前端页面入口** | `static/index.html`（`2,312` bytes） |
| **真实 SQLite 持久化** | `data/tuntun.db`（15 表 / 1039 行：`a2a_sessions`(11), `audit_events`(44), `companion_chats`(19), `credit_reviews`(241), `diary_entries`(7), `escrow_config`(1), `escrow_ledger`(4), `escrow_orders`(2), `file_assets`(164), `fraud_alerts`(4), `match_history`(332), `persona_profiles`(4), `privacy_audits`(201), `privacy_policies`(0), `story_progress`(5)） |
| **启动脚本与运行资产** | 启动：`start.bat` / `start.sh`；配置与日志：`.env.example`、`requirements.txt`、`logs/`（含 `logs/local_run.log`） |
| **安全与合规红线** | 零硬编码 API Key（支持 `.env` 与 `/api/config/keys` 热加载） |
| **一键验收与探活命令** | `python test_acceptance.py` ； `curl -fsS http://127.0.0.1:8011/api/health` ； 云端：`curl -fsS http://150.40.181.51:8011/api/health` |
