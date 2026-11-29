# 玩家 V2 相容性、備份時效與回復條件審查

> 最新正式讀回：兩項審查的實際證據已取得。玩家前端不相容缺口確認：21檔有9個404、3個舊版；不能移轉。備份metadata核對成功，同scope13個投影欄位相同，但仍有14時45分時差及非完整farm限制。詳見[實際缺口與前端更新範圍](player-compat-publication-review.md)。下方『尚待Cloud Shell』為讀回前狀態，不代表要重跑已完成的唯讀檢查。

2026-11-29（台灣）。本輪僅隔離驗證／唯讀核對準備，**不部署、不備份／匯入、不移轉、不啟用精煉**。結論分層：候選V2操作與回復guard通過隔離驗證；正式玩家網站版本、現有快取及指定農場備份差異仍需真實唯讀回報，不能先給移轉GO。

## 已確認的指定農場

使用者在台灣21:26:32回傳修正Profile後的真實dry-run：雙手斧1、獵弓1，近戰／遠程分別裝備這兩把，總量2、allocation2、issues空。scopeHash `7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e`；planHash `b83ac3c6f155581a81a4fea2a47f179a0a2aa92f343dd00c42175c43b886871d`。原錯誤scope沒有對應profile；新的scope已重新驗證歸屬。真正ID只存Cloud Shell私人檔。

這是讀取當下的V1來源，不是移轉後驗收。新計畫24小時到期，正式stage會比對最新武器來源fingerprint；過期或武器變動需重做審查。金幣與非武器進度不能用舊快照覆蓋。

## V2 玩家流程與相依性

應用固定 `19002b89d2a5bfe6874ffc8b3a95f62253a9b837`，相關runtime與B1已部署來源一致；GitHub Pages是否實際供應此版須另查。B3只更新homebasedb營運中心，與玩家`duncanyen.github.io/kids-checkin/`不同。

| 路徑／函式 | 行為與必要條件 |
|---|---|
| `js/farm/entry.js` → `main.js` | 原遊戲入口載入WarehouseScene與ShopScene；不能只新增一個未被引用的檔案 |
| `WarehouseScene.js` → `usesWeaponInstances`／`openWeaponInstances` | farm schema2便改用個體UI，不以新精煉開關阻擋既有V2倉庫 |
| `ShopScene.js` sell分支 | V2武器出售轉個體清單；商品售價不改 |
| `weapon-instance-ui.js` | 每把卡片獨立Instance ID，顯示+0、裝備狀態；裝備帶instanceId／ownerRevision／currentlyEquipped，出售帶quantity1／instanceIds／revision |
| `weapon-instance-client.js` | 透過可信任farmCommand／mutateOperations；不直接寫武器資產 |
| `weapon-refinement-ui.js`／`refinement-client.js` | details及capabilities可讀；開關false不顯示精煉／解除入口；原裝備／出售仍可操作 |
| `weapon-repository.cjs` owner／prepareChange | 驗證owner、schema、世代、投影、revision；已裝備或系統木棒不可出售；新功能准入false仍允許既有V2正常writer |
| `safety-runtime.js`／`safe-update.js`／`transaction-journal.js`／`tab-coordinator.js` | 原交易查回、跨分頁協調、版本標記與安全更新；不以清除玩家儲存或刪未完成交易處理更新 |
| `farm-daily-sw.js`／`public-art-worker.js` | worker及美術快取另檢；公開檔案更新不保證已開舊分頁或安裝PWA已更新 |

舊前端只有種類／數量、缺Instance ID與revision時，後端可能拒絕裝備／出售。這是資產保護，不可移除guard來讓舊前端繼續含糊操作。因此正式21個關鍵檔需先讀回；有差異只能標尚未驗證，不能自行推main／部署玩家前端。檔案相符亦不等同已安裝PWA、舊分頁或iPhone實機全部驗收。

## 本輪隔離驗證

只調整測試fixture，新增 `WEAPON_INSTANCE_ADMISSION_CLOSED=1`，讓既有真實Phaser遊戲入口在新武器准入false時，使用合成V2資料。精煉／解除／材料／release-control及戰鬥加成准入均關閉。原有private身份與farm後端屬既有遊戲服務，測試中維持可用。

```bash
# 先啟動工作目錄靜態server http://127.0.0.1:8032
WEAPON_INSTANCE_TESTS=1 WEAPON_INSTANCE_ADMISSION_CLOSED=1 \
  node tests/farm-private-backend-browser.cjs
node --test tests/migration-rollback-preflight.test.cjs
python3 tests/v2-client-backup-review-tests.py
```

已通過：實際倉庫／商店入口，三把同種+0獨立顯示、指定個體裝備、連點只一次、回應逾時重載查原交易不重做、買兩把／賣一把、320×568與390×844、無水平溢出／console錯誤。截圖為合成Alice農場，不是正式指定玩家：[320px](evidence/v2-backup-review-2026-11-29/warehouse-320.png)、[390px](evidence/v2-backup-review-2026-11-29/warehouse-390.png)。

5項新回復測試通過：合成相同類型的雙手斧1＋獵弓1移轉／驗證，revision0回復保留移轉後金幣／雞蛋，准入false下真正換裝仍可用且revision變1後禁止回復，戰鬥中禁止回復，新輸入協定啟用後禁止回復。前兩次新fixture少帶item／currentlyEquipped，原guard正確拒絕；補齊真正UI會送的必要欄位後通過，未改runtime或放寬guard。

7項唯讀工具測試通過：固定公開檔SHA、舊版／網路異常拒絕驗證、舊備份相符也不准整份覆蓋、有差異欄位顯示、時間差精確、雲端只允許既有operation／物件metadata及隔離farm GET、scope路徑檢查。這些不是新的真實Emulator執行；原真實Firestore proof仍須符合來源。

## 備份時效與可用範圍

已知成功PITR snapshot為 `2026-11-28T22:41:00Z`（台灣11/29 06:41），匯出143,239文件成功，隔離`gugu-rf-restore-476832900272`已有成功匯入。與這次dry-run相差 **53,132.153856秒＝14時45分32秒**。

舊備份證明該時點可匯出／還原，不含其後遊玩；不能直接拿來還原目前整份farm，更不能把所有正式資料回到那個時間。先前隔離27個V1農場通過基準不等於指定scope最新資產完全相同。

新增 `scripts/review-v2-client-backup-readonly.py`：

- 21個公開玩家關鍵檔與固定候選逐檔SHA比較，無登入、無cache清除／發布。這不是全相依圖或實機交易測試；不同SHA可能是別的版本，先審閱，不武斷判它一定損壞。
- GET既有成功export/import operation及備份overall_export_metadata物件metadata，核對作業身分、成功、URI、快照時間、非空物件；不下載整份143,239文件備份。
- 使用修正scope的私人快照，只讀隔離還原庫中同一farm的武器／裝備／金幣／材料／schema投影，比較上次正式dry-run投影，報changedFields。只額外讀1個隔離文件，正式玩家文件0讀；資料庫copy必須保持無其他測試寫入，這次工具不獨立證明copy全庫自匯入後未改動。
- 不發動新export/import、不改bucket IAM、不寫正式文件、不建立新migration approval、不更改功能開關。Token只存記憶體，公開檔請求不攜Token、所有GET禁轉址。權限不足／404或其他差異以未驗證列出，不自行修權限或重建備份。
- 匯出的是`public-client.json`／`backup-review.json`／`summary.json`及隔離比較私人投影，限新私人目錄，不覆寫既有證據。輸出狀態一律保留PRE_MIGRATION_REVIEW_REQUIRED，不自動宣布GO。

使用者原review位於`$HOME/nexus-profile-review.AQl2NU/result/review`。唯讀工具預計21次公開GET＋3個雲端metadata GET＋1個隔離document GET；不產生Functions呼叫／trigger寫入。價格依實際區域帳單，主要新增為1個隔離Firestore文件讀取及少量metadata／網路，不虛構總費用。

若舊備份與目前投影有差異：這可能是正常遊玩，不是資產遺失；舊快照不得覆蓋。若相同：仍只代表這些欄位，不能認定整份farm／原子交易歷史一致。新scope備份或較新PITR計畫需另行審閱／取得正式備份授權，本輪不執行。

## 安全回復與向前修復

`migrations/weapon-instances.cjs.rollback` 的實際限制：owner歸屬正確、無活動戰鬥、combatInputProtocol未啟用1、revision=0、目前武器fingerprint等於journal來源，否則拒絕。journal保留原必要schema／裝備來源，rollback只移除／還原必要欄位、合併當下farm，保留後續金幣、雞蛋、任務等非武器進度。allocation、owner與journal保留稽核（標rolled-back），不刪除歷史資產資料。

建議授權順序：

1. 先取得這次公開檔與既有備份／指定隔離farm的唯讀結果，確認前端與來源；目前移轉仍未核准。
2. 依結果處理玩家前端部署缺口及scope備份時效，所需正式操作另取明確授權。把最新scope備份、既有PITR、journal各自能保護的範圍寫清楚。
3. 新dry-run／計畫／fingerprint及備份條件審閱完成，再單獨核准測試scope migrate；功能保持關閉。
4. 移轉後先執行純verify與被動讀取檢查，確認數量／裝備／+0／非武器欄位。如果此時發現異常且仍符合revision0等guard，可另核准原子rollback。
5. **一旦開始換裝／買賣等V2交易，簡單rollback就可能不再允許。** 操作驗收前先確認走向前修復；不能完成買賣後才假設還能直接退回V1。保留收據與journal，資產異常用對帳與安全補償，不重播來源或整庫還原。

緊急停止新精煉／解除不刪既有能力與資產，不等同回復schema。統計開關不因本輪核對而改變。
