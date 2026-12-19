# Codex 6.3 Astra 开放世界分场景传送与角色同台飙戏工单：T02《武汉青年卡·豚豚》(:8011)

## 核心升级目标（解决用户痛点，打造真正的“开放世界传送 + 5 大分场景微短剧 + 剧情内卡片翻牌 + 教室人际关系破案”）
用户游玩刚才的 3D 校园后精准提出 4 大高光升级要求：
1. **光柱必须是「真传送门」**：走进或点击 3D 校园里的 5 处发光传送点时，触发丝滑的 **原神风白金传送闪光转场**，**真正传送进入 5 个完全独立的专属分场景**（顶部带清晰当前场景地标徽章 + **`← 返回 3D 校园总广场`** 按钮随时传回大世界漫游！）；
2. **每个分场景都是丰满的「多角色同台微短剧（6 段连续对白 + 角色真身同屏互动）」**：
   - `data/story_campaign.json` 已更新为 5 大分场景 × 6 段连贯群像剧本（共 30 段对白！），每段带完整 `cast` 阵型（`left / center / right`）；
   - 在分场景舞台中，**真实渲染出当前登场的 1～3 只高清官方原型豚豚大立绘卡**（圆形/圆角半身立绘卡片，高度约 `175px`–`210px`，悬停于对话框上方舞台两侧/中央，带名字铭牌、进场滑入/弹跳动画、`active: true` 说话角色高亮放大微浮 + 非说话角色轻压暗倾听），**彻底告别只有对话框角落 32px 小图标的干聊感！**
   - 配合 5 个分场景的专属环境氛围特效 CSS：`morning_steam`（柔和晨光粒子）、`rainstorm`（动态斜雨丝特效）、`alert_scan`（暮色红色隐私警告微光）、`starlight`（阶梯教室暖光尘埃）、`sunset_glow`（金色晚霞萤火）；
3. **剧情内直接弹出互动卡片（把 `#15` 顺路匹配卡 & `#14` 教室关系星图直接融进微短剧里玩！）**：
   - **第一幕（食堂）& 第二幕（暴雨栈道）选择 `kind: "match_cards"`**：不跳出剧情页！直接在分场景舞台正上方优雅弹出 **「🃏 顺路搭档翻牌选择卡」**（实时调用 `/api/match/rank` 取真实 Top 3 候选豚豚，带真实官方头像、`97.70 / 92.70 / 91.75` 大分、四维进度条 `距离35% / 时段30% / 意愿15% / 信用20%` 与接单/婉拒态），**点击其中一只愿意接单的卡片 → 立刻在剧情里触发该豚豚欢呼接单 + 自动在下方发起 `#11` 真实 A2A 托管流程！**
   - **第四幕（老教学楼 · 阳光阶梯教室，`scene_04_classroom.jpg`）选择 `kind: "fraud_overlay"`**：直接在教室黑板区域上方弹出 **「🔍 教室黑板 · 26 人关系星图与三类嫌疑豚档案卡」**（展示 **`风铃豚 STU_024`（墨镜鸭舌帽）· `板栗豚 STU_021`（递纸条）· `汽水豚 STU_026`（喝汽水装无辜）· `极客豚 STU_003`（正直目击证人）** 的真实新头像 + 真实 `/api/credit/fraud-detect` 检出结果与三类规则证据，并附一键 **`前往 #14 完整星图 & CSV 从 0 重算 →`** 按钮！）；
   - 同时同步把这 4 只新头像（`tuntun_suspect_bell.png`, `tuntun_chestnut.png`, `tuntun_soda.png`, `tuntun_geek.png`）映射到 `#14` 信用图谱选中检视卡里，让风铃豚/板栗豚/汽水豚/极客豚在 `#14` 里也拥有自己独一无二的官方原型头像！
4. **3D 开放校园大世界里也加入真实可见的 NPC 豚豚驻守（不再空荡荡！）**：
   - 在 `static/campus_game.js` 的 3D 校园总广场中，给 5 处发光传送门旁各放置 1 只**真实悬浮挥手的 3D 小豚豚 NPC**（按 `act.npc_3d` 配置：食堂旁橙耳机月牙豚、东湖栈道旁紫围巾章鱼豚、林荫道旁青帽护卫豚、教学楼旁墨镜风铃豚、落日水榭旁星光小豚，基于 `tuntun_3d.glb` 克隆并着对应配饰色 + 悬浮名字牌！），让 3D 开放世界鲜活热闹！

## 已准备就绪的全部 5 张分场景图 & 9 只官方原型豚豚头像（直接复用，严禁重写！）
- 分场景背景（`static/scenes/`）：
  - `scene_01_canteen.jpg`（樱花食堂二楼）
  - `scene_02_rain_pier.jpg`（东湖暴雨木栈道水榭）
  - `scene_03_alley_trap.jpg`（樱花林荫道暮色街灯）
  - `scene_04_classroom.jpg`（老教学楼阳光阶梯教室）
  - `scene_05_sunset_lake.jpg`（东湖橘色晚霞落日江滩）
- 9 只官方原型江豚头像（`static/avatars/`）：
  - 原 5 只：`tuntun_default.png`（团子豚）, `tuntun_scholar.png`（可可豚）, `tuntun_social.png`（月牙豚）, `tuntun_shy.png`（章鱼豚）, `tuntun_guardian.png`（护卫豚）
  - 新增 4 只：`tuntun_suspect_bell.png`（风铃豚 STU_024）, `tuntun_chestnut.png`（板栗豚 STU_021）, `tuntun_soda.png`（汽水豚 STU_026）, `tuntun_geek.png`（极客豚 STU_003）

## 严格验收与截图要求
1. 校验 `data/story_campaign.json` 为合法 UTF-8 JSON、`python -m py_compile` 全部通过；
2. 运行原版 `python test_acceptance.py` 与 `python test_e2e_connectivity.py` 确认 **100% ALL PASS**；
3. 重启 `:8011` 确认 `HTTP 200`，用 Playwright（`1440×900`）真机实测：
   - 3D 校园总广场呈现 5 处发光传送门 + 旁边驻守的多只 3D NPC 豚豚；
   - 点击/走入 ① 传送门 → 真正传送进 `scene_01_canteen.jpg` 樱花食堂分场景，推进 6 段对白看到 `团子豚 + 可可豚 + 月牙豚` 三只大立绘同台飙戏 → 点击翻牌选项弹出 Top-3 顺路搭档卡片，截取 **`screenshots/11-scene-canteen-cards.png`**；
   - 点击/走入 ④ 传送门 → 真正传送进 `scene_04_classroom.jpg` 阳光阶梯教室，推进对白看到 `板栗豚 + 风铃豚 + 汽水豚` 偷偷刷分与 `护卫豚 + 可可豚` 当场破案，弹出教室黑板嫌疑证据卡，截取 **`screenshots/11-scene-classroom-case.png`**；
   - 点击 `← 返回 3D 校园总广场` 丝滑切回 3D 漫游，刷新 `screenshots/11-3d-campus-game.png` 并同步更新 `deliverables/order_11/screenshots/01_发起与语音.png`、`02_任务与三方报价.png` 与 `交付截图总库/11_豚豚A2A互助协商/`！
