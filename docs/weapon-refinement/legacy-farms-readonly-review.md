# 其餘農場逐筆唯讀審查

本次只準備審查工具，不移轉或開放農場，不重做 B1／B2／B3 及原測試農場驗收。

## 輸入證據與範圍

使用者提供 2026-12-01 20:06:06（台灣）正式唯讀盤點：27 個農場，26 legacy／1 V2，未發現 staging／invalid。七種付費武器共 42 把；數量分布為狼牙棒 3、雙手斧 9、大鐵鎚 7、武士刀 2、短弓 3、獵弓 8、聖騎士弓 10。

這是使用者回傳結果，本工作區未登入正式 Google Cloud，未自行執行正式查詢。來源私人目錄為 `~/nexus-rollout-refresh.DrEVDT/result`。V2 農場被排除，不重新移轉、停用或重設其精煉能力。

## 工具與檢查

新增 `scripts/review-legacy-farms-readonly.cjs`，以有界投影、逐農場 `readOnly:true` Transaction 執行：

- 驗證盤點完整性、唯一農場路徑、總數及 24 小時時效；最多處理 50 個 legacy 農場。
- 依 accountId 查詢根 `users`，最多兩筆，必須得到唯一且未移除的真正 Profile。不能用管理員 Auth UID 代替；同帳號跨群組各自核對群組成員資格。
- 檢查 schema、武器數量與裝備、來源指紋、既存 owner／移轉 journal、allocations／states 殘留及未結算戰鬥。發現問題只記錄，不自動補正或隔離寫入。
- 與此次盤點數量／裝備不一致時要求重新審查。每個農場使用同一唯讀交易快照；各農場並非同一全服快照。
- 初次、每農場及結束時核對現行發布版本／revision、五項旗標和唯一原農場准入；途中變更則停止後續檢查。
- 固定既有 prepared runner／guard、模型及純 inspector 的 SHA-256，不呼叫移轉或精煉 API，不建立報價／授權檔案。

投影不含金幣、精煉石餘額、獎勵金額、密碼、電子郵件或聊天內容。個別結果及所選欄位快照寫入新的本機私人目錄（目錄 0700、檔案 0600），不得上傳 Git。`snapshotSha256` 只代表所選欄位快照，**不是完整農場備份或隔離還原證明**。只分享 `summary.json` 摘要。

## 執行方式

將本工具及未修改的 `review-single-farm-paid-opening.cjs` 放在同一新私人目錄，使用原 prepared 的 Node 22 路徑執行：

```sh
node review-legacy-farms-readonly.cjs \
  --inventory-dir "$HOME/nexus-rollout-refresh.DrEVDT/result" \
  --prepared-dir "$HOME/nexus-single-farm-plan.pfBzTt/result" \
  --review-dir "$HOME/nexus-paid-opening-review.O4BG0B/result" \
  --output /新的私人目錄/result
```

過期盤點或依賴目錄缺失時停止；不可改檔繞過。沒有 apply／migrate 選項。每農場約六個 point read（含准入文件）、一個至多兩筆 Profile 查詢及兩個至多一筆殘留查詢，另有前後兩次准入讀取。26 農場約至多 262 個文件讀取位置／回傳文件，空查詢最低計費、索引讀取及重試另計；不是帳單實測，不宣稱投影減少文件計費。工具不部署或呼叫 Cloud Functions。

## 隔離驗證

```sh
node --test tests/legacy-farms-readonly.test.cjs
FIRESTORE_EMULATOR_HOST=127.0.0.1:8092 \
GOOGLE_CLOUD_PROJECT=demo-nexus-private-farm \
node --test --test-concurrency=1 tests/legacy-farms-readonly.emulator.cjs
```

結果：8 項單元測試通過；官方 Firestore Emulator 3 項整合測試通過，無跳過。涵蓋唯一／重複 Profile、跨群組、資料變更、非法裝備、殘留狀態、未結算戰鬥、准入變動、唯讀交易、欄位投影及前後資產不變。

Emulator 1.19.8 官方封存 SHA-256：`708013ee1eb1fc34fc1b33e8b562e7c276e95749685050f347af0002d96be9ef`，JAR SHA-256：`3aeacaf290bf13ad6e829f962858c141320a85d5d8badcb93847893a95b71510`。只在本機 demo 專案建立／清理測試資料。Admin SDK 測試不驗證 Security Rules；本輪沒有修改遊戲邏輯或 Rules，沒有重跑整個 Phase 1 回歸，也不將其標為本次通過。

## 後續關卡

全數乾跑通過僅表示可進入備份與移轉設計審查，不能直接執行移轉。仍需新鮮備份保護、各農場方案／指紋綁定、併發重驗、對帳及條件式回復／向前修復。

目前 release schema 1 使用共用旗標，原農場 refinement／combat／stoneSources 已開啟。因此直接追加白名單會同時開新精煉，不能宣稱只發精煉石。後續須另外審查分農場准入設計，或明確審核同步開放的範圍；本輪未改程式或正式發布設定。解除及統計維持關閉。完整歷史資源、Auth disabled 狀態、最新 runtime／Rules／索引／PWA／完整備份及隔離還原皆不是本工具驗收範圍。
