# Codex 6.3 Astra 升级工单：#23《江岸老街故事》(:8023) — 高德交互街景地图 + 标准高德兼容 MCP 接口 + 10 栋老建筑真实历史/实景照片画廊

## 用户需求
用户希望在 `#23` 江岸老街故事里：
1. **加入可点击切换场景的高德交互地图 + 高德兼容 MCP 接口**：在地图上点任意老建筑地标就能直接切换场景与讲解，并支持高德地图路线/导航；
2. **展示相应的真实历史画面与实景照片**：不再只有 AI 导览插画，为 10 栋汉口老建筑抓取/补充公开可查证的**真实建筑实景照片与历史档案照**，点击建筑即可浏览真实历史画面！

## 必须落地的 3 项硬升级（严禁破坏 `test_acceptance.py` 与刚完成的 Humanizer 互动讲解 + 百炼真人语音！）

### 1. 接入交互式「🗺️ 汉口江岸老街 · 高德地图导览」+ 高德兼容 MCP（`POST /mcp`）
- **10 栋建筑真实高德坐标（GCJ-02）与步行串联路线**：
  - 在建筑数据中为全部 10 栋建筑补全真实武汉江岸/汉口经纬度坐标（`lng`, `lat`）与高德一键导航链接（`https://uri.amap.com/marker?position={lng},{lat}&name={name}`）；
- **前端内嵌真实高德底图交互地图**：
  - 优先加载高德标准地图瓦片（`https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}`，配合轻量本地 Canvas/Leaflet 或零外链自有瓦片交互渲染器——**切记若无本地 Leaflet 库，用纯原生 JS 瓦片地图 + 坐标投影 + SVG 漫游路线与 10 个可点击地标针实现，零外部 CDN 失效风险，断网时自动切汉口江岸老街矢量底图！**）；
  - 地图上清晰标出 10 栋老建筑编号针与虚线步行漫游路线，当前选中建筑脉冲高亮；
  - **点地图上任意地标针 → 0 秒切换右侧建筑场景、实景历史照片、并自动触发该建筑的真人领队互动开场！**
  - 地标信息卡附带 **「🧭 高德地图导航 ↗」** 按钮与相邻站点步行距离/时间（按真实球面距离计算）。
- **后端暴露标准高德兼容 MCP JSON-RPC 2.0 端点 `POST /mcp`**：
  - 实现 `initialize`、`tools/list`、`tools/call`，提供 3 个实用高德空间工具（如 `.env` 配有 `AMAP_MAPS_API_KEY` 则实时直连高德 Web API，否则自动走本机 10 站精确 GCJ-02 坐标与真实步行路线引擎，确保零 Key 也能 100% 跑通）：
    1. `amap_heritage_map`：返回 10 栋汉口老建筑坐标、高德标点 URL 与漫游推荐路线；
    2. `amap_walking_route`：给定起止建筑 ID，返回步行距离（米）、预计步行分钟数、沿途街道与高德导航链接；
    3. `amap_nearby_buildings`：给定坐标或建筑 ID，返回周边最近的 3 处历史建筑及实景照片链接。
  - 页面顶栏或地图角标清晰展示 **`🗺️ 高德 MCP 已就绪 (/mcp)`** 状态徽标。

### 2. 为 10 栋老建筑抓取并落盘真实历史/实景照片（`static/real_photos/`）
- 使用 `g:\Workspace\SAGI大赛\shared\web_search_client.py`（Tavily 搜图）与 Wikimedia Commons API，为全部 10 栋建筑检索并下载**真实公开建筑实景照 / 历史老照片**，保存到 `orders/order_23_old_street_story/static/real_photos/{building_id}_1.jpg`（每栋建筑尽量配 2–3 张真实照片：实景外观 + 细节/历史旧影，全部用 Pillow 验证有效可读且尺寸 >= 400px，严禁保存 404/损坏图或带大水印商业图库图！）；
- 在每张真实照片下记录来源标注（`source_label` / `caption`，如“巴公房子街角红砖实景 · 公开影像”）。
- **前端 Hero 视觉区升级为 3 模式一键切换 + 底部历史实景胶片条**：
  - 顶部右侧增加清晰切换胶囊：**`📷 真实历史与实景照片（默认有图时优先展示）` ｜ `🗺️ 高德老街地图选点` ｜ `🎨 导览插画`**；
  - 切换到「🗺️ 高德老街地图选点」或直接点击左侧/顶部的「地图漫游」按钮即可展开交互地图点击切站；
  - 真实照片模式下支持点击缩略图切换不同角度历史/实景照片，点击大图可灯箱放大查看，底部附清晰照片来源说明。

### 3. 验收与重启
1. **绝不覆盖/破坏**刚落地的 Humanizer 真人领队互动开场、百炼 `qwen3-tts-flash` 语音、`guide.js` 破缓存参数、`saig_voice_polyfill.js` 和 `<!-- SAIG_GLOBAL_PROGRESS_HUD -->`！
2. `python -m py_compile app.py` + 运行原有 `test_acceptance.py` 确认 **100% ALL PASS**；
3. 实测 `POST http://127.0.0.1:8023/mcp` 的 `tools/list` 与 `amap_walking_route` 返回有效 JSON-RPC 2.0 结果；
4. 校验 10 栋建筑 `static/real_photos/` 实景照片均有效且 `HTTP 200`；
5. 重启 `:8023`，用 Playwright 截取「高德交互地图视图」(`screenshots/23-amap-map.png`) 和「真实历史照片视图」(`screenshots/23-real-photos.png`)，确认地图点击能真实切换建筑场景！
