# 指定第三批：正式入口與連續備份

僅支援已審查候選計畫 `6bf523c0051013fb59935868de52f2e58338683e07848e1f03f2a8c67792ac8f`，選取雜湊 `cc7dac0ad5a8e3897999b752690c2847535a6bffe6a4a0b5975b1a420620bdad`。

實際移轉只含五農場：`wJOpq0uAnXvO4ezZ1IK9` 的 duncan、ethan、nelson，以及 `SJxQm2XqOt7pl366Igcg` 的 mama、papa，共 11 把付費武器、11 份 allocation。cindy、Nick 保留在七農場申請範圍，排除於所有移轉寫入。不能由其他群組的同帳號推定已移轉。

## 入口與證據

- `selected-third-policy.cjs` 綁定候選、七個開放申請 scope、五個寫入 scope、兩個排除 scope 與前兩批完成收據。
- `selected-third-executor.cjs` 沿用既有 migration primitive 及 `single-farm-migration-guard`。只在 demo Emulator 或取得本程序不可偽造的正式 permit 時可寫入。
- 正式每個資產交易重新核對發布設定、**前兩批**收據、歸屬、來源指紋、戰鬥狀態、owner／journal、租約及期限。共用 `third-after-<第二批 batchPlanHash>` slot，跨新計畫競爭時也不能同時移轉。
- 作業 ID 經集中函式與原本 `D.requestId` 驗證，實際為 73 字元，不放寬 80 字元上限；generation 為 72 字元。
- 主要來源清單為 12 檔 SHA-256。另驗證已完成第二批入口的 14 檔來源、已核准入口／作業規格及既有歷史證據，再使用已驗證的 gcloud OAuth SDK 連線方式；不讀寫 ADC、不安裝套件。
- 正式準備重新核對前兩批十農場的 allocations、裝備、journal、購買收據與目前來源；只對五個 legacy scope 做新移轉前檢。合法前批買賣可以通過，目前 target 武器或歸屬變更則停止，不重設為舊值。

## 連續流程

`prepare-selected-third-and-backup.py --refresh-and-backup --source-commit <固定版本> --review-dir <七農場審查結果> --completed-second-dir <已完成第二批入口> --output <新私人目錄>` 依序：

1. 下載並核對主要來源，建立新正式計畫及唯讀入口審查。計畫期限 24 小時，不沿用舊移轉核准。
2. 重新檢查後讀取五農場完整 `farm` 快照，保留 Timestamp 等型別。禁止未結算戰鬥、殘留個體資料、歸屬或武器指紋不符；不自行清理戰鬥或資料。
3. 本機建立 11 檔包：五份快照、前檢綁定、摘要、完整新計畫、作業規格、來源清單與 manifest。快照最早讀取時間加 15 分鐘，且不超過計畫期限。
4. 明確操作只上傳本次私人快照包至既有備份桶綁定路徑，以 generation-match=0 防覆寫。先核對所有檔案、提案雜湊、目的地及剩餘時間；不足三分鐘即停止。
5. 下載同一 GCS generation，核對整包 SHA-256、MD5 與全部 11 檔；建立全新最終入口並再次唯讀審查。
6. 僅在沒有 blocker 時輸出 `SELECTED_THIRD_FINAL_READY_FOR_SEPARATE_APPROVAL`、新 `entryBindingHash`、五農場與 11 把武器數量、有效期限、generation 及最終入口路徑。此時**尚未移轉**。

連續流程不支援 migrate／resume／rollback／部署或准入變更。上傳不明時不自動重送；相同工具、相同工作目錄的 `--verify-only --output <原工作目錄>` 只續做雲端讀取與本機綁定。已過期的包可核對為歷史證據，但不能建立可核准移轉的入口。

## 最終寫入與核對

正式 `migrate` 需要另行核准的新雜湊：`NEXUS_SELECTED_THIRD_MIGRATION_APPROVAL=APPROVE_SELECTED_THIRD_MIGRATION:<entryBindingHash>`。核准綁定操作者、來源、計畫、快照、遠端物件版本與前兩批收據。不得沿用第二批的環境變數或核准，也不能由備份流程自行產生核准。

當次寫入前會預留本機不可重複的 attempt marker；遠端 claim／slot 在同一交易內競爭。每農場 stage／resume 只修改武器相關欄位；金幣、精煉石、蛋、進度及其他資料以各次交易當下值保留，不整包還原快照。除資產交易外還有營運 claim／slot／lease 交易，不能把資產交易數視為全部寫入費用。

命令完成或中斷後先執行 `postcheck`；五農場必須 active、allocations／journal／裝備數量一致且 claim complete。不自動重送或回復；staging 的 `resume` 需要相同 attempt 的另一個明確核准與仍有效證據。

`rollback-review` 僅讀取每農場條件。正式回復不包含在移轉核准或此入口的 permit 中。原始指紋、revision0、無精煉 state、無戰鬥 protocol 使用、無未結算戰鬥等條件全數成立後，才另行準備單一 scope 的回復入口與核准；有後續操作則規劃前向修復。不得整包還原 farm 或影響已取得的加成。

## 隔離驗證與限制

測試使用 `demo-nexus-private-farm`／`127.0.0.1:8095`：實際入口 ID、五農場十一 allocations、前兩批資料及發布保留、併發、回應遺失後同 attempt 續跑、到期停寫、最新非武器值保留、完整快照／十一檔綁定、戰鬥／殘留資料阻擋及條件式回復。正式交易後檢還以 demo SDK 加上僅 mock permit，驗證兩個前批收據的交易內競態阻擋。

尚未執行正式移轉、未驗證新快照的獨立還原、未證明完整財務歷史。私人 JSON、tar.gz、前批目錄及核准紀錄均需保留，不可上傳 GitHub。準備與移轉不更新 Functions／玩家前端／Rules／IAM，不擴大白名單，不開啟材料來源、精煉、解除或統計。七農場的新准入需另外審查既有共用旗標及核准。
