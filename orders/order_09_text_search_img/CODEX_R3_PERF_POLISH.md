# Codex 6.3 Astra 第三轮精修工单：T01 `#09 一句话查图` (:8009) — 32 张街景图无损压缩提速 10 倍，首屏零延迟全亮！

刚才全十端 Playwright 巡检发现一个细节：`#09` 的 32 张高清街景 PNG 单张达 `1.5 MB`（32 张合计近 50 MB），导致首屏同时加载 32 张图时，在 1.4s 时页面底部仍有 2 张图还在排队下载（虽然最终都能 200 返回）。

请在不影响任何画质与 `test_acceptance.py` 断言的前提下做精准性能优化：
1. 检查 `generate_gallery.py` 生成的 32 张 `sample_gallery/01.png ~ 32.png` 尺寸与编码：
   - 保持标准 PNG 格式与清晰画质，将输出分辨率控制在 `640×360`（与原版一致，且 `optimize=True` 或合理量化/压缩）使单张 PNG 从 `1.5 MB` 降到 **`~220–400 KB`**（总传输量立减 4–5 倍！），并且确认 32 张图 **96 个区域 `app.verify(...) >= 0.60` 全部高分通过**（仍保持 ≥ 0.70+）！
   - 前端卡片 `<img>` 加上合适的 `decoding="async"`（绝不破坏原有首屏显示）和 `Cache-Control: public, max-age=3600` 响应头（仅 `/api/image/{i}`，不改动 CSP！）。
2. 运行 `python generate_gallery.py`、`python -m py_compile app.py gallery_config.py generate_gallery.py`、`python test_acceptance.py`（必须 **Top-5 10/10，ALL PASS**！）；
3. 重启 `127.0.0.1:8009`，用 Python Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`，`channel="msedge"`，1440×900）实测 `wait_until="networkidle"` 在 1.2s 内 **32/32 张图片全部 `complete && naturalWidth > 0`（`broken=0`）**，重截 `screenshots/09-real-search-after.png` 并同步覆盖 `g:\Workspace\SAGI大赛\交付截图总库\01_09_annotated.png`。
