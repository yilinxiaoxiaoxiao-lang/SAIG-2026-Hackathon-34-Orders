# Codex 6.3 Astra 工单：为 `#08 特殊装束与遮面提示` (:8008) 接入「10组正反例轮播验真」

当前目录已就位经过实测 10/10 校准的验证素材包：`verify_pack/`（含 10 组正反例素材：3 组正例多帧时序全脸遮挡/超大件包裹 + 7 组反例含汉服游客实拍、日常医用口罩、cosplay、戴帽、普通街景游客、单帧静止行李箱、边界对照，及 `manifest.json`）。
**极其严格红线**：
- 绝不可出现违禁四字词 `\u5947\u88c5\u5f02\u670d`；
- **系统默认关闭（`enabled=false, active=false`）绝对不可破坏**！验真脚本与 UI 绝不可绕过时段授权：当功能关闭时，点击轮播/素材后应在验真栏清晰提示「当前默认关闭（未开启时段）· 请先点右上角一键开启 1 小时授权时段后再验真」；当用户授权开启时段后，再真实调用 `POST /api/analyze` 验证正反例并计算准确率！测试结束后必须恢复 `enabled=false`！

请你为 `#08` 接入紧凑、专业的 **「🎬 10组正反例轮播验真（3正例 + 7反例）」** 模块：
1. **后端 (`app.py`)**：
   - 在 `do_GET` 新增两个只读本地路由：
     - `/api/verify-pack`：返回 `verify_pack/manifest.json`（每项带 `url: "/api/verify-pack/" + file`）；
     - `/api/verify-pack/<name>`：校验白名单返回对应 `.gif`（`image/gif`）或 `.jpg`（`image/jpeg`）。
2. **前端 (`index.html`)**：
   - 增加紧凑的 **「🎬 10组正反例轮播验真（3正例 + 7反例）」** 区块（深海警务蓝，零冗余）：
     - 顶部：`🎬 10组正反例轮播验真` + 实时准确率徽章（关闭态显示 `待授权时段`，开启时段后每测完一组更新 `已验 X/10 · 视觉准确率 XX%`）+ `◀ 上一组`、`▶ 自动轮播`（切换 `⏸ 暂停`）、`下一组 ▶`；
     - 10 组紧凑缩略图卡片（角标 `01 正`/`03 反`，显示 `title` 简称，测完叠加 `✓`/`✕`；390px 手机端零溢出）；
     - 点击任意卡片或自动轮播时：拉取 `/api/verify-pack/{file}` 真实字节，真实 POST 到 `/api/analyze`（带 `X-Local: 1` 头）；若返回 `status === 'inactive'` 则温和提醒开启 1 小时授权时段并自动暂停轮播；若在授权时段内则按 `hit = (res.reasons && res.reasons.length > 0)` 对比 `item.expected` 更新主预览、判定理由与视觉准确率！
3. **验证与重启**：
   - 运行 `python -m py_compile app.py` 和 `python test_acceptance.py`（5/5 PASS）及 `python test_real.py`（3/3 PASS）；
   - 重启 `127.0.0.1:8008`，确认 `/api/health` 为 **`enabled: false, active: false`**（严格默认关闭！）；
   - 用 Edge Playwright（`PYTHONPATH=g:\Workspace\SAGI大赛\.qa\deps`, `channel="msedge"`）在 1440×900 与 390×844 下验证（可先测关闭态合规提醒，再在独立测完后还原关闭态并确认 `settings.json` 已恢复 `enabled=false`！），零报错、零溢出！
