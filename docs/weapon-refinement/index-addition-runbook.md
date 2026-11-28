# 三個索引新增計畫：待授權，未執行

> 最新（2026-11-29）：使用者已執行審閱後的三個索引新增，回傳全部READY，索引前置條件通過。先前未建立／MISSING為歷史；整體發布仍NO_GO，未授權部署、參數初始化或移轉。詳見[完成紀錄](production-readonly-results.md#正式索引建立完成使用者回傳三項ready)。

使用者要求準備「僅新增三個索引、保留既有索引」的指令，建立及等待READY須再經授權。本次只編寫工具及隔離測試，不建立正式索引、不部署、不改Rules、IAM、參數或玩家資產。

工具：`scripts/prepare-refinement-indexes.py`。只使用Python stdlib與既有gcloud登入，固定homebasedb/default。限定兩個複合索引POST及boxes.openedAt的indexConfig PATCH，禁止DELETE和其他路徑。全部索引內容與phase-07-indexes.proposed.json一致；不使用整份Firebase索引deploy，不刪除任何其他索引。

## 計畫及使用方法

1. 下載固定commit工具到私人目錄（對話提供下載指令）。
2. `python3 prepare-refinement-indexes.py --output NEW_EMPTY_DIR`：只GET三筆metadata，保存before.json及plan.json。計畫列出每個POST／PATCH的完整body、既有欄位索引hash及工具hash。
3. 使用者審閱plan.json，取得正式建立索引授權。
4. `python3 prepare-refinement-indexes.py --apply --approved-plan PLAN_JSON --wait --output NEW_EMPTY_DIR`：重新讀取metadata，計畫不符即停止。依序建立尚缺的複合索引，最後新增單欄位collection-group ASC。已存在的CREATING／READY索引不重新建立。
5. --wait每15秒GET狀態，預設最多1200秒；三個索引全部READY才成功。逾時不會刪除或重新建立，用不含--apply的 `--wait` 與新輸出目錄續查。

欄位更新採「讀取有效既有indexes，保留所有方向／範圍及apiScope，再追加COLLECTION_GROUP ASC」。不觸及TTL。未知欄位設定或未完整取得metadata時停止。來源文件與operations保存在私人資料夾，檔案0600、資料夾0700，不覆蓋舊證據。

## 併發邊界及失敗處理

Firestore欄位索引設定API沒有本工具可用的原子CAS前提。工具在PATCH前立即重查hash，發現差異即停止，但這不能消除最後GET到PATCH之間的競態。因此執行窗口需避免其他管理員／pipeline同時修改boxes.openedAt索引；不能宣稱跨管理員修改絕對原子。若無法確保此窗口，不應執行PATCH。

寫入逾時或任一提交失敗不自動重送。先以預設唯讀模式確認實際狀態，重新產生並審閱剩餘計畫，不用過期計畫盲目重跑；先前已提交作業不撤回、不重建。不得以整份索引刪除／還原作為回復。READY只解除索引前置條件，不代表功能上線、參數已建立或玩家已移轉。

執行身分需要既有metadata讀取權限，以及新增／更新索引的必要權限；本工具不授予角色、啟用API、修改gcloud project或保存Token。

## 隔離測試

`python3 tests/refinement-index-preparation-tests.py`：8/8通過；Node包覆測試亦通過。涵蓋預設只有GET、保留全部既有索引／TTL不在PATCH、已存在／建立中不重建、READY判定、過期／竄改計畫拒絕、未知設定停止、清單不完整停止、API方法／路徑限制。沒有以此替代正式API建立驗證。

## 正式唯讀預覽修復：density與集合隔離

2026-11-29使用者回傳診斷：複合索引含 `density: SPARSE_ALL`，舊工具白名單未支援而在任何寫入前停止；boxes.openedAt既有COLLECTION ASC／DESC／CONTAINS三項都READY且沒有未知欄位。原回傳保留於[evidence](evidence/production-readonly-2026-11-29/index-options-diagnostic.txt)。預覽沒有plan.json是安全停止結果，不表示新增失敗或正式索引被刪除。

修復後支援並保留明確SPARSE_ALL；比較時把省略的density按SPARSE_ALL預設正規化，實際PATCH仍保留原本顯式值。其他未知density或索引選項仍停止，未放寬為任意忽略。

另加入完整索引resource name的project／database／collectionGroup比對，不依賴請求路徑假設回傳只含該集合。其他集合不參與匹配、不修改；名稱缺失或專案不符即停止。診斷摘錄未列出name，不能僅據相同欄位清單宣稱所有回傳列均屬該精煉集合。

12項離線安全回歸與Node包覆測試通過，新增涵蓋SPARSE_ALL匹配及保留、其他集合同結構不誤認READY、未知density拒絕及名稱邊界。這不是正式預覽成功證據；需用新工具與新的空目錄重新唯讀產生計畫，取得授權後再apply。正式環境仍未建立索引、不部署、不改參數。
