# Codex 6.3 Astra 工单：全量 29 项目关键截图视觉审计与高质量重截修复

## 问题背景
`g:\Workspace\SAGI大赛\shared\generate_annotated_screenshots.py` 之前用裸 Edge `--headless --screenshot` 截屏时，由于系统代理干扰 localhost 或未等待 CSS/JS/API 数据加载完成，导致 `#17`（可能还有其他项目）截出了白底无 CSS 的裸 HTML 废图！

## 你的任务（全权落地并自测通过）
1. **全面审计 `g:\Workspace\SAGI大赛\交付截图总库\` 全部 29 个子目录（共 145 张截图）**：
   - 写一个检查逻辑，检测每张截图中间内容区域（裁掉顶部和底部讲解横幅后）的视觉健康度：如果纯白/纯浅灰像素占比 > 72%，或边缘/颜色丰富度极低（说明 CSS 未加载或接口未渲染完成），将其列为 **FAIL 需重截项目**；
   - 此外，强制将以下近期深度视觉升级的项目也加入重截清单：`#17`（必须包含 `/` 桌面端、`/mobile` 手机扫码端、`/kitchen` 后厨大屏、`/admin` 店主后台）、`#26`（UE5 3D 实景 + 场地四视图）、`#31`（高管动态看板）、`#33`（映画级慢递邮局）、`#22`（文创图库）、`#25`（AIGC 查重）、`#29`（百炼 AI 出片）。
2. **修复 `shared/generate_annotated_screenshots.py` 的截屏引擎**：
   - 优先使用本机已安装的 Playwright（如无则使用 Edge `--headless=new` 加上 `--proxy-server=direct://` `--proxy-bypass-list=127.0.0.1;localhost` `--virtual-time-budget=9000` `--run-all-compositor-stages-before-draw` `--window-size=1440,900`），确保 **127.0.0.1 本地 CSS、图片、字体和异步 API 100% 加载完毕后再截屏**！
   - 为 `#17` 配置准确的 5 个页面视角：`['/', '/mobile', '/kitchen', '/admin', '/']`（分别对应桌面扫码点单、独立手机扫码端、后厨实时收单大屏、店主管理后台、大字/推荐展示）。
3. **只重截所有 FAIL 项目 + 上述 7 个升级项目**，自动盖上顶/底中文评审讲解栏，同步覆盖到各项目 `screenshots/` 和 `交付截图总库\Order_*\`。
4. **最终复检**：对所有 29 个项目 145 张截图再跑一遍白屏/裸 HTML 自动审计，输出清晰的审计汇总表（列出修复了哪些项目、复检后白屏/裸页数是否为 0）。
