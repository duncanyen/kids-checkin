# 第二批五農場重新建立計畫與唯讀入口

2026-12-03，使用者授權沿用新核對結果重建第二批，保留 cindy 新購武士刀，入口審查後才取得最新完整快照與異機備份，最後另核准移轉。

## 本次交付

`scripts/prepare-rebased-second-batch.cjs` 僅有兩種入口：

- `--previous-prepared PATH --current-review PATH --output NEW`：完全離線驗證來源、SDK、原備份／收據證據及最新核對綁定，建立新私人計畫與唯讀審查入口。
- `--review-prepared PATH --output NEW`：用固定 ADC 橋接唯讀工具重新查詢正式 metadata 與限定資產，確認原首批收據及其他四農場仍通過、Nick 現有結構一致、第二批來源未再變動、runtime 與操作者未更換。只讀，沒有 migrate、resume、rollback、批准檔或上傳入口。

新計畫只包含原第二批依原順序的五個 scope，不重建或覆寫原26農場設計。新計畫／批次／個別農場／generation 雜湊綁定本次新證據、工具來源、來源指紋及精確 actor。cindy 的大鐵鎚、武士刀、聖騎士弓各一把及目前武士刀／聖騎士弓裝備均保留；其餘四農場無付費武器時仍進行 schema 移轉設計。

原第一批完成收據以原 planHash／batchPlanHash保留。新第二批計畫的 firstBatchPlanHash 與 previousBatchReceiptHash 明確引用原首批，未假造新計畫的首批完成收據。首批 Nick 不可因舊revision0基準改變而回復；新目前結構核對與舊嚴格後檢並存。未證明完整購買數量／出售歷史或金流。

## 有效期與尚待保護

來源核對必須在24小時內。新計畫期限為本次第二批最早readTime加24小時，絕不延長原計畫或原快照。這是武器投影計畫，不是新的完整快照；本次不開始15分鐘快照期限。原PITR與隔離驗證僅列歷史證據，未重做匯出／匯入。

唯讀入口成功狀態為 `REBASED_SECOND_BATCH_ENTRY_READ_ONLY_CHECKS_PASSED`，仍列三個必要阻擋：最新完整農場快照、最新快照異機保存、最終寫入入口與獨立核准。`writeExecutorPrepared:false`、`usableForMigrationApproval:false`；不可使用原第二批或首批指令操作這個新計畫。最終寫入入口仍須專用新計畫驗證、原首批收據關聯、新快照／備份generation綁定及獨立隔離驗證；不因這次read-only檢查通過而自動取得寫入能力。

## 驗證

`node --test tests/rebased-second-batch.test.cjs tests/current-batch-weapon-assets.test.cjs tests/second-batch-adc-bridge.test.cjs`：21項通過。範圍包含純離線計畫、改裝備／買賣後現有結構、證據檔案／來源／順序／歸屬篡改、過期、前批異常、SDK實際gRPC metadata與同ADC refresh。這次未執行真實Emulator移轉，也未由開發環境查詢正式資料；既有Emulator執行器的結果不能冒充本次新計畫正式入口已驗證。

不推main，不部署Functions、Rules或Hosting；不改玩家資料、精煉設定、白名單或統計。
