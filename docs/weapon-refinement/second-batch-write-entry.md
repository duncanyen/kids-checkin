# 第二批正式寫入入口與重新審查

2026-12-02（台灣）。使用者已回傳ef47711唯讀入口真實審查通過，舊entryBindingHash為096cb9e8be0da3938a593f8229a0239b77fc737abe7f3d07d1054658e2f456ce，舊sourceManifestHash為4801a10b52b2f8a41a4ee82bf8d8e8c2f8446bedf73adcea724ad841a5214a2d。此結果只屬於舊review-only來源，**不批准這次新增寫入入口或正式移轉**。

本輪完成第二批專用寫入程式、隔離驗證及新的唯讀重綁定工具；沒有正式查詢、寫入、移轉、上傳、部署、IAM或准入修改。現有第一批runtime/manifest/permit與Functions來源不改。

## 範圍與新來源

固定原plan 32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd及batch2 b4e2b6d3ae632eedef8370ce6841790036515d2b64fe90d6109168056079b0b4，固定原5scope/generation，不重排26農場。

新增second-batch-production-admission.cjs及second-batch-migration-executor.cjs，第二批核心沿原經測核心獨立固定，不修改第一批。15份runtime來源及prepare本身共16份下載hash全部重新產生，SDK/model與原65檔計畫/還原/8檔快照證據鏈照原規則綁定。mode改為SECOND_BATCH_WRITE_READY；writeExecutorPrepared=true只是程式準備好，migrationAuthorized仍false。

review-second-batch-write-entry.py固定manifest SHA，從固定commit下載並逐檔核對，在新私人空目錄沿用~/nexus-second-batch-entry.WPlhv1/prepared/operation.private.json的8個輸入路徑重新prepare，唯一後續呼叫是--operation review。工具沒有執行/批准/刷新快照/上傳參數。不寫舊目錄，不覆寫舊證據。

## 唯讀重審與核准

review仍完成操作者ADC與gcloud一致、有效IAM權限檢查、私人桶及原generation hash、PITR metadata、兩區4支runtime source/env/revision、第一批receipt與5農場資產、第二批當前legacy來源、原release/白名單及identity ready。

新entryBindingHash加入SECOND_BATCH_WRITE_READY模式與全新sourceManifestHash/operationSpecHash。根目錄entry-review.private.json採exclusive create；同內容review可重查，hash或阻擋不同須新prepared目錄。每次結果另存run目錄。原第二批快照過期時繼續其他核對，輸出FRESH_PREFLIGHT_AND_SNAPSHOT_BACKUP_REQUIRED，不延長15分鐘或原design期限。待其他阻擋排除，再做新前檢、新包獨立批准上傳及重綁定。

review報告列出第二批付費武器數量、allocation文件數及資產文件寫入估計；估計不含控制收據、重試、前後檢與Storage讀取。approval-scopes.private.json保存五個完整私人plan row供指定範圍核准。只有真實Cloud Shell新report無阻擋且快照/design有效，才可提出單批正式核准方案；本輪不填真實批准環境值、不執行寫入。

## 寫入保護

- migrate需NEXUS_BATCH_MIGRATION_APPROVAL=APPROVE_SECOND_BATCH_MIGRATION:<新entryBindingHash>。精確檢查review內容、spec、mode、source、期限、scope、snapshot、實際operator/runtime與backups，第一批或舊review批准無效。
- HOME內.nexus-second-batch-attempt-<batchHash>.json以wx/fsync永久保留首次席位；換prepared目錄或開另一終端不能重送首次操作。失敗後先postcheck，不自動刪marker或重試。
- 遠端batch receipt/60秒lease與固定attemptId second-<batchHash>避免併發、重複配置及跨attempt重送。前批status=complete/mode=migrate/plan/batch及完整receipt hash在claim和每筆資產交易重新核對。
- 每筆資產交易重核原release與單農場准入、identity ready、lease、Profile與群組歸屬、當前武器指紋／generation、戰鬥衝突及schema殘留。只更新schema相關欄位，保留當時最新金幣、材料、蛋與遊玩進度及原生型別；不整份覆蓋備份。
- 跨Firestore與Functions metadata的檢查不是原子鎖；執行時不得併行部署或修改相關runtime。
- 逾時或未知提交結果先用同prepared --operation postcheck（強制readOnly，允許歷史快照過期）。若仍需續跑，必須--operation resume及NEXUS_BATCH_RESUME_APPROVAL=APPROVE_SECOND_BATCH_RESUME:<同review hash>，原marker/attempt及遠端狀態一致且原review/快照仍有效。不把migrate批准自動當resume批准。
- 若逾時後快照已過期，停止；需狀態感知的staging/active/legacy對帳與新保護方案，不能用legacy-only前檢覆寫原快照或改期限。本輪入口不繞過此門檻。
- rollback不在CLI允許操作內；已精煉／revision／新戰鬥異動應向前修復，個別條件式回復需另審與獨立批准。沒有自動退款、回復或下一批續跑。

## 驗證

32項單元／mock回歸通過：第二批opaque permit、第一批批准拒絕、scope/來源/操作者/runtime/首批收據變動、期限、獨立resume核准、跨目錄marker、來源manifest，以及原第一批permit/read-only與批次核心11項／metadata/archive回歸。

9項官方Firestore Emulator 1.19.8真實SDK測試通過：原第二批前檢3項與唯讀入口2項，加第二批實際移轉4項。新4項涵蓋兩終端競爭僅一次、精確第二批五scope且首批不變、保留新金幣/蛋/Timestamp、提交後回應遺失沿原attempt明確續跑不重複配置、前批未完成阻擋、來源衝突停止剩餘農場、首批receipt在stage後變動時每筆資產驗證停止。

最後一項production分支測試只mock permit.check，用demo Emulator執行SDK與收據漂移檢查，並非在正式環境核發permit或寫入。真實Google權限與新runtime/entry binding仍由Cloud Shell唯讀重審提供；沒有執行正式CLI migrate端到端。
