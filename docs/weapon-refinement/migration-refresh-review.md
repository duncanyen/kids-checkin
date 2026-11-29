# 玩家前端驗收後：指定農場唯讀盤點與備份保護更新

2026-11-29（台灣）。使用者已回傳玩家相容前端 `34fbba302f1d2357a1840edb9e34557d4dade885` 的 `PLAYER_COMPAT_ARTIFACTS_VERIFIED`，並另明確回覆「已全部驗收正常」。不再要求重做這一輪V1人工驗收。裝置、瀏覽器及精確人工測試時間未提供，不能補成iPhone／Safari專項通過。

本輪只更新之前指定、已解析正確Profile的單一農場，scopeHash固定 `7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e`。**不移轉、不正式備份匯出／GCS寫入、不還原、不部署、不開功能、不產生移轉寫入授權。**

## 為何需要新計畫

原dry-run發生於台灣21:26:32，當時雙手斧1／獵弓1均裝備。之後玩家前端已更新並實際操作買賣／換裝，不能再用這個舊數量、指紋或planHash當成最新狀態；新計畫仍採24小時到期，stage對武器指紋再比對。原計畫及報告保留，不覆寫、不延長期限，也不把新計畫綁到舊寫入授權（目前根本沒有移轉寫入授權）。

## 更新工具

`scripts/refresh-migration-review-readonly.py` SHA固定原唯讀工具、舊備份審查器與發布準備目錄的backend-only metadata helper，**不改既有移轉原則或正式guard**。使用：

- 原review：`$HOME/nexus-migration-review.jdqwRi/review.py`。
- 正確scope：`$HOME/nexus-profile-review.AQl2NU/result/resolved-scope.private.json`，不再使用原營運Auth UID。
- 舊備份審查器：`$HOME/nexus-v2-backup-review.iJ6QjC/review.py`。
- 已完成發布證據與helper：`$HOME/nexus-player-publication.ZOqNtQ/result`。
- 新的私人output，不寫入以上舊報告。

流程：

1. 確認scopeHash、工具SHA、Node22、無Emulator／專案混用、發布計畫commit及38檔範圍未改；唯讀ls-remote確認main仍是已驗收的34fbba3。若main已變動，重新審查，不重送發布。
2. 只執行SHA固定的`check-backend.py after`，GET Functions／B3 metadata及關閉master參數，與既有私人前置baseline一致；不執行任何publish／rollback腳本。
3. 原review讀1次farm取readTime，再用相同readTime讀六個指定文件，驗證Profile／群組／V1狀態／無衝突owner/journal／非進行中戰鬥／武器與裝備，產生新plan及summary。
4. 對**同一farm、同一readTime**額外做一次`documents:batchGet`，遮罩只含farm，保存完整farm的原始Firestore typed values；必須恰一份文件、正確專案與路徑、沒有其他根欄位、盤點的所有武器／裝備／金幣／材料／schema欄位與新projection一致。不得改讀其他玩家／profile私有欄位。超過10分鐘的readTime不再用於此新快照。
5. 私人檔保存後計算並重讀核對SHA256；manifest綁定scopeHash／readTime／新planHash／來源fingerprint。未知的其他farm型別如bytes保留原始typed JSON，不強制轉換而丟失內容。
6. 舊備份審查器以**新review**重讀21個玩家關鍵檔、既有PITR export/import／物件metadata及隔離同scope13個欄位，更新備份時間差與差異。若出現差異，先審閱，不用舊PITR覆蓋新進度，也不自動發動新備份。

## 輸出與閱讀方式

- `review/`：新的scope投影、plan.private.json、inspection.private.json、summary.json及固定核心來源。
- `scope-backup.private.json`：同readTime完整farm raw document／actor，只限私人保留，不上傳聊天或Git。
- `scope-backup-manifest.json`：快照SHA、綁定計畫hash與時間；原檔被修改就不再能通過完整性核對。
- `backup-review/`：新正式公開檔與既有備份／隔離比對結果；舊備份的metadata成功不代表變成新備份。
- `manual-v1-acceptance.json`：僅記錄使用者已確認V1全部正常，沒有虛構實機錄影。
- `summary.json`：彙整新plan、武器數量／裝備、快照完整性、公開相容檔與舊備份差異；不輸出真正Profile／群組ID。

`REFRESHED_REVIEW_READY_FOR_ASSESSMENT`只代表可審閱新證據，不是移轉GO。`REFRESHED_REVIEW_HAS_GAPS`或非零退出需先處理對應問題。完整本機快照若已保存但後續metadata失敗，也只保留實際產物，不能聲稱整體審查通過。

## 備份保護界線與最後核准

原PITR已成功匯出並隔離還原，時間為台灣11/29 06:41；新報告會重新計算其與目前盤點的時差。新增的是**唯讀、私人本機完整scope快照**：用於對帳與保留最新來源，不是新managed export、沒有異機保存，也未做獨立隔離還原驗證。`snapshotRestoreTested=false`／`offMachineBackupCreated=false`需如實保留，不能自行改true。

正式審查需分開評估：舊PITR的災難備援範圍、新完整scope來源的本機保留、stage內原子journal保存，以及revision0回復的實際條件。若要求新異機備份或真正隔離還原，需另行準備並取得相應寫入授權；本輪不執行，不能把範圍擴大為全庫143,239文件再匯出。

對帳回復沿既有程式：讀最新farm、比對武器指紋、合併必要schema／裝備欄位，保留其他最新金幣／雞蛋／任務進度。無戰鬥、revision0、來源指紋不變且未升級inputProtocol等條件全部符合，才可另核准回復；已做V2換裝／買賣或精煉後應向前修復。**完整私人快照不是把整份farm覆蓋回去的授權或工具。**

收到新summary後，才能具體審閱該scope、數量、裝備、planHash、備份保護缺口及操作窗口，最後另核准限定scope的移轉；精煉及材料／統計來源保持關閉。不要把「原來有兩把」寫進新移轉腳本當硬編碼權威。

## 成本與測試

本次預期8次正式玩家文件請求（原7＋完整farm1）、1次隔離farm讀取、21個公開HTTP GET及少量Google/Git metadata請求。無Firestore文件寫入、無遊戲Functions invocation或trigger事件。實際單價及重試費依區域帳單，不以舊假設承諾金額。

`python3 tests/migration-review-refresh-tests.py`：7項通過。包含三個原工具／helper SHA、同readTime新鮮度、完整typed資料保留、跨scope／時間／根欄位／盤點不一致拒絕、精確單一farm讀取body、私人檔案被改即SHA失敗、非法apply/migrate參數拒絕。網路使用fixture，未從工作區連正式玩家資料，也沒有新Emulator或snapshot還原執行。應用runtime未改動。
