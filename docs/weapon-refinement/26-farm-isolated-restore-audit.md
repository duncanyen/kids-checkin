# 26 農場隔離還原對帳

日期：2026-12-01（台灣）。使用者已回傳正式匯出與新命名隔離庫匯入成功結果；以下狀態屬使用者提供的雲端證據，不是本工作區實際存取正式Google Cloud。此次只準備唯讀對帳工具、隔離測試、文件與原發布分支提交；不匯入、不修改資料、IAM、Rules、部署或准入。

## 固定證據

- designPlanHash：`32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd`，26農場／39把付費武器，38份allocation設計。
- 備份快照：2026-12-01T12:46:00Z（台灣20:46）。URI：`gs://homebasedb-refinement-backup-476832900272/refinement-release-20261201T125123Z-c7fb8c18/firestore`。
- 匯出：`projects/homebasedb/databases/(default)/operations/ASBhNmM0OTI5ZWRlNTQtMTgxOC03YzA0LWViMjgtODM4YTgyMTckGnNlbmlsZXBpcAkKMxI`，SUCCESSFUL，173281份文件，149235149 bytes。
- metadata物件：`firestore/firestore.overall_export_metadata`（上述URI之下），99 bytes，generation `1796129687453624`，CRC32C `qXOhQA==`，MD5 `u5C/eYwvTrUAYQimAS1m0w==`。
- 隔離目標：`projects/gugu-rf-restore-476832900272/databases/rf-batch-20261201-32ad5a05`，asia-east1／Native，UID `2a63d5d8-c1bd-4863-9d74-7e3f75e44fc9`。既有(default)隔離庫不使用。
- 匯入：目標資源後綴 `/operations/AiBmN2FkY2QxN2I1NzEtZGU0Yi00MDI0LTU2ZDMtZmJiMmQ2MDIkGnNlbmlsZXBpcAkKMxI`，SUCCESSFUL，173281份文件，156819192 bytes；於台灣21:34:27完成。

匯出／匯入作業文件數一致；操作回報的位元組數可能不同，不用差額直接推論資產遺失。metadata檔的99 bytes也不是完整備份大小。服務端metadata checksum核對，不等同自行下載全部備份檔做雜湊。

## 工具行為

`scripts/audit-26-farm-restore.cjs` 只能接受 `--design-dir --prepared-dir --review-dir --output`，沒有project／database／import／apply選項。

1. 驗證本機整體planHash、個別farmPlanHash與批次範圍，固定helper／collector／設計模組SHA；沿用已核對的舊模型本機綁定，不呼叫舊單農場執行入口。
2. 使用既有gcloud登入，以四個固定GET URL核對隔離資料庫UID、原匯出與匯入作業、備份來源及metadata generation／checksum。API不符或非SUCCESSFUL立即停止；不自動改權限或重送。
3. Admin SDK明確呼叫 `getFirestore(app, 'rf-batch-20261201-32ad5a05')`，app project固定為隔離專案。沒有default庫fallback。SDK／ADC與gcloud token可能是不同身分；讀取失敗如實停止，不偽稱已驗證完整IAM。
4. 重用已測試的唯讀投影collector，逐scope檢查Profile唯一性與account、群組資格、武器數量／裝備／指紋、legacy schema、owner／journal／allocation／state殘留、戰鬥狀態及備份時間的發布准入；不讀金幣、材料餘額、聊天、電子郵件或密碼。
5. 同時比較來源plan的projectedSnapshot與還原投影之canonical內容hash。原snapshotSha256仍綁定原報告bytes，但不同欄位順序不能誤當資產遺失。不宣稱投影比較等於完整farm或全庫bytes一致。
6. 新私人目錄保存metadata-evidence.json、各farm私人結果及可分享summary。目錄0700／檔案0600，拒絕Git目錄及覆寫；不修改原設計來偽填backupVerified。

作業含一個正式匯出operation metadata GET，但正式玩家文件讀取為0；另三個GET為隔離庫、隔離import及GCS物件metadata。逐農場SDK讀取全部來自固定隔離命名庫，約158個point read位置及78個有界查詢，實際讀取計費含空查詢最低費及重試，不是零費用。沒有Cloud Functions呼叫或資產寫入。

## 結果解讀

`SCOPED_RESTORE_CHECKS_PASSED` 只表示固定計畫中的26農場在指定備份時間的選定欄位通過比較。`RESTORE_REVIEW_REQUIRED` 表示缺失／漂移／未結算戰鬥等需逐筆審查，不能靠重新匯入或刪資料強制通過。

即使通過，以下仍為false：完整資料庫一致性、完整farm最新scope備份、私人計畫異機保存驗證、正式現況重查、寫入執行器準備與移轉／啟用授權。備份時點在乾跑後約19分鐘，若期間正常遊玩改變武器或戰鬥狀態，應記錄差異與重審受影響scope，不修改原證據。

過期舊plan可作歷史還原比較，但不延長其移轉授權時效。下一階段仍需私人計畫異機備份、最新限定scope完整快照與15分鐘內前檢、批次執行器及原子保留資產／對帳／條件式回復的Emulator測試；再逐批取得核准。B1／B2／B3及既有原農場驗收不重做，原農場能力與准入不變。

## 隔離測試

```sh
node --test tests/audit-26-farm-restore.test.cjs tests/farm-batch-design.test.cjs tests/legacy-farms-readonly.test.cjs
FIRESTORE_EMULATOR_HOST=127.0.0.1:8093 \
GOOGLE_CLOUD_PROJECT=demo-nexus-private-farm \
node --test --test-concurrency=1 tests/audit-26-farm-restore.emulator.cjs
```

24項單元／工具回歸測試通過（含6項新測試），官方Firestore Emulator 1.19.8另有2項真實SDK測試通過，沒有跳過。命名庫測試在demo專案兩個fixture農場進行，故不宣稱已執行使用者26農場正式CLI／Google API／ADC端到端對帳。已確認同名路徑在(default)資料不同時不會誤查、真實指定命名庫漂移會阻擋、前後資產不變。Admin SDK測試不是Rules權限驗收，未修改Rules或玩家遊戲功能。Emulator封存及JAR來源雜湊沿用legacy-farms-readonly-review.md紀錄。
