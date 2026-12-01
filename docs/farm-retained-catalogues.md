# 商店／倉庫跨場景介面重用（2026-12-01）

## 行為

上次的輕量素材／卡片池只減少本次Scene內的重建。本次進一步保留整個商店與倉庫Scene：首次進入才執行preload/create；一般返回農場時sleep，再進入時run/wake，保留商品卡、文字、按鈕、分類、頁碼與預覽物件。只有這兩個展示場景留存，不把農場或戰鬥場景改成休眠。

返回自家仍重新進行原有伺服器進場確認；村落、拜訪、怪物、戰鬥、獎勵及精煉後端驗證不變。公開素材與前一輪33張小圖不變。本輪只改玩家JS與隔離測試，前端標記為20261201-retained-catalogues-v1。

## 資料與生命週期

- 新增catalogue-lifecycle.js，僅對ShopScene／WarehouseScene留存；assets.navigateFarmScene於素材就緒後執行同一導覽入口。原場景返回按鈕也改走此入口，避免仍用scene.start銷毀介面。
- 休眠前移除本Scene的registry快照監聽，關閉暫時彈窗、確認框、品種選擇與圖鑑，清除提示及暫時動畫。倉庫餵食愛心銷毀、跳躍位置回復；不保留一張蓋住下一次進場的舊確認視窗。
- 喚醒時重新接上同一全域存檔串流並套用registry最新快照，不新增Firestore即時監聽或把舊畫面當資產權威。重接具冪等性，反覆進出不增加監聽器。
- 保留上次分類與頁碼，但依最新庫存校正分頁／無效分類／裝備標示。個體武器分類喚醒後顯示入口，不自動重新打開上次已關閉的DOM對話框。
- 護衛犬分類喚醒時沿用既有API重新讀取已發布價目，更新原商品卡；確認租用前也保留既有最新報價驗證。靜態商品仍沿用目前發布版商品設定與原後端驗證，不宣稱新增所有商品的即時價格API。
- 每次訪問有獨立token；前一次價目讀取的遲到回覆不能在返回後重新打開租用視窗，也不能覆蓋新請求狀態。
- 買賣、餵食、裝備／丟棄尚未完成，或彈窗持有輸入鎖時，不准透過導覽休眠。補齊倉庫舊裝備／丟棄操作的進行中鎖及回覆token，避免舊回覆解除下一次操作鎖。原交易ID與安全日誌不清除、不重送；逾時未知結果仍由原全域恢復流程管理。
- 導覽交接到Phaser實際sleep／shutdown前有短暫交接鎖，快速重按不會排入兩個目的地。
- 留存綁定目前群組、帳號與Profile識別；切換後不喚醒舊介面，要求重新載入。此為前端顯示隔離，身份與資產仍由後端驗證。
- 真正shutdown／destroy時清除Scene池、token與事件；直接使用原生scene.start仍會重新建立（保留舊程式與強制重啟的相容路徑）。正常玩家導覽才走留存流程。

最多留存兩個目錄場景，增加的是這兩個介面的記憶體存活時間；休眠時不更新／繪製Scene，既有Scene時計時器暫停。全域resize監聽各保留一份以支援手機轉向，shutdown時移除。沒有增加引擎實例或載入全部戰鬥素材。

## 驗證

```sh
node --test tests/catalogue-lifecycle.test.mjs tests/farm-safety.test.mjs tests/farm-poultry.test.mjs tests/farm-art-cache.test.cjs
RETAINED_CATALOGUE_TESTS=1 node tests/farm-private-backend-browser.cjs
SHOP_STOCK_TESTS=1 node tests/farm-private-backend-browser.cjs
FEED_PREVIEW_TESTS=1 node tests/farm-private-backend-browser.cjs
WEAPON_INSTANCE_TESTS=1 node tests/farm-private-backend-browser.cjs
GUARD_RENTAL_TESTS=1 node tests/farm-private-backend-browser.cjs
```

單元37項通過，包括導覽快速重按、scope變更拒用舊介面、彈窗／進行中操作保護、sleep/wake與shutdown事件清理、原安全日誌與餵食規則。

真實Phaser／Chromium、現行service配MemoryDB：

- 原生返回6輪，加上跨目錄切換與320／390／430尺寸喚醒，商店與倉庫create各只有1次；標題、容器、雞卡與餵食預覽的物件身分保持。
- 休眠期間修改假存檔，返回後顯示最新金幣、庫存及裝備；registry與resize監聽數量不累積，主畫面與兩個目錄同時只有一個處於active。
- 一般往返零新增場景素材請求，農場伺服器進場檢查仍執行。
- 修改MemoryDB內已發布的柯基價目，喚醒後同一張卡顯示110／天、550／週；未修改正式價目。
- 模擬延遲價目讀取，在離開再返回後完成，未重開上一次租用彈窗。
- 模擬買藥、餵食、裝備及丟棄延遲回覆，完成前拒絕導覽，完成後可以正常切換；買藥／餵食均只提交一次及扣除一次。
- 原買賣／庫存／雞蛋分類、四雞種×兩飼料（長尾雞尺寸保留）、個體武器取得／裝備／出售／逾時原交易恢復、柯基1／7天觸控租用與取消／錯誤／離場輸入恢復皆通過。

本輪測試第一次誤用只在自家顯示的HUD按鈕做跨目錄切換，改用明確的導覽入口；另將素材請求統計限定於正式ASSET_MANIFEST，排除另一路背景每日任務素材。沒有修改HUD出現位置、載入規則或交易安全來通過測試。

隔離測試不等於正式玩家／Safari實機驗收，也沒有承諾切換延遲固定幾毫秒。前輪已記錄的批次寶箱逾時恢復測試缺口不在本次修正範圍，未標為通過。

## 交付與發布

僅提交原發布分支，不推main、不部署Functions／Rules／Hosting，不改正式資料或功能開關。本輪正式前端候選為assets.js、catalogue-lifecycle.js、ShopScene.js、WarehouseScene.js、guard-dog-ui.js及client-release.js六檔，須另經使用者核准發布。

緊急回復可回退這六個前端檔案並走原安全更新；留存不寫入伺服器或localStorage，不需移轉或回復玩家資產。未完成交易的日誌與原ID須保留，不能以清快取解決未知交易結果。

## 已核准正式前端發布

使用者後續明確要求發布正式網站。以當時main `515a92fdc18b9ad4bdaad57e872e81e4af62a2af`為父，建立六檔獨立提交`f04de02a02b46e13c94dfa5500ebe94efe8ffa00`；推main成功並git ls-remote讀回同SHA。六檔為ShopScene.js、WarehouseScene.js、assets.js、catalogue-lifecycle.js、client-release.js及guard-dog-ui.js，blob均與已驗證`6fa4bbd8ef3b22f27913c6aec2be17ef05da301a`一致；既存檔main基底亦與測試來源父提交一致。其他前端、素材與後端保持原樣，未整支合併發布分支。

首次GET公開ShopScene.js在CONNECT階段被目前環境代理403阻擋，未取得網站回應；其餘同站檔案標NOT_REQUESTED_NETWORK_BLOCK，沒有重複請求或宣稱公開新版已核對。main推送已完成，Pages公開artifact與玩家實際更新後驗收仍待確認。沒有部署Functions、Rules或Hosting，沒有修改正式資料／准入、沒有自動重送或回復。

更新後標記應為20261201-retained-catalogues-v1。人工驗收：商店／倉庫各進入一次後，使用返回按鈕回自家再進入數次，原分類保留；庫存／金幣／裝備更新，確認視窗不殘留，餵食與租用正常。第一次更新仍需重新載入程式；本次重用只適用同一次遊戲開啟期間。
