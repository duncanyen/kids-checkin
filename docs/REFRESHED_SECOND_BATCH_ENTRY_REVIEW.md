# 第二批五農場：新版入口審查

此工具只處理已重建第二批的五個固定 scope。第 28 個農場與其他未移轉農場不會加入；不修改遊戲程式、Functions、Rules、發布旗標、白名單或統計開關。

## 這次重新綁定的內容

- 歷史父計畫 `526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e` 及批次 `9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a` 保留為歷史證據。
- 必須重新唯讀確認現行五農場的來源指紋、唯一 Profile、群組成員、沒有未結算戰鬥或殘留個體資料；來源變更時停止，不能只改日期。
- 首批五農場的原移轉 journal、目前 allocations、裝備及購買收據需一致。合法後續購買及 revision 增加不視為損壞。
- 核對既有私有證據物件版本、正式匯出 metadata、操作者身分與權限、兩區四支交易／管理 Functions 的來源及開關，並確認八支統計 Functions 關閉。
- 使用現有 gcloud OAuth token 與該 token 的實際到期時間；不讀寫 ADC 憑證，也不安裝依賴。
- 新計畫的期限為建立後 24 小時。新 planHash、batchPlanHash、generation、farmPlanHash 與入口雜湊都重新計算；舊核准不繼承。

## 作業順序

1. `prepare`：下載固定來源並執行唯讀入口審查。此時不取得最新完整快照。輸出 `REFRESHED_SECOND_ENTRY_PREPARED_READY_FOR_SNAPSHOT`；缺少新快照是預期 blocker，尚不能移轉。
2. `capture`：用已準備入口重新核對正式狀態，再讀取五農場最新完整 `farm` 快照。本機快照包為 **11 檔**：五份完整快照、前檢綁定、摘要、計畫、作業規格、來源清單及 manifest。不是整個文件子集合或完整財務歷史備份。
3. 審閱具體包大小、SHA-256、提案雜湊、目的地後，另行核准上傳；以 `--if-generation-match=0` 保存，不能覆寫既有物件。
4. `verify-upload`：只讀取遠端 metadata，下載同一 generation，核對 archive SHA-256、MD5、manifest 與全部 11 檔。此命令**不會上傳**。
5. `bind`：在全新私人目錄綁定新版計畫、來源及新快照證據。原目錄與歷史包不改動。
6. 新入口 `review`：再核對正式狀態、遠端物件版本與證據。沒有 blocker 才輸出 `REFRESHED_SECOND_FINAL_READY_FOR_SEPARATE_APPROVAL`，並提供新的 `entryBindingHash`。
7. 審閱五農場範圍、武器數量及保護條件後，另行核准此雜湊的單次 `migrate`。核准不含白名單或精煉石來源開放。
8. 執行後只先做 `postcheck`。中斷、逾時或回應不明時，不重送 migrate。若有 staging，需審閱相同 attempt 的結果，再另行核准 `resume`；過期時不可直接續跑。

快照期限是最早快照讀取時間加 15 分鐘，且不能超過計畫期限。若工具準備或審查較久，先完成入口，再做快照，不得改 JSON 日期繞過到期檢查。

## 避免快照在人工切換步驟時過期

`scripts/refresh-second-snapshots-and-backup.py --refresh-and-backup --source-commit <固定版本>` 使用已核對的準備入口作為 seed，下載並核對固定版本的 14 檔來源，再連續執行新計畫唯讀審查、取得新快照、單次私人包上傳、同 generation 下載核對、最終綁定與唯讀審查。seed 僅提供已驗證的父證據路徑，不執行其舊版入口。此明確操作包含上傳本次新產生的 11 檔私人快照包；不等待逐步貼回結果，正式移轉仍獨立核准。

流程不執行 migrate／resume／rollback，也不支援把它們當作參數。舊過期包不重用、不延長到期日。上傳前會檢查全部檔案、提案雜湊、限定桶路徑及剩餘時間；不足三分鐘即停止，不改變原本 15 分鐘期限。只使用 `--if-generation-match=0`，上傳前保留不可重複的本機嘗試紀錄，失敗或中斷不自動重送。

若曾送出上傳，使用同一工作目錄的 `--verify-only --output <原工作目錄>`。這個模式沒有雲端寫入：只讀取原提案物件並核對，必要時建立新的本機最終綁定。已過期的包仍可核對為歷史證據，但不產生可核准移轉的入口。新的流程、計畫及每個快照包都有獨立目錄，不覆寫歷史證據。

### 作業 ID 長度修正

舊入口的 `refreshed-second-` 加 64 字元批次雜湊共 81 字元，超過既有 `D.requestId` 的 80 字元上限，因此在正式 claim transaction 前失敗；當時本機嘗試 marker 可能已保留。修正改由單一 `Policy.attemptId()` 產生 74 字元的 `second-v2-<批次雜湊>`，在產生綁定、准入驗證及預留本機嘗試前都經原驗證器檢查，不調高驗證上限。

修正版使用新的本機 v2 marker，保留舊 marker、舊快照及收據。遠端跨計畫 slot 沒有改名或繞過；準備流程仍先查所有批次 claim、slot、五農場 legacy 與殘留資產，若有曾寫入或其他進度即停止。修正使來源清單與入口雜湊改變，必須建立新計畫及新證據，舊核准不能直接重送或套用。

新增整合測試用實際入口綁定所產生的完整作業 ID 執行 Emulator 移轉，避免只用短測試字串而漏掉這個邊界。舊版 81 字元 ID 必須仍被原驗證器拒絕。

## 唯讀與本機指令

以下 `<入口>` 為實際 `preparedDirectory`；Node 使用既有私人 Node22。每個 `--output` 必須是尚不存在的新目錄。

```bash
"$HOME/.nexus-test-tools/node_modules/node/bin/node" \
  "<入口>/source/scripts/refresh-second-batch-entry.cjs" review \
  --prepared-dir "<入口>"

"$HOME/.nexus-test-tools/node_modules/node/bin/node" \
  "<入口>/source/scripts/refresh-second-batch-entry.cjs" capture \
  --prepared-dir "<入口>" --output "<新的私人快照目錄>"

"$HOME/.nexus-test-tools/node_modules/node/bin/node" \
  "<入口>/source/scripts/refresh-second-batch-entry.cjs" verify-upload \
  --prepared-dir "<入口>" --package-dir "<快照目錄>" --output "<新的核對目錄>"

"$HOME/.nexus-test-tools/node_modules/node/bin/node" \
  "<入口>/source/scripts/refresh-second-batch-entry.cjs" bind \
  --prepared-dir "<入口>" --package-dir "<快照目錄>" --proof-dir "<核對目錄>" --output "<新的最終入口>"
```

最終入口使用相同的 `review`、`postcheck` 及 `rollback-review` 操作。所有私人 JSON、tar.gz、快照及操作者證據都不可上傳 GitHub。

## 寫入保護與對帳

正式寫入需要 `NEXUS_REFRESHED_SECOND_MIGRATION_APPROVAL=APPROVE_REFRESHED_SECOND_MIGRATION:<新 entryBindingHash>`；續跑使用另一個明確的 resume 核准。此文件與 prepare 命令不會建立這些核准。

每個交易重新檢查發布設定、首批收據、來源指紋、歸屬、戰鬥狀態與 lease。第二批有跨計畫共用的 Firestore 作業 slot，避免兩份重新整理的計畫同時開始。slot 和作業收據是正式移轉時的營運寫入，不是玩家功能啟用；資產寫入估算不包含其交易與重試。

沿用既有武器移轉 primitive 及 guard，保留 cindy 新購武士刀。農場只允許武器 schema／migration／generation／revision／裝備相關欄位變更；金幣、精煉石、雞、蛋及其他欄位以交易當下資料保留，不覆蓋為快照舊值。對帳檢查 generation、移轉 journal、原始 allocations、數量、裝備個體及批次完成收據。

## 條件式回復方案

`rollback-review` 僅唯讀列出每農場是否符合條件，不執行回復。只有來源指紋與原裝備數量一致、owner revision 為 0、沒有精煉 state、沒有可信任戰鬥 protocol 標記且沒有未結算戰鬥，才可能使用原 migration primitive 逐農場回復。

**正式 rollback 不在本入口的寫入核准範圍。** 若需要回復，須先審閱當時結果，再準備單一 scope 的獨立回復入口及核准；不能直接套用 Emulator 的 rollback 命令。已有後續買賣、換裝、精煉或戰鬥能力使用時，保留現況並規劃前向修復，不整包還原 farm、不退款或補發、不自動回復。

## 驗證範圍

- 單元測試：核准隔離、來源／快照／入口綁定、到期與操作者變更阻擋、私人輸出、惡意 tar 拒絕、實際 SDK 的 gcloud OAuth 物件憑證。
- Firestore Emulator：同批併發、回應遺失後續跑、來源／收據／戰鬥競態、到期停在 staging、零武器農場、非武器資產保留、條件回復、首批合法新購買與收據、五農場完整快照及 11 檔包。
- 交易內的跨計畫 slot 與首批收據測試使用 demo SDK，只有本機 permit 驗證被 mock；不代表已驗證正式 IAM 或執行正式寫入。

正式審查、最新計畫雜湊與快照雜湊只能由操作者在 Cloud Shell 執行後產生，不能用本機測試結果代替。
