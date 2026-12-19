# Codex 6.3 Astra 实战升维工单：T01《#09 一句话查图检索》(:8009)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py`、`gallery_config.py`、`generate_gallery.py`、`static/` 文件。

## 一、绝对红线（务必一字不差核查 `test_acceptance.py`！本单静态检查极严！）
1. **`test_acceptance.py` 明确限制了以下所有项，严禁破坏任何一条！**
   - `assert len(records) == len(app.DATA) == 32 and len(quiz) == 10`
   - `assert all(set(r) == {'id','time','camera','location','regions'} for r in records)`
   - `assert all(len(r['checks']) == 3 and min(r['checks'].values()) >= .60 for r in app.DATA.values())`
   - **`assert all(r.path in {'/','/api/health','/api/options','/api/search','/api/image/{i}','/api/export'} for r in app.app.routes)`** → **严禁新增任何多余路由！**
   - **`assert not re.search(r'https?://|wss?://|sendBeacon|type=.file|WebSocket', page.text, re.I)`** → **前端严禁出现 `http://`、`https://`、`type="file"`、`WebSocket`！**
   - **`app.py` 的 import 必须严格留在 `test_acceptance.py` 允许的 `allowed` 白名单内！**
   - 保持 10 题基准 Top-5 命中 ≥ 9/10、检索耗时 ≤ 1000ms、多条件组合筛选、ZIP 打包导出全部 **100% PASS**！

## 二、在 100% 遵守全部严苛静态红线的前提下，如何把 `#09` 升维到公安实战级水准？
1. **升级图库视觉质感 + 保留 100% 像素颜色校验 (`verify >= 0.60`)**：
   - 检查 `generate_gallery.py` 和 `sample_gallery/`：在 `01.png ~ 32.png` 中，将背景街区绘制从单调色块升级为**更具武汉江岸区实景临场感的立体街景/巴公房子红砖拱廊/黎黄陂路梧桐/汉口江滩晚景监控镜头质感（含清晰 OSD、高机位俯拍纵深、镜头暗角与自然光影），同时严格保证 32 张图每一张的 3 个目标标注区域 (`regions`：上衣/下装/随身物或车辆) 在 `app.verify(...) >= 0.60` 全部高分通过！**（如果 `sample_gallery` 复用高分辨率实景背景叠加清晰目标，或升级 `generate_gallery.py` 用更精细的监控质感合成，必须实测 `test_acceptance.py` 100% PASS！）
2. **语义检索更聪明（更懂民警自然口语，零违禁依赖！）**：
   - 在不破坏 10 题精准测试的前提下，扩展自然语言同义词/口语容错词表（如「红衣/红色外套/红袄」「双肩包/书包/背包」「电驴/电动车/电瓶车」「拉杆箱/行李箱/拖箱」「下午三点后/15点以后」「巴公房子/八公房子」），并对每条命中结果展示清晰的 **「命中词高亮依据标签 + 视觉色彩置信度」**！
3. **UI 与警务贴心小细节全面升级（对齐 T01 统一风格，零冗余）**：
   - 顶部栏统一风格：盾牌标 + `#09 一句话抓拍图像检索` + `本地语义 + 非生物外观索引 · 离线` + 合规红线声明 + **`← #10 指挥舱`**（通过 JS `location.protocol + '//' + location.hostname + ':8010/'` 设置 `.href`，源码零 `http://`！）；
   - **贴心小细节 1：点击任意结果图弹出高清复核灯箱**（支持查看目标属性拆解 + 像素色彩验证读数 + 键盘 `←` `→` 快速翻阅候选图）；
   - **贴心小细节 2：勾选多张候选图批量打包导出 ZIP**（原有 `/api/export` 增强直观勾选计数条）+ **「📋 一键复制检索线索摘要」**；
   - **贴心小细节 3：快速查询胶囊分组清晰**（按「衣着特征 / 随身物品 / 车辆与点位」清晰排布，一键点即查）。

## 三、验收与重启
1. 运行 `python -m py_compile app.py gallery_config.py generate_gallery.py` 与 `python test_acceptance.py`（100% PASS，含严格路由白名单、import 白名单、Top-5 ≥ 9/10、`verify >= 0.60`、无 `type="file"`/`http://`！）；
2. 重启 `127.0.0.1:8009`（验证 `/api/health` HTTP 200），Playwright 截 `screenshots/09-real-search-after.png`（1440×900，展示一句话检索命中结果与高清卡片），更新 `ONE_PAGER.md`。
