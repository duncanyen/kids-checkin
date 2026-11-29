# B1部署後唯讀驗證

> 最新：B1四個callable雙區部署已完成，使用者postcheck於11/29 11:03台灣回8/8 ACTIVE／新revision／60來源檔匹配／六個開關關閉／invoker未改。詳見[B1完成報告](b1-completion-report.md)。不用重送部署；原遊戲正式交易驗收及後續精煉開放尚未進行。

日期：2026-11-29；使用者已回傳Firebase Deploy complete、exit0，完成時間10:55:52（台灣）。[CLI結果證據](evidence/production-readonly-2026-11-29/b1-cli-deploy-complete.json)。這次B1已實際執行，不再標示「尚未部署」；八個實例是否都符合目標仍待唯讀驗證，不因CLI exit0自動補PASS。

工具 `scripts/check-closed-deploy-result.py`，--prepared-dir固定本次/tmp/nexus-closed-deploy-prep.ZsAliO/result，--output新私人目錄。沒有deploy／apply／IAM修改／業務交易路徑。

## 核對範圍

1. 讀本次準備summary、deployment-attempt、deployment-result、manifest；確認homebasedb／363621c／四函式雙區／八baseline。
2. 各自GET函式metadata：預期ACTIVE、nodejs22、revision不同於原版本、updateTime不早於本次部署開始；參數必須精確true,true,false，不把未提供當已確認關閉。HTTP入口／target不變。
3. 讀對應Cloud Run invoker policy，與原保存binding語意相同（忽略etag及成員順序）。任何變更標示REVIEW_REQUIRED，不自動修IAM。
4. 從實際部署metadata的storageSource／resolvedStorageSource固定generation，只下載來源archive到私人/tmp。相同URI共用一次讀取，不抓正式資料庫或玩家文件。
5. 不解壓／執行來源，於ZIP內核對60個應用來源／package lock／generated模型／identity helper檔與候選manifest SHA256；排除非執行用.gitignore。再確認實際打包的六個精煉const都是false。核對的是應用來源，不是整個雲端image／第三方dependency二進位hash。
6. 寫出去識別summary：8實例狀態／新舊revision／三個非敏感布林值／應用來源匹配數／六個打包關閉旗標／zip hash。私有source archive不能提交Git或貼對話，不保存其他明文env值，不列IAM其他人員。

全部通過才回B1_METADATA_AND_SOURCE_VERIFIED。任一讀取／來源／狀態／IAM差異為REVIEW_REQUIRED，按實際錯誤處理，不重送部署。這是已授權B1的必要唯讀postcheck，不需再次請求相同部署授權。

## 非本輪完成範圍

不做真實玩家交易、登入／收蛋／偷蛋的正式資產測試，不測Hosting、Rules、觀測器、個體移轉或精煉啟用。後續若需要遊戲實測，先由使用者指定核准scope，不任意選正式玩家。原準備與CLI結果file保持原樣，新增postcheck證據，不把allFunctionsVerified:false手改為true。

10項Python與Node包覆測試通過，覆蓋revision／時間／project／gate、實際ZIP來源比對、包裝prefix、hash差異、六個flag、危險路徑拒絕及invoker差異。本次工具尚未由使用者跑到正式API結果，不冒稱已驗證8/8。
