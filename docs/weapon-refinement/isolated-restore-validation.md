# 隔離還原完成與有界資產基準核對

日期：2026-11-29（台灣）。[使用者回傳作業證據](evidence/production-readonly-2026-11-29/isolated-import-final-operations.json)。

## 還原作業結果

同一固定備份／隔離庫曾重送成4筆import。使用者依具體作業ID取消3筆，全部done=true／CANCELLED／error.code=1；保留的第3筆done=true／SUCCESSFUL，完成143,239文件，與export completedWork一致。成功結束時間UTC2026-11-28 23:10:59.488628，台灣11/29 07:10:59；其他三筆取消結束時間均在其之前。回傳清單沒有仍PROCESSING的import；不是代理另外查詢的即時全域證明。

正式homebasedb未作import。取消不撤銷先前隔離寫入或費用；不需要為了取消錯誤碼再清庫／重匯。4筆同prefix不是4份獨立資產，不能加總進度當作unique docs或確切費用。成功import completedBytes=126,745,069與export=124,156,899不同，單靠此欄不能判定內容相同或損壞；沒有byte／hash一致性證明。

## 下一步：固定隔離專案的只讀基準

工具 `scripts/audit-restored-farm-baseline.py`，標準Python＋既有gcloud登入即可，不改原demo-only完整audit exporter。API只允許隔離project gugu-rf-restore-476832900272/default的GET metadata與兩種唯讀POST查詢；不允許homebasedb文件、任意URL、commit／PATCH／DELETE。quota project homebasedb只是請求計費識別，不是資料讀取目的地。

- 指定users collection-group query只投影farm.coins、refinementStones、原武器數量、裝備與weaponSchemaVersion，最多501文件。只對groups/{group}/users/{account}的農場驗證；global users等其他路徑不納入farm。最多檢查前500，達501標REVIEW_REQUIRED，不能宣稱涵蓋全部。
- 依實際weapon-repository.cjs／migrations/weapon-instances.cjs既有規則：coins／stones非負安全整數、7種付費武器數量、免費club、近戰／弓裝備限制。未移轉農場不要求存在V2個體。
- 對ops_weapon_owners、ops_refinement_transactions、ops_refinement_wallet做3個count aggregation，不下載歷史交易內容。若任何非零，或農場為V2，標需完整對帳，不冒充已驗證個體／歷史成本／退款。
- 最多5次API請求，但一次query可計入最多501文件讀取，aggregation及空查詢也可能計費；不是「5次請求只花5讀」。不掃描143,239份全庫／聊天／Auth／照片。
- summary只輸出農場數、錯誤代碼／scope hash與涵蓋缺口，不含玩家姓名、ID、餘額或私有抽樣。私人資料夾0700、summary0600，不覆寫舊結果。

BASELINE_CHECKS_PASSED只代表此範圍的隔離舊農場基準通過，不是全部資料庫hash、最新正式餘額、全服歷史收據或正式發布GO。若沒有觀察到farm／超限／格式錯誤／缺權限，保留REVIEW_REQUIRED／BLOCKED。檢查期間隔離庫不可有其他寫入；不同query不冒充原子全庫快照。

本次8項Python測試及Node包覆通過，尚未在雲端跑本工具。下一步取得使用者回傳的summary後再更新備份還原／資產前置條件。後續B1部署、管理Hosting、統計觀測器、參數初始化、正式移轉／玩家啟用均未執行，也不因還原成功自動取得授權。

## 首次雲端核對未通過：資源名稱解析錯誤已修復

使用者回傳45筆users、0個farm、三個精煉集合count均0、NO_FARM_OBSERVED／REVIEW_REQUIRED。[首次結果](evidence/production-readonly-2026-11-29/isolated-baseline-initial-no-farm.json)。不能因errorCount=0或精煉集合為0就標資產對帳通過，也不能據此斷定資料遺失。

檢查發現collect原本將HTTP URL `https://firestore.googleapis.com/v1/projects/...` 當成document.name前綴；Firestore回傳的是不含HTTP host的resource name `projects/.../databases/(default)/documents/...`。removeprefix沒有移除成功，導致路徑長度／groups判定不符而全部略過。原Fake fixture也錯用HTTP URL，遮蔽此缺陷；不是正式Firestore權限或匯入失敗。

修正為分開RESOURCE與BASE，只接受固定隔離project ID或已確認的number 300594870235之resource prefix，其他project／HTTP document URL直接拒絕，不任意接受回傳namespace。fixture改為實際API的resource-name格式，新增同名HTTP URL拒絕、數字project alias、來源homebasedb namespace拒絕等測試。14項Python及Node包覆通過；沒有改正式程式／資料或放寬NO_FARM_OBSERVED。

新版summary附去識別的projectionDiagnostics：namespace分類、集合路徑形狀（文件ID替換*，未知collection遮蔽）、farm投影類型與已知欄位存在數，不輸出餘額、ID／姓名或原始內容。--diagnose-shapes-only只做一次投影query並回DIAGNOSTIC_ONLY，不能當對帳PASS；一般模式仍做有界資產核對。重新跑前檢查不是查最新正式資產，仍只讀隔離庫。

目前首次失敗證據保留；修正後的真實隔離audit尚待使用者重跑，發布仍NO_GO。不要重匯入或清庫來解決工具路徑解析問題。

## 修正版真實隔離核對通過

使用者回傳[修正版基準結果](evidence/production-readonly-2026-11-29/isolated-baseline-passed.json)：45份users投影中，27份groups/*/users/*農場、18份全域users；27個farm為map，均為V1。未達501上限，errorCount=0、gaps=[]、BASELINE_CHECKS_PASSED。coins／舊武器數量／裝備檢查通過；refinementStones欄位未出現在投影presence中，按既有規則缺值視0，不能宣稱觀察到27份已存在的精煉石欄位。

ops_weapon_owners／ops_refinement_transactions／ops_refinement_wallet各count=0。這說明該還原快照未觀察到新版個體或精煉交易，不是「已執行全部新版歷史／退款對帳」；沒有歷史可驗者標不適用，不補造紀錄。舊URL解析錯誤已由真實27個農場核對結果解除，首次REVIEW_REQUIRED證據仍保留。

已完成：Firestore snapshot匯出SUCCESSFUL、同備份隔離匯入SUCCESSFUL／143,239文件、三重送作業已取消且無活動import、限定舊農場資產基準通過。仍非全平台備份／全庫hash對照／最新正式餘額／正式精煉開放驗收。releaseApproval=false。

下一步部署前保全四個callable雙區原始source artifact與必要metadata。既有來源版本／回退建置尚未實際保存與驗證，不把目前候選Git當作舊正式artifact。只讀工具保存私人來源檔，不改正式服務、IAM或玩家資料；B1部署仍待具體審閱授權。
