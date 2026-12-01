# 第二批五農場前檢及移轉審查

2026-12-02（台灣）。使用者確認首批5農場倉庫人工驗收pass；首批正式唯讀postcheck亦已通過。最新盤點27農場為6 V2／21 legacy，白名單仍1。

本次沿原plan `32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd` 的batchNumber 2，不重新排序／重建26農場計畫，也不移轉、變更准入或上傳。固定planHash驗證與每批內容hash確保第二批原五個scope。第一批runtime、正式入口及下載manifest不變。

## 工具與證據

`preflight-second-farm-batch.cjs` 每筆Firestore transaction都指定readOnly，前後核對首批batch receipt為相同plan/batch且mode=migrate/status=complete。第二批如已有batch receipt，停止並要求既有attempt對帳，不自動續跑。逐農場核對實際Profile唯一性與群組歸屬、武器來源指紋、舊schema、無owner/journal/orphan allocation/state、無未結算戰鬥、金幣材料合法，以及原單農場release未變。

五份完整farm保留原生型別編碼、readTime/updateTime、actor、scope與farmPlanHash、sourceFingerprint、個別snapshotSha256。僅讀farm欄位，完整指的是farm map，不是整個玩家文件／Auth／子集合備份。私人檔案0600，結果目錄0700，公開摘要不列資產餘額或帳號。快照分別取得，不代表全庫同一時間點。

`prepare-second-batch-snapshot-package.cjs` 驗證原design、第二批五份快照與前檢hash、資源和裝備／數量，產生8檔包（5快照、binding、summary、manifest）、SHA256及create-only上傳提案。無上傳或移轉入口。期限是最早readTime+15分鐘與原design期限的較早值，過期不得修改或延長；歷史包可保存但不能解鎖交易。

## 獨立移轉審核狀態

本地隔離驗證通過；尚無Cloud Shell最新結果，不能宣稱正式前檢通過或提供有效第二批entryBindingHash。正式GO仍需：

1. 第二批真實前檢成功及五個來源／snapshot hash固定；若來源已變，先停止重審，不能修改舊plan湊過。
2. 新快照包另行批准上傳至私人桶，下載同一generation核對8檔，再核對PITR／還原與原計畫證據鏈。原65檔及首批快照不重傳。
3. 第二批專用正式入口綁定此batch及新證據、SDK／來源hash、操作者／權限／runtime、首批完成收據與獨立一次性attempt。既有第一批permit不適用；本輪尚未建立第二批寫入入口。
4. 快照及design仍有效、無阻擋後，提供五個私人scope、預計寫入與風險供單獨批准。不把唯讀／上傳批准當成移轉批准。

回復條件仍須schema/owner/generation/武器fingerprint一致、revision0、無精煉state／新版戰鬥或活動戰鬥，獨立對帳與批准；不整份覆蓋farm，不追回備份後金幣／獎勵，不自動回復。移轉工具提交時讀取現行farm，只變更schema相關欄位。

白名單不變；目前共享旗標直接新增scope也會開放付費精煉，不能當作僅開放材料。解除／統計保持關閉。

## 驗證

官方Firestore Emulator 1.19.8，demo-nexus-private-farm：3項實際SDK測試通過（第二批精確scope／原生值不變、前批收據與已嘗試阻擋、來源變動／活動戰鬥阻擋）。快照包4項、原首批包回歸4項通過，涵蓋8檔hash、檔案缺失／竄改／symlink／偽造期限、過期僅歷史保存、CLI無upload/migrate。沒有正式資料讀寫或部署。
