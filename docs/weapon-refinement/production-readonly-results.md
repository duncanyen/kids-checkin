# 正式唯讀盤點第一輪結果

日期：2026-11-29（台灣時間）。來源為使用者Cloud Shell回傳，採集時間05:49:49～05:49:58，工具commit `baacb8c`。證據見[回傳摘要片段](evidence/production-readonly-2026-11-29/user-returned-summary-excerpt.txt)。貼文末尾缺JSON結尾大括號，因此保留為txt片段，不補造完整原始JSON。本機沒有重新連線正式專案。

| 項目 | 正式回傳結果 |
|---|---|
| 專案 | homebasedb，476832900272，ACTIVE |
| Firestore | asia-east1，Native，PESSIMISTIC，PITR啟用 |
| Functions | 台灣12支、新加坡17支，均ACTIVE，兩區10支既有callable均存在 |
| 既有參數 | 身分開關true，6支gameOps農場開關true，兩區一致 |
| 精煉發布環境參數 | 均未提供，不能推論已部署新版准入保護 |
| Firestore／Storage Rules | 已發布hash均與候選一致 |
| 兩個週榜欄位CG索引 | stolenEggs20261123、monsterKills20261123均READY |
| boxes.openedAt CG ASC | MISSING，未建立 |
| ready文件 | ready、farmReady均true |
| 精煉設定 | release/current及三種設定pointer均ABSENT，未初始化 |
| Hosting | site homebasedb存在；本次讀取的本機targetBindings為空 |

本輪18次GET、5次營運文件請求、0玩家文件讀取、0正式寫入。**INCOMPLETE_METADATA，發布仍NO_GO**。ACTIVE不等於候選版本已部署或真實交易已驗證；PITR不等於備份與還原演練完成；localTargetBindings空不代表其他checkout沒有target。

## 待補查與修正

- 兩個精煉複合索引UNKNOWN：工具使用collectionGroups/-/indexes收到400 INVALID_ARGUMENT。修正為分別查詢兩個明確collectionGroup，各自保留完成狀態。這是工具錯誤，不是正式資料損壞。
- RTDB instances 403 PERMISSION_DENIED：Management API資源改用project number。403本身不能區分資源識別、API、OAuth scope或IAM；若仍403，繼續標未查證，不自行改權限或啟用API。
- RTDB Rules未讀取，不能宣稱與候選一致；不改查根資料。
- 新增2項安全回歸，12項Python測試及其Node包覆測試通過；尚未取得修正版正式結果。

## 下一步與邊界

使用修正版唯讀工具重跑，確認兩個精煉複合索引及RTDB。若仍403，先定位唯讀存取缺口。不建立索引、初始化參數、修改Rules／IAM、部署、備份或移轉。正式寫入均須後續明確授權。

## 第二輪：修正尚未解除錯誤

使用者回傳工具commit `dffd7ea`，採集時間2026-11-29 05:59:15～05:59:23（台灣）。[第二輪正式摘要](evidence/production-readonly-2026-11-29/second-summary.json)為完整JSON，19次GET、5次營運文件請求、0玩家讀取與0正式寫入。

兩個明確collectionGroup索引查詢依然各400 INVALID_ARGUMENT，RTDB改project number後仍403 PERMISSION_DENIED。前輪「修正」只是候選調整，未解決正式錯誤；不能宣稱查詢方式是已確認唯一根因，不能把UNKNOWN補為MISSING。

其他證據與第一輪一致。整體仍INCOMPLETE_METADATA／NO_GO。先前工具過度縮減錯誤內容，只保留status，無法定位400原因或403的權限／服務原因。下一步僅針對這3個失敗metadata GET取回有長度限制、移除Token及email的錯誤message與ErrorInfo reason，保留成功時索引定義。不重跑營運文件、不讀取玩家、不啟用API／變更IAM、不再要求下載116MiB。正式真實原因需以補查回應為準。

## 錯誤說明補查：已定位請求缺口

使用者提供三項API錯誤message：兩個Firestore索引均為 `Invalid page size. Only 0 is supported.`；RTDB為使用local ADC卻未指定quota project，附帶reason SERVICE_DISABLED。

確認索引400是pageSize=100不被此API接受，而非已確認的collectionGroup路徑錯誤。修正為pageSize=0。RTDB加入僅限該Management API的 `X-Goog-User-Project: homebasedb` 請求header；不修改ADC檔、gcloud設定、IAM或啟用API。這次SERVICE_DISABLED附帶明確缺quota project說明，不能單憑reason推論API尚未啟用。補header後如仍失敗，保留錯誤再定位，不擅自授權serviceusage.services.use。

新增 `--metadata-gaps-only`：只補查索引及RTDB，0營運文件讀取，不重跑服務／已確認Rules。本機14項Python安全測試及Node包覆測試通過；正式API修正後結果尚待Cloud Shell回傳，仍NO_GO。後續下載固定commit單一Python檔即可，不必git fetch整個shallow歷史。
