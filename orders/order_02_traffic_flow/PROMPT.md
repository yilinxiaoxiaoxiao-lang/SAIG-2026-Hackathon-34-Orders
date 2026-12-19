你是 SAIG 黑客松高级全栈与计算机视觉工程师，负责完成订单 #02《车流统计与机动车、非机动车穿行识别》（T01 江岸区公安分局，A级 80分）。

工作目录：`g:\Workspace\SAGI大赛\orders\order_02_traffic_flow`
服务端口：`8002`（必须提供 `GET /api/health` 返回 200）。

### 极度严格的红线（碰一条 0 分！）
- **100% 纯本地离线运行，不得将任何图片上传到任何第三方云端接口！**
- **不做人脸识别、不做车牌/身份比对、不输出任何人的身份信息！所有结果仅作“提示”交人工复核！**

### 100 分验收标准
1. **识别机动车、非机动车、行人三类目标并统计车流量**，纯本地 OpenCV/NumPy 多尺度形态学+长宽比+颜色/结构分类器，对内置 10 张街区道路/步行街测试图实现 **三类目标识别准确率 ≥ 90%（标准 ≥ 85%）**（30分）；
2. **在画面上自由划定步行区/禁行区多边形并可保存至本地 JSON**，车辆驶入禁行区即刻高亮框选并触发「AI 风险提示」进入人工复核，**禁行区事件召回 ≥ 90%（标准 ≥ 80%）、误报 ≤ 1 次/小时（标准 ≤ 3 次）**（30+15分）；
3. 识别非机动车高速穿行人群风险（带速度估算/密集人车交汇告警）；
4. **单张图片处理速度 ≤ 1 秒**（15分）；
5. 完整 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`（10分）。

### 交付与自测
- `app.py`（FastAPI + `static/index.html`，支持交互式 Canvas 划禁行区保存，深海警务蓝零 CDN 视觉，监听 `0.0.0.0:8002`）
- `generate_traffic_samples.py` + `sample_images/`（10 张步行街/路口模拟抓拍图 + `ground_truth.json`）
- `test_acceptance.py`（验证三类识别 ≥ 90%、禁行区召回 ≥ 90% 与低误报、区域保存生效、单张 ≤ 1s、红线零违反）
- 务必执行 `python generate_traffic_samples.py`、`python -m py_compile app.py test_acceptance.py`、`python test_acceptance.py` 确保全部 PASS。
