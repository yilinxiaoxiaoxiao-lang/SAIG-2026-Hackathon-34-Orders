# 陶仙居 · 一碗面的两种上桌方式

**SAIG 订单 #20　｜　T03 陶仙居鱼籽炸酱面　｜　C 级 · 40 分**

门店换价时，一处改动可能牵涉橱窗海报、收银台菜单和已备好的社媒文案。工作台把四项售价放在一处维护。每次保存先检查文案，再更新受影响的图文和印刷件，核验整套文件后才替换画廊。

**[打开本机工作台](http://127.0.0.1:8020/)　·　[下载整套 ZIP](outputs/taoxianju_print_social.zip)　·　[阅读六篇文案](outputs/xiaohongshu/posts.md)**

## 门店今天可以拿走什么

| 场景 | 交付物 | 取用方式 |
| --- | --- | --- |
| 橱窗与收银区 | [单品海报](outputs/posters/poster_01_noodle.pdf)、[套餐海报](outputs/posters/poster_02_meal.pdf)、[堂食菜单](outputs/posters/menu.pdf) | 每款有单页 A2 PDF 和配套高清 PNG，按实际大小输出 |
| 小红书 | 6 套图文、共 12 张 1440 × 1920 PNG | 打开任一篇，在封面与正文间切换，复制含标题、正文、声明和话题的完整文案 |
| 门店复用 | 一套本地工作台和可重建的下载包 | 点击「编辑文案与价格」改两组标题、副标题和四项价格。保存后检查并打包 |

**定价待门店确认。** 任务单未提供售价。初始排版采用鱼籽炸酱面 18 元、单人套餐 24 元、腌萝卜 3 元、酸梅汤 5 元。套餐按每样各一份展示。发布前核实售价、供应内容和配图，勿将门头示意图当作实景导览。

## 视觉与内容

暖陶红 `#9a3412` 与宣纸白 `#fffbeb` 贯穿工作台。单品用行楷叠在面碗特写上，套餐用拱形窗框住整桌俯拍，菜单按行对齐品名和价格。六篇笔记分别讲鱼籽口感、一个人的午餐、街巷夜色、拌面顺序、小菜搭配及点单选择。全部基于订单提供的三张 AI 图，不调用外部图片、模型或 CDN。

## 出品前的检查

- 15 张成品图在画面内印有「AI 辅助生成示意图」。PNG 保存 AIGC、Description 和 AI_Generated 字段，JPEG 预览与 PDF 内嵌图含 EXIF 和注释。原始素材保留在 `assets/`，不进入发布包。
- 「合规检查」比对成品角标像素、文件摘要、图片元数据、PDF 纸张和嵌入像素、文案规则及 ZIP 内容。词库会处理空格、符号与全角字符。规则筛查有边界，发布前仍须人工复核，并使用平台提供的 AI 声明功能。
- PDF 与 PNG 按 420 × 594 mm、4961 × 7016 px、300 DPI、sRGB 输出，无出血、无裁切线。原图短边仅 864 px，放大不会补回细节。批印前请先打样，印厂若要求出血或专用色彩配置，需按其要求另行制版。

## 本地运行

在项目根目录使用 Windows 和 Python。运行环境需有华文行楷、楷体、Georgia 及 Noto Serif SC、Noto Sans SC 可变字体。具体文件名见 `artwork.py` 的 `FACES`。默认读取 Windows 字体目录，也可将 `TXJ_FONTS` 指向备有这些字体的目录。复用与商用前请核对本机字体和所供图片的使用授权。

```powershell
python -m pip install -r requirements.txt
python generate_assets.py
python -m py_compile app.py test_acceptance.py
python test_acceptance.py
python app.py
```

单进程服务监听 `0.0.0.0:8020`，健康接口为 `GET /api/health`。工作台用于可信本机或内网，未配置账号鉴权。日常重建沿用上次保存的设置，`python generate_assets.py --defaults` 会恢复初始示例。仅需浏览时可直接使用已生成的文件。保存新版本会替换当前交付文件，需保留旧稿时请先下载整套 ZIP。
