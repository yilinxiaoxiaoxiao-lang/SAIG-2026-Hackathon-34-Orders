# Codex 6.3 Astra 升级工单：#29《蜂鸟设计稿一键出印刷文件》(:8029) — 单张↔批量联动 + Excel 导入在线修改 + 批量百炼 AI 生图出片 + 2 份现场演示 Excel 表

## 用户需求
1. **单张设计稿（Tab 2）与批量物料组合（Tab 1）联动**：在 Tab 2 出了单张设计稿（本地出片或百炼 AI 出大片）后，能**一键加入（或默认自动加入）到 Tab 1 的「物料组合与尺寸表」里**，保留编号、名称、净宽/净高、出血、DPI、材质以及刚刚生成的成品图，方便一起修改和批量打包验收；
2. **Tab 1 支持 Excel 导入 → 自动填表 → 在线修改 → 批量 AI 生图 & 批量出 300 DPI 印刷 PDF**：
   - 导入 `.xlsx` / `.csv` 表格后，后端解析接口 `POST /api/parse-spec-sheet` 返回全部物料行，前端自动填充进**可直接在网页上编辑的「物料尺寸表」**（可改编号/名称/净宽/净高/出血/DPI/材质、可增行/删行）；
   - 新增 **「✨ 批量百炼 AI 生图 + 一键出 300 DPI 印刷 PDF」**（后端新增 `POST /api/batch-ai-generate`）：遍历当前物料表中的每一项，已有绑定图的优先用图生图/高清出片，无图的用物料名称+材质+尺寸自动调用 `shared.openai_media_client.generate_image_bailian`（`wan2.7-image`）批量生成商业级印刷图，再逐张压制 **3mm 出血 + 四角裁切线 + 外框材质/尺寸标注栏的 300 DPI 印刷 PDF**，最后全部打包成一个可一键下载的完整 ZIP，并展示每张成品缩略图与单独 PDF 下载链接！
3. **新建 2 份现场演示专用标准 Excel（`.xlsx`）表格**，存放在 `orders/order_29_print/demo_excels/` 目录（使用 `openpyxl` 生成规范美观的中文表头，列名与 `#29` 解析器 100% 匹配，直接拖拽导入零报错！）：
   - `orders/order_29_print/demo_excels/演示物料表_A_SAIG峰会开幕式物料清单.xlsx`（5 条常见活动物料：主视觉 A3 活动海报、主入口签到展板、嘉宾手举打卡牌、VIP 参会名片、桌面指引立卡）
   - `orders/order_29_print/demo_excels/演示物料表_B_蜂鸟咖啡文创快闪物料清单.xlsx`（5 条常见文创快闪物料：快闪主题海报、特调饮品菜单卡、限量联名明信片、品牌邀请函、集章打卡折页）
   - 在 Tab 1 顶部顺手提供一个 **「📂 导入预设演示 Excel（表 A / 表 B）」** 快捷按钮，同时保留手动拖拽上传 `.xlsx` 文件！

## 严守兼容与验收要求
1. **绝不破坏原有 `test_acceptance.py` 与现有纯本地离线单张/批量出片接口**（保留顶部安全说明，仅在用户主动点击「百炼 AI 生图」时才调用云端模型）；
2. `python -m py_compile` 所有改动文件 + 运行原有 `test_acceptance.py` 确认 **100% ALL PASS**；
3. **真机端到端实测**：
   - 用 `demo_excels/演示物料表_A_SAIG峰会开幕式物料清单.xlsx` 实测 `POST /api/parse-spec-sheet`，确认成功解析出 5 行；
   - 实测 Tab 2 单张出片后加入 Tab 1 物料表，表行数变为 6 行；
   - 用 2 条精简物料实测 `POST /api/batch-ai-generate`（真实调用百炼 `wan2.7-image` 生成并压制 300 DPI 印刷 PDF + 打包 ZIP），验证返回 `HTTP 200` 且每个 PDF 和 ZIP 有效可读！
4. 重启 `:8029`（给前端脚本/页面加防缓存），用 Playwright 截取新版 Tab 1（展示 Excel 导入后的可编辑物料尺寸表 + 单张联动行 + 批量 AI 出片成品区）到 `screenshots/29-excel-batch-ai.png`；
5. 同步更新 `ONE_PAGER.md`。
