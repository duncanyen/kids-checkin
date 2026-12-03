# 第二批重建前的現有武器唯讀核對

2026-12-03：使用者回報首批 Nick 的舊移轉後檢為 SOURCE_OR_LATER_OPERATIONS_CHANGED；第二批 cindy 比原盤點多一把武士刀，且改裝備武士刀。這是差異證據，尚不能判定資產異常或正常交易來源。

工具 `scripts/review-current-batch-weapon-assets.cjs` 沿用已驗證 ADC bridge、固定原 prepared 來源清單、SDK、私人證據、ADC/gcloud 同操作者與權限核對。不變更原入口、來源指紋、過期時間或完成收據；只允許 prepared-dir/output，無正式寫入／續跑／回復操作。

Nick 限定為原首批中群組 SJxQm2XqOt7pl366Igcg、帳號 Nick 的唯一 scope。以唯讀 transaction 核對現有 V2 header/farm/revision、原 journal/generation/移轉配置不可變欄位、現有 allocations 扣除 removed 的數量及裝備個體歸屬。最多讀取 501 allocation，達上限即阻擋；states 只讀一筆存在性，有精煉狀態則另審。新增 allocation 最多查 50 個直接引用的交易收據，核對 actor、transactionId 與 buyWeapon action；其他來源留待審查。

第二批仍固定原五個 scope，重讀目前合法 legacy 武器／裝備及歸屬。差異保留於 sourceChanged、inspection 和原始 Collector summary，不將「與舊盤點不同」當成目前結構異常；這些新觀察僅供建立新計畫。戰鬥未結算、殘留 owner/journal/children、身分或 release 異常仍阻擋。前後核對首批完成收據穩定及第二批未嘗試。

結果不表示完整金融或出售歷史已重建。buyWeapon 收據沒有可還原的完整數量明細；allocation 移除索引也不記錄出售收據。工具不證明歷史全部來源、無備份功能，不產生新可核准移轉計畫。舊嚴格後檢結果另存，絕不冒稱原計畫已恢復可用。

本機驗證：`node --test tests/current-batch-weapon-assets.test.cjs tests/second-batch-adc-bridge.test.cjs`，12 項通過，涵蓋原始狀態、新增／換裝、出售後排除、裝備已移除個體、投影／generation／journal／不可變配置錯誤、精煉狀態、查詢上限、未知來源，以及原 ADC 實際 gRPC metadata 測試。這是隔離模型／SDK 測試，未在此環境查詢正式玩家，也未完成 Emulator 或正式核對。

執行後請保留整個私人結果目錄，不上傳 GitHub。只分享 summary.json；current-weapon-assets.private.json 留作後續精確設計輸入。
