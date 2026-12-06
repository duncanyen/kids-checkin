# 第一版隔離驗證

日期：2026-12-06。沒有正式資料讀寫、部署、功能開放、發卡或補發。

- `node --test game-admin/tests/*.test.cjs tests/farm-poultry.test.mjs tests/farm-safety.test.mjs`：439 項通過。
- `CARDS_TESTS=1 FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs`：真實 Phaser、隔離 SDK 與真實應用服務通過。含第四個 dock、五階卡面、素材不足停用、精確合成、最高階生效、手機觸控／原生捲動、320／390／768／1280px、輸入鎖復原、Escape、已提交回應遺失＋原收據恢復、寶箱獎勵卡片與持有數同步。
- `FARM_BASE_URL=http://127.0.0.1:8032 node game-admin/tests/cards.browser.cjs`：營運中心真實服務測試通過。預設 5%、調整取得率及階級占比、拒絕不合計 100%、revision、防重、原因及操作紀錄；手機版沒有橫向溢出。
- `git diff --check`：通過。

交易測試使用 MemoryDB 測試庫；瀏覽器為 Chromium 手機尺寸與觸控模擬，沒有實體 iOS／Android 裝置或 Firestore Emulator 驗證，不代表正式區後檢。

驗收圖保存在工作區 `/workspace/card-collection-review/`：`mobile.png`、`five-tiers.png`、`chest-reward.png`、`admin-settings.png`。截圖帳號與資產均為隔離 fixture；後台圖的 7.5% 為輸入修改驗證範例，不是正式設定。


## 卡面 v2 與未知卡揭露

- 四張新生成雞種插畫，普卡原圖保持不變。
- 真實 Phaser／Chromium 隔離服務測試通過：零卡時五張均為問號棋盤、無插畫 img；普卡合成銀卡後兩階已解鎖，即使普卡為 0 仍顯示；更高三階仍隱藏。
- 五階全解鎖時依序驗證母雞、烏骨雞、布雷斯雞、日本長尾雞、梵天雞及五個不同插畫路徑，圖片解碼成功；390px 與既有 320／768／1280px 排版無橫向溢出。
- 原合成扣卡、無金幣扣款、最高階加成、跨重新開啟、逾時原請求恢復與開箱流程皆通過。卡片／養殖／交易安全 40 項 Node 測試通過。
- 未讀寫正式玩家資料，未改機率、配方、加成或發布到正式區。畫面留存於工作區 `/workspace/card-collection-review/breed-v2/`。
