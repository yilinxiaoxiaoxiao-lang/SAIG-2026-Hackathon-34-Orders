# Codex 6.3 Astra 全栈 3D 剧情游戏单干工单：T02《武汉青年卡·豚豚 A2A 开放校园 3D 剧情游戏 (#11–#16 · 440分)》(:8011)

## 核心任务（发挥 gpt-6.3-astra 强建模 + 强工程优势，独立全栈落地！）
将现有的 `#11–#16` 豚豚平台升级为 **「参考《原神》派蒙随从 + 开放校园突发事件剧情 + 5 只江豚完整武汉身世」的真·可玩 3D 校园剧情互动游戏**，同时交付 **Blender 5.3.1 真实建模的 `.glb` / `.fbx` + Unreal Engine 5.8 (`E:\Epic Games\UE_5.8`) 一键导入搭景脚本包**，并 100% 保留原有 6 题独立功能、3 种虚拟数据从 0 实跑、百炼多音色语音与 `test_acceptance.py` ALL PASS！

## 已有本地素材（直接复用，严禁覆盖或删改）
- `static/avatars/tuntun_default.png`, `tuntun_scholar.png`, `tuntun_social.png`, `tuntun_shy.png`, `tuntun_guardian.png`（5 款主办方原版江豚高清头像）
- `static/campus_stage_bg.jpg`（原神风武汉樱花东湖校园 16:9 背景画）
- `data/tuntun_lore_draft.json`（5 只江豚完整武汉身世、喜好、雷点、口癖与小秘密设定集）
- 本机 Blender：`C:\Users\16852\AppData\Local\Microsoft\WindowsApps\blender-launcher.exe`（或 PATH 中的 blender）
- 本机 Three.js：可从 `..\order_26_event_3d\static\three.min.js` 复制到 `static/three.min.js` 离线零外链使用！

---

## 一、Blender 5.3.1 真实 3D 建模 + UE 5.8 资产包（`blender_campus_game.py`）
编写并执行无头 Blender Python 脚本 `blender_campus_game.py`，生成高质量低多边形（Stylized Anime / Genshin 风格）3D 场景与角色模型：
1. **武汉樱花校园开放岛场景**（导出 `static/models/wuhan_campus.glb` + `ue5_package/wuhan_campus.fbx`）：
   - 标志性绿瓦中式高校老图书馆（带台阶与屋檐层次）；
   - 樱花大道（8～12 棵粉色樱花树冠 + 树干）；
   - 东湖碧蓝水面 + 湖畔木栈道 + 绿瓦水榭凉亭；
   - 枫园 3 栋宿舍楼、热干面食堂（暖黄灯光招牌）、菜鸟驿站小屋；
   - 4 处发光世界任务基座光环（对应 4 个校园突发事件地标）！
2. **主办方原版 3D 江豚随从模型**（导出 `static/models/tuntun_3d.glb` + `ue5_package/tuntun_3d.fbx`）：
   - 严格还原浅蓝圆滚滚江豚轮廓、大圆深蓝眼睛+白色高光点、粉色腮红、微笑嘴型+右侧白色小虎牙、两侧可爱小鱼鳍，平滑着色与清爽 PBR 材质！
3. **Unreal Engine 5.8（`E:\Epic Games\UE_5.8`）工程接入包（`ue5_package/`）**：
   - 放入 `wuhan_campus.fbx`、`tuntun_3d.fbx`、`wuhan_campus.glb`、`tuntun_3d.glb`；
   - 编写 **`ue5_package/import_to_ue5.py`**（标准 `unreal` Python API 脚本：自动导入 FBX 网格与材质、摆放校园主场景 + 3D 豚豚随从、架设 SkyAtmosphere / DirectionalLight / CineCameraActor）以及简明 **`ue5_package/README_UE5.md`**，方便随时在本地 `UE_5.8` 中一键导入渲染电影级画面！

---

## 二、注入 5 只江豚完整武汉身世设定 + 羁绊系统（`core/companion.py`）
- 启动时加载 `data/tuntun_lore_draft.json`，将 `title`, `backstory`, `likes`, `dislikes`, `catchphrase`, `secret`, `chat_topics` 完整注入：
  - `GET /api/persona` & 4 套预设角色卡（同时刷新 `demo_data/角色卡_*.json` 使其包含完整身世）；
  - `POST /api/companion/chat`：DeepSeek 系统提示词与离线规则兜底全面融入 5 只豚豚的**江汉关/东湖/图书馆五楼/粮道街/芦苇荡**身世彩蛋（问“你从哪来的 / 虎牙 / 眼镜 / 耳机 / 零钱包 / 秘密 / 江汉关 / 东湖”都能娓娓道来！）；
  - 每次闲聊、触发事件或完成互助增加 `bond`（羁绊好感度 `0~100`，带等级称号变化）！

---

## 三、浏览器内真·可玩 3D 武汉校园剧情舞台 + 派蒙式悬浮豚豚随从（`static/index.html` + `static/campus_game.js`）
在 `#11` 顶部打造极具沉浸感与可玩性的 **「武汉校园开放剧情舞台」**（支持顶部一键切换 **`🎮 3D 开放校园漫游（Blender 建模）`** ｜ **`🌸 2D 樱花剧情舞台（campus_stage_bg.jpg）`**，默认 3D 模式，若无 WebGL 自动优雅降级 2D）：
1. **真·可玩 3D 开放校园漫游（Three.js 离线加载 `wuhan_campus.glb` + `tuntun_3d.glb`，如解析异常亦可用同源精细 Three.js 几何兜底保证 100% 必渲染出精美 3D 校园与 3D 豚豚！）**：
   - **WASD / 方向键 / 点击地面寻路**：控制学生小主角在武汉樱花校园里自由漫步；
   - **3D 派蒙式豚豚随从**：3D 小江豚轻盈上下漂浮、实时跟随在主角右肩旁，伴随微弱星光粒子，支持鼠标拖拽环绕视角与滚轮缩放；
   - **4 个发光世界事件光柱（`! 突发事件` 蓝/金脉冲标点，点击或走近自动触发剧情！）**：
     1. **`! 突发事件 · 午后骤雨忘带伞`**（东湖栈道）→ 触发暴雨剧情，分支可选 `◇ 吐槽武汉天气（闲聊+羁绊）` 或 `◇ 委托豚豚找顺路同学送伞（8 积分，直接启动下方 #11 A2A 谈判！）`；
     2. **`! 过早奇遇 · 食堂热干面出锅`**（食堂旁）→ 触发过早剧情，带入「不要葱」记忆习惯，分支可选 `◇ 听月牙豚讲粮道街过早` 或 `◇ 找顺路豚豚带热干面（6 积分，启动 #11 协商！）`；
     3. **`! 暗涌事件 · 可疑“辅导员”私信`**（樱花林荫道）→ **护卫豚** 闪现登场警示，分支可一键跳入 `#12 隐私守护` 击退套话；
     4. **`! 江湖悬案 · 口碑榜现神秘红线`**（图书馆前）→ 护卫豚举放大镜，分支可一键跳入 `#14 信用星图` 破案抓刷单！
2. **经典原神风底部半透明琉璃剧情对话框（开放式互动）**：
   - 显示说话角色官方头像 + 名牌（如 `团子豚 · 江汉关看晚霞的软萌陪伴豚`）+ `羁绊 Lv.2 · 好感 65/100` + `📖 身世档案` + `🔊 听它说`（真实调用 `/api/tuntun/speak` 百炼三音色真人语音！）；
   - 丝滑逐字打字机文本 + 右侧 **2～3 个经典菱形剧情分支选项（`◇ ...`）** + 底部 **开放式自由输入框 & 语音麦克风**（想聊身世八卦或发任何全新生活突发需求随时开口！）；
   - 舞台下方自然保留完整的 **双豚 A2A 实时谈判剧场 + 确认托管 + 互评 + A2A 协议报文折叠**！
3. **全站常驻「派蒙式悬浮豚豚随从挂件」**：
   - 漂浮在页面右下角（轻盈上下浮动、绝不遮挡按钮），跨 `#11–#16` 全站伴随；切到不同模块时冒出一句贴合角色性格的随从伴随台词，点击随时打开 **「身世档案 & 角色卡养成弹窗」**（看完整武汉身世、喜好、雷点、小秘密、习惯记忆、一键换角色卡、导入导出 JSON）！

---

## 四、严格验收与交付标准
1. `python -m py_compile` 校验全部 Python 文件；
2. 确认 Blender 真实产出 `static/models/wuhan_campus.glb`、`static/models/tuntun_3d.glb`、`ue5_package/wuhan_campus.fbx`、`ue5_package/tuntun_3d.fbx` 均存在且大小 > 20KB；
3. 运行原版 `python test_acceptance.py` 与 `python test_e2e_connectivity.py` 确认 **100% ALL PASS**；
4. 重启 `:8011` 确认 `HTTP 200`，用 Playwright（`1440×900`）真机实测：
   - 3D 校园与 3D 豚豚随从正常渲染（Canvas 非空、WASD 移动后像素变化、无 console 报错）；
   - 切换 2D 樱花插画舞台正常；
   - 点击 4 个事件光柱弹出原神风剧情对话框与菱形选项；
   - 自由提问身世（如“你从哪来的？”）返回含「江汉关/东湖」等真实身世设定且羁绊值增加；
   - 点击委托分支无缝联动下方 `#11` A2A 谈判；
   - 点击右下角悬浮随从弹出完整身世养成卡；
5. 截取 2 张重磅 `1440×900` 验收图并同步刷新 `deliverables/order_11/screenshots/01_发起与语音.png` 与 `交付截图总库/11_豚豚A2A互助协商/`：
   - `screenshots/11-3d-campus-game.png`（3D Blender 武汉校园漫游 + 3D 豚豚随从 + 发光事件光柱 + 原神风底部剧情对话框与菱形选项！）
   - `screenshots/11-2d-story-lore.png`（2D 樱花舞台 + 展开的完整身世档案养成弹窗！）
6. 更新 `ONE_PAGER.md` 记录 3D 校园游戏、Blender 资产与 UE 5.8 导出包。
