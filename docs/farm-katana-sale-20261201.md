# 武士刀上架與新價格

2026-12-01（台灣）。使用者要求武士刀開放商店購買，買進30000金幣、出售15000金幣。

修改唯一商品來源js/farm/combat-rules.js的katana：purchasable=true、buyPrice=30000、sellPrice=15000。WEAPONS_CONFIG沿用此商品資料，玩家ShopScene、可信任FarmTransaction及營運中心gameBalance均使用同一模型。原始攻擊力400、攻擊怪物限制、手勢／速度、圖片、精煉規則及能力快照不變。既有武士刀不重新建立或移轉、不補退過去成本；賣出不自動解除精煉、不額外返還精煉成本，仍沿用原確認及後端限制。

玩家client-release預備更新20261201-katana-sale-v1。本輪只修正／隔離驗證與發布分支提交，未推main、部署Functions、修改正式玩家或准入／統計。正式套用需先更新兩區FarmTransaction的game/combat-rules.js；營運中心gameBalance也讀同一包內模型，因此兩區gameOpsAdmin需同步相同檔，避免管理介面顯示舊售價。只換此檔、保留其他來源（包含已上線進場攻擊與排行）、環境／權限／開關，不重新使用舊全關codebase覆蓋目前原農場准入。後端驗證通過後，再發布玩家combat-rules.js與client-release.js兩檔。

27項隔離測試通過：買／賣及重送去重、價格／purchasable前端竄改不影響伺服器計價、29999金幣不足／滿倉不扣款、兩把V2實例ID不同、賣一把留另一把且其他武器既有+1狀態不變、原武器／精煉／進場命中回歸與營運中心商品內容。舊戰鬥的傷害規則不變。

KATANA_TESTS=1 node tests/farm-private-backend-browser.cjs通過實際Phaser商店流程：買兩把每把30000、倉庫裝備／重登保存／卸下、出售一把15000、原始武士刀一擊野狼與原獎勵不變。所有資產為MemoryDB假帳號，沒有正式交易；正式callable Emulator案例同步改為購買／出售新價格及去重，但本輪未執行官方Emulator。

證據：docs/weapon-refinement/evidence/katana-sale-20261201/。截圖在/tmp/gugu-katana-available.png、/tmp/gugu-katana-sale.png。本次不是正式上架完成證明，需後續按相依順序部署及公開檔案／玩家驗收。
