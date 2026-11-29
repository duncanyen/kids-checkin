# 指定測試農場：正式移轉前唯讀審查

2026-11-29（台灣）。B1／B2／B3相容部署及新版營運中心四項人工驗收已完成；使用者指定一個測試農場進行移轉前審查。**本次只準備正式唯讀 dry-run，未執行正式玩家資料讀取、資料移轉或精煉啟用。** 實際scope僅存私人檔，不把UID／群組／帳號放進Git。

## 固定版本與相容性

移轉核心固定 `19002b89d2a5bfe6874ffc8b3a95f62253a9b837`，包含正式移轉CLI、plan/job、primitive、repository、domain及refinement-core，共7個必要檔案。唯讀工具 `scripts/review-weapon-migration-readonly.py` 內含逐檔SHA。測試已將7檔逐位元與B1候選 `363621ced38e9ca704b16ee61ff2213866766510` 比較，完全一致。B3網站候選7209a85與移轉工具版本分開，不把工具版本當成新的已部署runtime。

保留原 `scripts/weapon-migration-release.cjs` 正式寫入授權機制；不修改runtime、Rules或既有原始碼雜湊，也不為唯讀盤點生成 `APPROVE_REVIEWED_WEAPON_MIGRATION`。新的工具只有Firestore `documents:batchGet`讀取路徑，沒有SDK寫入或任何apply／migrate選項。

指定農場仍須確認Profile `users/{uid}.accountId`、未移除狀態、`groups/{groupId}.members`及`groups/{groupId}/users/{accountId}.farm`相符。這個uid依玩家profile核對，不因它同時是營運管理員就略過驗證。私人scope檔必須且只含uid/groupId/accountId，單檔4KiB上限，未指定不連線。

## Dry-run讀取內容與一致性

先讀一次指定farm取得伺服器readTime，再以相同readTime讀六個精確文件：

1. 指定farm。
2. 指定玩家profile。
3. 指定group（核對成員）。
4. 該scope的`ops_weapon_owners/{scopeHash}`。
5. `ops_refining_migrations/{scopeHash}`。
6. `ops_farm_active/{hash(uid+':'+groupId)}`。

batchGet是HTTP POST的**讀取API**，請求只含documents／mask／readTime，不含writes／newTransaction；同一快照內所有回應需齊全、無重複、來源專案相符且readTime一致。不對其他專案呼叫、不掃全服users、不呼叫遊戲交易或管理API。欄位遮罩只取身分歸屬、武器／裝備、金幣與材料、schema、owner/journal/battle狀態；不讀密碼、Auth claims、聊天或照片。Token只在記憶體且不落盤、不跟隨轉址。

限定7次文件請求讀（兩次API）；包括不存在文件的最低計費讀取，以Firestore實際帳單為準。無文件寫入、無Functions呼叫或觸發統計事件。下載7份固定小檔與既有Node22，無npm／新全域工具／大型clone；目前PATH非22時會找先前私人測試工具。

## 檢查與產物

沿用真正 `M.inspect`、`P.validate`、`P.sourceHash`、`P.generation`、`P.hash`產生原格式計畫，不另寫一套武器數量規則。三把大鐵槌仍是3，不在dry-run生成任何個體。

檢查：7種付費武器非負安全整數、近戰／遠程裝備對應及庫存、總量、allocation數量上限、來源指紋、schema、非負金幣／精煉石。免費木棒不轉成付費庫存，保留club規則。V2／staging、既存owner／journal未回復、進行中戰鬥、缺farm或身分不符會要求審閱，不能直接繼續。

私人輸出：

- `snapshot.private.json`：同readTime的最小投影及指定scope，非全服備份。
- `inspection.private.json`：檢查與計畫hash。
- `plan.private.json`：僅有效時產生，24小時到期、固定runId／generation／sourceHash；不是寫入授權。
- `summary.json`：狀態、武器數量及裝備、來源指紋與hash，不含原UID；仍建議私人保存，不直接上傳整個資料夾。
- `pinned-source/`：7個已核對SHA的工具依賴，不含憑證。

`DRY_RUN_READY_FOR_REVIEW`代表可審閱這一個農場的來源，**不是移轉GO**。`REVIEW_REQUIRED`／非零退出則先看issues，不擅自改資產或重建generation。output必須新目錄，不覆寫舊證據。

執行介面（收到指定scope後由已登入Cloud Shell執行）：

```bash
# scope.private.json格式：{"uid":"指定Profile ID","groupId":"指定群組ID","accountId":"指定帳號ID"}
python3 review-weapon-migration-readonly.py \
  --scope-file /私人目錄/scope.private.json \
  --output /私人目錄/result
```

此程式只能唯讀；沒有--apply選項。不要換用舊移轉CLI的migrate或建立production approval。

## 本機驗證及限制

11項新工具測試通過，涵蓋scope／跨群組隔離、Unicode scope hash與JS一致、固定readTime／缺少／重複／其他專案回應、HTTP端點及請求欄位限制、原核心三把武器與裝備／計畫、負數／小數／資源溢位／裝備錯誤、舊owner／journal／V2／戰鬥及群組拒絕、7檔固定版本且與B1完全一致、非法寫入參數、Node22重用及不可覆寫證據。原移轉9項回歸測試通過（MemoryDB／本機CLI，不冒充此次正式資料或新跑Emulator結果）。

本輪不修改runtime，既有真實Firestore proof仍應匹配。這次沒有正式登入或資產讀取證據，不把本機fixture改成正式PASS。

## 後續移轉核准前仍需審閱

- 閱讀這次真實dry-run的scopeHash、各武器數量／總量、裝備、來源fingerprint、planHash、時間及異常；有變更或到期需重做審查，不能自行延長授權。
- 本輪不掃owner下的所有allocation／state或全部歷史。若已有V2／journal／owner、異常殘留或其他移轉痕跡，必須額外限定範圍對帳，不以此摘要略過。原始全服稽核為27個V1農場只能作舊基準，不證明目前仍無殘留。
- 原正式PITR備份時間為2026-11-29 06:41台灣，已成功匯出並隔離還原；後續遊玩不在該快照內。正式移轉前需審查時效及新的單scope可回復證據／備份要求，不能整庫還原覆蓋玩家後續成果。
- 確認目前真正提供給測試玩家的前端版本與V2倉庫／裝備個體請求相容。B3是營運中心，不是玩家前端部署；測試者目前V1遊玩正常也不能證明移轉後V2正常。舊版使用類型而非instanceId的換裝／出售可被後端拒絕，需先確認安全更新及指定測試入口。不得為了移轉自行推main／玩家GitHub Pages。
- `weapon-repository.prepareChange`已對既有V2保留原武器操作，不以新功能開關阻擋writer；舊release-plan中「V2且開關false一律拒絕」為歷史描述。這個修正不等於任意舊前端都能操作V2個體。
- 共用物理協定的正式准入仍不能以測試參數true替代。移轉不自動開精煉／戰鬥加成，待正式精煉啟用前需另審安全條件。
- 對帳和備份／前端條件審過後，**再取得僅指定農場migrate的明確核准**，另綁完整planHash／期限／備份／操作範圍。staging只暫停該scope武器變更；買賣／換裝若已變更，stage會以最新來源指紋拒絕過期計畫。非武器資產由merge保留，不用舊snapshot整份覆寫farm。
- 正式移轉後須驗證數量與裝備、三把同種個體獨立性、+0能力、買賣／換裝／戰鬥等。新增武器交易後不能做原revision0回復，應向前修復。精煉／統計／材料開放另行核准。

## 首次正式唯讀結果：身分歸屬不符，未產生計畫

使用者回傳同一指定農場在 `2026-11-29T13:19:27.140700Z`（台灣21:19:27）的真實結果：7次文件請求、2次batchGet，`REVIEW_REQUIRED`，僅`PROFILE_ACCOUNT_MISMATCH_OR_REMOVED`，planHash=null、weaponSummary=null。沒有寫入、移轉、授權檔或功能啟用。這不是武器數量通過或資產遺失證據。私人報告留在使用者HOME，不上傳整份投影。

程式確認 `functions/identity-access.cjs`：遊戲登入token的`nexusProfileId`用來讀`users/{profileId}`，Auth uid則由`I.profileUid(profileId)`驗證；營運Auth uid與遊戲Profile ID不能直接等同。使用者先前提供的值曾作為營運Auth uid，但此次尚未讀取私人快照，不能武斷認定一定是UID差異，也不能認定帳號removed。

新增純讀輔助程式 `scripts/resolve-migration-profile-readonly.py`：

1. SHA固定原774099f唯讀review.py，不改guard、不改原scope或報告。
2. 讀既存`result/snapshot.private.json`，只輸出舊profile是否存在、是否有accountId／匹配／removed的布林診斷。原group成員與farm仍須已存在；原profile標為removed會停止，不另選profile繞過。
3. 僅在`homebasedb`根`users`用**指定accountId完全相等**查詢，投影只取accountId/role、limit2。沒有collection-group／全服掃描／Auth claims／credential查詢，不自動比對其他同名或大小寫別名。
4. 必須剛好一個profile且未removed，才建立新的`resolved-scope.private.json`；groupId/accountId不變，原scope保留。零個、多個、錯專案或nested path停止，不能猜測。
5. 以固定原review.py對這個候選scope重新執行唯讀dry-run：重新驗證目前profile、group與farm，並在新的同readTime快照讀資產。根users查詢與舊快照的讀取時間不同，不能混成已通過歸屬；最終以新dry-run結果為準。

此次輔助只有一個新的runQuery讀取（最多2文件、零結果仍可能最低讀費）及原review最多7文件請求；JSON POST是讀取API，無writes。輸出新目錄的診斷、身分解析hash與新review報告，不產生可執行migration的授權或呼叫遊戲交易。真正Profile ID僅留私人新scope；公開報告只留hash。新的planHash／scopeHash需重新審閱，不能套用原無效scope。

7項解析器fixture測試＋11項原review測試通過。正式lookup／新dry-run仍待Cloud Shell，沒有從工作區執行或假造通過。

```bash
python3 resolve-migration-profile-readonly.py \
  --previous-dir "$HOME/nexus-migration-review.jdqwRi" \
  --output /新的私人目錄/result
```
