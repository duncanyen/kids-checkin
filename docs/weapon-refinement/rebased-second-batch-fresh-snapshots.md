# 新第二批計畫的完整快照與本機打包

2026-12-03：Cloud Shell 回傳新計畫 526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e、第二批 9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a，唯讀入口 8b295ab1c54026ce370f8b93a51279e5b187fc76d077ade500eb547d76f55a41 通過；正式寫入仍未準備／核准。

`scripts/snapshot-rebased-second-batch.cjs` 固定上述三個hash，拒絕舊26農場計畫／舊第二批入口。使用固定原rebase腳本完整重驗SDK／來源／私人證據／首批資產與收據、ADC及gcloud同一操作者、runtime／准入；無 migrate、resume、upload 或 rollback 參數。原有腳本及計畫不修改，兩個既有helper的SHA固定。

通過後重新建立ADC bridge並查metadata，使用唯讀transaction逐農場讀取完整farm欄位，核對目前profile、群組會員、武器指紋、schema及裝備、無owner/journal/allocations/states殘留與無未結算戰鬥。僅讀這五個farm，無root聊天或照片資料。收據查核仍引用原第一批planHash與batchPlanHash及其精確內容hash；新planHash不會被冒充成首批收據來源。新、舊第二批執行收據任何一個存在都拒絕。

五份完整farm快照各綁定readTime／updateTime／actor／farmPlanHash／sourceFingerprint與JSON SHA。保存完整farm（包括金幣、精煉石及其他非武器欄位），使用原nativeValue序列化Firestore Timestamp等型別。這不是全資料庫備份或可直接覆寫正式資料的還原指令。

preflight-binding額外綁定原入口與本次入口hash、runtime／ADC操作者／首批收據hash與快照工具SHA。新快照到期為五份最早readTime加15分鐘，且不超過新計畫期限。逾期不延長，不影響歷史保存。工具只產生本機8檔私人包與確切GCS提案（5份fullFarm、binding、summary、manifest），不執行上傳、不改IAM、不產生移轉批准檔。新計畫異機保存與最終正式寫入入口／隔離測試仍需完成。

## 驗證

真實官方Firestore Emulator 1.19.8，demo-nexus-private-farm，127.0.0.1:8095：

`FIRESTORE_EMULATOR_HOST=127.0.0.1:8095 GOOGLE_CLOUD_PROJECT=demo-nexus-private-farm GCLOUD_PROJECT=demo-nexus-private-farm node --test tests/rebased-second-batch-snapshots.emulator.cjs`

4項通過：完整快照保留新katana／裝備／coins／Timestamp、正確引用舊首批收據且本機8檔包綁新planHash；4種阻擋情境（來源改變、未結算戰鬥、收據改變、舊批次已有claim）；CLI拒絕寫入／上傳操作；取快照途中出現第二批claim也會拒絕產生可用結果。測試建立的是demo fixture，正式工具的exact-plan入口未在開發環境連正式資料庫。不是正式移轉或回復測試。

另跑21項新計畫／目前資產／ADC回歸測試通過。未重做正式匯出、隔離匯入或B1/B2/B3；未部署／推main／啟用功能。
