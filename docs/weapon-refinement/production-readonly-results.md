# 正式唯讀盤點結果：盤點完成、發布仍 NO_GO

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

## 最終補查：唯讀盤點範圍已完成

採集時間2026-11-29 06:07:10～06:07:12（台灣），工具commit `9e3e278`。使用者回傳[完整補查摘要](evidence/production-readonly-2026-11-29/gaps-final-summary.json)，toolSha256與固定commit工具一致；7次GET、0營運文件／玩家文件讀取、0寫入，errors為空。這是Cloud Shell使用者回傳證據，本機未另外登入正式環境。

本次索引／RTDB結果與前兩輪服務、Firestore／Storage Rules及參數證據合併後，完成本次明確限定的正式唯讀盤點。各輪採集時間不同，不宣稱為單一原子時間點、完整IAM稽核或候選artifact已正式部署。

| 項目 | 最終證據 | 後續 |
|---|---|---|
| 精煉交易複合索引 | ops_refinement_records MISSING | 待另行授權建立並等待READY |
| 農場統計快照複合索引 | ops_refinement_farm_snapshots MISSING | 同上 |
| 寶箱統計補算單欄位索引 | boxes.openedAt CG ASC MISSING | 建立時須保留正式既有其他索引，不能直接整份覆蓋 |
| 兩個20261123週榜索引 | READY | 本次無異動 |
| RTDB | homebasedb-default-rtdb，ACTIVE，asia-southeast1 | 現有RTDB仍在新加坡，不能稱所有資料庫都在台灣；本次不遷移 |
| RTDB Rules | canonical hash fab4967858646cb3a48dee72e4c88490305d4ff72cbe37d302b1b337e3461de2，與候選JSON一致 | 無須為本輪差異重部署Rules |

先前400／403的盤點連線阻擋已解除。READ_ONLY_METADATA_COLLECTED只代表已取得證據，不代表缺少的索引已建立。先前未查證／尚待修正結果段落保留為歷史紀錄，以本節為最新。

### 正式發布狀態與建議順序

**NO_GO**：3個索引未建立，精煉發布控制及三種參數pointer仍未初始化（05:59正式讀取證據）；相容artifact部署／權限、正式備份與隔離還原、專用測試scope、移轉及資產對帳仍須依release-plan逐項完成。不可因讀取API成功直接開放玩家或宣稱功能已上線。

下一個最小正式變更建議為「只新增上述3個索引、保留既有索引、等待READY後唯讀複查」，提交具體命令／差異供核准後執行。此為索引配置寫入，超出目前唯讀授權，本輪沒有執行。後續仍分開安排相容版本部署、參數關閉狀態初始化、備份還原／移轉與白名單驗收，不同時全服開放。實機DEFERRED_BY_USER維持原狀，不補為PASS。

## 正式索引建立完成：使用者回傳三項READY

2026-11-29（台灣日期）使用者回傳Cloud Shell執行結果：兩個複合索引POST與boxes.openedAt PATCH均已提交；後續狀態由CREATING轉為三項READY，結尾顯示「三個索引均READY」。依據為[使用者終端摘要紀錄](evidence/production-readonly-2026-11-29/index-ready-user-reported.json)，未提供精確執行時間與完整作業JSON，本機未另外查詢正式API。不能把本次有授權的索引寫入稱為整個階段零正式寫入；先前唯讀盤點的零寫入證據仍維持原事實。

索引建立前置條件現已通過。先前MISSING／候選未建立的描述為歷史，已不再是目前索引阻擋。工具已按審閱計畫提交，保留既有欄位設定的設計與測試見index-addition-runbook；如需完整最終審查證據，可從Cloud Shell保留的before.json、operation-*.json與ready.json對照，不假稱本機已收到這些完整檔案。

整體發布仍NO_GO：正式相容artifact部署範圍與版本、備份／隔離還原證據、正式參數初始化、指定測試scope、移轉及資產對帳等仍須逐步準備、核准與驗證。此次建立索引不等於部署／初始化參數／改Rules／移轉或開放功能的授權。下一步先整理固定候選commit、相容部署清單、備份及還原所需範圍，再依授權分步執行，不直接啟用精煉。
