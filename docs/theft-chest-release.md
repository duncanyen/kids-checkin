# 成功偷蛋額外 5% 寶箱

每筆後端確認成功、實際取得至少 1 顆蛋的偷蛋交易，獨立抽一次 0–9999 整數，0–499 得到 1 個未開啟寶箱。直接 stealEgg 與 visitEncounter + stealWhenClear 共用相同邏輯。攔截、無蛋、倉庫已滿、冷卻或不合法目標不發箱；不是每顆蛋各抽一次。護衛犬、蛋種、禁偷時間、排行榜與任務保持原邏輯。

寶箱快照固定為 1–100 金幣，保留當下既有 Cards.dropSnapshot 的圖鑑設定；日後修改圖鑑設定不改舊寶箱。沒有新增精煉石來源。偷蛋結果原視窗增加一列寶箱及圖示，倉庫的既有寶箱清單顯示「偷蛋獲得」，沿用原開箱／批次開箱。

安全：亂數只在進入 Firestore 交易前取一次，自動交易重試沿用該值；蛋的轉移、冷卻、寶箱計數、來源文件和原交易收據原子提交。已提交的原請求重送只讀原收據，不重抽、不重複發箱；開箱延用既有冪等及歸屬檢查。箱 ID 綁定本人 Profile、群組與原交易，不偽裝成擊敗怪物。

後端以線上完整來源 ZIP 的最小增補發布：只修改 farm-transactions.cjs 的兩個唯一接線位置、加入 theft-chests.cjs。保留同 ZIP 內精煉、圖鑑、遊玩時間、水豚或其他怪物程式。需確認線上 cards.cjs 與有圖鑑快照能力的 chests.cjs 已存在；缺少即停止，不以 main 中較舊的整份後端覆蓋正式來源。

前端基準：main 8741c6a2408f4b08de9793957bc8eb679cd5e5be（已包含遊玩時間）。本次只發布 chest-ui.js、steal-result-ui.js、client-release.js 三檔。兩區各一個既有 gameOpsFarmTransaction，共 2 個 Functions 先通過來源、參數及權限後檢，才推送指定三檔至 main。營運中心、Rules、索引、IAM、資料移轉、既有功能旗標與掉落設定不變；不用新增服務或重設排行榜。

驗證：完整相容後端基準的隔離工作區 `/tmp/theft-chest-validation` 套用固定增補，6 項新增測試及既有進場、寶箱、圖鑑共 38 項通過。真實 Phaser + 實際隔離後端驗證偷蛋、寶箱提示、390/320 木框範圍、來源標籤與開箱。Firestore Emulator 驗證同時偷蛋只有一筆成功、只轉移一蛋並建立一箱，以及跨請求同時開箱只付一次；沒有正式資料讀寫。

Repository 的 backend source 與正式 Functions 的版本分開維護。新增後端測試須在完整相容基準套用 scripts/theft-chest-backend-spec.json 及新模組後執行，不以舊 main backend 取代正式來源。發布工具離線測試驗證所有全域名稱與完整 prepare 路徑，防止先前 PROJECT 未定義問題。

中斷後只用原目錄 --postcheck，不重跑發布、不自動回復；原來源 ZIP、設定、權限與發布前 main 都會保留。正式功能狀態須以 THEFT_CHEST_RELEASE_VERIFIED 與人工偷蛋／開箱驗收確認。
