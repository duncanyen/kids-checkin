# 統計觸發器安全修正與營運中心核對

## 最新指定帳號與Hosting結果：唯讀完成、權限及target尚缺

2026-11-29使用者回傳[指定帳號及Hosting唯讀結果](evidence/observer-safety-2026-11-29/user-operator-hosting-review.json)：帳號未停用、live role=admin，但read/edit/publish/risk皆false；有效game-admin/.firebaserc未綁定nexus-game-admin（mappedSites=null）。site identity已HTTP200確認，FINALIZED回復版本a1c8db8ea7bb3871仍為目前live，11檔。先前「UID／checkout未提供」是歷史狀態，現在已取得兩者，不再要求使用者重做同一盤點。

目前不授權、不部署，也不把role=admin當成精煉管理權限已通過。後續具體變更提案只針對這個UID：合併加入refinementPermissions的read/edit/publish/risk，保留role及其他claims；先重新讀取該帳號的完整claims確認前置狀態，不能用這份精簡摘要覆蓋整份claims。

**原營運權限相容重點：** service.cjs中有細分帳號隔離；只新增refinementPermissions陣列、卻未保留既有營運存取，可能使原本可用的其他管理模組被拒絕。變更工具須先計算修改前的legacy可用狀態：原本沒有refinementPermissions陣列或opsLegacyAccess=true且帳號為有效admin者，新增陣列後需維持其既有legacy能力；原本就被限制者不得順帶解除限制。報告未回傳陣列存在性或opsLegacyAccess，不假設現值，也不直接一律加true。這需在正式Auth變更核准後於單帳號前置核對、保存私人備份／摘要及合併計畫；不得列舉全Auth或清除其他claims。登入token刷新及實際API權限也仍需之後驗證。

Hosting target只在新準備的部署工作目錄綁定nexus-game-admin→homebasedb；不要污染B1固定候選目錄，不執行hosting deploy或clone。回復命令與目標保持下文方案，Hosting寫入權限／回復及瀏覽器登入沒有被唯讀查詢冒充為通過。

本次只記錄結果與權限變更提案。正式Auth權限變更仍需使用者另外明確核准；不包含Functions／Hosting部署、其他IAM／Rules／claims、玩家開關、資料移轉或通知政策建立。

日期：2026-11-29（台灣）。僅本機／localhost demo；未部署、未操作正式資料／權限／功能開關，未合併 main。B1 已完成狀態不變；本次新增後端來源不同於 B1 的固定 `363621c`，不能重用舊 source hash 當新 B2 發布證據。

## 1. 已確認的正式前置與本次範圍

使用者回傳既有報告摘要：八支 `gameOpsRefinement*` 在台灣皆 HTTP404／NOT_DEPLOYED_IN_TAIWAN；Eventarc、Pub/Sub、Cloud Run 皆 HTTP200／ENABLED。這是使用者提供的 metadata，不是此工作區再次登入正式雲端取得，也不是 Eventarc 服務代理及真正投遞驗收。

先前已確認三個索引 READY；Hosting 版本 `sites/homebasedb/versions/a1c8db8ea7bb3871` FINALIZED／11檔為回復候選。不重建索引，不重做備份，不因本次修正自動發布 observer 或網站。

本次只調整 `game-admin/functions/index.cjs` 的八個統計 observer 接線、新增觀測 runner／明確永久錯誤型別、調整統計投影驗證及 state 事件排序。沒有改玩家前端、原交易扣款／發獎／戰鬥數值、Rules 或原 reporter。後端管理查詢繼續使用原權限檢查。

## 2. 永久錯誤隔離與告警

`statistics-errors.cjs` 的明確 `StatisticsSourceError` 才可進入隔離；不是看到所有 failed-precondition/resource-exhausted 就吞掉。

- `SOURCE_INVALID`：同步解碼／來源欄位驗證失敗，例如成本缺漏、非安全整數、未定義欄位；在開始統計寫入前拒絕。
- `SOURCE_CHANGED`：同一已投影來源的內容指紋改變，保留原統計及對帳差異，不再讓此事件反覆觸發平台重試。
- `AGGREGATE_OVERFLOW`：純數值加總超出安全整數，屬明確統計數值錯誤；Firestore quota 的 resource-exhausted 不是此型別，仍拋出供平台重試。
- `EVENT_TIME_INVALID`：不合法的伺服器事件時間。

runner 以 observer 名稱＋CloudEvent ID＋來源路徑的 SHA256 作為 `ops_refinement_quarantine/{id}`，transaction 中先讀再 create。重送不新增紀錄或重複加總。儲存 observer/eventId/sourcePath/reason/errorCode/status=open/alertState=pending/createdAt，不保存來源 payload、原始 exception message、stack、密碼或 Token。

新隔離紀錄成功提交後，使用 Firebase structured logger 輸出 ERROR `REFINEMENT_STATISTICS_QUARANTINED`、alertType=`statistics-permanent-source-error`。日誌只有 observer、隔離 hash 及原因，不記玩家內容。正常重送不重複輸出新告警；pending 狀態保留，表示需人工處置，不代表通知已送達。

若隔離文件寫入失敗，不 acknowledge 成功，仍拋出讓平台重試。IAM、quota、unavailable、transaction contention 及未識別的程式錯誤均不假裝是永久來源錯誤。

`statistics-alert-policy.example.json` 為停用的 Cloud Monitoring 設定草稿，沒有通知管道，**沒有建立正式 alert policy 或寄送通知**。後續須核准政策與通知對象後才能確認實際送達。日誌落地與 durable quarantine 可在隔離測試驗證，不能冒稱正式值班告警已啟用。已提交隔離與 structured log 之間仍有程序終止視窗；需保留 pending 文件對帳，不宣稱外部通知 exactly-once。

不得透過刪除隔離文件、修改原交易收據或直接覆寫每日 totals 來假裝修復。先核對原交易及統計 audit，再決定獨立修復／補算；本次沒有自動補發玩家資產或修復正式統計。

## 3. 武器刪除及事件亂序

State observer 同時接收 after 存在的更新與 before 存在的刪除；刪除使用 before 的個體身分，將統計 view 標記 deleted，不改玩家個體或資源。

更新採 after.updateTime；刪除採可信任 CloudEvent.time。canonical sourceTime 保存九位小數，避免只留毫秒造成同毫秒不同更新／刪除亂序。晚到的舊更新／刪除不覆蓋較新的觀測，真正在之後重新建立相同 ID 的事件可取代舊 tombstone。相同時間的 tombstone 優先，重送不重複寫入。

相容既有沒有 sourceTime 的 view，以原 updatedAt 作最低排序界線；原直接呼叫 captureState 的舊測試／售出語意保留。整個流程只 transaction 讀寫統計 view，不額外鎖住玩家武器文件，也沒有新增每擊查詢。

統計彙整原本便排除 deleted views，因此後續新 snapshot 不再把被刪武器算成仍存在。已生成的歷史快照不會自動改寫；需要另行分批重新彙整，不在此授權內。

## 4. 獨立停用及費用界線

新增 `NEXUS_REFINEMENT_STATISTICS_ENABLED`，正式 default=false。與原有個體／精煉／材料開關及精煉 release control 無相依；八個 observer 一進入 runner 就判斷，關閉時不呼叫投影、不讀寫任何統計／隔離文件、不記逐事件暫停日誌。只開玩家功能不會暗中開統計，只停統計不會刪除武器能力、金幣、寶箱或中斷原交易。

這是 runtime 環境參數，並非本次新增可遠端任意操作的公開 API 或營運 UI。正式部署／更新八支 observer 的參數需要另外核准，應逐支核對一致狀態；本次沒有改正式環境。已開始執行的事件不會因其他 revision 切換而撤回已提交統計。

**函式已部署且路由仍存在時，Eventarc／Functions 呼叫仍可能計費。** 軟停用只阻止統計 Firestore 工作；若要停止此類持續費用，需要另外核准暫停／移除對應 trigger/路由或函式。不得把軟旗標稱為零雲端成本，也不得為停統計關閉原玩家交易或原 reporter。

停用期間的事件會被略過並 acknowledge，不保留昂貴的逐事件 paused queue。重新開啟不會自動回播。收據／開箱／經濟等可依原保存來源分批補算；暫停期間的歷史每日最後觀測及當時已刪的武器，不能保證由現況完整還原。必要時標註觀測缺口，不能當全歷史／全服統計。管理員主動查詢／補算是獨立管理操作，不受此背景 handler 開關自動禁止，仍須既有權限及操作授權。

新增成本：正常投影與 state view 原本的讀寫量不變；首次隔離另加1R/1W、相同隔離重送1R/0W，此外可能先發生原投影拒絕前的讀取。沒有新增全服熱點文件或每次攻擊的讀取。

## 5. 營運中心：準備完成與仍需輸入

新增 `scripts/check-refinement-admin-readonly.py`：

1. 讀指定 checkout 的 `game-admin/firebase.json` 與 **game-admin/.firebaserc**，核對 target=`nexus-game-admin`、public=`site`、homebasedb target 只對應 homebasedb。依 Firebase CLI detectProjectRoot/loadRC，使用 `--config game-admin/firebase.json` 時，根目錄 `.firebaserc` 不能代替這一份。
2. 以正確 project-qualified URL GET site、GET 既有 FINALIZED version 與最新 live release；live 版本有漂移就要求重新審查，不悄悄換回復目標。
3. 只有明確提供單一 `--operator-uid` 才使用 Auth `accounts:lookup`（POST 形式的唯讀查詢，不是帳號更新）。不列舉其他使用者，不儲存 email、密碼雜湊或整份 custom claims；輸出 UID hash、disabled、admin 及 read/edit/publish/risk 布林。
4. 缺少 UID 不做 Auth 查詢；權限不足不自動 grant role／set claims。四權限分開呈現，不要求唯讀人員都變成發布者。後端仍會核對 token admin＋Auth 最新狀態；此盤點不代表登入後 API 及 JWT 已實測。
5. 只列出回復命令，不執行、不變更 target、不發布網站；rollback 的 Hosting 寫入權限也不以讀取成功冒稱驗證。

使用者尚未提供指定 Firebase Auth UID 與實際部署 checkout；因此正式細分權限與 target **待核對，不標 PASS**。本工作區沒有可用的正式登入，不能代替使用者 Cloud Shell 執行。已透過非同步問題請使用者提供 UID／路徑，不需要密碼或 Token。

使用方式（在新 `/tmp` 下載審查 commit 的工具後；不要污染 B1 固定候選目錄）：

```bash
python3 check-refinement-admin-readonly.py \
  --checkout "$NEXUS_ADMIN_CHECKOUT" \
  --operator-uid "$NEXUS_OPERATOR_UID" \
  --output "$NEXUS_ADMIN_REVIEW_OUT/result"
```

上述三個變數需由使用者依其實際路徑／UID設定；不得自行猜帳號。工具只讀本機 target 與雲端 metadata／指定帳號，不呼叫玩家交易或任意讀玩家資產。

## 6. Hosting 回復方案（沒有執行）

保留版本：`homebasedb@a1c8db8ea7bb3871`。核對候選仍 FINALIZED、live release 未漂移、site identity 與 target 無誤後，才可把它定為該次 B3 的回復基準。既有 metadata 不能替代發布前再次查證。

另外核准回復後的命令（依已安裝 Firebase CLI hosting:clone 的 site@version 語法核對）：

```bash
firebase hosting:clone homebasedb@a1c8db8ea7bb3871 homebasedb:live \
  --project=homebasedb
```

同 site 既有 version 的 clone 會建立新 live release；不需要覆蓋玩家 Firestore 或整庫還原，不會回退 B1 Functions。此命令是正式寫入，**本次沒有執行**。使用後另驗證舊管理網站登入及快取；不得刪除目前 live version 或用刪除檔案當回復。

若 target 只設在 repo 根目錄而有效 config 目錄未綁定，先報告差異；在另外核准的準備步驟中才調整正確部署 checkout 的本機 target，不能在本工具默默修補後聲稱原本正確。B3 必須單獨核准 Hosting 範圍，不能使用整個 nexus-ops codebase deploy 順帶更新 B1。

## 7. 驗證與交付狀態

測試使用本機假資料與 localhost demo Firestore，涵蓋正常／重複／併發投影、不可變來源變更、非法成本、暫時性錯誤、隔離儲存失敗、九位時間排序／刪除／重新建立、停用零統計 DB 工作及 candidate Rules 的隔離資料拒絕。原遊戲交易程式沒有變更，真實 Emulator 同時重跑原資產、精煉、解除、獎勵、戰鬥、移轉、PWA 恢復等 suite。

最終測試數字與來源 hash 以同目錄 evidence/observer-safety-2026-11-29 為準；來源變動期間的中間 proof 不可啟用正式發布，保留歷史而不改旗標。測試不包含真實 Eventarc IAM／投遞、Cloud Monitoring 通知或正式登入操作。

最終結果：

| 類別 | 結果 | 證據 |
|---|---|---|
| 全部現有單元＋新增統計單元 | 742/742，0 fail/cancel/skip | [unit-742.log](evidence/observer-safety-2026-11-29/unit-742.log) |
| 實際 export 接線＋安全案例獨立重跑 | 14/14（8共用安全＋6接線，部分與全單元重疊，不加總冒充新案例） | [wiring-and-safety-14.log](evidence/observer-safety-2026-11-29/wiring-and-safety-14.log) |
| 官方 Firestore 1.19.8／candidate Rules | 14 suites／66 tests 全通過，新增 observer suite 9/9 | [原始summary](evidence/observer-safety-2026-11-29/firestore-summary.json)、[observer紀錄](evidence/observer-safety-2026-11-29/observers-firestore.log) |
| 最終來源完整性 | sourceChangedDuringRun=false，proof.verify=true | [摘要](evidence/observer-safety-2026-11-29/summary.json) |
| 指定管理員／target 唯讀工具 | 5/5 fixtures | [工具測試](evidence/observer-safety-2026-11-29/admin-readonly-tests.log) |

中間整套測試同樣每項通過，但驗證期間來源仍在修改，proof 為 false／sourceChangedDuringRun=true，[中間紀錄](evidence/observer-safety-2026-11-29/intermediate-source-drift.json)保留；凍結程式後已完整重跑14 suites，不能使用中間 artifact。原舊候選的 Emulator proof 也不因本輪修復自動適用新程式。

命令（只接受本機 demo，不支援正式 project/deploy/apply）：

```bash
node --test --test-concurrency=2 tests/*.test.cjs tests/*.test.mjs game-admin/tests/*.test.cjs
node --test tests/weapon-refinement/observer-predeploy.test.cjs game-admin/tests/refinement-observers.test.cjs
node scripts/run-refinement-firestore-tests.cjs --output /tmp/nexus-observer-safety-firestore-verified
PYTHONDONTWRITEBYTECODE=1 python3 tests/refinement-admin-readonly-tests.py
```

實際測試使用 Node22；Firestore runner 的服務綁定127.0.0.1:8092、project=demo-nexus-private-farm，退出後關閉其自有程序。新隔離集合在既有candidate Rules下，匿名及帶admin claim的client讀寫均被拒絕，不需放寬Rules。

主要修改檔案：`game-admin/functions/index.cjs`、`refinement-statistics.cjs`、新增 `refinement-observers.cjs`／`statistics-errors.cjs`；新增 tests 下的 observers 共用／單元／Emulator；調整 `tests/weapon-refinement/observer-predeploy.test.cjs`；將新suite納入 `scripts/run-refinement-firestore-tests.cjs` 及 `scripts/lib/firestore-emulator-proof.cjs`；新增 `scripts/check-refinement-admin-readonly.py` 與 Python工具測試、告警草稿及本報告。沒有修改商店／倉庫／戰鬥／獎勵 writer、Hosting網站檔案或正式部署設定。

正式 B2/B3 仍未核准；下一步僅取得指定 operator／checkout 的唯讀結果，再整理新候選、八支 observer 的獨立範圍與 Hosting 回復基準供審核。新程式不能視為已在正式執行。原有實機 DEFERRED_BY_USER 不因本輪背景修正轉成 PASS。
