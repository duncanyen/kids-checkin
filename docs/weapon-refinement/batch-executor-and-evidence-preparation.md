# 私人證據保存、批次核心與首批最新快照準備

2026-12-01（台灣）。使用者要求依序準備異機保存、完成批次執行器隔離驗證、準備首批5農場最新前檢與完整快照，再單獨核准移轉。本輪沒有上傳私人資料、執行正式移轉或回復、啟用功能或部署，不重做PITR匯出／隔離匯入／B1／B2／B3。

## 已完成的前置證據

使用者回傳 `~/nexus-26-restore-audit.6Y7PTt/result`：26個農場、39把付費武器的隔離還原選定欄位全數通過，metadata來源、173281份文件作業數、UID與checksum均核對。這不是完整資料庫或金幣歷史驗收。綁定planHash：`32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd`。原農場仍排除，解除／統計不啟用。

## 1. 異機保存：現在只準備本機包

新增 `scripts/prepare-26-farm-evidence.cjs`。只讀既有本機私人報告與固定模組，零Google API與雲端寫入；沒有upload／IAM／apply選項。

固定允許清單，共65個檔案（含manifest）：

- design：`design.private.json`、summary及6份batch計畫，共8檔。
- source：最新乾跑summary及26份farm投影報告，共27檔。
- backup：本次已綁定的備份提案plan.json，共1檔。
- restore：summary、metadata-evidence及26份farm對帳，共28檔。
- manifest：逐檔相對路徑、bytes及SHA-256，不循環包含manifest自身hash，共1檔。

來源報告bytes必須符合design中的sourceReportSha256與sourceSummarySha256；備份提案hash、每批方案、每個還原報告farmPlanHash及canonical投影內容均重新檢查。拒絕符號連結、非一般檔案、單檔超過8MiB、總來源超過32MiB、Git內輸出及覆寫。其他Auth備份、私鑰、.env、Token、私人目錄不在清單。暫存payload與archive均在新0700目錄，檔案0600。

使用GNU tar固定時間／排序／owner生成壓縮包，讀回manifest核對後計算整包SHA-256與uploadProposalHash。summary只顯示hash／大小／檔數／限定URI，不顯示玩家資料。包內包含私人actor識別，不得上傳Git、聊天或公開網站。

目標提案固定私人桶的新路徑：

`gs://homebasedb-refinement-backup-476832900272/weapon-migration-evidence/<planHash>/<archiveSha256>.tar.gz`

產生的 `upload-proposal.json` 只記錄待審argv：`gcloud storage cp <本機包> <唯一URI> --if-generation-match=0 --billing-project=homebasedb`，工具不執行。此precondition禁止覆寫既存object。**只有使用者另行核准具體archiveSha256／URI後，才能提供並執行上傳。** 不改IAM、存取權、生命週期或既有備份。

未來上傳後，須保存object generation／CRC32C／size，下載同generation副本核對整包SHA並讀回manifest；不要把cp成功或GCS單一metadata當成逐檔一致證據。資料量與GCS操作／儲存可能計費；本機準備不產生Firebase讀寫。異機驗證前保持offMachineVerified=false。

## 2. 批次核心與正式寫入界線

新增 `scripts/lib/batch-migration-executor.cjs`，重用既有移轉primitive及single-farm資產保留guard，不修改玩家遊戲、Functions／Rules或原移轉核心。每次明確指定batchNumber，每批1～5個scope；只接受exact plan／batch／farmPlanHash／generation，不包含原農場。

**目前transport只允許localhost Emulator + demo-* 專案，正式homebasedb一律拒絕。** 已完成可獨立測試的批次核心，並未宣稱正式寫入CLI已可用。正式入口仍需在所有證據齊全、單獨核准首批之前，另行綁定operator身分、精確版本／backup／fresh snapshot hash及一次性批准並審核；不能直接刪除emulator限制就當上線完成。

Emulator內新增的操作紀錄設計路徑（不是已存在的正式Collection）：

| 路徑 | 用途 |
| --- | --- |
| `ops_weapon_migration_batch_runs/<batchPlanHash>` | attemptId、worker、60秒租約、狀態與最後通過scope |
| `ops_weapon_migration_rollback_runs/<farmPlanHash>` | 個別回復attemptId／worker／租約／收據 |

狀態為running／review-required／complete；回復完成後批次變為rollback-completed-review-required，阻擋下一批擴大。下一批claim必須看到上一批同plan的complete收據，不掃描全服，不使用全服單一鎖。這些操作文件是執行時的額外費用，原194次估計只含核心資產文件寫入，不能當含所有控制／對帳／重試的總費用。

- claim以Firestore Transaction原子create及固定attemptId防雙終端重入。worker ID在Transaction回呼外產生，SDK重試不改worker或武器generation。
- 同attempt已完成時只對帳，不新增武器；其他attempt不能搶用原批次。
- 每個asset Transaction重查原准入版本／唯一原farm、歸屬、戰鬥、來源指紋與lease；同scope確定性allocation只create一次。
- 同一讀取交易捕捉非schema欄位hash，更新後必須一致，包含金幣、材料、武器數量、雞蛋及其他進度。保持原生Timestamp／GeoPoint／bytes／DocumentReference。
- stage及resume分開提交；一個scope失敗、逾時、租約過期或對帳不符，停止剩餘scope。postcheck唯讀檢查全部當批，不把staging誤報為武器遺失。
- staging進度需比對實際持久allocation prefix、journal.completed與validatedCounts；不能只相信計數器。active需schema／owner／journal／裝備instance一致；缺失、殘留state或後續revision改變則要求審查。
- 續跑需原attemptId與明確 `CONFIRM_REVIEWED_SAME_BATCH_STAGING`，只在review-required或租約已過期後接手，沿用原generation與個體ID。不自動續跑或跨批。
- 回復需單獨 `APPROVE_SINGLE_FARM_CONDITIONAL_ROLLBACK`、同scope／generation、revision0、無新精煉state、無戰鬥或combatInputProtocol1，且移轉不在running。保留最新非武器進度及allocation歷史，不退款、不補發；已完成同attempt回復重送僅回原對帳結果。回復提交後但收據未完成時，保留pending證據另審，不自行重做。

## 3. 首批5農場正式唯讀前檢與完整快照

新增 `scripts/preflight-first-farm-batch.cjs`。CLI只讀固定homebasedb(default)中的**原計畫第一批5個農場**，不接受任意scope或batch，沒有寫入／upload／migration模式。使用者本輪已要求準備這個限定資料讀取流程；本工作區未登入或執行正式查詢。

前檢再次核對Profile唯一性／群組、原release4與唯一准入、legacy且無owner／journal／殘留個體／未結算戰鬥、當下來源指紋及非負餘額。Profile／group只投影必要欄位；farm文件只取完整farm，不取user根層或登入欄位。每farm使用readOnly Transaction，完整內容只存本機0600檔，不列印金幣／材料數值。

每份 `farm-NNN.full.private.json` 包含actor、farmPlanHash、來源指紋、readTime、updateTime及保留原生型別標記的完整farm；snapshot SHA為compact snapshot物件hash，後續異機保存還需計算完整檔案bytes hash。`preflight-binding.private.json` 綁定5份快照及batchPlanHash；summary只顯示preflightHash／檔數／效期。

效期是最舊readTime＋15分鐘與原計畫到期時間的較早值。部分失敗可能留下先前scope的私人檔，但沒有完整summary／binding就不算通過；不可混用不同準備目錄。這不是整份舊farm回灌來源，寫入時仍須使用最新farm。

**先完成第1步異機保存，再於準備核准首批時執行此唯讀前檢**，避免現在取得快照卻在審查／上傳期間過期。新快照的異機保存及驗證另行審核，offMachineFreshSnapshotVerified在完成前為false。之後才具備首批正式移轉具體審查條件；現在沒有首批移轉批准。

## 隔離驗證

```sh
node --test tests/batch-migration-executor.test.cjs \
  tests/private-evidence-package.test.cjs tests/farm-batch-design.test.cjs \
  tests/audit-26-farm-restore.test.cjs tests/legacy-farms-readonly.test.cjs
FIRESTORE_EMULATOR_HOST=127.0.0.1:8095 \
GOOGLE_CLOUD_PROJECT=demo-nexus-private-farm \
node --test --test-concurrency=1 tests/batch-migration-executor.emulator.cjs
```

38項單元／工具回歸測試通過（11項批次核心、3項證據包、24項既有工具），官方Firestore Emulator 1.19.8另6項真實SDK測試通過。涵蓋5scope完整移轉、雙終端競爭、提交後回應遺失／明確續跑、防重、非武器／原生型別保留、staging prefix回復、回復後新進度保留、refinement或revision後拒絕回復、租約到期、Transaction回呼重試、跨批順序、證據遭改與符號連結拒絕、最新完整快照及非法餘額／重複Profile阻擋。測試使用獨立合成帳號，沒有正式資料寫入。

無實際私人26份文件，因此不宣稱Cloud Shell真實打包已通過，archiveSha256／uploadProposalHash由使用者執行後取得。沒有上傳／IAM／GCS下載核對實測，也未驗證正式批次CLI寫入或全套玩家回歸；Admin SDK隔離測試不是Security Rules驗收。舊Emulator SHA證據沿用legacy-farms-readonly-review.md。沒有部署或重做既有B1／B2／B3。
