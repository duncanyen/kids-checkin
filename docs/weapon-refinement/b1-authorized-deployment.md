# 已授權B1單次部署入口

> 最新：B1四個callable雙區部署已完成，使用者postcheck於11/29 11:03台灣回8/8 ACTIVE／新revision／60來源檔匹配／六個開關關閉／invoker未改。詳見[B1完成報告](b1-completion-report.md)。不用重送部署；原遊戲正式交易驗收及後續精煉開放尚未進行。

> 最新：使用者已完成B1 Firebase部署，exit0（11/29 10:55:52台灣）。不再標尚未執行；下一步僅[部署後metadata／實際source ZIP核對](b1-readonly-postcheck.md)，allFunctionsVerified仍待實際結果，不重送部署或啟用新功能。

日期：2026-11-29。使用者已明確核准四個callable雙區相容部署，所有新功能關閉。[授權範圍](evidence/production-readonly-2026-11-29/b1-explicit-deployment-authorization.json)。不再重複要求同一B1批准；其他Phase8寫入仍不在範圍。

## 使用方式

使用者Cloud Shell已準備的目錄為 `/tmp/nexus-closed-deploy-prep.ZsAliO/result`。從對話固定commit下載 `scripts/deploy-reviewed-closed-compat.py` 後：

```bash
python3 deploy.py --prepared-dir /tmp/nexus-closed-deploy-prep.ZsAliO/result --apply
```

省略--apply只跑守門檢查、回GUARDS_PASSED_NO_DEPLOY，不部署。這份指令現已取得使用者B1授權，仍需由有登入的Cloud Shell執行；Codex工作區沒有同一GCP／Firebase登入，不假稱已代執成功。

## 守門檢查與紀錄

- 準備摘要READY、homebasedb、363621c、四函式／兩區、176檔manifest與六個false／true,true,false env、Node22與Firebase14.18均再核對。原準備摘要的deploymentAuthorized=false保留作歷史，不修改JSON來製造批准。
- 只執行已審閱的精確四個--only selector，命令JSON含其他flag／codebase／project／cwd即停止。重封裝已驗證來源模型，避免使用修改後的generated副本。
- 檢查必要API已啟用，缺少即停止，不由工具啟用；部署前再讀8個實例的ACTIVE／nodejs22／revision／三個參數／平台預設，與原始baseline不符即停止。
- 對比原保存Cloud Run invoker bindings（忽略etag及成員順序，實際角色／條件／成員變更會阻擋）。工具不呼叫IAM修改、Rules、Hosting、trigger、交易或玩家資料API。
- 使用已準備工具的PATH與/tmp npm cache，不依Cloud Shell預設Node26，也不重新安裝或打開功能。
- 真正呼叫Firebase前以O_EXCL原子建立deployment-attempt.json；同一工作區多分頁／重送只允許一個部署入口。已有紀錄就停止，不刪紀錄來強行重送。
- Firebase CLI輸出保留於terminal，回傳後保存deployment-result.json。exit0僅為CLI_FINISHED_POSTCHECK_REQUIRED，尚需唯讀核對8個新revision／env／ACTIVE；exit非0可能已部分提交，為CLI_FAILED_OR_PARTIAL_POSTCHECK_REQUIRED。Ctrl-C／結果不明保留journal，不自動retry／cancel／rollback。
- 工作區在/tmp，若消失或檔案不符，先停止並重新準備／審閱，不能換成main或其他checkout。源程式回退檔與正式DB備份不移除。

Firebase的正常既有API／service identity檢查不代表授權工具新增未啟用服務或擴大權限；遇新IAM要求、刪函式、遷區或artifact cleanup例外先回報，不加--force。如果CLI已更新服務卻最後cleanup失敗，先metadata核對，不再次部署。

## 證據與目前狀態

11項Python與Node包覆通過：固定命令／scope／source、政策語意比對、revision／gate漂移、原子journal、預設不部署、--apply只呼叫一次且必須postcheck、CLI失敗不重試。測試只mock CLI，不冒充正式deploy。

本輪只完成入口工具及授權紀錄，正式執行結果仍待使用者Cloud Shell。玩家精煉開放、正式個體移轉、營運中心Hosting與統計觸發器未執行，完整發布不因B1批准變成全服GO。
