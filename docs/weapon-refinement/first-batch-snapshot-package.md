# 首批完整快照的私人保存包

2026-12-01（台灣）。使用者回傳 `~/nexus-first-batch-preflight.4A00sg/result`，首批5農場正式唯讀前檢通過、完整farm已存本機，未上傳／移轉／啟用。此紀錄不是本工作區實際執行正式查詢。

固定planHash `32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd`；首批batchPlanHash `772de6c8293158a895e15d8a22f3a16ab22d20256fc0c409e761a2a910ba3882`。本次回傳preflightHash `9fa3369ddfde6cbf51a2ce3f213683a45e19fa0ffb6574d464b0212dc3d6d911`，效期至2026-12-01T14:34:36.905Z（台灣22:34:36.905）。不手動延長此期限。

原65檔私人證據包已由使用者單獨核准上傳，並下載generation `1796134536911792` 比對整包與全部manifest entries通過，證據在 `~/nexus-evidence-upload-proof.fI7lCT`；該包不含後來產生的5份完整快照，不能直接宣稱新快照已異機保存。原包SHA為 `03030f10ecee889ce5dd960c126ae60d7465b2249c0ec23ba2cb87b90c289d1a`。

新增 `scripts/prepare-first-batch-snapshot-package.cjs`，只讀本機design及完整前檢目錄，沒有Google API、SDK、upload、refresh-expiry或migration入口。固定設計模組SHA及plan／batch，接受同首批後續合法新前檢，但必須重新綁定其preflightHash，不能混用5個scope或不同批次。

驗證5份完整快照compact JSON SHA、actor、farmPlanHash、來源指紋、readTime／updateTime、武器數量與裝備、非負且安全整數餘額及legacy狀態；重算binding的canonical hash及最舊readTime+15分鐘與原plan期限的較早值。拒絕額外／缺漏的full快照、符號連結、超量、Git內輸出及覆寫；額外非快照檔不打包。

本機新私人包包含8檔：5份 `farm-NNN.full.private.json`、`preflight-binding.private.json`、原summary與manifest。manifest記錄前7檔的bytes／SHA，整包另計SHA；固定tar排序／mtime／owner，讀回manifest核對。目錄0700、檔案0600。summary只列雜湊／大小／URI與期限，不列印資產數值。未取得使用者私人內容，因此本工作區只用合成資料測試，真實archiveSha需在Cloud Shell產生。

上傳目的地僅為待核准提案：`gs://homebasedb-refinement-backup-476832900272/weapon-migration-snapshots/<planHash>/<batchPlanHash>/<preflightHash>/<archiveSha>.tar.gz`。只產生含 `--if-generation-match=0` 的argv，不執行上傳。使用者之前對65檔包的授權不涵蓋這份新包；取得具體雜湊／URI後單獨核准，下載同generation比對整包及manifest各檔。

前檢過期仍可保存作歷史保護，摘要 `preflightExpiredAtPreparation:true`；不會把原passed紀錄重新當成現在有效或自動更新expiresAt。上傳完成也不會重設15分鐘期限，正式asset Transaction前仍需重新檢查。若正式入口／核准準備超過期限，先完成入口的獨立證據綁定與驗證，再重新前檢及保存新快照，不能為趕期限略過正式寫入審查。

本輪只新增本機工具、文件、隔離測試及原發布分支提交推送。沒有實際讀取私人farm、上傳、IAM變動或正式移轉，正式入口仍鎖定。B1／B2／B3、PITR與隔離還原不重做。

測試：`node --test tests/first-batch-snapshot-package.test.cjs`，4項全部通過，包含8檔包與私有權限、過期保留但不延展、快照／效期偽改／缺漏／符號連結阻擋及拒絕寫入CLI選項。這是本機打包測試，不是正式GCS存取或資產交易驗證。
