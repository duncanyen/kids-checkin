# 商店賣出分開雞與蛋（2026-12-01）

賣出分類改為「雞／蛋／武器／其他」。「雞」只列可出售的雞隻，「蛋」只列各雞種庫存蛋；維持有庫存才顯示、庫存數量、出售確認、價格、數量上限及原後端交易。

買進仍為原六類，不顯示沒有買進商品的蛋分類。從賣出「蛋」切回買進，自動回到「雞」，避免停在無效分類。倉庫原有雞／蛋歸類不受影響。

實作：`item-categories.js`新增商店專用分類清單及分類函式；`ShopScene.js`於建卡、庫存重排、分類驗證與分頁使用一致分類。前端版本標記為`20261201-shop-chicken-egg-tabs-v1`。

隔離驗證：

- `SHOP_STOCK_TESTS=1 node tests/farm-private-backend-browser.cjs`通過。真實Phaser、現行service、MemoryDB，操作原商店入口，驗證雞蛋不混列、雞隻出售、蛋最大數量出售、庫存更新、其他物品分頁、庫存變動時對話框縮減／關閉、裝備保護、買進分類恢復及320／390手機寬度。
- 所有雞種的雞／蛋分類對照、商店賣出四類與倉庫既有分類獨立檢查通過。
- 已檢視`/tmp/gugu-shop-stock-eggs.png`截圖，確認四個分類按鈕及蛋庫存顯示；測試圖片為本機假資料，不是正式交易。

本輪只修改前端並提交原發布分支，尚未發布main／GitHub Pages；沒有部署Functions或修改正式資料、精煉准入、價格或Rules。正式發布範圍為ShopScene.js、item-categories.js、client-release.js三個玩家檔案，保留先前弓箭及武士刀修正。

## 正式發布紀錄

使用者已明確核准發布正式網站。以遠端main `84a7093f4e023f229e0970e8963443da4f143e40`為父，建立三檔獨立提交`76e174a4418907bc9c55d5ae2ac416d043ee3616`；推main成功並讀回相同SHA。三檔blob與測試過的`466e301a1ae3a724b611d4f721bbf8b1f1838043`完全一致，archery.js及combat-rules.js均保留當時main原內容，沒有整支合併發布分支。

三個Pages公開檔案GET皆於CONNECT階段被環境網路代理403拒絕，未取得網站HTTP回應，不能宣稱公開新版artifact已驗證。推送main已完成，Pages公開結果與更新後玩家畫面仍待確認；未重送部署、修改Functions或操作正式玩家資料。
