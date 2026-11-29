# B2：八支台灣統計觸發器獨立部署審核

> 核准更新：使用者已明確核准B2關閉狀態部署並要求繼續；已備妥[單次執行與後檢工具](b2-authorized-deployment.md)，15項fixture通過，尚待Cloud Shell實際結果。下方NOT_GRANTED為當時審核，不再重問相同核准；B3仍未核准。

2026-11-29（台灣）。結論：**可提交限定範圍核准；尚未核准、尚未部署。** 只核准本份B2不代表B3、正式統計收集或精煉開放也獲核准。B1部署與原遊戲驗收、指定帳號權限及原營運功能人工驗收已完成，不重做。

## 固定候選與更新範圍

- Project：`homebasedb`；Firestore default Native：`asia-east1`。
- 應用來源固定：`7209a85730d6d42b1c067e8f6f9fd9700f9b5d38`，包含已驗證的永久錯誤隔離、刪除同步與獨立暫停。不是B1舊候選363621c，也不是追蹤移動中的main／branch HEAD。
- Codebase：`nexus-ops`，Node22；使用既有Node22及Firebase CLI14.18.0，先核對工具再繼續，不使用預設Node26或重裝全域工具。
- 八支均為新建、僅`asia-east1`；使用者正式唯讀回報均404。若部署前發現已存在或來源有變，停止重審，不能用這份「新建」計畫直接覆寫。

| 函式 | Firestore事件來源 |
|---|---|
| gameOpsRefinementReceipt | ops_refinement_transactions/{id} |
| gameOpsRefinementDailyStone | ops_daily_grants/{id} |
| gameOpsRefinementGiftStone | ops_redemptions/{id} |
| gameOpsRefinementChestStone | ops_farm_chests/{owner}/boxes/{id} |
| gameOpsRefinementEconomy | ops_farm_report_events/{id} |
| gameOpsRefinementBattle | ops_verified_farm_events/{id} |
| gameOpsRefinementState | ops_weapon_owners/{owner}/states/{id} |
| gameOpsRefinementFarmSnapshot | groups/{groupId}/users/{accountId} |

每支maxInstances=3、retry=true。沒有新加坡部署；不包含原gameOpsFarmReportCapture、公告版本觸發器、四支B1 callable或其他Functions。

## 本次部署後仍保持關閉

```text
NEXUS_REFINEMENT_STATISTICS_ENABLED=false
NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED=false
```

六個原個體／精煉／解除／戰鬥加成／精煉石／release-control程式旗標皆false。既有身分及農場參數保留true，避免把既有啟用設定誤當新功能而關掉；不更新任何B1服務。

這一批是**先建立相容基礎設施，統計收集不開始**。停用期間會略過事件、不自動回播；不能宣稱已累積歷史統計。Firestore統計讀寫可為0，但Eventarc／Functions呼叫仍可能計費。啟用統計、補算歷史、正式隔離錯誤演練或建立通知政策都不在本次範圍。

## 可審閱的實際產物

`scripts/build-b2-b3-review.py` 已在本機新目錄以git show固定commit建立B2/B3分離產物，沒有網路、npm、登入或部署。B2 functions目錄共**63個檔案**（含package/lock、打包game/identity helpers與四個布林參數的env檔）；不再執行可能連回舊B1目錄的predeploy。外層firebase.json只有functions，不含Hosting／Rules。

- [機器可讀的兩份範圍](evidence/b2-b3-approval-2026-11-29/review-plans.json)
- [B2逐檔SHA256](evidence/b2-b3-approval-2026-11-29/b2-manifest.json)
- [產物工具4項測試](evidence/b2-b3-approval-2026-11-29/review-builder-tests.log)
- [新目錄實際SDK export分析](evidence/b2-b3-approval-2026-11-29/sdk-export-analysis.json)：Node22.23.4、demo project、重用本機SDK載入已打包index，八支皆gcfv2／asia-east1／maxInstances3／Firestore written／對應path／retry true。沒有呼叫事件handler或Firestore API，也不是正式部署／Eventarc投遞測試。

Cloud Shell尚未建立這份新B2 source目錄。本機的`/tmp/nexus-b2-b3-approval-review/b2`是審核產物，不是使用者Cloud Shell同名路徑。取得B2核准後，須在Cloud Shell新`/tmp`依固定候選及manifest準備、核對套件及開關，再從該目錄部署；不使用／覆寫B1固定目錄，不以舊63檔或舊source zip代替新候選。這是部署前機械檢查，不再改候選數值。

## 核准後命令範圍

下列變數僅代表**已完成manifest／依賴與參數核對的新B2目錄**，不是現在可直接執行的命令。不可把filter縮成functions:nexus-ops，也不使用--force。

```bash
firebase deploy --project homebasedb \
  --config "$NEXUS_B2_PREP/firebase.json" \
  --only "functions:nexus-ops:gameOpsRefinementReceipt,functions:nexus-ops:gameOpsRefinementDailyStone,functions:nexus-ops:gameOpsRefinementGiftStone,functions:nexus-ops:gameOpsRefinementChestStone,functions:nexus-ops:gameOpsRefinementEconomy,functions:nexus-ops:gameOpsRefinementBattle,functions:nexus-ops:gameOpsRefinementState,functions:nexus-ops:gameOpsRefinementFarmSnapshot"
```

不包含Auth/IAM、Rules／索引、Hosting、玩家前端、資料移轉、配置初始化／發布、任何開關啟用。API先前回報已啟用，不重複enable；若CLI要求額外專案IAM擴權、API啟用、變更服務帳號或刪除其他資源，停止回報，不以--force自動處理。新建標準Gen2/Eventarc資源的預期控制面資訊須在後檢列出，不能偷偷改既有服務。

## 部署後驗收與停止條件

1. 保存單次attempt、CLI exit、操作時間與log。exit不明／失敗先查metadata，不自動重送；尤其不得因artifact cleanup警告盲目重建。
2. 八支僅台灣ACTIVE／Node22，Eventarc來源與event type正確、retry/maxInstances符合；實際來源逐檔與候選manifest匹配，runtime統計與release-control參數明確false。
3. 與部署前metadata比對B1八實例、原reporter／公告等服務revision及設定未改，不要只看新函式成功。
4. 不寫正式來源文件造錯、不改玩家資產驗證隔離；正式IAM／Eventarc投遞、隔離通知及效果仍須後續獲核准的實際觀察，不能把已停用時的metadata健康當統計收集成功。
5. 觀察既有原入口正常使用時的錯誤／呼叫量，統計關閉不能產生投影、快照或隔離寫入。不要為了測試重新授權帳號、移轉或啟用精煉。

既有驗證為742項單元、14套66項真實Firestore／Rules，source proof符合7209a85應用；新增4項只驗證產物及範圍。真實Eventarc控制面、Cloud Monitoring通知及此B2正式部署均尚未執行，不混為全部正式GO。

## 回復與費用

因八支原本不存在，不存在可切回的舊revision。先保持統計false，不回滾B1、不刪任何統計或玩家資料。若要停止新觸發器的持續呼叫費，可另外核准移除這八支中的本次新增資源；不能自動刪除或中止原reporter。刪除／停用基礎設施也不會恢復略過事件，須保留觀測缺口。

此次核准不包含自動rollback、統計啟用或修復資產。下一階段若要開始收集，需另外提交參數變更、觀測窗口及費用範圍，不能把「部署成功」當成開關授權。

**可核准文字：僅核准B2八支指定觸發器在asia-east1部署，統計與所有新玩家功能保持關閉；不包含B3或其他變更。**
