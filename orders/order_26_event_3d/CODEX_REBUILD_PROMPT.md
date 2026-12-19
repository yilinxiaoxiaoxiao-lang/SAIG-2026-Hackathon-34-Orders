# Codex 6.3 Astra 工单：彻底重构 #26《活动布置方案智能体》(:8026) — 去除巴公房子硬编码 + 2 套虚拟场地 + 真正同源图生图动态工作流 + Blender 建模

## 核心要求
1. **彻底去除「巴公房子」「黎黄陂路」硬编码**：
   - 将预置场地替换为 2 套干净、通用的虚拟商业活动场地（同时把两套场地的空场地原图、需求说明 JSON、价格表放入 `orders/order_26_event_3d/demo_venues/venue_A_summit_hall/` 与 `orders/order_26_event_3d/demo_venues/venue_B_plaza_market/`，方便用户现场直接拖拽上传演示）：
     - **场地 A（`01_summit_hall`）**：`现代多功能无柱峰会展厅`（20m × 12m × 5.5m，150 人，预算 120,000 元，现代极简科技风）
     - **场地 B（`02_plaza_market`）**：`阳光滨水户外创意广场`（18m × 10m × 6.0m，220 人，预算 85,000 元，原木绿植快闪市集风）
2. **真正同源图生图（Image-to-Image Consistency）动态流水线**：
   - 复用 `g:\Workspace\SAGI大赛\shared\openai_media_client.py` 中的 `generate_image_bailian` 与 **`generate_image_bailian_i2i`**。
   - 无论预置场地还是用户现场上传的**任意新场地照片**，生成流程必须严格执行同源三步闭环：
     - **Step 1（空场地底图）**：预置场地先用 `generate_image_bailian` 生成 1 张干净无人的空场地建筑实拍图（`venue.jpg`）；用户自定义上传时直接使用用户上传的场地照片（`venue.jpg`）。
     - **Step 2（图生图 → 实景布置效果图 `concept_render.png`）**：以 `venue.jpg` 为参考图调用 **`generate_image_bailian_i2i`**，严格保持原空场地的建筑结构、墙面、地面、采光与视角不变，仅在空场地内按当前方案参数（舞台/LED/通道/座椅/展位/风格）置入活动布置，并自动盖上红线水印「示意 · 仅供参考，非现场实景」。
     - **Step 3（图生图 → 同源场地四视图 `four_view.png`）**：以 Step 2 生成的 **`concept_render.png`** 为参考图再次调用 **`generate_image_bailian_i2i`**，生成与该实景布置图 **100% 同构同材质的 2×2 标准工程四视图**（鸟瞰 / 正立面 / 俯视平面 / 侧立面），并盖上合规水印「示意 · 仅供参考，非现场实景」。
   - **绝不再复制旧静态图糊弄**：当用户上传新场地照片并点击「生成方案与报价 →」时（或通过智能体对话修改风格/布局时），后端实时触发上述图生图流水线，确保**放任何其他场地进去都能跑出一致的动态效果**！
3. **升级 `blender_scene_builder.py` 真机建模**：
   - 根据当前方案真实的 10 个点位尺寸与材质，生成更精致的 Blender 5.3.1 PBR 场景脚本（含金属桁架舞台、发光 LED 屏幕、观众座椅阵列、木质展篷、三点影视灯光与相机），并在预置场地 A、B 下各用本机 `$env:LOCALAPPDATA\Microsoft\WindowsApps\blender-launcher.exe --background --python ...` 真正渲染出 `blender_render.png`（同时在点击页面「Blender 建模 → 渲染 PNG」时可动态实时重渲新场地！）。
4. **前端精简与 1:1 报价一致**：
   - 去掉冗余的旧「概念图」重复页，保留清晰的 5 个视角：`实景布置效果图（图生图）`、`📐 同源场地四视图`、`平面图 PNG/SVG`、`交互 3D`、`Blender 5.3.1 建模渲染`；
   - 保留顶部的 **5 步动态工作流条**、**🤖 蜂鸟空间布置实时对话智能体（支持语音/文字改预算、改人数、换风格重绘）** 以及 **1:1 对应的 10 点位 BOM 物料清单与精确含税报价单（Excel/CSV/ZIP）**；
   - 保留 `<!-- SAIG_GLOBAL_PROGRESS_HUD -->`。
5. **自测与交付**：
   - 运行 `python -m py_compile` 校验全部改动文件；
   - 重启 `:8026`，实测两个预置场地 A、B 的 `venue.png / concept_render.png / four_view.png / floorplan.png / blender_render.png / quotation.xlsx / package.zip` 全部 `HTTP 200`；
   - 更新 `orders/order_26_event_3d/ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`；
   - 在最终回复中列出 `demo_venues/` 下两个场地的完整文件路径清单。
