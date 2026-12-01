# 26 農場備份保護與分批移轉設計

日期：2026-12-01（台灣）。本階段只產生本機私人計畫與備份提案；沒有執行正式備份、還原、資料寫入、移轉、部署或准入發布。原測試農場的武器與精煉能力不變，解除／統計不啟用。

## 已有證據與範圍

使用者回傳最新乾跑 `~/nexus-legacy-recheck.Qwkjkx/result`，時間 2026-12-01 20:26:46 台灣：26 個 legacy 農場全部通過，沒有 blocked／unread，原先未結算戰鬥的阻擋已消失。付費武器共 39 把：mace 3、battleaxe 8、ironhammer 6、katana 2、shortbow 3、huntingbow 7、paladinbow 10。這是使用者提供的正式查詢結果，本工作區未存取正式玩家資料。

必須與全服 42 把的盤點區分：本輪只含其餘26農場，原農場完全排除；不能用前次42與本輪39的差額，當成原農場當下庫存的對帳證據。免費木棒沿用虛擬預設武器，不能把它當付費武器額外生成或增加庫存。無付費武器的農場也保留在26範圍內，需驗證其預設裝備。

原白名單維持唯一原農場；revision 4／release-f00f74aa6f407c7caa2cbcf4209889531553b5834170fb1097f10d5f3677b7fe，instances／refinement／combat／stoneSources 開、reset 關。移轉設計不修改白名單。schema 1 的共用功能旗標會讓新增白名單同時開精煉，故「移轉」與「新增精煉石准入」必須分開審核。

## 本機計畫工具

新增 `scripts/prepare-farm-batch-design.cjs` 及純模組 `scripts/lib/farm-batch-design.cjs`。工具不載入 Firebase SDK、不呼叫 Google API、不建立備份或寫入授權；僅讀取既有私人文件與固定模型來源。舊單農場 runner 只用其已固定 SHA 的本機 bindings 檢查來源檔案，絕不呼叫其 main／migration／postcheck 或舊 metadata 檢查。

輸入必須是24小時內的26農場完整乾跑。各份私人文件需符合：真實 Profile／group／account、farm path／scope一致、沒有既存owner／journal／allocation／state、無未結算戰鬥、來源未變、武器投影欄位白名單、Inspector重新計算結果完全一致。原農場 scope 明確排除，不接受重複scope或同一farm對應兩個Profile。

| 綁定 | 內容 |
| --- | --- |
| 來源證據 | 摘要檔原始bytes SHA-256、每份farm報告原始bytes SHA-256 |
| 農場 | actor、scopeHash、farmPath、readTime |
| 資產 | 數量／裝備來源指紋、投影快照 SHA-256、各武器預期數量／配置批次數 |
| 個別方案 | farmPlanHash、固定runId衍生的generation、目標schema2／精煉+0 |
| 整體方案 | 包含全部26農場、原准入版本、備份提案雜湊及執行限制的planHash |
| 批次 | 綁定整體planHash與每farmPlanHash的batchPlanHash |

generation 使用既有核心算法 `migrate- + hash(JSON.stringify([runId, scopeHash]))`。runId由同一份證據的摘要hash與按scope排序的報告hash決定；同證據重跑不產生新的個體世代，不能換準備目錄繞過重送防護。備份提案改變會改整體planHash，必須重新審閱；不會藉此改變同一來源證據的generation。

輸出0700目錄／0600檔案：`design.private.json`、六份 `batch-NN.private.json`、可分享的 `summary.json`。方案kind為 `weapon-migration-batch-design-only`，**不是現有可執行的 weapon-migration-release 格式**；本輪刻意不提供寫入執行器或 migration approval。原單農場工具含固定scope／plan及過期舊前端baseline，不能改參數套到26農場。現有job的maxBatches是全輪共用計數，也不能直接假設會跑完五個農場。

## 新備份保護方案

1. 使用既有 `plan-firestore-backup.py` 唯讀讀取正式資料庫metadata，核對homebasedb／(default)／asia-east1／Native／PITR，產生新時間點及新GCS路徑的**匯出提案**。不沿用2026-11-28舊匯出冒充本次備份。
2. 將其plan.json原始bytes SHA、snapshotTime、URI及精確export argv綁定新批次設計；時間不得早於26農場中最新readTime。只允許已知私人備份桶的新refinement-release前綴；禁止擴大命令參數／替換project／collection範圍。匯出snapshot及URI由Cloud Shell實際metadata產生，本工作區不虛構。
3. 審閱具體planHash／URI／時間／費用後，另行核准**單次全庫PITR匯出**。執行成功須保存operation name、SUCCESSFUL、完成數與overall_export_metadata的GCS generation／size／CRC32C。PROCESSING不等於可用備份，不能盲目重送。
4. 另行核准將私人計畫／scope證據存入同私人桶的獨立planHash前綴，記錄object generation與checksum並下載核對SHA；本機檔存在不等於異機保存。保存前核對IAM／publicAccessPrevention，不公開內容、Token或玩家識別資訊。
5. 另行核准隔離還原。既有隔離專案 `gugu-rf-restore-476832900272` 的default庫已有舊還原內容，**不可直接覆蓋匯入**。先審查新命名空資料庫（例如 `rf-batch-20261201-<planHash前8碼>`）的可用性／費用／權限；無法使用則另建空隔離專案，不自行建立。來源保持homebasedb，目標必須明確不同、asia-east1、空庫且無會向正式區發獎的觸發器。
6. 還原成功後逐一比對26農場的Profile／群組歸屬、武器數量／裝備、owner／journal／殘留／戰鬥狀態，保留對帳報告。若備份時點後有正常遊玩變化，列差異，不假裝是同一時間的快照；受影響農場重做乾跑並重綁計畫。不得因此把舊資產覆寫回正式。
7. 實際首次stage前，仍須取得該農場**當下完整farm的私人快照**與hash（包括原生Timestamp／bytes／GeoPoint等型別），綁定farmPlanHash、readTime、Firestore updateTime。此步屬未來另核准的限定資產讀取與私人備份，**本輪未讀金幣／材料餘額**。逐批異機保存並驗證；允許一般非武器進度繼續更新，完整farm只作證據，不作覆寫來源。

建議門檻：全庫備份最多24小時、首次stage前scope證據最多15分鐘。這是待審的作業時效規則，不是已取得的證據；逾時重審，不手改expiresAt。計畫摘要 `backupVerified:false` 在所有證據實際取得前保持false。

## 分批與核准

依scopeHash穩定排序，分為 **5／5／5／5／5／1**，每農場依序執行、不併發多農場資產寫入。每批需獨立核准明確的planHash、batchPlanHash及scope清單，前一批完成對帳後才核准下一批。使用者已略過額外具名測試農場，不再要求提供新測試帳號；該略過不標為通過。

每農場的未來執行順序：

1. 重新核對原准入版本／唯一原scope，確認本農場仍未准入，身份、群組成員、legacy、無其他世代／殘留及無戰鬥。
2. 重新驗算來源指紋與裝備，核對備份／scope證據／授權期限及所有工具雜湊；任何變更停該批，不自動重建計畫。
3. 保留目前最新farm，stage Transaction將schema移轉狀態設為staging、建立owner／journal。每次可能寫入的Transaction內重驗戰鬥及歸屬；只允許該scope和同generation確定性配置文件寫入。
4. 以原generation依序建立武器配置，最後resume Transaction核對持久資料並切schema2／owner active。所有武器+0，裝備槽保留，沒有精煉費用或退款。現有核心stage／resume是多筆獨立原子交易，不是跨全批的單一原子操作。
5. 完成後立即唯讀對帳，保存原生非武器欄位在**同一提交交易**的before／after hash一致證據。不能把隔幾分鐘的餘額不同直接判定移轉扣款，也不能用整份舊farm壓過新進度。
6. 一個農場失敗／逾時／staging或對帳不符，停止該批剩餘農場。只查詢原generation和journal，再審閱是否續跑；不得換ID自動重送，下一批不自動開始。

## 對帳驗收

- 所有26scope只出現一次；同帳號不同群組分開owner，不共用武器。
- 每種武器farm數量＝owner摘要＝有效allocation數量扣除removed；總和與39把設計來源一致，或明確記錄合法後續交易差異。
- 確定性allocation ID屬同generation／scope，instance索引唯一且在quantity範圍，不能重跑變成78把。
- schema2、owner active、journal完成、generation／revision與farm一致。已裝備instance存在，武器種類與原近戰／遠程槽一致。
- 每個新instance初始+0、精煉加成0、無憑空成功／失敗成本；木棒虛擬規則不變。
- 非武器欄位提交前後hash一致；不修改金幣／精煉石／雞蛋／簽到／排行／任務／獎勵。若有合法後續V2操作，區分目前一致性與原數量差異。
- 所有准入仍只有原農場；不把migration結果當作材料／精煉開放。

## 條件式回復與向前修復

回復必須另行核准，且在同一原子交易重驗：同plan／scope／generation、owner及journal一致、status為active或可核對staging、owner revision=0、來源指紋及數量未變、無進行中戰鬥、未設定combatInputProtocol1、沒有新精煉state／成本／後續個體操作。schema與提交紀錄不一致時停止，不用降低驗證規則解套。

符合時只撤銷本輪schema切換，將owner／journal標記rolled-back，保留配置與歷史文件，使用最新farm保存非武器進度；不刪除資料、不退金幣、不發材料、不整庫還原。回復通常三份文件寫入，可能因併發需重試。已使用新版戰鬥、裝備／買賣使revision改變、曾精煉或來源漂移，均改走對帳後的向前修復，不能直接退回+0或刪除個體。

## 費用與限制

- 本機計畫產生器零Firestore讀寫。備份提案工具只讀資料庫metadata，零玩家文件讀取。
- 完整PITR匯出依文件讀取數、GCS儲存計費；隔離匯入與保存另外計費。舊備份143239份文件僅是歷史紀錄，不能作現在的精確估價。
- 武器配置為既有compact allocation，而非每把武器一份Firestore文件；39把不一定39份。工具依逐scope數量計算allocationDocuments。
- 正常stage三份、每次resume一份journal，最後多owner／farm兩份；無重試估計 `5×農場數＋allocationDocuments＋resume次數` 文件寫入。每次最多20配置，至少一次resume；另有身份／戰鬥／前後對帳讀取、操作證據、衝突重試。各種mirror與已關閉統計trigger仍可能有呼叫費。
- 計畫未檢查新runtime／Rules／索引／PWA快取，也沒有完整金幣歷史對帳；不得將其當作全服精煉發布驗收。

## 測試與目前交付狀態

```sh
node --test tests/farm-batch-design.test.cjs tests/legacy-farms-readonly.test.cjs
```

10項新離線測試及8項原唯讀工具回歸全部通過，沒有跳過。包含26農場分批／穩定ID、獨立指紋與hash、過期／重複／阻擋／敏感欄位拒絕、批次覆寫偵測、檔案權限、備份目的與命令範圍綁定。此次沒有新增交易服務，不用mock測試宣稱正式寫入成功；沒有重跑全套遊戲回歸或真實移轉Emulator驗收。既有官方Emulator三項唯讀投影測試的證據見legacy-farms-readonly-review.md。

本工作區沒有使用者26份私人報告，只以相同collector輸出格式的隔離資料驗證。真實planHash／各farmPlanHash／batchPlanHash必須由Cloud Shell讀取真實私人報告產生；不得在文件中虛構。下一關是審閱產生的摘要及備份提案，再單獨核准備份／異機保存／隔離還原；全部證據完成後才準備並驗證批次寫入執行器，之後再逐批取得移轉核准。
