# 全站可点元素热区普查（mb8b_probe 自动生成）

三档：320x640, 375x667, 393x852；判据：宽与高都 ≥44 屏幕像素（容差 0.6）。

量的是**开局后可交互状态**：HUD → 设置弹窗 → 配方面板，三段各扫一次（同一把尺 `getBoundingClientRect()`，已是屏幕 px）。

- 白名单（`.prefmodal` 内，本批修的）：37 条，不达标 **0** 条
- 其余（留给下一批）：不达标 45 条 / 共 393 条

| 区域 | 条数 | 不达标 |
| --- | --- | --- |
| guide | 27 | 0 |
| hud | 315 | 0 |
| modal | 51 | 45 |
| prefmodal | 37 | 0 |

| 位置 | 元素 | 文案 | 宽 | 高 | 档位 | 达标 |
| --- | --- | --- | --- | --- | --- | --- |
| hud | button `prefsbtn` | 设置 | 62.2 | 44 | 320x640 | ✅ |
| hud | button `audio` | 音乐 | 62.2 | 44 | 320x640 | ✅ |
| hud | button `morebtn` | 热潮 | 62.2 | 44 | 320x640 | ✅ |
| hud | button `pill prep` | ● 开门营业 | 124.5 | 44 | 320x640 | ✅ |
| hud | button `chip` | 酸笋 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 豆豉 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 酸辣椒 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 西红柿 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 生菜 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 豆芽 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 葱花 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 猪杂 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 猪粉肠 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 猪花肠 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 猪肚 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 猪肝 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 猪肉片 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 瘦肉片 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 碎肉 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 牛肉片 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 牛腩 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 煎蛋 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 生鸡蛋 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 66.2 | 44 | 320x640 | ✅ |
| hud | button `chip` | 油条 | 48.2 | 44 | 320x640 | ✅ |
| hud | button `recipe` | 配方 | 50 | 44 | 320x640 | ✅ |
| hud | button `staff` | 员工 | 50 | 44 | 320x640 | ✅ |
| hud | button `shop` | 店铺 | 50 | 44 | 320x640 | ✅ |
| hud | button `contest` | 比赛 | 50 | 44 | 320x640 | ✅ |
| hud | button `collection` | 图鉴 | 50 | 44 | 320x640 | ✅ |
| hud | button `ledger` | 账本 | 50 | 44 | 320x640 | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 320x640 | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 320x640 | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 320x640 | ✅ |
| hud | button `16` | ×16 | 47.1 | 44 | 320x640 | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 54.2 | 44 | 320x640 | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 68.2 | 44 | 320x640 | ✅ |
| guide | button `gbtn main` | 下一步 › | 64.3 | 44 | 320x640 | ✅ |
| hud | button `prefsbtn` | 设置 | 62.2 | 44 | 320x640|panel | ✅ |
| hud | button `audio` | 音乐 | 62.2 | 44 | 320x640|panel | ✅ |
| hud | button `morebtn` | 热潮 | 62.2 | 44 | 320x640|panel | ✅ |
| hud | button `pill prep` | ● 开门营业 | 124.5 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 酸笋 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 豆豉 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 酸辣椒 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 西红柿 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 生菜 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 豆芽 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 葱花 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 猪杂 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 猪粉肠 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 猪花肠 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 猪肚 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 猪肝 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 猪肉片 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 瘦肉片 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 碎肉 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 牛肉片 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 牛腩 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 煎蛋 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 生鸡蛋 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 66.2 | 44 | 320x640|panel | ✅ |
| hud | button `chip` | 油条 | 48.2 | 44 | 320x640|panel | ✅ |
| hud | button `recipe` | 配方 | 50 | 44 | 320x640|panel | ✅ |
| hud | button `staff` | 员工 | 50 | 44 | 320x640|panel | ✅ |
| hud | button `shop` | 店铺 | 50 | 44 | 320x640|panel | ✅ |
| hud | button `contest` | 比赛 | 50 | 44 | 320x640|panel | ✅ |
| hud | button `collection` | 图鉴 | 50 | 44 | 320x640|panel | ✅ |
| hud | button `ledger` | 账本 | 50 | 44 | 320x640|panel | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 320x640|panel | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 320x640|panel | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 320x640|panel | ✅ |
| hud | button `16` | ×16 | 47.1 | 44 | 320x640|panel | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 54.2 | 44 | 320x640|panel | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 68.2 | 44 | 320x640|panel | ✅ |
| guide | button `gbtn main` | 下一步 › | 64.3 | 44 | 320x640|panel | ✅ |
| modal | button `on` | 配方 | 40.2 | 24.4 | 320x640|panel | ❌ |
| modal | button `` | 员工 | 40.2 | 24.4 | 320x640|panel | ❌ |
| modal | button `` | 店铺 | 40.2 | 24.4 | 320x640|panel | ❌ |
| modal | button `` | 手艺 | 40.2 | 24.4 | 320x640|panel | ❌ |
| modal | button `` | 比赛 | 40.2 | 24.4 | 320x640|panel | ❌ |
| modal | button `` | 图鉴 | 40.2 | 24.4 | 320x640|panel | ❌ |
| modal | button `` | 账本 | 40.2 | 24.4 | 320x640|panel | ❌ |
| modal | button `mclose` | × | 14.4 | 14.4 | 320x640|panel | ❌ |
| modal | button `dhead` | 老友粉
         | 142.4 | 21.1 | 320x640|panel | ❌ |
| modal | button `dbtn on` | 在架 | 69.6 | 23.3 | 320x640|panel | ❌ |
| modal | button `dbtn` | 转手 | 69.6 | 23.3 | 320x640|panel | ❌ |
| modal | button `mact` | 火 | 10 | 10 | 320x640|panel | ❌ |
| modal | button `mact` | 料 | 10 | 10 | 320x640|panel | ❌ |
| modal | button `mact` | 碗 | 10 | 10 | 320x640|panel | ❌ |
| modal | button `mact` | 价 | 10 | 10 | 320x640|panel | ❌ |
| modal | button `dcard add` | 菜单位满了（1/1）·  | 155.8 | 48.9 | 320x640|panel | ✅ |
| hud | button `prefsbtn` | 设置 | 72.9 | 44 | 375x667 | ✅ |
| hud | button `audio` | 音乐 | 72.9 | 44 | 375x667 | ✅ |
| hud | button `morebtn` | 热潮 | 72.9 | 44 | 375x667 | ✅ |
| hud | button `pill prep` | ● 开门营业 | 145.8 | 44 | 375x667 | ✅ |
| hud | button `chip` | 酸笋 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 豆豉 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 酸辣椒 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 西红柿 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 生菜 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 豆芽 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 葱花 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 猪杂 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 猪粉肠 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 猪花肠 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 猪肚 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 猪肝 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 猪肉片 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 瘦肉片 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 碎肉 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 牛肉片 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 牛腩 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 煎蛋 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 生鸡蛋 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 68.3 | 44 | 375x667 | ✅ |
| hud | button `chip` | 油条 | 50.3 | 44 | 375x667 | ✅ |
| hud | button `recipe` | 配方 | 58.6 | 44 | 375x667 | ✅ |
| hud | button `staff` | 员工 | 58.6 | 44 | 375x667 | ✅ |
| hud | button `shop` | 店铺 | 58.6 | 44 | 375x667 | ✅ |
| hud | button `contest` | 比赛 | 58.6 | 44 | 375x667 | ✅ |
| hud | button `collection` | 图鉴 | 58.6 | 44 | 375x667 | ✅ |
| hud | button `ledger` | 账本 | 58.6 | 44 | 375x667 | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 375x667 | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 375x667 | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 375x667 | ✅ |
| hud | button `16` | ×16 | 49 | 44 | 375x667 | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 56.3 | 44 | 375x667 | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 70.3 | 44 | 375x667 | ✅ |
| guide | button `gbtn main` | 下一步 › | 66.6 | 44 | 375x667 | ✅ |
| hud | button `prefsbtn` | 设置 | 72.9 | 44 | 375x667|panel | ✅ |
| hud | button `audio` | 音乐 | 72.9 | 44 | 375x667|panel | ✅ |
| hud | button `morebtn` | 热潮 | 72.9 | 44 | 375x667|panel | ✅ |
| hud | button `pill prep` | ● 开门营业 | 145.8 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 酸笋 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 豆豉 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 酸辣椒 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 西红柿 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 生菜 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 豆芽 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 葱花 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 猪杂 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 猪粉肠 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 猪花肠 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 猪肚 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 猪肝 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 猪肉片 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 瘦肉片 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 碎肉 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 牛肉片 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 牛腩 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 煎蛋 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 生鸡蛋 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 68.3 | 44 | 375x667|panel | ✅ |
| hud | button `chip` | 油条 | 50.3 | 44 | 375x667|panel | ✅ |
| hud | button `recipe` | 配方 | 58.6 | 44 | 375x667|panel | ✅ |
| hud | button `staff` | 员工 | 58.6 | 44 | 375x667|panel | ✅ |
| hud | button `shop` | 店铺 | 58.6 | 44 | 375x667|panel | ✅ |
| hud | button `contest` | 比赛 | 58.6 | 44 | 375x667|panel | ✅ |
| hud | button `collection` | 图鉴 | 58.6 | 44 | 375x667|panel | ✅ |
| hud | button `ledger` | 账本 | 58.6 | 44 | 375x667|panel | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 375x667|panel | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 375x667|panel | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 375x667|panel | ✅ |
| hud | button `16` | ×16 | 49 | 44 | 375x667|panel | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 56.3 | 44 | 375x667|panel | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 70.3 | 44 | 375x667|panel | ✅ |
| guide | button `gbtn main` | 下一步 › | 66.6 | 44 | 375x667|panel | ✅ |
| modal | button `on` | 配方 | 42.3 | 25.4 | 375x667|panel | ❌ |
| modal | button `` | 员工 | 42.3 | 25.4 | 375x667|panel | ❌ |
| modal | button `` | 店铺 | 42.3 | 25.4 | 375x667|panel | ❌ |
| modal | button `` | 手艺 | 42.3 | 25.4 | 375x667|panel | ❌ |
| modal | button `` | 比赛 | 42.3 | 25.4 | 375x667|panel | ❌ |
| modal | button `` | 图鉴 | 42.3 | 25.4 | 375x667|panel | ❌ |
| modal | button `` | 账本 | 42.3 | 25.4 | 375x667|panel | ❌ |
| modal | button `mclose` | × | 16.9 | 16.9 | 375x667|panel | ❌ |
| modal | button `dhead` | 老友粉
         | 166.9 | 20.8 | 375x667|panel | ❌ |
| modal | button `dbtn on` | 在架 | 81.5 | 24.1 | 375x667|panel | ❌ |
| modal | button `dbtn` | 转手 | 81.5 | 24.1 | 375x667|panel | ❌ |
| modal | button `mact` | 火 | 11.7 | 11.7 | 375x667|panel | ❌ |
| modal | button `mact` | 料 | 11.7 | 11.7 | 375x667|panel | ❌ |
| modal | button `mact` | 碗 | 11.7 | 11.7 | 375x667|panel | ❌ |
| modal | button `mact` | 价 | 11.7 | 11.7 | 375x667|panel | ❌ |
| modal | button `dcard add` | 菜单位满了（1/1）·  | 182.5 | 50.8 | 375x667|panel | ✅ |
| modal | button `ncard bcard on` | 老友底
         | 182.5 | 137.4 | 375x667|panel | ✅ |
| hud | button `prefsbtn` | 设置 | 76.4 | 44 | 393x852 | ✅ |
| hud | button `audio` | 音乐 | 76.4 | 44 | 393x852 | ✅ |
| hud | button `morebtn` | 热潮 | 76.4 | 44 | 393x852 | ✅ |
| hud | button `pill prep` | ● 开门营业 | 152.8 | 44 | 393x852 | ✅ |
| hud | button `chip` | 酸笋 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 豆豉 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 酸辣椒 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 西红柿 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 生菜 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 豆芽 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 葱花 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 猪杂 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 猪粉肠 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 猪花肠 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 猪肚 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 猪肝 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 猪肉片 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 瘦肉片 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 碎肉 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 牛肉片 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 牛腩 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 煎蛋 | 51 | 44 | 393x852 | ✅ |
| hud | button `chip` | 生鸡蛋 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 69 | 44 | 393x852 | ✅ |
| hud | button `chip` | 油条 | 51 | 44 | 393x852 | ✅ |
| hud | button `recipe` | 配方 | 61.4 | 44 | 393x852 | ✅ |
| hud | button `staff` | 员工 | 61.4 | 44 | 393x852 | ✅ |
| hud | button `shop` | 店铺 | 61.4 | 44 | 393x852 | ✅ |
| hud | button `contest` | 比赛 | 61.4 | 44 | 393x852 | ✅ |
| hud | button `collection` | 图鉴 | 61.4 | 44 | 393x852 | ✅ |
| hud | button `ledger` | 账本 | 61.4 | 44 | 393x852 | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 393x852 | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 393x852 | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 393x852 | ✅ |
| hud | button `16` | ×16 | 49.6 | 44 | 393x852 | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 57 | 44 | 393x852 | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 71 | 44 | 393x852 | ✅ |
| guide | button `gbtn main` | 下一步 › | 67.3 | 44 | 393x852 | ✅ |
| hud | button `prefsbtn` | 设置 | 76.4 | 44 | 393x852|panel | ✅ |
| hud | button `audio` | 音乐 | 76.4 | 44 | 393x852|panel | ✅ |
| hud | button `morebtn` | 热潮 | 76.4 | 44 | 393x852|panel | ✅ |
| hud | button `pill prep` | ● 开门营业 | 152.8 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 酸笋 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 豆豉 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 酸辣椒 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 西红柿 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 生菜 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 豆芽 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 葱花 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 猪杂 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 猪粉肠 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 猪花肠 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 猪肚 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 猪肝 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 猪肉片 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 瘦肉片 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 碎肉 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 牛肉片 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 牛腩 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 煎蛋 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 生鸡蛋 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 69 | 44 | 393x852|panel | ✅ |
| hud | button `chip` | 油条 | 51 | 44 | 393x852|panel | ✅ |
| hud | button `recipe` | 配方 | 61.4 | 44 | 393x852|panel | ✅ |
| hud | button `staff` | 员工 | 61.4 | 44 | 393x852|panel | ✅ |
| hud | button `shop` | 店铺 | 61.4 | 44 | 393x852|panel | ✅ |
| hud | button `contest` | 比赛 | 61.4 | 44 | 393x852|panel | ✅ |
| hud | button `collection` | 图鉴 | 61.4 | 44 | 393x852|panel | ✅ |
| hud | button `ledger` | 账本 | 61.4 | 44 | 393x852|panel | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 393x852|panel | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 393x852|panel | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 393x852|panel | ✅ |
| hud | button `16` | ×16 | 49.6 | 44 | 393x852|panel | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 57 | 44 | 393x852|panel | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 71 | 44 | 393x852|panel | ✅ |
| guide | button `gbtn main` | 下一步 › | 67.3 | 44 | 393x852|panel | ✅ |
| modal | button `on` | 配方 | 43 | 25.9 | 393x852|panel | ❌ |
| modal | button `` | 员工 | 43 | 25.9 | 393x852|panel | ❌ |
| modal | button `` | 店铺 | 43 | 25.9 | 393x852|panel | ❌ |
| modal | button `` | 手艺 | 43 | 25.9 | 393x852|panel | ❌ |
| modal | button `` | 比赛 | 43 | 25.9 | 393x852|panel | ❌ |
| modal | button `` | 图鉴 | 43 | 25.9 | 393x852|panel | ❌ |
| modal | button `` | 账本 | 43 | 25.9 | 393x852|panel | ❌ |
| modal | button `mclose` | × | 17.7 | 17.7 | 393x852|panel | ❌ |
| modal | button `dhead` | 老友粉
         | 174.9 | 21.2 | 393x852|panel | ❌ |
| modal | button `dbtn on` | 在架 | 85.4 | 23.9 | 393x852|panel | ❌ |
| modal | button `dbtn` | 转手 | 85.4 | 23.9 | 393x852|panel | ❌ |
| modal | button `mact` | 火 | 12.3 | 12.3 | 393x852|panel | ❌ |
| modal | button `mact` | 料 | 12.3 | 12.3 | 393x852|panel | ❌ |
| modal | button `mact` | 碗 | 12.3 | 12.3 | 393x852|panel | ❌ |
| modal | button `mact` | 价 | 12.3 | 12.3 | 393x852|panel | ❌ |
| modal | button `dcard add` | 菜单位满了（1/1）·  | 191.3 | 50.5 | 393x852|panel | ✅ |
| modal | button `ncard bcard on` | 老友底
         | 191.3 | 138.5 | 393x852|panel | ✅ |
| modal | button `ncard bcard locked` | 番茄底
         | 191.3 | 138.5 | 393x852|panel | ✅ |
| hud | button `prefsbtn` | 设置 | 62.2 | 44 | 320x640|prefs | ✅ |
| hud | button `audio` | 音乐 | 62.2 | 44 | 320x640|prefs | ✅ |
| hud | button `morebtn` | 热潮 | 62.2 | 44 | 320x640|prefs | ✅ |
| hud | button `pill prep` | ● 开门营业 | 124.5 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 酸笋 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 豆豉 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 酸辣椒 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 西红柿 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 生菜 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 豆芽 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 葱花 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 猪杂 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 猪粉肠 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 猪花肠 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 猪肚 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 猪肝 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 猪肉片 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 瘦肉片 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 碎肉 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 牛肉片 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 牛腩 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 煎蛋 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 生鸡蛋 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 66.2 | 44 | 320x640|prefs | ✅ |
| hud | button `chip` | 油条 | 48.2 | 44 | 320x640|prefs | ✅ |
| hud | button `recipe` | 配方 | 50 | 44 | 320x640|prefs | ✅ |
| hud | button `staff` | 员工 | 50 | 44 | 320x640|prefs | ✅ |
| hud | button `shop` | 店铺 | 50 | 44 | 320x640|prefs | ✅ |
| hud | button `contest` | 比赛 | 50 | 44 | 320x640|prefs | ✅ |
| hud | button `collection` | 图鉴 | 50 | 44 | 320x640|prefs | ✅ |
| hud | button `ledger` | 账本 | 50 | 44 | 320x640|prefs | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 320x640|prefs | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 320x640|prefs | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 320x640|prefs | ✅ |
| hud | button `16` | ×16 | 47.1 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `mclose` | × | 44 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `music` | 开 | 44 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `sfx` | 开 | 44 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `volume` | 中 | 44 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `contrast` | 关 | 44 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `bigText` | 关 | 44 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `lean` | 跟系统（现在：关） | 124.3 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `reset` | 恢复 | 44 | 44 | 320x640|prefs | ✅ |
| prefmodal | button `prefclose` | 关闭 | 152.5 | 44 | 320x640|prefs | ✅ |
| prefmodal | div `prefrow wide how` | 怎么点一碗配方页挑三样， | 152.5 | 76.7 | 320x640|prefs | ✅ |
| prefmodal | button `prefval step` | 翻一下 | 44 | 44 | 320x640|prefs | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 54.2 | 44 | 320x640|prefs | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 68.2 | 44 | 320x640|prefs | ✅ |
| guide | button `gbtn main` | 下一步 › | 64.3 | 44 | 320x640|prefs | ✅ |
| hud | button `prefsbtn` | 设置 | 72.9 | 44 | 375x667|prefs | ✅ |
| hud | button `audio` | 音乐 | 72.9 | 44 | 375x667|prefs | ✅ |
| hud | button `morebtn` | 热潮 | 72.9 | 44 | 375x667|prefs | ✅ |
| hud | button `pill prep` | ● 开门营业 | 145.8 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 酸笋 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 豆豉 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 酸辣椒 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 西红柿 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 生菜 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 豆芽 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 葱花 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 猪杂 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 猪粉肠 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 猪花肠 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 猪肚 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 猪肝 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 猪肉片 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 瘦肉片 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 碎肉 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 牛肉片 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 牛腩 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 煎蛋 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 生鸡蛋 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 68.3 | 44 | 375x667|prefs | ✅ |
| hud | button `chip` | 油条 | 50.3 | 44 | 375x667|prefs | ✅ |
| hud | button `recipe` | 配方 | 58.6 | 44 | 375x667|prefs | ✅ |
| hud | button `staff` | 员工 | 58.6 | 44 | 375x667|prefs | ✅ |
| hud | button `shop` | 店铺 | 58.6 | 44 | 375x667|prefs | ✅ |
| hud | button `contest` | 比赛 | 58.6 | 44 | 375x667|prefs | ✅ |
| hud | button `collection` | 图鉴 | 58.6 | 44 | 375x667|prefs | ✅ |
| hud | button `ledger` | 账本 | 58.6 | 44 | 375x667|prefs | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 375x667|prefs | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 375x667|prefs | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 375x667|prefs | ✅ |
| hud | button `16` | ×16 | 49 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `mclose` | × | 44 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `music` | 开 | 44 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `sfx` | 开 | 44 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `volume` | 中 | 44 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `contrast` | 关 | 44 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `bigText` | 关 | 44 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `lean` | 跟系统（现在：关） | 137.7 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `reset` | 恢复 | 44 | 44 | 375x667|prefs | ✅ |
| prefmodal | button `prefclose` | 关闭 | 211.6 | 44 | 375x667|prefs | ✅ |
| prefmodal | div `prefrow wide how` | 怎么点一碗配方页挑三样， | 211.6 | 58.6 | 375x667|prefs | ✅ |
| prefmodal | button `prefval step` | 翻一下 | 44 | 44 | 375x667|prefs | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 56.3 | 44 | 375x667|prefs | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 70.3 | 44 | 375x667|prefs | ✅ |
| guide | button `gbtn main` | 下一步 › | 66.6 | 44 | 375x667|prefs | ✅ |
| hud | button `prefsbtn` | 设置 | 76.4 | 44 | 393x852|prefs | ✅ |
| hud | button `audio` | 音乐 | 76.4 | 44 | 393x852|prefs | ✅ |
| hud | button `morebtn` | 热潮 | 76.4 | 44 | 393x852|prefs | ✅ |
| hud | button `pill prep` | ● 开门营业 | 152.8 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 酸笋 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 豆豉 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 酸辣椒 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 西红柿 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 生菜 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 豆芽 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 葱花 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 猪杂 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 猪粉肠 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 猪花肠 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 猪肚 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 猪肝 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 猪肉片 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 瘦肉片 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 碎肉 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 牛肉片 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 牛腩 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 煎蛋 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 生鸡蛋 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 鹌鹑蛋 | 69 | 44 | 393x852|prefs | ✅ |
| hud | button `chip` | 油条 | 51 | 44 | 393x852|prefs | ✅ |
| hud | button `recipe` | 配方 | 61.4 | 44 | 393x852|prefs | ✅ |
| hud | button `staff` | 员工 | 61.4 | 44 | 393x852|prefs | ✅ |
| hud | button `shop` | 店铺 | 61.4 | 44 | 393x852|prefs | ✅ |
| hud | button `contest` | 比赛 | 61.4 | 44 | 393x852|prefs | ✅ |
| hud | button `collection` | 图鉴 | 61.4 | 44 | 393x852|prefs | ✅ |
| hud | button `ledger` | 账本 | 61.4 | 44 | 393x852|prefs | ✅ |
| hud | button `1` | ×1 | 44 | 44 | 393x852|prefs | ✅ |
| hud | button `4` | ×4 | 44 | 44 | 393x852|prefs | ✅ |
| hud | button `8` | ×8 | 44 | 44 | 393x852|prefs | ✅ |
| hud | button `16` | ×16 | 49.6 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `mclose` | × | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `music` | 开 | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `sfx` | 开 | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `volume` | 中 | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `contrast` | 关 | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `bigText` | 关 | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `lean` | 跟系统（现在：关） | 138.2 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `reset` | 恢复 | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | button `prefclose` | 关闭 | 232 | 44 | 393x852|prefs | ✅ |
| prefmodal | div `prefrow wide how` | 怎么点一碗配方页挑三样， | 232 | 59.4 | 393x852|prefs | ✅ |
| prefmodal | button `prefval step` | 翻一下 | 47.7 | 44 | 393x852|prefs | ✅ |
| prefmodal | div `prefrow wide how` | 怎么把碗端出去点一下托盘 | 232 | 59.4 | 393x852|prefs | ✅ |
| prefmodal | button `prefval step` | 翻一下 | 44 | 44 | 393x852|prefs | ✅ |
| prefmodal | div `prefrow wide how` | 面板上那七个页签配方、员 | 232 | 59.4 | 393x852|prefs | ✅ |
| prefmodal | button `prefval step` | 翻一下 | 44 | 44 | 393x852|prefs | ✅ |
| guide | button `gbtn ghost` | 先关掉 | 57 | 44 | 393x852|prefs | ✅ |
| guide | button `gbtn ghost` | 不用教了 | 71 | 44 | 393x852|prefs | ✅ |
| guide | button `gbtn main` | 下一步 › | 67.3 | 44 | 393x852|prefs | ✅ |