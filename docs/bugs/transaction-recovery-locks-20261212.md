# 中斷交易造成後續全部交易失敗

目前正式 main 基線：`424e579a7d170b0cf6cb37572099eb98c7eb052b`。本修正尚待 Cloud Shell 更新後端及玩家頁面。

上一版移除了同步提示，也修正商人收據及 preflight 假待辦，但沒有移除 transaction-journal.begin 與 safety-runtime.initialize 的全域交易限制。任何舊 unknown 收據仍能阻塞全部新經濟操作。此為可重現的程式原因；沒有取得每位受影響玩家的正式收據，不能斷言所有失敗都只有同一原因。

## 完整處理方式

- transaction-journal 允許不同請求並存；同動作與同內容的未完成請求仍保留原 ID。
- safety-runtime 只對同一筆請求等待核對。其他操作可繼續，不以全域 recovery 狀態封鎖購買、收蛋或交易。
- 新 resolveFarmTransaction 仍經既有正式 session、actor、範圍及 fingerprint 驗證。它不重新執行原經濟操作。
- 已完成：取回原結果。未完成：在原收據或精煉 intent 路徑以 Firestore transaction 建立 rejected fence，然後才移除本機日誌。
- generic farm transaction 的重播入口新增 fence 檢查。精煉與解除精煉沿用原 rejected intent 檢查。遲到的舊請求不能越過中止標記再扣款。
- 原交易與結束操作同時發生時，Firestore 衝突重試使結果只有完成或拒絕其中一種。結束回應遺失時保留原 ID，再查結果；沒有自動重送經濟操作。
- 既有多分頁、過期頁面、權限、版本與資料異常檢查保留；網路中斷仍可能使當次操作失敗，但不應永久封鎖其他操作。

## 驗證與限制

54 項 Node 前後端測試全部通過，包含完整既有 service dispatcher 的正式 session 路徑、同操作恢復、其他操作隔離、回應遺失與防重扣。真實 Firestore Emulator 另有 4 項測試全部通過：先結束／先完成／並行競爭／真正精煉與解除處理器拒絕舊請求。Phaser browser recovery 測試通過，沒有首頁同步提示、幽靈待辦或全域交易鎖。

部署測試另核對現行來源 ZIP 的受限增量、實際 patched source 合約測試、先後端後前端、未知部署結果停止，以及 postcheck 不重送。

沒有更改金幣、道具、獎勵、白名單、IAM、Rules、活動開關、營運中心或新加坡 Function。伺服器恢復過程只寫必要收據／intent metadata，不更正玩家資產。未驗收實際玩家網路；上線後仍需手動測試購買、收蛋、商人與精煉。

## 發布與回復

scripts/release-transaction-recovery.py 僅更新台灣 gameOpsFarmTransaction 的 farm-recovery.cjs、farm-transactions.cjs、service.cjs 三段來源，先對當前完整 ZIP 執行合約測試，再發布三檔 safety-runtime、transaction-journal、client-release。其他 ZIP 內容逐檔保持原樣。

準備／執行都核對 main、來源、設定與權限。提交一次後只做 postcheck；不自動重試部署或回復。不能單獨先發布前端。

已產生的拒絕收據必須保留。回復前端時後端 fence 仍須保留，否則遲到請求可能繞過已結束交易；不要直接回復整個舊後端 ZIP。若需緊急暫停，經獨立核准用既有營運控制暫停相關新交易，再檢查收據及版本，不刪日誌、不補發或重送。
