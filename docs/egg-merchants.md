# 每日收蛋商人（開發版，未發布）

五位商人共用同一套暖色木牌、羊皮紙、金幣與寶箱圖示。接單、交付、獎勵及笑話不使用瀏覽器 alert／confirm。手機短畫面可在木框內捲動，操作按鈕固定在下方；鍵盤支援 Tab、Escape，關閉後還原原場景輸入。

## 規則

- 自家農場持有三種以上活雞才出現，室內、室外均計入；病雞仍計入，逾期死亡不計入。拜訪場景不掛商人。
- 每日台灣時間 06:00 換日。全服五位商人依序輪替：小松、小刺、小寶、小兔、小乖。輪替錨點：2026-12-11 台灣 06:00 為小松。
- 首次符合資格的當日查看，保存三種持有雞種的訂單，每種三顆；接單前庫存不可交付；只計入接受委託後自家收取或成功偷得的蛋。刷新、增購雞種不會重抽。
- 收購總額 = 三種蛋各自商店蛋價 × 各三顆 × 三倍。開單時鎖定價格與獎勵設定，後續營運調整不改動當日舊訂單。
- 接受後或完成後，即使賣雞低於三種類型，當日商人仍存在。尚未接受的訂單須重新符合三種類型才可接單。
- 接受 → 一次繳交九顆蛋 → 扣蛋、金幣入帳、建立商人寶箱與完成訂單在同一 Firestore 交易完成。任務有效蛋數與原收蛋／偷蛋交易一起更新；重送不重複累計。扣蛋時先消耗舊／非任務庫存，再消耗有效蛋；若消耗有效蛋，可交數量同步下降。禮包或寶箱取得的蛋不增加有效蛋數。蛋不足、戰鬥未結算、頁面失效、過期均不扣蛋。
- 同日新請求或原請求重送，都不會重複扣蛋、發錢或發箱；與原有交易復原收據整合。
- 完成後前三次有效點選顯示明天請早；第四次起詢問是否要聽笑話。已開啟視窗時連點不計數；計數保留於當前分頁 sessionStorage，不寫後台。對話及五則笑話採用已確認原文。
- 不補發歷史訂單，不掃全服每日重置，不自動增加准入名單，不改怪物或圖鑑卡機率。

## 營運中心

「遊戲數值」內新增「每日收蛋商人 · 獨立寶箱設定」。沿用正式 Admin 身分驗證、多因素驗證、revision 比對、請求去重及操作稽核。

可設定新訂單開關、每次完成發放 0–5 個商人寶箱、單箱金幣範圍及固定物品。商人寶箱不附加怪物寶箱的圖鑑卡或精煉石快照；物品交付仍檢查原有雞舍／倉庫容量。暫停只停止新開單，不撤銷已開出的訂單。

**尚未設定時預設關閉，寶箱數量為 0。** 開發截圖中的兩個寶箱、100–200 箱內金幣是測試資料，沒有寫入正式設定。正式上線前須選定並透過營運中心儲存實際獎勵。

## 資料及呼叫

- 訂單：`ops_farm_merchant_orders/{雜湊農場身分}/days/{台灣營業日}`，含來源蛋價、獎勵快照、接受／完成時間。
- 設定：`ops_game_config/merchant-orders`。
- 原農場僅新增 `merchantOrderDay`、`merchantOrderStatus`、`merchantOrderEligibleEggs` 呈現投影，交付時更新既有蛋庫存、coins、chestCount。
- 寶箱沿用既有 `ops_farm_chests/.../boxes`，來源為 `merchant-order`，不加入怪物清單。
- 一次場景／營業日取得並快取訂單；接受與交付各一次操作。完成對話、笑話、動畫和 Phaser frame loop 不發網路請求。重進場或交易復原可重新讀取以核對另一裝置進度。
- 只使用既有 myFarmData 監聽，不新增 Firestore 監聽。場景離開清除事件、計時器及精靈。

## 驗證

```bash
node scripts/prepare-game-admin.cjs
node --test game-admin/tests/management.test.cjs game-admin/tests/farm-transactions.test.cjs game-admin/tests/merchant-orders.test.cjs
node tests/merchant-ui-browser.cjs
```

第一組 47 項測試涵蓋既有交易回歸、Admin 權限、換日、獎勵快照、併發重送、失敗回復、開箱及異常資產。瀏覽器使用實際 Phaser 與商人模組、模擬 API，核對 390／320 寬度、五位角色、動作幀、固定位置、笑話無後台寫入、場景清理與 Admin 表單提交內容。畫面採用測試農場，不表示正式玩家資料。

也可對已核對的現行後端來源進行增量隔離驗證：

```bash
node scripts/stage-merchant-validation.cjs <verified-current-functions> <new-local-directory>
MERCHANT_FUNCTIONS=<new-local-directory> node --test game-admin/tests/merchant-orders.test.cjs
FIRESTORE_EMULATOR_HOST=127.0.0.1:8089 MERCHANT_FUNCTIONS=<new-local-directory> node game-admin/tests/merchant-emulator.integration.cjs
```

Emulator 測試只允許本機 127.0.0.1，固定 demo 專案。真實 Firestore 交易測試五筆同時交付、原收據重送、重複開箱及過期拒絕。模擬資料庫的儲存失敗注入用於原子回復測試；不將其當成正式網路延遲或成本測量。

## 發布與暫停準備

本次沒有部署、main 推送或正式資料變更。正式後端及營運中心存在來源增量發布，**不可直接部署此 repo 的完整舊後端或整包舊 Admin 網站**。

- `scripts/lib/merchant-source-patch.cjs` 提供精確單一錨點的 FarmTransaction、Management 及 Admin 畫面增量變更；來源不符合即停止，保留其他已部署的戰鬥、圖鑑卡、遊玩時間與報表功能。
- 後端增加 `merchant-orders.cjs` 與純模型 `game/merchant-core.js`，僅修改 FarmTransaction／Admin 所需來源。實際地區與 Functions 以發布前現況為準，不在本次自行清除或恢復新加坡端點。
- 確認正式 Rules 的既有 ops_ 命名空間拒絕客戶端存取也涵蓋新訂單。片段規則已補上新路徑，但片段不是完整 Rules，不可直接部署。現有 broad allow 不能靠另加 deny 覆蓋。
- 後端相容驗證 → 增量發布 Admin → 發布玩家檔案與新版 client-release／素材快取版本 → 設定商人獎勵 → 少量農場驗收。任一來源或版本變動都重新核對，不覆蓋正式現況。
- 暫停新訂單：營運中心關閉新訂單；已接單仍可完成。若需回退 UI，先保存實際發布前的來源與 Hosting／Pages 版本；保留已提交訂單、箱子與收據，不反向自動扣款／回收獎勵。絕不回復玩家舊農場快照覆蓋後續操作。

## 預覽

- [接單](merchant-previews/merchant-offer.png)
- [繳交](merchant-previews/merchant-deliver.png)
- [獎勵](merchant-previews/merchant-reward.png)
- [笑話](merchant-previews/merchant-joke.png)
- [農場位置](merchant-previews/merchant-farm.png)

## 接單後取得規則的本次驗證

47 項單元／回歸測試通過（含 19 項商人測試），覆蓋舊庫存與接單前收蛋拒絕、自家收蛋＋偷蛋混合、按實際蛋種累計、消耗舊庫存優先、消耗有效蛋後減少進度、寶箱蛋不能補回進度、原收蛋交易失敗原子回復、重送不重算、偽造前台進度無效。瀏覽器驗證 320／390 寬度與有效進度顯示；來源增量套用與本地 FarmTransaction 實作一致。

僅在當日已接單且有符合來源的雞蛋增加，或雞蛋扣除時讀取私人訂單；需要變更有效蛋數才寫入，與原交易原子提交。一般聊天、動畫、無關交易不增加任務帳本讀寫。不新增監聽器；前台使用既有農場監聽的進度投影，後端交付仍以私人訂單驗證。

本次發布準備已重新執行新版 Firestore Emulator 測試：舊庫存交付被拒絕，接單後收蛋可累計，重送收蛋不重算，五筆同時交付只結算一份；重複開箱及過期交付不重複發獎。測得 9 筆交易呼叫、14 次 callback（5 次 SDK 重試）。

## 已授權的發布工具

`scripts/release-egg-merchants.py` 使用 Cloud Shell 現有 gcloud OAuth，分為 `--prepare`、`--execute-approved`、`--postcheck`。每次帶固定的 `--source-commit`；工具、來源、計畫與玩家檔案皆有雜湊綁定。

1. 準備階段讀取台灣 `gameOpsFarmTransaction`、`gameOpsAdmin` 的現行來源與設定，對下載來源精確增量套用；以記憶體資料庫執行 19 項商人契約測試。營運中心也只增量修改商人設定與快取參照。
2. 驗證現行設定、IAM、Rules、正式 main 與其他 Functions 未變動後，各送出一次來源更新，僅使用 `buildConfig.source` 遮罩；保留新加坡 Functions。
3. 確認後端後發布營運中心，再從固定正式 base 建立僅包含 14 個玩家檔案的發布 commit，非強制推送 main。
4. 唯讀核對兩個 Functions、Hosting 全檔清單、GitHub Pages 的 14 個檔案及控制設定。中斷或結果不明時只執行原目錄 `--postcheck`，不自動重送或回復。

六項發布工具離線測試驗證來源增量範圍、保留其他模組、未知來源即停止、重複模組停止、玩家檔案雜湊及 Hosting 局部更新。正式來源與帳號權限須由工具在 Cloud Shell 核對；目前開發工作區沒有 gcloud 登入，尚未送出正式部署。

**部署工具不寫入商人開關或獎勵設定。** 若正式設定不存在，發布後新訂單仍關閉。完成後由營運中心「遊戲數值 → 每日收蛋商人 → 編輯商人與寶箱」設定實際寶箱數量、內容，再開放新訂單；預覽的兩箱只是測試資料。
