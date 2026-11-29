# B1關閉功能相容部署：準備完成、待執行授權

> 最新：使用者已回報原有登入／收蛋／偷蛋／清潔／買賣裝備／每日／重登保存全部正常。B1相容部署、8/8來源驗證及人工驗收已完成；後續B2/B3與移轉／精煉開放未執行，不自動擴大授權。詳見[B1人工驗收收尾](b1-completion-report.md#使用者原有功能人工驗收通過b1收尾完成)。

> 最新：B1四個callable雙區部署已完成，使用者postcheck於11/29 11:03台灣回8/8 ACTIVE／新revision／60來源檔匹配／六個開關關閉／invoker未改。詳見[B1完成報告](b1-completion-report.md)。不用重送部署；原遊戲正式交易驗收及後續精煉開放尚未進行。

> 最新：使用者已完成B1 Firebase部署，exit0（11/29 10:55:52台灣）。不再標尚未執行；下一步僅[部署後metadata／實際source ZIP核對](b1-readonly-postcheck.md)，allFunctionsVerified仍待實際結果，不重送部署或啟用新功能。

> 最新：使用者已明確授權B1四callable雙區相容部署、所有新功能關閉；不再以舊的「待授權」段落阻擋此範圍。已準備[單次守門部署入口](b1-authorized-deployment.md)，工作區尚未執行正式deploy，等待Cloud Shell實際回傳。

日期：2026-11-29；使用者回傳準備時間10:42:37（台灣）。[原始過濾摘要](evidence/production-readonly-2026-11-29/closed-preparation-ready-for-review.json)。

## 準備結果

READY_FOR_CLOSED_DEPLOY_REVIEW，8個正式實例的revision／入口／HTTP／空Node建置腳本／無其他自訂env／既有後端true／新主開關關閉／既有public invoker均通過。舊source八份及invoker policy已保全；176個固定候選檔、lock依賴安裝、模型封裝與本機六個false／部署env true,true,false均完成。

Firestore正式PITR匯出及隔離還原143,239文件成功，3個重送已取消；隔離27個V1農場的有界資產基準通過、未觀察到新版個體／精煉歷史；三個所需索引READY。既有HTTP27／Firestore57來源proof及其他隔離測試保留，不冒充本次全套重跑。

工作區位於使用者Cloud Shell `/tmp/nexus-closed-deploy-prep.ZsAliO/result`，原始碼在checkout，離線checker與manifest在review-tools，待核准命令與PATH在deploy-command-after-approval.json。這是遠端使用者回傳證據，不是本機直接讀到該/tmp目錄。Cloud Shell重啟可能清除工作區，不以其他checkout代替。

## 提交核准的精確範圍

- 候選commit：363621ced38e9ca704b16ee61ff2213866766510（不變）。
- project：homebasedb。
- 四個callable：gameOpsFarmTransaction、gameOpsAdmin、gameOpsDailyChallenges、gameOpsRedeem。
- 區域：asia-east1與asia-southeast1，共8實例，依候選定義雙區部署，不刪除／遷移其他服務。
- 所有六個新精煉預設false；部署新主開關false。既有NEXUS_PRIVATE_IDENTITY_ENABLED與NEXUS_FARM_BACKEND_ENABLED保持true。
- 不部署Hosting、玩家前端、8個新觀測器、Rules或索引；不合併main、不初始化設定、改白名單／IAM、不移轉或啟用精煉。

待核准CLI語義為：

```bash
# 以下只有在B1明確授權後，於已核對的固定checkout和Node22/Firebase14.18 PATH中執行。
firebase deploy --project homebasedb --config game-admin/firebase.json   --only 'functions:nexus-ops:gameOpsFarmTransaction,functions:nexus-ops:gameOpsAdmin,functions:nexus-ops:gameOpsDailyChallenges,functions:nexus-ops:gameOpsRedeem'   --non-interactive
```

不要直接在Cloud Shell任意目錄／預設Node執行。實際作業需先從private command JSON恢復已準備工具PATH、核對checkout HEAD／manifest／env與工作區仍存在，確認自準備後沒有其他部署者改動revision。若需要更動未列API／IAM或刪除其他服務，停止回報，不加--force。Firebase CLI失敗可能已有部分區域提交，需查metadata後判斷，不盲目重送。

## 審查結論與剩餘界線

本輪可提交**僅B1相容函式部署的執行授權審核**；deploymentAuthorized=false／deploymentExecuted=false，尚未執行。Phase8使用者要求正式操作逐步明確授權，此準備結果不是該授權。

完整精煉發布仍NO_GO：本次不是Auth／RTDB／Storage完整災難演練、最新正式資產對比或已移轉V2／歷史退款對帳；實機DEFERRED_BY_USER仍不標PASS。這些限制與後續玩家啟用／移轉／補償驗證另行審查，不因B1開關關閉而宣稱完成全部Phase8。

B1若核准且部署後，先只讀確認8個實例ACTIVE／新revision／runtime／三個env、既有invoker不變，再以另外核准專用scope測舊流程。這涉及正式資產操作，不能拿任意玩家測或把OPTIONS當交易成功。
