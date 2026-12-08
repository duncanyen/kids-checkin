# Functions 統一台灣：執行紀錄與切換順序

目標：玩家 API 與可遷移的背景 Functions 最終集中 asia-east1；保留遊戲資料、功能旗標、獎勵規則、精煉准入、圖鑑機率與權限。此分支以 main d46ff9934d619c8b602f43de22539bf4b1392487 為程式盤點基準；正式來源不一定等於 Git，不能直接部署整個工作目錄。

## 已有程式證據

| 位置 | 現況與影響 |
| --- | --- |
| js/farm/operations-client.js:36 | farm / daily / guard / redeem / announcements 的 Functions client 指定 asia-east1，沒有區域故障轉移 |
| js/private-auth-client.js:8 | 身分橋接指定 asia-east1 |
| game-admin/site/config.js:6、runtime.js:9 | 正式管理介面使用設定中的 asia-east1；Emulator 另用 asia-southeast1 |
| js/live-read-config.js:4 | 即時讀取 API 區域 asia-east1 |
| functions/index.cjs:21 | callableRegions 雙區、背景鏡像仍 asia-southeast1 |
| game-admin/functions/callables.cjs:11 | 營運 callable 目前雙區宣告 |
| game-admin/functions/index.cjs:17 | gameOpsFarmReportCapture 背景觸發仍新加坡 |
| functions/index.cjs:15、js/firebase-config.js | RTDB 實體仍新加坡，保留原 databaseURL；不能將網址改成台灣假裝遷移資料庫 |

本地環境沒有 gcloud、GCP 身分或 GCP 網路連線授權。本輪完成工具與離線驗證，由使用者既有 Cloud Shell 登入讀取正式資訊。不是已完成遷移。

## 第一步：一次唯讀盤點（本次交付）

`scripts/audit-taiwan-consolidation.py` 只接受 GET，只使用 gcloud 現有 OAuth，不使用 ADC，不存或列印 token；不讀玩家文件、不呼叫 callable、不觸發測試交易。以 v1/v2 wildcard 分頁列出所有區域 Functions，Gen2 資料優先；保存 metadata 的私人證據、SHA-256 及摘要。取得兩區 Eventarc 和 Scheduler 配置、Firestore 資料庫位置及近七天逐 Function 監測請求量。

近七天有流量即需調查依賴；零流量或無資料均不能證明可刪。權限失敗／分頁上限／不可達區域均明列缺口，不視為空。Gen2 Cloud Run 請求包含重試、失敗、背景事件與健康或非玩家請求，不能當作人數或活躍玩家數。不額外建立查詢、匯出、服務或 IAM。摘要可回貼；inventory.private.json 含正式設定，不放 Git 或公開網站。

## 第二步：玩家 HTTP API 收斂

1. 依正式 inventory 列出每一新加坡 HTTP Function 與台灣同名對應。比對**各自正式來源**與環境、秘密版本、服務帳號、IAM、CPU/記憶體/逾時/併發、ingress/App Check。存在同名服務不是相容證據。
2. 台灣來源缺功能則只補必要差異，不將舊 Git 全來源覆蓋到正式。水豚仍是獨立未完成發布；不要用移區工具意外發布水豚或較舊功能。
3. 公開 Pages、正式 Admin、已安裝 PWA/舊客戶端、排程 HTTP target 都需檢查。使用當前服務程式及已發布產物核對，不僅看 repo 搜尋。非台灣 URL 的所有已知呼叫需切換、升版並驗證。
4. 後續部署來源把正式 callableRegions 改成僅 asia-east1，保留 Emulator 既有區域，不修改其他 options。Firebase deploy 可能提示刪除不在新 manifest 的舊區域，故只明確指定台灣 API；不允許整包 deploy 隱含刪除。
5. 新加坡 HTTP API 在已知客戶端轉換及涵蓋使用週期的觀察期間仍保留原服務；只在未發現依賴且台灣後檢通過後列出具體退役名單。不得把 HTTP 交易自動改為跨區重試，避免結果不明時重複操作。

## 第三步：背景觸發器遷移

不能僅修改 onDocumentWritten 的 region 後直接部署：會建立另一個訂閱，跨訂閱事件 ID 是否一致並未證明。

- 報表 capture 現有去重鍵是 groupId/accountId/event.id；跨觸發器 ID 不同可能重複記帳。需要基於來源文件路徑及 committed updateTime 的一致事件鍵、版本相容策略，或經驗證可回補的切換邊界。必須先在隔離環境測同來源雙送、亂序、重試、逾時與中途切換，不得丟失報表或把整段歷史重算成新事件。
- mirror 現有每節點版本交易會拒絕舊值，但需逐一驗證刪除、同版本、群組成員與權限更新，以及新加坡 RTDB 的跨區延遲；不能僅以 farm 節點成功就認定全部 mirror 可搬。
- 保存舊 trigger、訂閱、retry、dead-letter、服務帳號及 IAM。只有明確的互斥／去重協定驗證後才切換；新舊長期並行會增加讀寫費用。
- 先部署台灣替代與必要權限（有變更須列出具體差異），按指定切換邊界驗證；舊背景 Function 的刪除需確認不再處理事件、已在途事件的結果與回補辦法。不要先刪舊服務再觀察缺什麼。

## 第四步：退役及持續防回歸

退役工具須綁定 inventory / 正式 source / 配置 / 權限指紋，逐 Function 一次執行，保存每次 operation；有不確定結果先後檢。台灣前端只部署明列產物；更新仍指定雙區的發布工具，舊 pinned 工具不再使用。新增檢查禁止正式區域宣告恢復新加坡，但允許 Emulator 區域及現有 RTDB URL。

回退先保留原新加坡 HTTP 服務，台灣來源保留發布前 ZIP；背景回退遵守同一事件邊界及去重協定，不能直接雙開重跑報表。區域回退不回滾玩家資產，不重發獎勵，不變更白名單。刪除後重新建立不是零成本或零延遲回退，退役必須排在最後。

## 現階段狀態

- 已完成：獨立分支、來源靜態盤點、唯讀正式盤點工具、離線測試、切換與回退設計。
- 待 Cloud Shell 正式證據：完整 Function/trigger inventory、近七天流量、台灣對應缺口與正式來源差異。
- 未完成／未執行：正式程式來源或區域修改、部署、刪除、IAM 修改、資料庫搬遷、背景切換。
