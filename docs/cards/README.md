# 圖鑑卡平台第一版

開發分支：`feature/farm-card-collection`。第一張為「豐收母雞卡」，採 A 原作經典角色；本次沒有部署、修改正式設定、發卡、補發或更動精煉准入。

## 玩家規則

- 下方第四個「圖鑑」按鈕開啟 DOM 收藏視窗，不重建 Phaser 場景；關閉、Escape、場景 shutdown 會解除輸入鎖與復原焦點。
- 五階：普卡／銀卡／金卡／白金卡／鑽石卡；產蛋速度 +1%／+2%／+3%／+5%／+10%。卡名、階級、持有量、歷史解鎖、目前效果及合成需求均可查看。
- 3 普 → 1 銀、3 銀 → 1 金、3 金 → 1 白金、2 白金 → 1 鑽石；100% 成功、不收金幣、無保底、沒有週任務發卡。
- 普／銀／金總取得率 5%，條件占比 90%／9%／1%；單箱實際 4.50%／0.45%／0.05%。白金與鑽石不直接掉落。每卡種獨立抽選；寶箱其他金幣、物品、精煉石獎勵不被取代。
- 掉落在開箱時以獨立伺服器密碼學亂數判定；同一交易重試沿用同一組亂數。新寶箱建立時保存設定快照；舊箱沒有快照即沒有卡，後台修改或關閉掉落不重寫既有箱。
- 卡片不占倉庫容量、不出售、不贈送、不交易、不拆解。同農場只取本卡持有的最高階，自動生效；收集解鎖不隨合成消耗而消失。
- 帳號＋Profile＋群組綁定農場；跨裝置一致，同帳號不同群組不共享。拜訪不帶自己的加成給對方。

## 產蛋計算與安全

`interval = breed.interval * 10000 / (10000 + productionSpeedBp)`。四小時原週期遇 +10% 約為 3 小時 38 分 11 秒；每次蛋數、每日儲蛋上限、生病及滿產停鐘規則不變。

首次取得或最高階改變時，在同一交易先以舊倍率結算到伺服器時間，再將健康、未滿產雞隻的剩餘週期按比例換算。已累積的進度保留；不回頭以新倍率重算離線時間。病雞／滿產鐘不被重啟。

卡片權威持有量在 `ops_farm_cards/{hash([profileId,groupId,accountId])}`，持有數量依 cardId 分五階陣列，含 revision 與永久 unlocked。農場 `cardProductionSpeedBp` 僅為客戶端顯示投影；FarmTransaction 自家與拜訪、禮包、每日領獎使用 protected card owner 重新解析倍率，不接受客戶端的數量、效果、機率或掉落結果。

合成走既有 `ops_farm_transactions` 收據與一般交易恢復，`expectedRevision` 防止不同裝置同時扣同批卡。同一 requestId 防重，逾時先查原收據；UI 另外保存 scoped payload＋requestId，重新開啟也不另造合成。戰鬥未結算或武器移轉 staging 時不允許合成。開箱的原結果可重讀，只有實際新開的箱才加入持有量；重疊批次不重複發卡。

部署時須確認正式 private farm Rules 仍禁止玩家寫入整個 farm，並禁止所有 `ops_*` 客戶端存取。現有 `rules/firestore.private-farm.candidate.rules` 的 ops-prefix 排除可涵蓋新集合；`game-admin/rules/firestore.ops.fragment.rules` 增補兩個集合。片段不是可直接覆蓋正式 Rules 的完整檔，也無法抵銷其他寬鬆 allow。

## 營運中心

導覽新增「圖鑑卡管理」。`cardConfig` 讀取目錄與設定；`saveCardConfig` 限現行有效 admin，沿用既有管理驗證，不授予權限。

設定為 `ops_game_config/cards`：

```json
{"enabled":false,"revision":0,"drops":{"harvest_hen":{"chanceBp":500,"tierWeights":[9000,900,100,0,0]}}}
```

預設僅停止新箱附帶卡片機會，避免程式部署即自動開放；開放需由營運中心明確儲存。保存設定要求原因與 expectedRevision，包含請求防重與 ops_audit 前後值。率為 0–100%，階級占比合計 100%；白金與鑽石權重強制 0。關閉不移除既有卡片加成或舊快照。

## 擴充方式

1. 在 `js/farm/card-catalog.js` 增加 append-only 定義：穩定 id、名稱、插圖路徑、effect key、五階 values。五階配方共用，不把規則散落在場景。
2. 收藏、合成、後台與前台都遍歷目錄，不另外建立每卡專用 API／頁面。最多 32 種卡的安全上限、每階 10 億張及 revision 溢出保護。
3. 新卡在既存設定中沒有資料時以 0% 起始；舊箱快照只抽原有卡種，不因新增目錄混入新卡。新的機制版本需保留歷史快照解讀器。
4. 效果 resolver 目前同類效果取最大值（產蛋硬上限 +10%）。若新增攻擊、爆擊、掉落等不同效果，須新增對應權威消費端與測試，不只添加 UI 文案；不能把任意 effect key 當成可執行指令。
5. 新卡藝術可重用五階 frame family；插畫、框、階級與能力文字分層。現有卡值不可直接改寫成另一套能力；另作版本及既有卡持有者處理方案。

## 發布／回復準備

本次只是開發，不提供自動正式發布。

- 維持既有權限／參數下，同步兩區 FarmTransaction、Admin、Redeem、DailyChallenges 的相關依賴；編譯 `scripts/prepare-game-admin.cjs` 會包含 card-catalog.js。Redeem／Daily 的改動是避免獎勵造成的養殖結算繞過權威倍率。
- 後端先驗證，再發布營運中心及玩家前端／版本標記。介面從第四個 dock 接入；新圖片只在打開收藏時讀取，沒有常駐新監聽器或每幀 API。
- 正式未開放前檢查 Rules、現行來源差異、備份與測試帳號，再另行核准設定開放；不與精煉白名單或統計開關混用。
- 尚未發卡時可回復前端／後端原版本。已有卡片與產蛋加成後，不可直接回退到忽略倍率的舊養殖程式；應先停新箱掉落，保留已取得卡片、快照與權威倍率，以相容的向前修復處理。

## 驗證

- `node scripts/prepare-game-admin.cjs`
- `node --test game-admin/tests/*.test.cjs`
- `node --test tests/farm-poultry.test.mjs tests/farm-safety.test.mjs`
- 本機靜態伺服器上執行 `CARDS_TESTS=1 FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs`
- `FARM_BASE_URL=http://127.0.0.1:8032 node game-admin/tests/cards.browser.cjs`

瀏覽器測試需 Playwright、Chromium，以及 Phaser 3.60.0 的 `/tmp/kids-phaser.js` 測試快取（可用 `PHASER_FIXTURE` 指定既有檔案）。

測試為交易記憶體測試庫＋真實 Phaser／Chromium＋隔離 SDK／真實應用服務；不是正式資料或正式裝置測量。沒有使用 Firestore Emulator，不宣稱完成 Emulator／正式 Rules 部署驗證。

藝術來源：以使用者選定 A 原作經典設計為參考，透過 imagegen 生成無字插畫，轉為 480×720 WebP；框與能力文字由 UI 渲染。原圖不納入首屏 Phaser 貼圖。

卡面 v2：普卡維持母雞，銀卡／金卡／白金卡／鑽石卡分別使用烏骨雞／布雷斯雞／日本長尾雞／梵天雞。四張新插畫以原卡與遊戲雞種圖為參考生成，壓成 480×720 WebP；前端 `card-art.js` 管理階級對應，不改後端數值或目錄協定。開箱獎勵與合成成功畫面共用對應卡圖。

尚未取得的階級不建立插畫 img，顯示黑白棋盤背景、「？」與未知卡面；首次實際取得後揭露。沿用後端永久 unlocked，曾取得但後來作為合成素材消耗仍保持揭露，未取得高階不會因為擁有低階而提前揭露。此美工修改尚未部署；原本固定 a8d89c5 的初版發布工具不包含 v2。


### 村落風格介面 v3（設計驗收，未上線）

重新沿用正式遊戲的 `egg_result_panel.png` 木框九宮格、`ui-wood.webp` 花葉木牌、`wood-label.png` 進度標籤及 `coop_clean_button_yes/no.png` 立體按鈕。五階卡框維持稀有度識別，能力列改用遊戲蛋圖示；操作按鈕統一尺寸、觸控範圍與反白狀態。

收藏進度依永久解鎖計算；規則收進原生 details，卡面優先。手機兩欄可捲動、標題與關閉鈕固定在捲動區外，獨立層級避免捲動卡片攔截關閉。沒有新 API、監聽器、Phaser 場景或遊戲規則變動。

預覽是隔離測試持有量，非正式發卡；檔案在 `/workspace/card-collection-review/village-v3/`。
