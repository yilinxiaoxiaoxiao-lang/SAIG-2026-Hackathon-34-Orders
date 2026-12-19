你是 SAIG 黑客松高级全栈工程师，负责完成订单 #28《施工进度和现场验收打卡》（T05 江岸区蜂鸟创意，B级 60分）。

工作目录：`g:\Workspace\SAGI大赛\orders\order_28_site_checkin`
服务端口：`8028`（必须提供 `GET /api/health` 返回 200）。

### 定制视觉设计规范（必须严格执行）
- 面向**蜂鸟创意施工搭建团队**，采用「现场工程高对比暖灰 + 蜂鸟电光琥珀橙(`#f97316`) + 验收翡翠绿(`#10b981`) + 偏差警戒红(`#ef4444`)」双端视觉语言（手机端单手大触控区 ≤3 步极速打卡 + PC 端负责人进度总览看板），零外部 CDN 依赖。
- 顶部常驻合规红线条：「项目内部验收专用 · 所有现场照片仅限本地项目归档，严禁外传」。

### 100 分验收标准
1. **师傅手机端极简打卡 ≤ 3 步**（30分）：第 1 步选点位 → 第 2 步拍照/上传现场照（支持 `capture="environment"` 及一键载入内置 SAIG 现场模拟照）→ 第 3 步一键提交打卡。
2. **自动对照点位清单与效果图**（50分）：
   - 内置 10 个 SAIG 会场搭建点位清单（`P01`~`P10`）及 Pillow 生成的高清参考效果图（清晰构图与主色特征）+ 合格现场照 + 明显不符测试照（如主色偏差、缺少核心展板、严重偏斜/遮挡）；
   - 后端用 Pillow + NumPy/OpenCV 实现稳定的视觉差异分析（色彩直方图相关性、主色 ΔE/RGB 偏移、结构相似度/边缘密度比），精准判定 `completed`（已完成）、`missing`（缺项未打卡）、`mismatch`（与效果图明显不符，并给出具体差异说明与整改建议），可接入 `g:\Workspace\SAGI大赛\shared\llm_client.py`（DeepSeek 1214，带确定性兜底）生成负责人整改提示。
3. **一键出进度表给负责人**：实时统计完成率、各点位状态、不符项明细与现场缩略图，支持导出 HTML/CSV 进度单及一键复制微信汇报文本。
4. 完整 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`（20分）。

### 交付物与验证
- `app.py`（FastAPI + SQLite + `static/index.html`，监听 `0.0.0.0:8028`）
- `generate_samples.py` + `sample_photos/`（运行生成 10 个点位参考效果图 + 合格/不符现场照）
- `test_acceptance.py`（测试健康检查、≤3 步打卡、合格/缺项/明显不符三类精准判定、进度表导出、红线标注）
- 务必执行 `python generate_samples.py`、`python -m py_compile app.py test_acceptance.py`、`python test_acceptance.py` 确保全部 PASS。
