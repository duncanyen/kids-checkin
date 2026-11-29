# B2 首次重試政策確認造成 CLI 中止：唯讀診斷

2026-11-29（台灣）。使用者已回傳[首次執行紀錄](evidence/b2-retry-prompt-2026-11-29/user-attempt-result.json)。原核准B2仍有效，B3未核准；本輪不要求重複授權，也不重送或使用--force。

## 已確認的工具缺漏

固定來源需要retry=true。Firebase CLI14.18.0的`promptForFailurePolicies()`遇到新retry函式時：force為false、nonInteractive為true就直接拋`Pass the --force option to deploy functions with a failure policy`。原工具使用--non-interactive且不使用--force，所以一定會被這個首次確認擋下。這是原工具設計缺漏，不是玩家交易或精煉資料錯誤。

已直接呼叫本機未修改的Firebase CLI14.18.0函式，在demo backend資料上重現此guard；沒有部署、沒有呼叫cloud API，[真正CLI guard證據](evidence/b2-retry-prompt-2026-11-29/real-cli-prompt-contract.json)。CLI prepare程式在第186行詢問failure-policy，第190行才ensureServiceAgentRoles；本次log也沒有create/update或成功source upload訊息。仍需目前inventory確認有無其他同時變更，不能只靠log斷言整個project完全沒變。

不能直接用--force解掉所有確認：此flag也可越過刪除／migration／費用或cleanup等確認。原B2核准是固定八支／retry=true／統計false，並非所有force副作用的授權。後續續行方向是保留同一候選及八個selectors，使用正常CLI確認此已核准retry政策；在基準差異釐清前不提供重送指令，也不刪attempt席位。

## 後檢還有哪個未知

原工具只輸出整體`protectedServicesProjectIamHostingUnchanged=false`，未拆哪個部分不同。verifiedFunctions=0及通用runtime mismatch也無法區分「不存在」與其他metadata異常；因此不能把八個錯誤解讀成八個runtime都壞掉。

新診斷會明列：

- 完整inventory中實際存在幾個目標；缺少者標TARGET_NOT_IN_COMPLETE_INVENTORY，另列unexpected新增。
- 原受保護Functions新增／刪除／metadata hash改變清單，以及Run IAM改變清單。
- project IAM hash與Hosting release是否各自改變。
- metadata改變者的目前revision／updateTime／state，並立即再讀一次metadata，判斷有無跨讀取變動。這只是診斷，不擅自將hash差異當無害或更改原baseline。
- 若project IAM hash真的不同，才查attempt起算最多15分鐘、最多20筆Resource Manager SetIamPolicy audit。輸出role/action及主體hash，不輸出email或整份policy；查無／無權限不代表沒有變更。
- 從原firebase.log辨識已知retry確認錯誤及create/update/source upload訊息。

原baseline.json、attempt.json、cli-result.json、firebase.log及HOME單次席位不改、不刪。更新postcheck前把前一份保存到postcheck-history，現況snapshot另存snapshot-after.json。診斷API只有讀取；不修改IAM、不重新安裝套件、不依賴原/tmp source、也不需要Node22。

## 本次交付與執行

修正後的`scripts/deploy-approved-b2-closed.py --postcheck-only`仍能讀原e7078c4作業證據。新版已暫停有缺漏的非互動部署入口（execute模式直接拒絕），避免把診斷版當成重送部署器；舊e7078c4程式及歷史命令保留在Git，不改舊報告旗標。

請下載新固定commit至舊作業的**另一個檔名**，不覆蓋原deploy.py；用原evidence-dir做postcheck-only。完整指令見交付訊息。請貼最後摘要，尤其protectedDiff／diagnostics；不要提供私人完整IAM／log或刪除journal。

[19項測試](evidence/b2-retry-prompt-2026-11-29/diagnostic-tests.log)通過：包含舊15項保護、新CLI中止零目標分類、分項diff、IAM audit讀取有界與主體遮罩，以及診斷版不可部署。既有應用runtime／數值沒有改變，先前66項Firestore proof不因診斷變更失效。

狀態仍為B2部署未完成／需釐清差異，不是B2成功，也不是B3授權。取得差異後，再於既有B2核准範圍準備受控續行；不能讓自動化把不明差異忽略後重送。
