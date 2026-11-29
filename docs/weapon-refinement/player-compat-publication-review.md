# 玩家前端相容更新：正式缺口與可審閱範圍

2026-11-29（台灣）。兩項審查已取得使用者Cloud Shell實際回報。**現在不能移轉：先解決玩家前端缺口。** 本輪僅記錄證據／建立本機更新計畫，未授權或執行玩家網站發布、main合併、正式備份、移轉或開關啟用。

## 正式玩家網站的確切缺口

21個關鍵檔中9個相符、9個HTTP404、3個內容不同。這不是「精煉未啟用所以看不到入口」，也不僅是瀏覽器舊快取；Cloud Shell直接讀公開URL就得到缺檔。

| 分類 | 路徑 | 影響 |
|---|---|---|
| 404 | weapon-instance-client.js／weapon-instance-ui.js | 無獨立武器清單與Instance ID／revision操作路徑 |
| 404 | refinement-client.js／weapon-refinement-ui.js | V2武器詳細與capabilities相依模組缺少；即使精煉不開放仍不可假設可省略其import |
| 404 | safety-runtime.js／safe-update.js／transaction-journal.js／tab-coordinator.js／client-release.js | 新版交易恢復、更新與跨分頁保護未在此站提供 |
| 舊版 | WarehouseScene.js／ShopScene.js／backend-client.js | 既有入口未對應新版個體與安全交易流程 |

已唯讀 `git fetch origin main`，目前main仍為`0233ffd632d82ac0cede326d508718ea3cdbe734`。三個舊版檔案的SHA與這個base逐位元相符。這是三檔與ref的比對，不冒稱已對整站所有檔案做完整發版來源證明。

因此不能把指定農場先搬成V2再期待舊UI能裝備／出售；後端會要求精確個體與revision，拒絕含糊舊請求是正確資產保護。也不能只用「main.js相同」判斷整個模組圖已上線。

## 備份審查的實際結論

既有export、import、備份metadata核對成功；隔離還原庫的同scope13個選定欄位，與台灣21:26:32那次dry-run相同，changedFields=[]。本次正式玩家文件0讀、隔離farm1讀，無寫入／移轉。

這解除「舊備份metadata未核對／選定武器與餘額是否不同」的疑問，不解除備份時效限制：PITR比dry-run早14時45分32秒，完整farm未比較，dry-run後的遊玩也未納入。不能整份覆蓋正式farm，更不能回灌全庫。

正式移轉前要審閱新鮮scope證據與保護範圍；如需新增備份要另取核准。移轉本身的journal在stage原子讀最新來源並核對fingerprint，僅revision0／無新武器操作／無戰鬥／未升級inputProtocol時可另核准安全rollback；換裝後也會改revision，之後應對帳向前修復。既有備份不是自動同意回復。

## 為何更新範圍不是12個檔案

已用固定base `0233ffd…` 與已隔離驗證候選 `19002b89d2a5bfe6874ffc8b3a95f62253a9b837` 建立本機完整前端差異範圍：**38檔＝34個js/farm模組、2個CSS、2個素材／cache manifest檔；15新增、23修改。**

包含9個直接404以外的safety-ui、refinement-material、verified-input相關模組；樣式為farm-chest.css／farm-daily.css，素材為refinement_stone.png與cache-manifest。共享戰鬥／運動／輸入模組在候選依賴鏈內，不能只補9個檔卻遺漏相依，或只替換3個入口形成混版。

這是固定候選相對base的完整一致前端差異，不宣稱38檔每一檔在語意上都絕對必要。若希望更小範圍，需另開相容分支、隔離戰鬥安全依賴並重新驗證，不應手刪候選模組。這批不改怪物HP、武器原始能力或攻速設定檔；共享協定／運動計算仍需在發版審查中明示，不用「只加精煉UI」掩蓋其影響。

不包含Functions、Rules、營運中心、玩家資料、正式設定／Auth/IAM；不合併整條含後端、工具及文件的發布分支。`weaponInstanceEnabled`前端常數仍false；V1原有流程維持，V2按schema讀個體，精煉／解除由後端capabilities關閉。不發布精煉參數，不增加白名單。

## 已準備的產物及驗證

`python3 scripts/build-player-compat-review.py --output <新的本機目錄>` 只讀固定Git物件，輸出38檔candidate-files、逐檔before／after SHA、完整binary patch及manifest；**不apply、不checkout、不merge、不push、不部署**。目前工作區產物為`/tmp/nexus-player-compat-review-20261129`，不代表使用者Cloud Shell已存在同一路徑。

[38檔manifest](evidence/player-compat-gap-2026-11-29/player-patch-manifest.json)，patch SHA `c29565e252e56f99f8a2dcba1fd6bade4f53823bd31dc461de1b97f5d208ca53`。base若變動先重新審閱，不能套用寬鬆force或直接覆蓋main。

3項測試通過：固定38檔與三個正式舊hash／路徑範圍、base＋更新檔的本機literal import圖完整且關鍵新模組與CSS／素材齊備、不覆寫舊證據。import掃描是靜態字面值檢查，不能當作任意執行期載入完整證明。先前候選的實際Phaser倉庫／商店隔離測試（新准入false、同種獨立卡片／指定裝備／買兩賣一／逾時恢復／320與390px）已通過，本輪無runtime變更，不為manifest重跑整套。

## 下一個正式操作必須另行核准

先審閱這份38檔玩家相容更新範圍，準備針對GitHub Pages的獨立單次發布／來源備份／main與live漂移檢查；不要用Firebase Hosting的B3命令發玩家站。

核准後才可發布相容前端，保持所有新功能關閉且無移轉；發布後核對完整依賴與公開SHA、V1原遊戲回歸、登入／交易恢復與更新流程。舊分頁／安裝PWA可能保留舊執行中的模組，應確認指定測試裝置安全更新，不刪玩家儲存或待確認交易。

前端驗收通過後，再更新scope dry-run／新鮮備份保護證據，單獨核准一個農場移轉。若前端更新後還未移轉任何農場，可審閱回退到原base；已存在V2農場則不能直接回退到缺少個體模組的舊玩家站。

目前：**B1／B2／B3維持完成；玩家前端相容發布未授權、未執行；正式移轉及精煉仍關閉。**
