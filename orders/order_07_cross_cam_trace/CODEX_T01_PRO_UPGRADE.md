# Codex 6.3 Astra 实战升维工单：T01《#07 跨镜目标轨迹关联》(:8007)

请先阅读 `g:\Workspace\SAGI大赛\shared\T01_DESIGN_AND_CV_SPEC.md` 和 `g:\Workspace\SAGI大赛\shared\t01_vision_core.py`，再仔细阅读当前目录的 `test_acceptance.py`、`app.py`、`static/` 文件。

## 一、绝对红线（务必一字不差地核查 `test_acceptance.py`！）
1. **`app.py` 与前端静态扫描铁律**：
   - `assert "仅外观特征比对 · 零人脸识别 · 仅供人工复核" in html`
   - `assert not re.search(r'https?://|(?:src|href)=[^a-z0-9]{1}//|sendBeacon|WebSocket', html, re.I)`
   - `assert all(url.startswith("/api/") for url in re.findall(r"""fetch\(['"]([^'"]+)""", html))`
   - **`app.py` 中严禁出现任何 `face|dlib|cascade|\.dnn|\.onnx|\.pt\b|https?://|imwrite` 字符串！** 且 `app.py` 顶层 import 严格限制在 `{"pathlib","random","json","PIL","io","time","fastapi","numpy","cv2","uvicorn"}` 之中！（**绝对不要在 `app.py` 里 import `t01_vision_core` 或出现 `.onnx`/`.dnn` 字样，否则静态扫描会直接 FAIL！**）
   - 保持 `sample_captures/` 24 张 + 3 张查询图 = 27 张 `.jpg`、`GET /api/health` 返回 `{"status":"ok","captures":24,"cameras":4}`、`CSP connect-src 'self'`、3 组案例命中率与精度 ≥ 90%、耗时 ≤ 1s 全部 **100% PASS**！

## 二、如何在 100% 遵守静态红线的前提下，做到真正的「真实照片跨镜非生物外观检索 + 实景案例」？
1. **升级纯 OpenCV + NumPy 非生物外观特征提取器（零人脸、零 `.onnx`、完全符合 import 白名单！）**：
   - 升级 `app.py` 的外观特征比对（保留对原有 3 组合成案例 `>=90%` 满分精度）：
     - 增加**前景显著性分割 + 上衣/下装/背包多区块 LAB+HSV 颜色直方图 + 梯度方向纹理（HOG-like 统计）+ 纵横比非生物几何特征**，让导师现场**上传任意一张真实街景行人/行李箱/电动车截图**时，也能毫秒级精准提取「上衣主色 / 下装主色 / 随身物主色」并输出相似度排序与主色占比条，真正能跑通真实照片！
     - 同步支持把 `real_demo/`（独立目录，绝不放进 `app.DATA` 影响 27 张 `.jpg` 断言！）里的 **4 张同人跨镜模拟实景抓拍**（复用 `#10` 的 `07_cross_camera_track.png` 与 `09_text_image_search.png` 两张红衣黄包街景，再用 Codex 内置 `image_gen` 生成 2 张同款「红衣黄包行人在江岸区巴公房子广场 / 汉口江滩入口的高机位背影俯拍实景图，无正脸无文字」凑齐 4 镜头跨镜实景链！）接入新端点：
       - `GET /api/real-demo`：返回 4 镜红衣黄包实景跨镜轨迹演示数据（经同一纯 OpenCV 非生物颜色直方图实时计算 4 镜相似度与停留时长！）；
       - `GET /api/real-images/{name}`：读取 `real_demo/` 下的 PNG 实景图。
2. **UI 与警务小细节打磨（对齐 T01 深海战术风格）**：
   - 顶部栏保持 `仅外观特征比对 · 零人脸识别 · 仅供人工复核` 徽章，右侧增加 **`← #10 指挥舱`**（用 JS 构造 `location.protocol + '//' + location.hostname + ':8010/'` 赋给 `a.href`，**绝不在 HTML 里写 `http://` 或 `//`！**）；
   - 左侧「目标检索」列表顶部新增 **「📷 00 模拟实景 · 红衣黄包四镜跨镜追踪」** 精选实景案例，下方保留 01/02/03 原版案例 + **「📤 上传真实街景目标截图（支持拖拽 / Ctrl+V 粘贴）」**；
   - 贴心细节：点击任意抓拍时间线卡片可放大查看高清实景 + 主色比对拆解 + 一键 **「📋 复制跨镜轨迹研判摘要」**（含 4 个点位时间顺序与非生物外观说明，不涉及身份）。

## 三、验收与重启
1. 运行 `python -m py_compile app.py` 与 `python test_acceptance.py`（100% PASS，含静态白名单审计！）；
2. 重启 `127.0.0.1:8007`（验证 `/api/health` HTTP 200），Playwright 截 `screenshots/07-real-trace-after.png`（1440×900，展示 00 实景四镜跨镜轨迹地图 + 底部 4 张红衣黄包实景时间线），更新 `ONE_PAGER.md`。
