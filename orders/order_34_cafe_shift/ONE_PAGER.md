# 订单 #34 一页纸说明文档（ONE PAGER）

**项目名称**：助残机器人咖啡厅远程上岗排班系统  
**所属赛道 / 社区**：T06 数命 SPU 社区（B 级任务 · 60 分）  
**服务地址与端口**：`http://0.0.0.0:8034`（健康检查：`GET /api/health`）  

---

## 1. 项目愿景与人文定位

本项目面向 **残疾人同胞** 打造远程机器人咖啡师协同工作平台。通过“云端操作机械臂 + 本地无障碍工作台 + 确定性智能排班 + 透明工时结算”模式，让每一位 **残疾人同胞** 能够依据自身舒适的作息时段与无障碍交互偏好，平等、自主、有尊严地参与咖啡出品与顾客温情服务。

- **红线坚守**：系统内 20 位远程咖啡师档案均为纯虚构示范数据（`SPU-C01` 至 `SPU-C20`），不含任何真实个人信息；全站界面与文档统一使用 **“残疾人同胞”** 称呼，充分尊重每一位伙伴的专业特长与工作节奏。

---

## 2. 核心能力与技术架构

| 模块 | 核心实现 | 关键保障 |
| :--- | :--- | :--- |
| **20 位虚构档案库** | `data/employees.json` | 含虚拟工号、称呼、可工作时段、偏好班次、时薪标准、协同工位及 3 项岗前培训模块 |
| **100% 契合排班引擎** | `app.py` (`MRV + 公平度优先 + 单步交换修复`) | 严格硬约束校验：**100% 满足每人可工作时段**、同日不连班、零冲突、零越界；支持手动微调与一键重排 |
| **AI 排班解读** | `shared/llm_client.py` (DeepSeek 1214) | 结合排班统计指标生成温和、适合读屏朗读的排班说明，并具备确定性本地兜底 |
| **培训打卡与工时结算** | FastAPI + 实时计时器 + CSV 导出 | 在线培训模块打卡；上岗实时 `HH:MM:SS` 计时；精确核算 `round(分钟 × 时薪 ÷ 60, 2) + 津贴`；支持 UTF-8 CSV 一键导出 |
| **无障碍交互底座** | `static/index.html` (零外部依赖) | 读屏朗读（`speechSynthesis`）、大字/高对比度一键切换、语音指令（`SpeechRecognition` + 文本/模拟语音兜底）、全量 `aria-label` 与键盘焦点支持 |

---

## 3. 核心接口清单

- `GET /api/health`：服务健康检查（返回 `200 OK`、端口 `8034`、员工总数与当前 LLM 配置）
- `GET /api/bootstrap`：加载全量初始化数据（20 位残疾人同胞、排班表、在岗会话、结算汇总）
- `POST /api/schedule/generate`：一键生成一周三班制自动排班表（支持 `per_shift` 与培训优先配置）
- `POST /api/schedule/adjust`：手动微调班次（增/删/换），强拦截未开放时段与同日重复排班
- `POST /api/schedule/explain`：调用 DeepSeek 1214 生成排班解读
- `POST /api/training/toggle`：在线岗前培训模块打卡与总状态更新
- `POST /api/attendance/clock-in` / `clock-out`：上岗计时与下班按分钟精确结算
- `GET /api/settlement/export.csv`：导出含 UTF-8 BOM 的薪资结算报表

---

## 4. 快速启动与验收

```powershell
cd g:\Workspace\SAGI大赛\orders\order_34_cafe_shift
python -m py_compile app.py
python test_acceptance.py
python app.py
```

访问 `http://127.0.0.1:8034` 即可进入完整无障碍协同工作台。
