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
