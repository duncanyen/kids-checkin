# 第三批五農場：唯讀盤點與候選計畫

`review-third-farm-batch-readonly.py` 搭配同版本且 SHA-256 綁定的 `review-current-refinement-rollout-readonly.py` 執行。只使用既有 gcloud OAuth 登入及唯讀 REST API；不使用 ADC、不寫入 Firestore、不部署、不上傳、不啟用功能。

## 已完成批次的辨識

第二批必須使用已完成的修正版計畫 `173fe47cab3a1277463f6a85da5121d71fa502eea1ef8aadb7018a4f8a713cc8`、批次 `aaf88d3107f3f4c7e0b078ad3bb7f84ba7be5e42143861d8e1f88178380c54a0` 及入口 `a7a950e55ab6e3c987500e7980f90cfcd7247117c11e31fbdf3c45ace9587f51`。

不得以先前未執行的 `526f…`／`9b4e…` 取代第二批，也不得因歷史快照過期而否認已完成移轉。核對本機成功 postcheck 收據、現在的正式完成收據及跨計畫 slot，並重新讀取目前資產；本機快照僅作歷史證據，不作新移轉授權。

前兩批十農場的核對包含 owner、journal、目前 allocations、被移除個體、目前裝備與新購買收據。原移轉 allocations 的不可變欄位及 journal 必須保持一致；合法出售或購買後的 counts、revision 與裝備可變更，只要目前投影與配置、收據一致。存在精煉 state 時需另外審查，不推定可回復或忽略。

## 第三批選取與資料保留

讀取原 26 農場計畫 `32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd`，選取其中第三批原定五農場（原序列第 11～15 筆）。同時核對計畫雜湊、批次雜湊及原定 farmPlanHash／generation，不能調換、重排、插入新農場或重複第一、二批。

逐農場重新核對唯一 Profile 映射、群組成員、武器數量與裝備、舊版 schema、未結算戰鬥，以及殘留 owner、journal、allocations／states。正常新購買或換裝會反映為 `sourceChangedSinceOriginalPlan`，新候選計畫保留目前資產，不使用舊數量覆蓋。歸屬不一致、未結算戰鬥或異常資料需先處理。

重新查詢全部 users collection-group 並統計 legacy／V2／staging／異常形狀，以及不在原 26 農場及原測試農場內的新農場。新農場另列，不能自動加入第三批。查詢上限會停止審查，不能將截斷結果當作完整盤點。

所有 Firestore 查詢與點讀均綁定同一 readTime；Functions metadata 在其後另行讀取。核對目前發布版本、旗標與原單一農場白名單，並確認兩區四支交易／管理 Functions 主開關與台灣八支統計 Functions 的狀態。三組設定版本與宣告雜湊僅作盤點，沒有取代設定的語意驗證。

## 產出與下一個門檻

- `summary.json`：最新數量、前兩批核對結果、第三批名單與數量、阻擋原因。
- `review.private.json`：具體私人歸屬、武器與收據證據，不得上傳 GitHub。
- `candidate-plan.private.json`：僅在查核沒有 blocker 時產生，綁定本次來源指紋、前批收據與證據雜湊。

狀態 `THIRD_BATCH_CANDIDATE_PLAN_PREPARED_NOT_AUTHORIZED` 代表可以進入第三批正式入口設計與隔離驗證，**不是移轉核准**。目前第三批 `writeExecutorPrepared` 為 false；不產生時效性的完整快照，不執行移轉。

審閱實際結果後，先準備並驗證第三批正式寫入入口，才連續取得最新完整快照、私人異機備份與最終入口審查，最後單獨核准第三批五農場。第二批倉庫驗收及 B1／B2／B3 不需重做，白名單與精煉石來源不自動擴大。

限制：不是完整金流歷史或全資料庫相等性審計；未檢查 Firebase Auth 帳號停用狀態、已安裝 PWA 或所有未移轉農場的完整資產。`remainingLegacyFarms` 是版本統計，不是可直接移轉的農場數量。
