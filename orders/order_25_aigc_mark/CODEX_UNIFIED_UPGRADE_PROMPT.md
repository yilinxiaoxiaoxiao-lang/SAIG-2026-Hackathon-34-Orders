# Codex 6.3 Astra 工单：升级 #25 墨以文化《AIGC 作品标识和版权自查》(:8025) 为「单张/批量合一 + AIGC/实拍/工程图三分类取证 + SerpAPI 全网反查 + 出版级视觉工作台」

## 核心痛点与升级目标
1. **合并割裂的标签页**：把原本拆开的「AIGC 哈希查重与相似复核」和「显式标识批量检测」**合并为同一个主工作台「🔍 一站式作品全检（单张/批量合一）」**！
   - 上传 1 张图 → 立即执行全量检测并展示完整核查卡片；
   - 一次上传 5 张（或点击加载内置 20 张验收测试集）→ 左侧展示可切换/可勾选的批量作品队列缩略图，右侧同时支持「逐张并排对比视图」和「单张深度解剖视图」，每张图一站式呈现：
     1. **图像来源属性取证（AIGC 生成图 vs 相机实拍图 vs 工程图/设计线稿）**
     2. **显式标识角标检出 + 隐式元数据（TC260 `AIGC/1.0` / C2PA）检出**
     3. **SHA-256 / 64-bit pHash / dHash / ORB 局部重复点查重 + 一键/自动 SerpAPI Google Lens 全网像素级原图反查 + DeepSeek 1214 版权风险结论**
     4. **一键入库版权台账**
2. **新增专业级「图像属性取证引擎（`forensics_engine.py`）」**（区分 AIGC 生成图 / 相机实拍图 / 工程图·CAD·平面设计图）：
   - 综合业界公认的多维可解释取证指标（绝不瞎猜，全部展示真实证据条目）：
     - **元数据取证**：检查 EXIF 相机硬件指纹（`Make` / `Model` / `LensModel` / `ExposureTime` / `FNumber` / `ISOSpeedRatings` → 强实拍证据）；检查 PNG `parameters` / `prompt` / `workflow` / `ComfyUI` / `Midjourney` / `AIGC` / `C2PA` / `Software`（`Stable Diffusion`、`Adobe Firefly`、`AutoCAD`、`Illustrator` 等 → 强 AIGC 或工程软件证据）；
     - **频域与噪声取证（OpenCV / NumPy）**：2D FFT 径向高频能量比、Laplacian 高频噪声方差（实拍自然传感器噪声 vs AI 扩散平滑纹理）、HSV 色彩直方图稀疏度与高对比纯白/纯黑背景占比 + 霍夫直线/尖锐边缘密度（精准识别 CAD 工程图 / 平面矢量图 / 流程图！）；
   - 输出结构化 JSON：`predicted_class`（`AIGC 生成图` / `相机实拍图` / `工程图/平面设计图`）、`scores`（三类置信度百分比，之和 100%）、`evidences`（3–5 条可解释技术证据）、`disclaimer`（声明为技术初筛参考，不替代司法鉴定）。
   - 将取证结果接入 `/api/detect/single`、`/api/detect/batch`、`/api/similarity/check`（新增 `forensics` 字段，**绝不破坏原有字段名与 `test_acceptance.py` 任何断言**！）。
3. **保留并强化 SerpAPI Google Lens 全网原图反查**：
   - 保持已验证可用的 `web_audit.py`（SerpAPI Google Lens + Codex 6.3 + Tavily + DeepSeek 1214）；
   - 在批量队列的每一张图卡片上都提供一个 **「🌐 SerpAPI 全网原图反查」** 按钮（单张上传时自动触发，批量上传时可一键逐张或全部触发反查），并在旁边并排显示原图出处、重复率与 ORB 绿色连线图！
4. **彻底重塑 UI 设计感与视觉层次（`static/index.html`）**：
   - 修复旧版中重复出现两条黄色免责横幅的杂乱问题；
   - 顶部增加**墨以文化出版级深青玉色 Hero 头部**（可调用 `shared.openai_media_client.generate_image_bailian` 生成 1 张淡雅宣纸与青玉印章纹理氛围头图放进 `static/hero_moyi_audit.png`，或优雅渐变纹样），清晰分出 4 个精简顶级导航：`① 一站式全检与全网查重`、`② 隐式标识写入与核验`、`③ 版权与素材来源台账`、`④ 《标识办法》合规清单`；
   - 视觉层次分明：顶部 4 枚大数字 KPI 汇总卡（检测总数 / AIGC 占比 / 显隐双合规 / 全网高风险预警），下方宽屏左队列右详情/并排对比卡片，内置 **AIGC / 实拍 / 工程图三色概率进度条** 与取证证据徽章，保留 `<!-- SAIG_GLOBAL_PROGRESS_HUD -->`。
5. **严守红线与自测验证**：
   - 严禁提供任何去水印/擦除标识功能；
   - 运行 `python -m py_compile` 和 `python test_acceptance.py` 确认 **100% ALL PASS**；
   - 重启 `:8025` 服务并验证 `/api/health`、`POST /api/similarity/check` 返回含 `forensics` 字段；
   - 同步更新 `orders/order_25_aigc_mark/ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`。
