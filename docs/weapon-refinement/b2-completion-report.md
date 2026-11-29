# B2台灣八支統計觸發器：關閉狀態部署與後檢完成

2026-11-29（台灣），使用者回傳八項Successful create、CLI Deploy complete／exit0及`B2_CLOSED_DEPLOYMENT_VERIFIED`。[過濾後實際回傳證據](evidence/b2-continuation-2026-11-29/user-verified-completion.json)。本工作區核對輸出欄位與既有工具成功條件一致，沒有重新登入正式GCP或再次執行部署。

完成範圍為homebasedb／asia-east1八支gameOpsRefinementReceipt、DailyStone、GiftStone、ChestStone、Economy、Battle、State、FarmSnapshot，固定應用7209a85730d6d42b1c067e8f6f9fd9700f9b5d38。八支皆驗證通過，新增集合恰好八支，沒有其他新增Functions；CLI exit0／errors空／globalPostcheckError=null。

後檢包含實際source generation／應用檔案hash、六個false程式旗標、四個runtime參數、ACTIVE／Node22／maxInstances3、Firestore事件path／retry／Eventarc控制面與私有invoker；完整逐函式私有報告位於：

```text
/home/duncan_yen/nexus-b2-evidence.qjERSB/result/retry-confirmed/postcheck.json
```

終端摘要沒有逐函式revision或archive hash，這些保持在私人完整報告，本文件不虛構值、不要求為完成判定再重做同一後檢。

## 關閉與原服務保全

- statisticsEnabled=false，playerFeaturesActivated=false；尚未開始統計收集，不代表已累積完整歷史，也不代表Eventarc呼叫零費用。
- protectedServicesProjectIamHostingUnchanged=true；protectedDiff全部空／false，舊服務metadata、Run IAM、project IAM與Hosting皆與已證明的基準一致。
- hostingDeployed=false，B3沒有被本工具執行；Auth權限先前已完成，B2沒有重做claims變更、Rules、玩家資料或移轉。
- actualEventDeliveryTested=false、notificationDeliveryTested=false。控制面部署完成不改稱正式統計效果／通知送達測試通過，統計開啟及通知設定仍需另外範圍。

## 原失敗與續行紀錄保留

原e7078c4非互動指令遭首次retry政策確認中止，CLI exit1／verified0的紀錄保留，未刪baseline或HOME席位。續行工具只在eventFilters排列能精確還原原整份hash、兩讀語意穩定與IAM／Hosting完全一致時，另存canonical基準並採正常CLI互動確認；沒有force或略過真實變更。此次成功是新增證據，不是把舊失敗旗標改成PASS。

本次互動CLI輸出繼承終端，沒有另存retry-confirmed/firebase.log；摘要cliFailure的create/update/sourceUploadLogged=false只是該子目錄未捕捉那份log，不是實際沒建立。八項使用者create紀錄、exit0與實際來源後檢已確認成功，不再以缺log的布林要求重部署。

原作業根目錄、首次失敗報告、continuation marker及retry-confirmed資料請保留；不要再執行部署段落或刪席位，私有完整metadata／Auth備份不貼公開Git。若之後需查狀態，使用相同續行工具的postcheck-only，不能當成新的部署入口。

## 下一步只剩獨立B3審核核准

B2核准工作完成，不重做。B3審核來源及10個網站檔仍固定7209a85，新準備目錄`/home/duncan_yen/nexus-admin-approved.IH6XC5/run/hosting-prep`，target=nexus-game-admin→homebasedb；[B3範圍與回復](b3-admin-hosting-deployment-review.md)保持有效，執行前仍需重新確認目錄hash、live release及FINALIZED回復版本未漂移。

**B3尚未獲核准。** 接下來可單獨核准只部署該營運中心Hosting、不動B1/B2、Rules、claims或玩家資料、不開統計／精煉；網站發布與新頁面驗收完成前，不宣稱精煉全服正式GO。
