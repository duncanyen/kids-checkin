# 首批正式批次入口：證據綁定與審查

2026-12-01（台灣）。使用者明確要求完成正式入口的證據綁定與審查，再提供首批移轉核准方案。允許新入口程式、來源準備與唯讀審查工具、隔離驗證及原發布分支提交推送；**沒有核准正式移轉、續跑、回復、部署或准入變動**。先前兩次私人包上傳與原快照驗證由使用者執行完成，本輪不重做。

## 現況與結論

原完整快照的preflightHash為 `9fa3369ddfde6cbf51a2ce3f213683a45e19fa0ffb6574d464b0212dc3d6d911`，於台灣12/01 22:34:36.905到期。它仍是已異機保存的歷史證據，不再符合首次正式移轉的15分鐘新鮮度條件。**目前首批移轉NO-GO**；此結論不因入口程式測試通過而改為可執行。

本輪完成受核准閘門保護的正式transport，取代只能Emulator的限制；不是直接放寬project判斷。公開玩家App沒有引用入口，沒有部署新的callable，仍須具有GCP IAM的可信任操作者在私人Cloud Shell中執行。Security Rules不變，Admin SDK的權威邊界是操作者IAM與入口內的scope／證據驗證，不能宣稱Admin SDK Emulator測試等於Rules測試。

## 新增模組與修改

- `scripts/prepare-first-batch-entry.cjs`：純本機來源／證據檢查，複製15份固定SHA的runtime來源到新的私人操作目錄，沿用既有固定版本Admin SDK，不安裝套件、不讀Google API、不建立核准。
- `scripts/first-batch-entry-downloads.json`：固定公開原始碼下載清單與SHA，含prepare及runtime共16檔；不包含私人資料。
- `scripts/lib/first-batch-entry-evidence.cjs`：重驗原65檔包、新8檔完整快照包、GCS generation與本機讀回證據、每個manifest entry、原設計與還原對帳，並綁定首批5個snapshot／fingerprint。
- `scripts/lib/first-batch-live-review.cjs`：以實際ADC與gcloud各自的token向Google tokeninfo識別操作者，僅保存email的SHA；要求兩者一致。以實際ADC執行testIamPermissions，檢查entities get/list/create/update，檢查私人桶、防公開IAM、兩包指定generation／size／MD5及原PITR metadata generation／CRC。讀取兩區FarmTransaction／Admin共4既有Functions的ACTIVE、revision、source、env hash及master／statistics狀態；不部署或更改env。
- `scripts/lib/first-batch-production-admission.cjs`：核准與快照仍有效、角色／來源／runtime未漂移後，產生僅本程序可用的不可偽造permit。以WeakMap保留獨立scope資料；複製plain object或改原array不會取得permit。
- `scripts/run-first-batch-entry.cjs`：review／postcheck唯讀，migrate／resume各自要求精確entryBindingHash核准。沒有正式rollback選項。
- `scripts/lib/batch-migration-executor.cjs`：保留原Emulator路徑，另加permit與強制readOnly正式adapter；正式資產交易再檢查backend identity ready、來源／成員／戰鬥／准入／租約與permit效期。其餘資產guard與核心不變。

## 綁定內容

固定project `homebasedb`／database `(default)`；planHash `32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd`；batch1 hash `772de6c8293158a895e15d8a22f3a16ab22d20256fc0c409e761a2a910ba3882`，只含原計畫按scope排序的第一批5農場，不含原測試農場。

本機operation spec綁定：

1. 全部runtime原始碼SHA、固定SDK入口與loader SHA，原prepared綁定檢查仍只讀本機。
2. 原65檔包hash `03030f10ecee889ce5dd960c126ae60d7465b2249c0ec23ba2cb87b90c289d1a`及下載generation `1796134536911792`；還原scope報告須符合包內原證據。
3. 此次或後續合法首批最新preflightHash、5份compact snapshot SHA與各檔bytes SHA、actor、scope／farmPlanHash、readTime／updateTime／來源指紋。新包必須位於同私人桶精確plan／batch／preflight／archive路徑；不接受其他目的地。
4. 首批新8檔包本次hash `5d47523dd1743fd395258679dc80534e138c5262f00ca007a554fe78fe5e70df`、generation `1796135200357589`。若後續更新前檢，必須用新包／新證據重新準備入口，不能手改舊spec延長期限。
5. 實際操作者hash、IAM、metadata baseline、operationSpecHash及sourceManifestHash，組成entryBindingHash。它必須由Cloud Shell真實證據產生，本工作區不虛構。

token只在程序記憶體及發往Google的TLS請求使用，不寫入證據或錯誤。tokeninfo若無email、ADC與gcloud不一致、權限缺少、物件／runtime或來源漂移即拒絕，不自動切換身分或改IAM。testIamPermissions是唯讀POST，不是資產更新。IAM結果不能排除更細資料限制或之後撤權，實際SDK交易仍可能拒絕，屆時停止並postcheck。

## 可立即執行的準備與唯讀審查

prepare讀既有八個私人目錄，複製小型公共runtime，不複製node_modules。輸出新0700目錄／0600檔案，拒絕Git內路徑與覆寫。`operation.private.json`不含憑證；SDK原本位置及三個以上入口hash逐次核對。

```sh
node <kit>/scripts/prepare-first-batch-entry.cjs \
  --inputs <inputs.private.json> --output <new-private-prepared-dir>
node <prepared>/source/scripts/run-first-batch-entry.cjs \
  --prepared-dir <prepared> --operation review
```

review在載入SDK前驗證全部本機證據，之後讀取上述固定metadata及首批5農場的武器／歸屬投影、原准入與backend readiness，不讀其他農場、不建立鎖或批准檔。有效權限test、操作者識別都是真實Cloud Shell執行後才可列通過；本機測試中的metadata mock不算正式證據。

若所有條件通過，輸出 `FIRST_BATCH_ENTRY_READY_FOR_SEPARATE_APPROVAL` 及entryBindingHash。否則 `FIRST_BATCH_ENTRY_REVIEW_NO_GO`，例如 `FRESH_PREFLIGHT_AND_SNAPSHOT_BACKUP_REQUIRED`。同內容readonly review可重查；entry binding或blockers改變時準備新目錄，不覆寫舊review。metadata API失敗只保存failure紀錄，不宣稱NO-GO內容已完整查完。

現有過期快照可先用來完成操作者、SDK與metadata前置審查；先解決其他阻擋，再取得新前檢與新包，減少15分鐘重跑。歷史資料、PITR及65檔包不重傳、不重匯入。

## 首批移轉的具體核准方案（尚未授權）

先完成無阻擋新review，再提供真實entryBindingHash、5個私人scope清單、預計配置／文件寫入、snapshot期限與Cloud Shell目錄供使用者核准。核准範圍限：將這5農場的既有數量轉為+0武器個體，保留裝備及非武器進度；不開精煉／材料／解除／統計，不擴大其他批次，不自動回復。

未來移轉入口要求 `NEXUS_BATCH_MIGRATION_APPROVAL=APPROVE_FIRST_BATCH_MIGRATION:<entryBindingHash>`，且readiness無阻擋、原始碼／SDK／證據未變、live operator／runtime hash一致、快照與核准未過期。這是待核准的介面規格，**本輪不提供帶有真實核准值的執行指令，不產生approval檔，不進行寫入**。

執行前用HOME內 `.nexus-first-batch-attempt-<batchHash>.json` exclusive-create保存一次性席位，attemptId固定為 `first-<batchHash>`，換目錄不能繞過。已嘗試不重送首次操作；即使只有控制文件或未確認提交，也先postcheck。遠端批次鎖、lease、journal、generation仍沿用已測核心。每筆資產transaction檢查permit與identity readiness，保持非schema／數量欄位的提交前後hash一致；貨幣、雞蛋可在前檢後正常變動，updateTime作稽核，不用過期全farm當覆寫來源。

每次移轉／續跑入口啟動前重查Google metadata及實際權限；這不是跨Google Functions部署與Firestore交易的原子鎖，操作期間不得併行部署／修改相關runtime。程式不修改runtime、Rules、索引或准入。已關閉統計或mirror仍可能因schema事件產生呼叫費。原194次是資產文件估計，另有控制收據、前後檢、重試及Storage metadata讀取。

## 逾時、續跑與回復

```sh
node <prepared>/source/scripts/run-first-batch-entry.cjs \
  --prepared-dir <prepared> --operation postcheck
```

postcheck不要求新寫入批准或原快照仍新鮮，使用強制readOnly transaction adapter；呼叫run／rollback也會在寫入前拒絕，供中斷後查原scope／generation／prefix。若本機證據缺失，先恢復已核對的私人操作證據，不臨時改plan猜資料。

明確續跑另要求 `APPROVE_FIRST_BATCH_RESUME:<entryBindingHash>`、同原attempt marker及遠端狀態、可續跑的staging／review-required或租約到期，不能用首次批准自動重送。此入口只接受仍有效的快照與原review；若已過期或剩餘legacy farm需新保護，停止並另做狀態感知的續跑前檢／最新備份與核准，不偽裝原15分鐘仍有效。這種過期復原不是本輪首次移轉批准可涵蓋的操作。

正式rollback入口刻意不在這次migration permit允許範圍。若需要，先對帳並單獨審閱個別farm條件、獨立核准與操作工具；已發生revision、精煉state或新版戰鬥只能向前修復，不退+0、不退款、不刪資料。Emulator回復核心仍保留測試。

## 測試及尚待的真實審查

52項工具／核心回歸中原有42項，另10項新入口／metadata／archive測試，共52項通過；官方Firestore Emulator另6項真實SDK核心測試通過，沒有跳過。涵蓋exact permit、偽造token拒絕、scope／期限／operator／permission／source漂移、獨立resume核准、readOnly防寫、GCS generation與逐檔hash、metadata介面模擬，以及原五農場併發／逾時／原生型別保留／回復。

正式權限與metadata測試是mock，不是Google Cloud驗收。工作區沒有使用者真實65／8檔包與SDK／ADC；prepare私人happy path及正式CLI端到端必須由Cloud Shell唯讀審查補上，不能宣稱已正式通過。沒有實際建立正式批次控制Collection或資產寫入，沒有跑完整玩家UI回歸；玩家程式與Functions未變。
