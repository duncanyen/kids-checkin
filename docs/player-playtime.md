# 玩家遊玩時間：待發布實作

已完成程式、Emulator／Rules 測試及固定來源的發布工具；工具須在已有 Google Cloud 登入的 Cloud Shell 執行。目前未部署 Functions／Hosting／Pages，未存取或寫入正式資料。主程式分支基準為 main `663ed7a62569fcd611f8ab16dc9db08fd56c3bf9`；已存在但未發布的水豚功能不包含在本分支，也不應整支互相覆蓋。

## 定義與使用方式

- 載入遮罩實際關閉後建立一次工作階段，初始登入載入時間不計。
- 頁面可見為前景時間；在前景且距最近點擊、拖曳、觸控、鍵盤或滾動未滿 180 秒為有效時間。動畫、自動產蛋與場景是否切換都不是活動依據。
- 切背景或 pagehide 時暫停、嘗試回報；回到前景但沒有新操作，維持閒置。背景不定時送網路請求。
- 前景每 60 秒回報；狀態變更、重新連線可能額外回報。以 capture 監聽輸入，避免 Phaser 或彈窗停止冒泡而漏記。正常輸入只更新本機記憶體，不發 RPC；不在 Phaser update 中送請求。
- 同一 Profile ID 的所有裝置與所有群組，以伺服器錨定後的區間聯集合計；同農場也用聯集。不同玩家永不合併。農場明細與個人跨群組總數分開，後者不能將各列直接相加。
- 台灣時間午夜切日，跨日回報分拆計入；日報只使用已確認區間。
- 超過 150 秒未回報，查詢時顯示離線。這是 presence 推估，不把這 150 秒加到時數，也沒有真正的登出時間。
- 關頁面的最後一段可能遺失。每分鐘正常回報時通常小於一分鐘；斷網、背景系統暫停時可能更多。不猜測或補算未確認時間。
- 每次最多接納伺服器最近 90 秒的區間；更早資料不補記。單包最多 64 段，同時最多 16 個近期裝置、每個 Profile 每分鐘最多 90 筆新回報，超限只影響分析。
- 目前尚無歷史資料，發布後才開始收集。這是客戶端活動分析，不是防作弊或可靠考勤證明，不用來發獎或排名。

營運中心新增「玩家遊玩時間」，可用群組／accountId／台灣日期範圍查詢。每頁 20 個農場、一次最多 31 天，支援本頁遞增／遞減排序、最近進場／回報／有效活動、有效與前景時數、個人跨群組去重總時間、每日及各次工作階段明細。工作階段明細可向前／後翻頁。個別工作階段時數可能重疊，權威營運合計使用日報聯集。

## 架構與資料

```
村落載入完成 → 本機活動時鐘
  → 60 秒／前背景切換 → gameOpsAnnouncements(playtimeHeartbeat)
  → 現有私有登入、Auth 停用、成員與封鎖檢查
  → 同一交易合併 Profile 與農場的時間區間

營運中心 → gameOpsAdmin(playtimeReport / playtimeSessions)
  → 現行 Admin Auth claims 檢查 → 有界查詢
```

既有 `gameOpsAnnouncements` 的專用 `playtimeHeartbeat` 路由 與農場經濟交易完全分開。使用現有 Firebase Auth 連線，回報序號確保重送冪等，晚到與亂序不重複累計。送出失敗不進交易日誌、不顯示對話框、不阻擋攻擊或導航。

僅寫以下集合，沒有玩家資產、戰鬥、任務、排行榜或精煉控制寫入：

- `ops_playtime_players/{profileHash}`：近期裝置 presence 與回報頻率限制。
- `ops_playtime_players/{profileHash}/days/{taipeiDay}`：跨群組全裝置區間聯集。
- `ops_playtime_farms/{scopeHash}`：Profile／群組／帳號與最近進場／回報資料。
- `ops_playtime_farms/{scopeHash}/days/{taipeiDay}`：該農場聯集。
- `ops_playtime_farms/{scopeHash}/sessions/{uuid}`：每次工作的累計與最後確認資訊。

前端不直接讀寫這些集合。Rules fragment 已加明確 deny；正式上線仍須唯讀核對現行 Rules，特別是廣泛 allow，因為 deny 不能覆蓋另一條匹配的 allow。

報告查詢無需新增複合排序索引；資料列表使用 groupId／accountId 等值篩選及預設文件排序、工作階段只按 startedAt 排序。應在 Emulator／測試區確認現行索引設定；若單欄索引已被豁免，需另行規劃，不自動建立。

## 頻率與成本

不是每次點擊都寫資料。一名玩家一小時持續前景開啟約 60 筆正常心跳，另有初始及狀態轉換。

按現有私有登入程式靜態計數、正常無重試的單日心跳約 10 次文件讀取、5 次文件寫入，外加一次 Auth 使用者查核；跨日最多增加兩個日報文件的讀寫。這不是正式帳單量測，交易重試會增加讀取。依此推估約 600 reads／300 writes／玩家前景小時。日報聯集避免跨裝置多算時間，但多開裝置仍會產生各自回報成本。

管理查詢每頁 20 農場：預設 7 天最多約 321 文件讀取（若 20 個不同 Profile）；31 天最多約 1281，另有管理權限及限流成本。沒有自動輪詢或整庫掃描。正式擴大上線前應依實際並行人數與費率檢查預算。

沒有自動刪除、TTL、匯出或 IAM 變更。保留期限及玩家隱私告知應在發布前決定；可考慮工作階段 30 天、日報 90 天，但本次未實施刪除政策。

## 驗證與限制

- 本機後端／HTTP Callable／前端與相關進場回歸測試已通過：跨裝置／跨群組／不同 Profile、台灣午夜、閒置、背景、過期窗口、重送、亂序、偽造未來、撤銷資格及 Admin 權限。
- 真實 Chromium + 實際 Phaser：載入完成才發一次初始化、滑鼠活動不逐次發 API、60 秒後確認時數寫入，沒有頁面錯誤。
- 真實 Chromium + Admin 服務：查詢、工作階段／日明細、空查詢、320／390 寬度無整頁水平溢出。
- 單元測試使用 MemoryDB；另外完成真正的 Firebase Emulator 整合測試。其後改由 Google Cloud SDK 官方套件取得 Firestore Emulator 1.23.0 並驗證 SHA-256，已完成真正的跨裝置併發交易、重送去重、台灣午夜與現行 Rules 禁止讀寫測試。仍未進行正式負載測試。
- 網路延遲與分頁排程使時間屬分析近似值，不是逐毫秒的使用者存在證明。

重現：

```bash
node scripts/prepare-game-admin.cjs
node --test game-admin/tests/playtime.test.cjs game-admin/tests/admin-app-check.test.cjs game-admin/tests/service.test.cjs tests/farm-playtime.test.mjs tests/farm-entry-encounter.test.mjs tests/farm-scene-cleanup.test.mjs
# 另開本機 HTTP server 後：
FARM_BASE_URL=http://127.0.0.1:8062 PLAYTIME_TESTS=1 node tests/farm-private-backend-browser.cjs
FARM_BASE_URL=http://127.0.0.1:8062 node game-admin/tests/playtime.browser.cjs
```

## 待發布與回退

不得直接用 main 中較舊的整份後端或 Admin Hosting 取代現行正式來源。正式發布前需從線上保存完整來源、環境、IAM、Hosting 版本與玩家 main，將此功能的最小變更套用到當時基準，尤其保留已上線的精煉、圖鑑與怪物功能。

預期範圍為兩區既有 gameOpsAnnouncements 與 gameOpsAdmin 共四個 Functions 的來源增補、營運中心與指定玩家檔案。沿用既有私有登入、HTTP 服務與 IAM，無新服務或權限變更。

順序：Emulator／Rules 驗證通過 → 固定正式基準與有界發布方案 → 部署後端並唯讀確認 → 發布 Admin 與玩家前端 → 用測試帳號驗收兩裝置同時遊玩、背景／恢復與跨日。正式核准與部署另行進行。

回退先停用玩家時間回報的前端接線，再回到保存的 Admin 前端與受影響來源。不要刪除分析資料，不碰資產與任何玩家功能旗標。若只分析服務故障，遊戲可繼續操作，無需回退戰鬥或經濟資料。


## 本次正式發布工具

`scripts/release-player-playtime.py` 使用固定候選 `08be327a4d4c6301775980bf12f45a50a79864a5` 與 main 基準 `663ed7a62569fcd611f8ab16dc9db08fd56c3bf9`。順序為兩區 4 個既有 Functions → 4 檔有界 Admin Hosting 增補 → 7 檔玩家前端。只將 service.cjs 的三個入口接線與新的 playtime.cjs 加入線上來源 ZIP，不用整份舊 repository 覆蓋線上後端。Admin 依經審查的唯一接線位置增補，其他內容及 Hosting 設定保留。

準備與執行均核對來源、設定、IAM、Rules、玩家 main、其他 Functions 與 Hosting，保留私人來源／設定／回復基準。每次提交先留存 attempt，沒有自動重送、回退或刪除。中斷後使用原目錄 `--postcheck`，不重跑發布腳本。實際發布成功須以 Cloud Shell 的 `PLAYTIME_RELEASE_VERIFIED` 與正式人工驗收確認。

Emulator 套件來源為 Google Cloud SDK 594.0.1 官方 component：Firestore Emulator 1.23.0，壓縮包 SHA-256 `f92f5fc07cc2d7e1f1e11045ee2b3908d3401c45aaed2ea6bd50b0a9898b6f3b`。測試使用 localhost:8186 與 `demo-nexus-playtime`，既有 Rules SHA-256 `7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b`。三項真實 Emulator 整合測試通過，不需部署或更改 Rules。

測試重現需 Java 25 執行該版官方 Emulator、Firebase Admin、firebase@11.10.0、@firebase/rules-unit-testing@4.0.1；依賴可置於使用者的獨立測試目錄，再以 NODE_PATH 指向該目錄執行：

```bash
FIRESTORE_EMULATOR_HOST=127.0.0.1:8186 node --test game-admin/tests/playtime.emulator.cjs
python3 scripts/test-release-player-playtime.py
```


## 2026-12-08 發布準備工具修正

初版 `ba0b21d` 在準備函式讀取設定時，因遺漏全域 `PROJECT='homebasedb'` 而發生 NameError，發生位置在產生部署計畫及任何雲端提交之前。已補上固定專案定義、所有發布／內嵌 Hosting 來源的全域名稱檢查、完整 prepare 流程的隔離測試，並讓 NameError 顯示缺少名稱與函式位置，不列出憑證。

`review-playtime-prepare-failure.py` 只驗證原目錄的初版工具雜湊、固定輔助工具雜湊、沒有計畫／提交標記且結果目錄只存在準備輔助工具。只有證據全部符合，才可在新私人目錄重新準備。若曾有提交紀錄或資料不符，停止，不重送。原作業目錄保留，不改寫原工具、計畫或雜湊。


### 準備證據檢查的 Python 快取修正

CPython 在 importlib 載入 metadata-helper.py 時，會自動建立 `result/__pycache__/metadata-helper.cpython-312.pyc` 等版本快取。初版恢復檢查只允許 metadata-helper.py，會因此誤擋。恢復檢查現僅另允許這個快取目錄中、符合指定輔助工具名稱的普通 pyc 檔，不執行或載入快取，也不刪除任何檔案；其他內容、計畫及提交紀錄仍阻擋並列出名稱。回歸測試已用實際 py_compile 產生快取重現，並驗證計畫、提交標記、未知快取及非快取證據仍拒絕續行。
