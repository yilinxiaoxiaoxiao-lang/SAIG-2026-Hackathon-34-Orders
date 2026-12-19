# 蜂鸟创意（T05）全系产品统一视觉设计系统（Fengniao Creative Studio Suite）

> 适用范围：`#26 活动布置 3D 智能体 (:8026)`、`#27 智能报价核价 (:8027)`、`#28 现场施工打卡验收 (:8028)`、`#29 设计稿一键出印刷 (:8029)`
> 视觉基准：以 `#28`（`orders/order_28_site_checkin/static/site.css` & `bird.svg`）的「暖白设计工作室 + 蜂鸟活力橙 + 石墨炭黑数据横幅」为母版，四款产品共享同一套品牌标识、色彩系统、卡片层级、顶部套件切换条，方便 T05 导师一站式连贯检阅。

## 1. 品牌与色彩 Token（四站严格一致）
```css
:root {
  color-scheme: light;
  --fn-bg: #f6f6f4;           /* 暖工作室浅灰白底色 */
  --fn-paper: #ffffff;        /* 纯白卡片底色 */
  --fn-ink: #242321;          /* 深墨主文字 */
  --fn-ink-2: #575651;        /* 次级正文 */
  --fn-muted: #706f6b;        /* 辅助说明文字 */
  --fn-rule: #e7e6e2;         /* 1px 精致分割线 */
  --fn-orange: #f97316;       /* 蜂鸟品牌主橙 */
  --fn-orange-hover: #ea580c; /* 悬停深橙 */
  --fn-accent: #c84a05;       /* 选中文字深橙 */
  --fn-orange-soft: #fff4ec;  /* 浅橙提示底 */
  --fn-orange-border: #fed7aa;
  --fn-hero-bg: linear-gradient(110deg, #292927, #252422 72%, #2f2d2a); /* 标志性炭黑数据横幅 */
  --fn-green: #10b981;
  --fn-amber: #f59e0b;
  --fn-red: #ef4444;
  --fn-shadow: 0 2px 6px rgba(48, 40, 20, .04), 0 1px 2px rgba(48, 40, 20, .03);
  --fn-radius: 14px;
}
```

## 2. 统一品牌 Logo（内联 SVG，与 `#28/static/bird.svg` 100% 一致）
```html
<svg class="fn-bird" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 54 48" width="34" height="30" aria-hidden="true">
  <path fill="#f97316" d="M0 4 30 14 35 24 22 23Z"/>
  <path fill="#ff9d33" d="M12 3 32 11 34 17Z"/>
  <path fill="#e9590b" d="M11 19 36 26 19 32Z"/>
  <path fill="#f97316" d="M14 46 34 17 41 16 53 21 42 21 30 35 23 35Z"/>
  <path fill="#bc430b" d="m22 33 9-6-5 8-12 11Z"/>
</svg>
```

## 3. 统一顶部「T05 蜂鸟创意套件切换条」（四站同款，导师一键串场检阅）
置于最顶部合规提示条下方（或紧贴纯白主导航上方，高度 `38px`，深暖灰 `#252422` 细条或极简浅暖白 `#faf9f7` 带底边线）：
- 左侧标识：`T05 蜂鸟创意全链路工作台`
- 中间 4 枚胶囊切换链接（通过 JS 动态使用 `location.protocol + '//' + location.hostname + ':' + port`，本地 `127.0.0.1` 与华为云公网 IP 均无缝跳转！当前页高亮蜂鸟橙 `#f97316` 白字胶囊）：
  - `① 3D 活动布置` → `:8026`
  - `② 智能报价核价` → `:8027`
  - `③ 现场施工打卡` → `:8028`
  - `④ 设计稿印前出片` → `:8029`
- 右侧：`← 返回大赛总控台` → `:8000`

## 4. 统一版面与组件规范
- **顶部合规红线提示条**：保留各自原有红线文案，统一样式（浅暖红底 `#fff0ed` 或浅暖绿底 `#ecfdf5`，字号 `12.5px–13px`，居中紧凑单行）。
- **白色主导航栏（Masthead）**：纯白底 `#fff` + `1px solid #e7e6e2`，左侧 `bird.svg` +「蜂鸟创意」+ 模块副标题，中间底划线式导航 Tab（选中态下方 `3px` 蜂鸟橙指示条），右侧在线状态绿点 + 主操作按钮。
- **标志性炭黑总览横幅（Editorial Hero Strip）**：圆角 `16px`，`linear-gradient(110deg, #292927, #252422 72%, #2f2d2a)`，内含关键数字指标（`font-variant-numeric: tabular-nums`，白色大字 + 橙色高亮重点数据）。
- **内容卡片（Panel）**：纯白底 `#fff`，`1px solid #e7e6e2`，圆角 `14px`，轻阴影，表单输入框浅暖白 `#faf9f7` + 聚焦橙色描边 `2px solid #fdba8c`，主按钮蜂鸟橙 `#f97316`（白字或深墨字高对比度），次按钮白底灰框。
- **3D/图片/PDF 预览区**：在暖白卡片内以精致深炭灰 `#1e1e1c` 展台框呈现（突出设计稿与 3D 灯光质感），而非让整页变成黑漆漆的程序员后台！
- **绝对红线**：不得删改任何已有功能按钮、ID、API 调用、校验测试或比赛合规声明；静态资源统一加 `?v=fn_suite1` 防缓存。
