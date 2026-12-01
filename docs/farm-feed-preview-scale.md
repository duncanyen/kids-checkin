# 倉庫餵食日本長尾雞大小修正（2026-12-01）

原因：WarehouseScene.feedItem將所有品種的完整圖框顯示寬度固定96。母雞圖框314、可見高度287；日本長尾雞圖框400、可見高度221，因此原日本長尾雞只有53.04可見高度，母雞為87.75。

改為沿用農場既有BREEDS.displayWidth比例：預覽寬度＝96×（品種displayWidth或64）÷64。日本長尾雞圖框顯示寬度156，可見高度86.19；其餘雞種維持96，保留圖片比例、長尾與原動畫。此修正限餵食預覽，不改原圖、倉庫品項圖示、農場雞隻尺寸或遊戲規則。

修改玩家WarehouseScene.js及client-release.js（20261201-feed-preview-scale-v1）。不需要更新Functions。

隔離驗證：

- `node --test tests/farm-poultry.test.mjs`：9/9通過。
- 本機靜態伺服器8032，`FEED_PREVIEW_TESTS=1 node tests/farm-private-backend-browser.cjs`：真實Phaser、現有後端service、MemoryDB，四品種×菜蟲／蚯蚓8組通過；原扣除數量、30／60分鐘提示、動畫、解除操作鎖一致；由長尾雞切回母雞恢復96寬，沒有沿用放大比例。
- 實際atlas裁切高度測量：母雞87.75、烏骨雞83.77、布雷斯雞87.13、日本長尾雞86.19。檢視真實畫面截圖，身體尺寸接近、長尾完整，無遮住上方資訊或下方分類。
- 截圖：/tmp/gugu-feed-preview-worms-hen.png、/tmp/gugu-feed-preview-worms-onagadori.png，其他品種與蚯蚓亦各有截圖。皆為隔離假資料，不是正式餵食交易。

本輪提交原發布分支，沒有推main／部署、修改正式玩家資料、功能准入或精煉設定；正式前端更新仍須另行核准。

## 已核准的正式前端發布

使用者後續明確要求發布正式網站。已以main `76e174a4418907bc9c55d5ae2ac416d043ee3616`為父建立兩檔獨立提交`8acb41977ce4835a63ca13e4ce4b69e5f09ebf87`，推main成功並讀回相同SHA；兩檔blob與測試過的`864c88806f188cf9d8279a598a0fd3e1fa52d085`一致。其餘main檔案保持，沒有整支合併發布分支或更新Functions。

公開兩檔GET在CONNECT階段被本環境網路代理403拒絕，未取得網站回應；不可宣稱Pages公開新版已核對或正式玩家已驗收。推送已完成，不自動重送或回復。新版本標記為20261201-feed-preview-scale-v1。
