# 第二批專用正式唯讀入口與證據綁定

本文件記錄ef47711階段的review-only來源。後續使用者核准準備寫入程式，最新入口與重審規範見[second-batch-write-entry.md](second-batch-write-entry.md)；舊review不作新寫入批准。

2026-12-02（台灣）。依使用者要求，完成第二批入口的本機證據綁定及隔離驗證，準備Cloud Shell真實唯讀審查。本輪沒有正式資料讀寫、雲端上傳、部署、IAM修改或功能啟用。真實權限／runtime及私人證據端到端結果仍待使用者Cloud Shell輸出，不能宣稱已通過正式審查。

## 固定範圍與既有證據

- 原26農場planHash：`32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd`。
- 第二批batchPlanHash：`b4e2b6d3ae632eedef8370ce6841790036515d2b64fe90d6109168056079b0b4`，固定原plan第二批5scope，排除已完成首批。
- 目前preflightHash：`50af6e48261d86c61c16e60f1d41cb287c680ac4060ddbe2cfbc6851fd9fa1ef`。
- 已保存快照包SHA256：`f7c2545bf69d60c6b539fdbc782eefc204907328731030f3698a6e14629572d3`，21,096 bytes，8檔。
- 原包GCS generation：`1796141525667483`，使用者已回傳同版本下載及8檔hash通過。
- 原快照到期：2026-12-02 00:23:28.982台灣時間。過期保留歷史保護；不延長，不改時間，不要求在入口其他阻擋尚未解決前先反覆更新。
- 私人快照目錄：`~/nexus-second-batch-review.xWCmOO/{preflight,package}`；讀回證據：`~/nexus-second-upload-proof.pbs962y0`。

## 程式及審查流程

`prepare-second-batch-entry.cjs` 為純本機準備，驗證原65檔計畫／隔離還原證據、第二批8檔包、相同generation讀回、每farm snapshot與來源指紋、原SDK／model hash，複製固定15份來源與SDK綁定至新私人目錄。`second-batch-entry-downloads.json` 另包含prepare自身，共16個下載檔雜湊。既有第一批manifest及permit不改。

`run-second-batch-entry.cjs --operation review` 是唯一可用operation。migrate/resume/rollback/postcheck/apply皆在讀取憑證前拒絕。輸出mode=SECOND_BATCH_REVIEW_ONLY及writeExecutorPrepared=false；沒有可用第二批寫入permit、approval檔、attempt席位或交易鎖。未來實作寫入入口時來源manifest及entryBindingHash會改，必須重新審查與單獨批准，這份review hash不能當作寫入批准。

審查沿用經測試的metadata工具：比較實際ADC及gcloud principal雜湊、唯讀testIamPermissions檢查get/list/create/update（不授權或修改IAM）、私人桶PAP／UBLA／非公開IAM、65檔及8檔原generation size/MD5、PITR overall metadata固定generation/CRC，兩區FarmTransaction/Admin共4支ACTIVE、release主開關true且統計未啟用，以及source/env/revision形成runtimeHash。Token只存記憶體，輸出不帶email或Token。

Firestore審查強制每個transaction為readOnly：

1. 前後讀取首批及第二批batch receipt，綁定首批完成收據完整內容hash；首批status=complete、mode=migrate、plan/batch一致且前後未改。
2. 用既有唯讀核心重查首批5農場schema、owner、allocation、journal及原裝備；revision/state異動列阻擋，不修改玩家資產。這是保守門檻，合法遊玩也可能要求人工再審。
3. 第二批依原五個farm path唯讀檢查Profile唯一性／群組歸屬、數量／裝備、legacy schema、無owner/journal/orphan state與未結算戰鬥，確認原release與單農場白名單未變。
4. 讀可信任後端identity ready/farmReady。第二批若已有attempt receipt，停止並要求原attempt對帳；不重送首次操作。

entryBindingHash綁定plan／batch／preflight／五份snapshot SHA與來源指紋、證據包讀回hash、spec與15來源manifest、SDK條目、操作者、runtime、首批完成收據hash。完整私人facts及每次review存新run目錄，不覆寫歷史review。

期限過期仍完成其他檢查，輸出NO_GO與FRESH_PREFLIGHT_AND_SNAPSHOT_BACKUP_REQUIRED；design過期另列DESIGN_EXPIRED。全通過也只輸出SECOND_BATCH_REVIEW_CHECKS_PASSED_WRITE_ENTRY_NOT_AUTHORIZED，不宣稱可移轉。metadata／ADC失敗則輸出failure，不偽稱其他檢查已完成。

## 測試

13項單元／mock回歸通過：second binding漂移、過期與其他阻擋、拒絕寫入operation、16檔來源hash、archive generation／逐檔hash與竄改阻擋，加原第一批permit／production read-only核心及metadata模擬回歸。

另2項官方Firestore Emulator 1.19.8真實SDK測試通過：先在demo專案完成首批，再審查首批5已移轉+第二批5 legacy；強制所有review transaction只讀並比對前後資產相同。首批收據損壞／資產revision異動／第二批已有attempt均辨識為阻擋。這不是正式Auth登入或正式GCP權限驗收。

## 後續

先取得Cloud Shell唯讀report，解決非期限阻擋；再更新第二批preflight／8檔包並獨立批准異機保存。保持原plan第二批順序／generation，不重做全庫匯出或還原。正式寫入入口與新entry binding另審；只有無阻擋、未過期且明確單批批准後才可移轉。不改白名單、精煉、解除或統計。
