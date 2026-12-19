# 陶仙居演示素材

使用 Codex 内置 image_gen 制作。均为演示插画或生成示意图，未使用门店实拍。原图在生成记录中保留，项目按网页展示尺寸转为 WebP，九格素材按格分装。上线前由门店提供实际照片、份量和描述。

| 用途 | 项目内资源 |
|---|---|
| 武汉主题横幅 | [wuhan.webp](../static/images/wuhan.webp) |
| 鱼籽炸酱面、芝麻热干面、红烧牛肉面 | [1](../static/images/1.webp) · [2](../static/images/2.webp) · [3](../static/images/3.webp) |
| 清汤阳春面、三鲜豆皮、香酥面窝 | [4](../static/images/4.webp) · [5](../static/images/5.webp) · [6](../static/images/6.webp) |
| 五香卤蛋、桂花米酒、冰镇酸梅汤 | [7](../static/images/7.webp) · [8](../static/images/8.webp) · [9](../static/images/9.webp) |
| 自绘碗面标识、空餐单插画 | [logo.svg](../static/images/logo.svg) · [empty.svg](../static/images/empty.svg) |
| 马善政毛笔字体子集 | [Google Fonts](https://fonts.google.com/specimen/Ma+Shan+Zheng) · [OFL 授权](../static/fonts/OFL.txt) |

## 横幅生成提示词

```text
Use case: illustration-story. Create one exquisite very wide 3:1 panoramic full bleed vintage illustrated restaurant banner BACKGROUND for a historic Wuhan noodle shop, with absolutely NO lettering. Hand-pulled Chinese woodblock print / illustrated 1930s travel poster aesthetic, tactile uncoated creamy rice paper, subtle grain, refined confident dark sienna ink contours, fine engraved hatching, muted burnt vermilion and ochre screen print inks, little touches of dark greens. Rich artwork with a strict limited palette and an airy cream background. On the RIGHT HALF, inviting huge shallow blue-and-white Chinese porcelain bowl with rust red decorative wave patterns overflowing with golden noodles, glossy dark minced pork sauce, orange fish roe and green scallions, cucumber slivers. A pair of dark chopsticks from upper right lifts a generous bunch of beautiful curving golden noodle strands up from bowl, steam curls. Appetizing and heroic, bold silkscreen layers, hand drawn, not a photo. The main bowl center at 73% width, 62% height, bowl sides between x=57% and x=87%, rim horizontally at center height. Behind on the far right is the beautiful historic tiered Yellow Crane Tower, small clustered traditional houses, warm orange sun disc with thin ivory clouds and 3 tiny birds, river, trees, light distant tan ink drawing of Wuhan Yangtze truss bridge extending to middle. The entire LEFT 44% of picture is spacious blank pale cream paper reserved for later text overlay, with only very faint wisps of auspicious Chinese clouds and distant shore ink line near bottom edge. Art fades toward left into paper. Keep key features centered vertically for wide cropping. Edge-to-edge scene with no framing, no borders, no typography, no words, no seals, no watermark, no people, no UI. Wide landscape.
```

## 菜单摄影九格生成提示词

```text
Use case: photorealistic-natural. A single precision food photography sprite sheet, landscape 3:2 image. Exactly NINE separate landscape professional restaurant menu photographs arranged in a perfect 3 columns × 3 rows contact sheet. All cells identical size, full-bleed with ZERO spacing, absolutely no borders, gutters, graphic labels, letters or text. The seams must fall at exact thirds horizontally and vertically. Heroic close-ups, glossy appetizing bright real food, warm light from upper left, rich texture on meat, steam, fresh green garnishes, shallow depth of field, on natural golden to dark warm walnut wood tabletop with subtle chopsticks or folded natural cloth near the edge. Artisan white ceramic bowls with fine dark blue rim patterns. Each dish fills almost all its own frame, interior of bowl fully visible from a high three-quarter angle, a little cropped at edges. Authentic Wuhan Chinese breakfast shop photography, commercial styling. Left to right by row, follow strictly:
Row one: (1) signature Chinese zhajiang mian: beautiful yellow noodles showing, glossy dark minced pork bean sauce in the center with a generous spoonful of tiny jewel-like bright orange fish roe prominently heaped on top, bright green shredded cucumber and scallions on side, NO egg. (2) Wuhan reganmian: bright golden thick sesame paste-coated round dry noodles, topped with chopped green onion, small pickled brown radish dices and a drizzle of paler creamy sesame sauce. No egg. (3) Spicy red braised beef noodle soup: several large luscious dark red brown cubes of beef brisket, bright orange-red broth, pale noodles, green bok choy and cilantro. 
Row two: (4) simple clear broth fine pale noodles with green scallion, tender green bok choy, light golden broth, no meat, no chili. (5) Wuhan sanxian doupi, a white plate heaped with rectangular golden fried egg crepe squares layered with sticky rice, diced pork and mushroom, scallions. (6) Two crispy Wuhan mianwo, shallow golden-brown fried rice batter rings with small holes and sesame seeds on a white plate.
Row three: (7) Chinese soy-braised dark tea eggs two halved showing golden yolks, another whole egg with star anise on small dark ceramic plate. (8) Traditional sweet fermented rice soup 酒酿 with tiny white glutinous rice balls and scattered orange osmanthus in a small porcelain bowl, white ceramic spoon. (9) A bright glass tumbler of dark ruby red sour plum drink with ice cubes and golden osmanthus flowers, in sunlight. Each of nine tiles is an independent food photo. No people. No utensils covering food. No typography.
```
