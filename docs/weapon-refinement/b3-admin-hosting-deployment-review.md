# B3：獨立營運中心Hosting部署審核

> 目前狀態更新：使用者已針對B3明確範圍要求『請執行下一步』，核准單次Hosting部署；[執行方案](b3-authorized-deployment.md)已準備。本頁下方『尚未核准』是前次審核時的歷史狀態，尚未取得本次正式部署結果。

> 前置更新：B2已由使用者Cloud Shell完成並通過八支來源／關閉參數／既有服務與IAM／Hosting後檢，[完成紀錄](b2-completion-report.md)。B3仍需單獨明確核准；不因B2 PASS而自動部署或開啟統計。

2026-11-29（台灣）。結論：**可提交限定範圍核准；尚未核准、尚未部署。** 與B2分開，不需要重新部署已完成的B1四支callable，也不因Hosting發布而開啟精煉。

## 已完成前置

使用者Cloud Shell結果APPLIED_AND_READBACK_VERIFIED：指定UID的read/edit/publish/risk已合併、整份預計claims讀回符合，其他claims及原營運能力保留。新準備目錄target綁定成功。使用者亦已回報原有營運管理功能可正常使用，[紀錄](evidence/b2-b3-approval-2026-11-29/admin-completion-and-user-acceptance.json)。不重跑授權工具、不再要求同一輪驗收，也不要求再次提供UID。

這是使用者回傳的實際結果與人工驗收，不是本工作區登入正式GCP操作。沒有JWT擷取、精確時間／裝置、目前新版精煉頁正式截圖，不補造這些證據。

## 固定來源與網站範圍

- Project／site：`homebasedb`；target：`nexus-game-admin`。
- 應用來源固定`7209a85730d6d42b1c067e8f6f9fd9700f9b5d38`，與權限工具已備妥網站相同。
- 使用者新準備目錄：`/home/duncan_yen/nexus-admin-approved.IH6XC5/run/hosting-prep`。
- 有效firebase.json只含hosting、public=site；同目錄.firebaserc只綁nexus-game-admin→homebasedb。沒有Functions／Rules來源。
- 10個應用網站檔：app.js、config.js、index.html、login.html、login.js、management.js、refinement.js、report.js、runtime.js、styles.css。[預期網站逐檔SHA](evidence/b2-b3-approval-2026-11-29/review-plans.json)與[本機B3審核產物manifest](evidence/b2-b3-approval-2026-11-29/b3-manifest.json)。Firebase保留init檔另由平台處理，不用應用10檔數量冒充最終Hosted fileCount。
- Hosting headers/CSP沿固定候選；site/config.js使用台灣API。現有B1 gameOpsAdmin已有所需API；B2統計未啟用時，統計頁允許無資料，不能用假數據填補。

新網站會顯示精煉管理頁面；四項管理權限不等於玩家開關。首次顯示預設參數也不代表正式配置已初始化。這一批不按發布設定、不調release-control、不建立玩家白名單／精煉資料、不移轉。

## 部署前最後檢查與命令

先核對10檔SHA、config JSON與綁定一致。manifest中的整份config／RC有格式差異時應以JSON結構比對原工具產物；網站檔案必須位元相符。固定目錄若被改過就停止，不能直接用repo最新HEAD取代。

重新GET site、live release及FINALIZED回復version。已知回復基準為`sites/homebasedb/versions/a1c8db8ea7bb3871`、11檔，先前確認仍是live。若期間live變更、version不存在／非FINALIZED或target不同，先重新審閱，不覆蓋他人新發布、不自動選另一版。

核准後才可使用下列命令，需先核對Node22／Firebase CLI14.18.0，不另行安裝全域工具：

```bash
firebase deploy --project homebasedb \
  --config "/home/duncan_yen/nexus-admin-approved.IH6XC5/run/hosting-prep/firebase.json" \
  --only "hosting:nexus-game-admin"
```

此命令沒有functions、Rules或玩家GitHub Pages；不得改成firebase deploy全部，也不推main。任何額外target、API/IAM、Auth變更或config publication均排除。先前獲核准並完成的Auth變更不重做。

## 發布後驗收

1. 保存CLI、目前release/version與網站manifest，確認只有homebasedb Hosting新release，原B1與B2revision不因本步改變。
2. 從`https://homebasedb.web.app`正常登入；原營運功能及精煉管理頁可讀取。新／舊分頁重新載入時沒有refinement.js遺漏、CSP或模組快取錯誤。不清除玩家PWA登入、資產或未完成交易。
3. 權限／統計UI正確：有權限能讀，無權限由後端拒絕；無統計來源時顯示無資料／樣本不足。不得藉正式越權試驗去修改帳號；既有隔離權限測試證據保留。
4. 不點設定發布、初始化、材料發放、補算或玩家release開關。正常管理讀取可能有既有節流／日誌寫入，不能宣稱網站驗收完全零Firestore寫入；禁止的是新增玩家資產寫入及未核准配置發布。
5. 驗收的是獨立營運中心，與先前使用者略過的玩家iPhone／Safari完整PWA專項分開，不將它補成PASS。

本機742單元、66真實Firestore／Rules及既有管理介面隔離瀏覽器流程已通過；本次新審核產物4測試通過，沒有更改網站runtime。正式Hosting新介面、快取、寫入權限及此次實際發布尚未測，需在核准部署後完成。

## 回復

若新介面有重大登入／資源錯誤，先保留console訊息與新release ID，不自動重送Hosting發布。另取回復核准後，使用已確認的舊FINALIZED版本：

```bash
firebase hosting:clone homebasedb@a1c8db8ea7bb3871 homebasedb:live \
  --project=homebasedb
```

這是建立一筆新的live release，不回灌Firestore，不還原／撤銷已核准的claims，不回退B1/B2。版本有效性與Hosting寫入權限要再確認，不因GET成功宣稱rollback已實測。若live版與本次基準已漂移，停止、重新指定正確回復基準。沒有自動執行clone或刪除version。

**可核准文字：僅核准B3將固定候選的獨立營運中心部署至homebasedb Hosting，保持所有新玩家功能及統計開關不變；不包含B2或其他變更。**
