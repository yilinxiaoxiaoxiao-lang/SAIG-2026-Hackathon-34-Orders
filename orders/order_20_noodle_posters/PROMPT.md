你是 SAIG 黑客松高级全栈与平面排版工程师，负责完成订单 #20《鱼籽炸酱面门店海报和图文》（T03 陶仙居鱼籽炸酱面，C级 40分）。

工作目录：`g:\Workspace\SAGI大赛\orders\order_20_noodle_posters`
服务端口：`8020`（必须提供 `GET /api/health` 返回 200）。

已为你预置 3 张商业级 AI 美食摄影原图在 `assets/` 目录：
- `assets/hero_noodle.jpg`（鱼籽炸酱面特写大片）
- `assets/set_meal.jpg`（炸酱面+酸梅汤+腌萝卜套餐俯拍）
- `assets/storefront.jpg`（武汉暖灯老街面馆门头）

### 严格红线（碰了0分！）
- **全站文案、海报、菜单、小红书图文绝对不写“最正宗”“第一”“顶级”“绝味第一”“全网最佳”等广告法极限词，绝对不写任何养生/保健功效类说法！**（内置广告法合规词自动扫描拦截器）。
- **所有 AI 生成的图片必须清晰标注显式「AI 生成」标识（如「AI 辅助生成示意图」角标），且写入 PNG/JPEG 隐式元数据标识！**
- 不用明星肖像和他人版权作品。

### 100 分验收标准
1. **出 2 张门店海报（标准 A2 竖版 420×594mm，支持 300 DPI 直接印刷 PDF 与高清预览 PNG）和 1 张新菜单图（可直接印 PDF + 高清 PNG）**（35分）：基于 `assets/` 商业级真图叠加高级暖陶红/米金排版字体、菜品价格表与「AI 辅助生成」显式标识，放在 `outputs/posters/`；
2. **出 6 张小红书图文（每篇含 3:4 高颜值封面图 + 正文图 + 可直接复制发布的完整小红书文案与话题标签，全部无极限词、带 AI 生成标识）**（30分），放在 `outputs/xiaohongshu/`；
3. **AI 标识齐全**（20分）：所有成品图均带清晰可见显式 AI 标识，支持在工作台一键检查合规状态、一键自定义改文案/改价格重出海报、一键打包下载整套印刷+社媒 ZIP；
4. **定制品牌视觉**：暖陶红(`#9a3412`) + 宣纸白(`#fffbeb`) + 优雅杂志感画廊工作台，零外部 CDN 依赖；
5. 完整 `ONE_PAGER.md` 与 `DEMO_SCRIPT_5MIN.md`（15分）。

### 交付与自测
- `app.py`（FastAPI + `static/index.html`，监听 `0.0.0.0:8020`）
- `generate_assets.py`（直接生成 2 张 A2 印刷海报 PDF/PNG + 1 张新菜单 PDF/PNG + 6 套小红书封面图与完整文案 JSON/MD）
- `test_acceptance.py`（验证 2 海报 + 1 菜单 A2/印刷 PDF 有效、6 套小红书图文齐全、所有图带 AI 标识、全仓文案极限词/功效词零出现）
- 务必执行 `python generate_assets.py`、`python -m py_compile app.py test_acceptance.py`、`python test_acceptance.py` 确保全部 PASS。
