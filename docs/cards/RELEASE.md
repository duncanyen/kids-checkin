# 圖鑑卡正式發布入口

使用者已核准上線。程式來源固定為 `a8d89c54898dcd416688738a8ca9b5c023f99db2`，玩家 main 基準固定為 `b5bca7bc76c3075b5d0b2abbb87446fe97ed1afa`。

`scripts/release-card-collection.py` 只透過既有 Cloud Shell gcloud 登入執行；不使用 ADC、服務帳號金鑰、瀏覽器 Console 或新增權限。開發工作區沒有正式 GCP 登入，因此本地測試不代表部署成功。

## 執行順序

1. `--prepare`：唯讀取得八個既有 Functions 的完整來源 ZIP、設定及 IAM；保存專案 IAM、精煉發布與四組設定、目前 Firestore Rules、Hosting 完整檔案表及安全設定。不讀玩家文件、不寫設定。只接受已審查 private-farm Rules 的完整雜湊；不同時停止，不能略過或直接覆蓋 Rules。
2. 在私人輸出目錄產生限定程式差異：兩區 `gameOpsFarmTransaction`、`gameOpsAdmin`、`gameOpsRedeem`、`gameOpsDailyChallenges`。新增 cards.cjs 與 game/card-catalog.js，並套用各入口所需的卡片、養殖依賴差異；不整包覆蓋其他現行程式。任何上下文不符，準備階段即停止。
3. `--execute-approved`：核對所有基準後，每個 Function 僅一次 `updateMask=buildConfig.source`。八個來源內容、既有設定、IAM 全部驗證後才發布營運中心。
4. Hosting 僅覆蓋 app.js、index.html、management.js，保留所有其他檔案與 config；相容已審查的排序前／排序後版本，不覆蓋報表或精煉頁。
5. Hosting 驗證後，從固定 main 產生隔離提交，僅加入十二檔玩家圖鑑資產及程式，再正常 fast-forward 推送 main。不合併整個開發分支、不強推。驗證 Pages 公開內容雜湊。
6. 成功狀態為 `CARD_COLLECTION_RELEASE_VERIFIED`。`cardDropConfig.enabled` 應仍為 false，功能程式已發布，但此時新箱尚無卡片掉落。

執行需要既有的 `$HOME/kids-checkin` Git checkout 及其 GitHub main 推送權限。所有私人輸出必須位於 Git 目錄外。工具不會新增 IAM、部署 Rules、匯出或匯入資料庫、移轉武器、擴大精煉白名單或啟用統計。

## 營運中心設定開放

部署後登入 `https://homebasedb.web.app/`，進入「圖鑑卡管理」→「編輯圖鑑卡掉落」。使用原有 Admin 驗證及確認按鈕：

| 欄位 | 值 |
| --- | --- |
| 新寶箱卡片掉落 | 開放 |
| 豐收母雞卡取得本卡機率 | 5% |
| 普卡占比 | 90% |
| 銀卡占比 | 9% |
| 金卡占比 | 1% |
| 原因 | 上線豐收母雞圖鑑卡；新怪物寶箱總掉落5%，階級90/9/1，舊箱不補發 |

白金、鑽石不直接掉落；無保底；合成固定 3→3→3→2、100% 成功；同農場只取最高持有階級。只儲存一次，結果不明先重新讀取，不連按。此設定獨立於精煉發布控制，無須修改精煉白名單。

儲存後，以同一 release.py、同一 `--output` 執行 `--postcheck`。應同時看到 `CARD_COLLECTION_RELEASE_VERIFIED`、`cardDropConfig.enabled: true`、`approvedRates: true`，並核對管理頁版本及操作紀錄。工具後檢只有 GET／唯讀 Git 查詢，不發布或重送。

## 中斷、驗收與暫停

中斷或不明結果先執行 `--postcheck`，不要重新執行 execute 或刪除 attempt marker。部分完成時保存原目錄，再針對從未送出的目標另做續行審查。工具不會自動重試或回復。

人工驗收：主頁第四個按鈕可開啟圖鑑、五階外框與持有量正常、關閉後遊戲可操作；新寶箱顯示卡片機率，舊寶箱沒有補發；有足夠實際卡片時驗證合成、重新登入與跨裝置數量一致、其他群組不共享。5% 為機率，不以少量沒有掉卡判定失敗；不要在正式區強制發卡或改機率測試。

暫停僅將「新寶箱卡片掉落」改為關閉並填原因。已取得寶箱沿用快照，既有卡片與產蛋加成保留。正式資料尚無卡片時，保存的原始 ZIP、Hosting version 及 main 父提交可作經審查的回復基準；已有卡片後不得盲目退回忽略倍率的舊後端，應保留相容結算並向前修復。

本次發布工具隔離測試為 mock 雲端 API，不是正式部署或 Firestore Emulator；卡片功能的瀏覽器與服務測試限制見 VALIDATION.md。


## 卡面與村落介面獨立發布

UI v3 來源 `111b2b6ac6d52d59b31a76fcd9ae562a187117d5`。發布以已完成初版的 `434e7fc4313e84a60901e4f1ff6bb39a4d0e9337` 為父提交，隔離加入 11 個玩家檔案，發布提交 `3fa29131fcaf05360bc5a06af4f3bb1fb606cb10`。不合併開發分支，不更新 Functions、Admin Hosting、掉卡設定、精煉或玩家資料。

`scripts/verify-card-village-ui-publication.py` 是此版本的唯讀公開檔案後檢，無須 GCP 登入。不應以初版工具要求 main 仍等於舊提交的結果判定這次 UI 更新失敗，也不可重跑初版 execute。

本環境 GitHub Pages 連線遭 proxy 403 阻擋，main 推送與 Git 內容可核對；Pages 公開內容仍須在可連線的 Cloud Shell 執行新版後檢，不宣稱已完成公開驗證。人工驗收須確認 PWA 更新後的雞種卡圖、未知階級問號、木框及按鈕樣式。
