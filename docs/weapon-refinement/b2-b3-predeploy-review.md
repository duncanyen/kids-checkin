# B2 統計觸發器與 B3 營運中心：部署前審查

日期：2026-11-29，台灣時間。固定應用候選：`363621ced38e9ca704b16ee61ff2213866766510`。本次審查開始的發布分支 HEAD：`9a1b934`。

**結論：本機程式／權限／介面審查完成；B2、B3 尚不可直接部署。** 尚待正式 Hosting／服務 metadata、管理員細分權限與回復目標確認，以及統計錯誤處理及成本範圍確認。B1 四支 callable 雙區部署與使用者原有遊戲驗收已完成，維持有效，不要求重做。

## 最新：使用者回傳的 metadata 片段核對

2026-11-29 使用者提供 `/tmp/nexus-b2-b3.tbkekB/result/metadata.json` 的終端片段；從索引清單中段開始，沒有報告開頭的 functions/services。已保存[限定解析證據](evidence/b2-b3-review-2026-11-29/received-metadata-fragment.json)，包含原附件 SHA256、終端斷行恢復方式及缺失章節。沒有把此片段拼造成完整原報告，也沒有將其他 collection 的索引當作精煉索引。

- `ops_refinement_records` filterTokens CONTAINS／createdAt DESC：READY；`ops_refinement_farm_snapshots` date ASC／occurredAt ASC：READY；boxes.openedAt 的 COLLECTION_GROUP ASC：READY，原 COLLECTION 三種索引也都 READY。不需重建。
- 最新回傳 release：`sites/homebasedb/releases/1795634367295000`，DEPLOY，UTC 2026-11-25 19:19:27.295（台灣 11/26 03:19:27.295）。其 version `sites/homebasedb/versions/a1c8db8ea7bb3871` 為 FINALIZED，11 檔、versionBytes 30,954，檔案 metadata 完整。
- 11 檔含 9 個應用檔（index/login/app/config/management/report/runtime/styles）及兩個 Firebase init 保留檔，沒有 `/refinement.js`。組成符合原營運中心，但僅憑檔名不能宣稱 live 內容逐檔與舊 repo 相同。此 FINALIZED version 可列回復目標候選；未執行回復、clone 或額外 release，也未驗證操作者能執行回復。
- `hostingSite.http=404` 來自舊工具不完整的 `sites/homebasedb` site GET。已依本機 Firebase CLI 的 getSite 實作改為 `projects/homebasedb/sites/homebasedb`；不能據舊 404 判網站不存在。release/version/files 的已成功結果維持有效，不要求重部署或重建 site。新工具對 site 非 200 會明列缺口，不再只顯示統一的 claims／artifact 缺口。
- 舊工具的複合索引 list 回應包含其他 collection，因此報告過長並導致使用者貼回缺少開頭。新工具依完整 collection resource prefix 過濾；缺失的 functions/services 可用 `--input-report` **只讀既有本機 JSON** 摘要，零新增雲端查詢、零 Token 取得，不需再執行 18 個查詢。

本輪工具回歸 **7/7** 通過（原4＋新3），見[修正紀錄](evidence/b2-b3-review-2026-11-29/readonly-collector-followup.log)。先前4項證據保留。尚缺八支 observer 實際狀態、三項 API 狀態、site identity 的修正版查證、target 與指定管理員細分權限；統計錯誤及成本處置限制仍保留，不因 Hosting 有 FINALIZED version 改成部署 GO。

最少的下一步是請使用者以新工具 `--input-report /tmp/nexus-b2-b3.tbkekB/result/metadata.json` 貼回精簡摘要；目前不需再部署、重建索引或重做 Firestore 備份。此環境對 Hosting 公開 URL／discovery 的讀取遇到 proxy 403，沒有取得額外 CDN 內容，也沒有要求使用者擴大網路權限；不將失敗讀取冒稱內容驗證。

本次只新增審查文件、獨立測試及唯讀工具；未修改遊戲／Functions／Hosting runtime、Rules、索引、正式設定或玩家資料，未執行部署、移轉、補算、設定初始化或授予權限。所有新玩家功能維持既有關閉狀態。沒有在此工作區登入正式 GCP，以下正式狀態以先前使用者回傳證據為準；未知項目不補成 PASS。

已核對 `363621c..HEAD` 的 `game-admin/functions`、`game-admin/site`、`game-admin/firebase.json` 沒有差異；審查沒有另造不同的應用候選。[本輪摘要](evidence/b2-b3-review-2026-11-29/summary.json)。

## 1. B2 部署範圍與相依

八支新 observer 都在 `game-admin/functions/index.cjs`，`asia-east1`，Firestore `onDocumentWritten`、`retry:true`、每支 `maxInstances:3`。不應順便更新新加坡原有 `gameOpsFarmReportCapture`，也不包含公告版本觸發器、四支已完成 B1 callable、Rules 或玩家前端。

| 函式 | 來源文件路徑 | 寫入用途 |
|---|---|---|
| gameOpsRefinementReceipt | ops_refinement_transactions/{id} | 精煉／解除明細、每日分片、每日參與者 |
| gameOpsRefinementDailyStone | ops_daily_grants/{id} | 簽到／每日材料明細及分片 |
| gameOpsRefinementGiftStone | ops_redemptions/{id} | 禮包材料明細及分片 |
| gameOpsRefinementChestStone | ops_farm_chests/{owner}/boxes/{id} | 開箱明細及分片，含零精煉石開箱 |
| gameOpsRefinementEconomy | ops_farm_report_events/{id} | 觀測金幣增減明細及分片 |
| gameOpsRefinementBattle | ops_verified_farm_events/{id} | 成功擊退明細及分片 |
| gameOpsRefinementState | ops_weapon_owners/{owner}/states/{id} | ops_refinement_state_views 最新個體觀測 |
| gameOpsRefinementFarmSnapshot | groups/{groupId}/users/{accountId} | ops_refinement_farm_snapshots 每日最後資產觀測 |

共同明細／彙總目標為 `ops_refinement_records`、`ops_refinement_daily`、`ops_refinement_day_players`。沒有回寫上述玩家來源文件的迴圈。統計在原交易提交後非同步處理；統計失敗不撤回已提交的扣款或發獎，但不能因此宣稱沒有配額、費用或共享資源影響。

原 `gameOpsFarmReportCapture` 在新加坡，產出 `ops_farm_report_events`，再由台灣 Economy 處理。因此此既有報表鏈仍有跨區執行；本次不自行搬動原觸發器。Firestore 本體在台灣。

**六個精煉開關與發布主開關都不是統計停用開關。** 已用實際 export callback 接線＋MemoryDB 重現：開關全 false，普通金幣變動仍產生 farm snapshot；普通開箱即使精煉石為 0，仍新增一筆統計明細及每日分片。原有寶箱、打怪及報表活動可立即產生成本。未命中處理條件的寫入也會呼叫函式，雖然可不再讀寫統計文件。

部署 trigger 不會自動補統計歷史文件。`refinementReconcileStatistics` 等工具是另外的管理寫入操作，本次沒有執行或授權。每日快照彙整也是手動分批工作，沒有自動排程。

## 2. 正確性、重試及需要處理的風險

已驗證的防護：明細 sourceId 防重、同來源內容雜湊核對、彙總原子更新、群組隔離、售出 tombstone／舊 revision 忽略、分頁有界、補算重跑不重複加總。這是投影的冪等性，不代表平台只投遞一次。

| 項目 | 實際行為／影響 | 部署前處置 |
|---|---|---|
| 永久來源錯誤 | 既有投影來源內容改變時拋 failed-precondition；retry:true 可能持續投遞至平台重試期限。資料不被悄悄覆寫，但目前沒有專用隔離／重試次數上限邏輯 | 定義不可變來源契約、告警與永久錯誤隔離／處置策略；不能只把 maxInstances 當費用上限。若需改程式，另提修復，不在本次偷改候選 |
| hard delete | export wrapper 一律跳過 after 不存在事件；已觀測 state 真正刪除後，統計 view 不會標 deleted | 正常出售使用 soldAt 可正常處理。正式移轉／回復或維護若會硬刪 states，必須補處理或對帳重建，不能沿用此統計為完整數量依據 |
| 熱點 | 32 分片依 ownerId 固定分配，同一 owner 的大量事件落同一日分片 | 目前不宣稱已壓測高併發；先量測重試／分片衝突，再決定需否改分片策略 |
| 統計範圍 | 快照只含當天相關資產有變動的群組農場，非全部活躍 UID；武器 state 為彙整執行時觀測，非歷史日末 | 保留既有「觀測／非全服」提示，不冒充全服金幣分位數或精煉參與率 |
| 金幣口徑 | Economy 是已提交餘額差額，不能拆出同一交易內相抵的全額產出與消耗 | 僅稱觀測增減；完整經濟需沿帳本補充，不能推估不存在的營運數據 |
| 戰鬥耗時 | 可信任事件時間差含等候與網路，非單純有效攻擊操作時間 | 儀表板解讀須保留這個限制 |
| 留存與停用 | 尚無統計專用保留期限／快速停用開關；原玩家開關不會停止 observer | 發布計畫需有成本告警、停用特定 observer／事件路由的審核步驟；不能透過關閉玩家精煉假裝已停統計。停用期間的每日最後觀測也不能保證事後完整還原 |

本次新測試中「hard delete 留下 view」及「來源變更拒絕」是**成功重現限制**，不是缺口修復 PASS。沒有修改既有交易邏輯來掩蓋問題。

## 3. Firestore／Functions 成本與效能

以下為候選程式的文件操作數，排除來源原交易、Transaction 重試、索引項目計費、Eventarc/PubSub/Functions 時間、儲存及流量；不是正式帳單或官方台灣單價估算。

| 新增觀測動作 | 單次文件讀取 | 單次寫入 |
|---|---:|---:|
| 新精煉明細投影 | 3 | 2；該 owner 當日首筆再加 1 |
| 解除／材料／開箱／經濟／勝利明細投影 | 2 | 2 |
| 已處理明細重送 | 2；精煉為 3 | 0 |
| 新個體 view | 1 | 1 |
| 有關資產變動的 farm snapshot | 1 | 1 |
| snapshot 相同或較舊事件 | 1 | 0 |
| snapshot 資產完全未變、未開箱、非有效擊退 | 處理器可為 0 | 0；仍有觸發呼叫成本 |

例如一筆會被原 reporter 記錄的普通金幣變更，可再觸發 Snapshot 1R/1W＋Economy 2R/2W，合計約 **額外 3R/3W**。若每天 10,000 筆此類事件，理論額外 30,000 reads、30,000 writes；這只是情境，不是目前玩家實測。每筆完整精煉若同時影響 receipt/state/farm/report，理論額外約 7R、6～7W，尚未含原玩家交易。

獨立 MemoryDB probe 的七組結果存於 [cost-probe.json](evidence/b2-b3-review-2026-11-29/cost-probe.json)：初次 admin overview 4R/1W＋一次 Auth 查詢；儲存草稿 6R/4W；驗證 6R＋一次空查詢最低讀取／3W；發布 9R＋一次空查詢最低讀取／11W；首筆精煉投影 3R/3W；有一天一筆資料的統計頁 3R/1W；一筆交易列表 2R/1W。管理頁的寫入包含既有節流／操作紀錄，不能將「只看畫面」誤認完全零寫入。

Dashboard 最長 31 日、正常最多 32×31=992 分片文件，另讀 snapshot 與管理節流；交易頁最多掃 200 候選、回傳 25，可能需游標額外讀取。不是每次全玩家／全歷史掃描，也沒有全服 realtime listener。大量統計明細仍會長期累積。

目前沒有正式事件頻率／重投率、執行時間、配額／帳單資料，不能給可信的每日美元或中位數／P95。B2 前需接受成本範圍，部署後只對已授權範圍量測，不增加每次攻擊 Firestore 請求。

## 4. B3 營運中心、權限與 Hosting

- 獨立站點來源 `game-admin/site`；`game-admin/firebase.json` public=`site`、target=`nexus-game-admin`。不是玩家 App，沒有新增村落 HUD。
- `site/config.js` 指向 `homebasedb`／`asia-east1`，現有 B1 `gameOpsAdmin` 已包含所需 API。此次發布網站不需要重送四個 B1 callable。
- 伺服器 `service.admin()` 檢查 token admin，再 `auth.getUser()` 核對未 disabled 及最新 `customClaims.role==='admin'`。精煉管理另檢查 `refinementPermissions` 的 read/edit/publish/risk；只隱藏按鈕不是安全邊界。
- 統計補算、對帳、建立 snapshot 是管理寫入，要求 edit；發布要求 publish；高風險發布／release control 另要求 risk。只授予 read 的帳號不能透過舊資產／設定 writer 繞過。
- 靜態網站可能被公開下載，但後端資料仍須權限。文字使用 textContent，版本／輸入驗證在後端。App Check 現行不是強制，MFA 依現有帳號狀態，不把這兩項冒稱新增必備或已驗證。
- 首頁顯示未初始化的預設參數不等於正式文件已建立；不能在介面驗收時順手按發布或初始化。正式玩家功能開關也不得開啟。

**Hosting 發布風險仍待查證：** 已知 site ID=`homebasedb`，不代表已確認 target 綁定、目前 live 網站是此營運中心、最新版本可回復。Hosting 部署會取代目標 site 的 live release；若目前包含其他網站，不能直接覆蓋。本工作區沒有 `.firebaserc`，不能當成使用者 Cloud Shell 也未綁定。

部署前需取得：目前 live release／version/config／files metadata、可回復的既有 FINALIZED version、Cloud Shell target 對應、候選網站檔案範圍。若 site 是其他用途，先提出獨立 site／路徑方案，不自行建立 site 或改路由。本輪不要求重做已成功的 Firestore 匯出。

需確認指定營運帳號的細分 claims，不能列舉所有正式 Auth 使用者或任意授權；若現有帳號沒有 read/edit/publish/risk，UI 拒絕是預期行為。UI 靜態資源部署後需以新／舊分頁驗證模組快取及重新登入，不把本機 Chromium 當正式 Safari 或 Hosting 實測。

## 5. 本次驗證與尚未驗證

| 驗證 | 結果 | 範圍限制 |
|---|---|---|
| 原統計、管理權限、部署診斷單元 | 30/30 | MemoryDB／本機測試 |
| 新 observer export 接線檢查 | 5/5 | 實際 index callback、SDK 註冊 stub；包含兩項風險重現，不是真實 Eventarc 投遞 |
| 唯讀 metadata collector | 4/4 | fixture，驗證外部主機／redirect 拒絕、停用站點、讀取失敗不補 PASS |
| 原營運中心瀏覽器流程 | 1 組通過，15 次 API 呼叫 | 真實管理頁導航＋真實 service＋MemoryDB；1440×1000 與 390×844 Chromium |
| 文件操作 probe | 7 組測量 | 非 Firestore 計費 telemetry |
| 先前真實登入／Rules／callable 證據 | 保留原結果 | 本輪沒有再啟動正式或隔離交易，不擴稱背景觸發器已驗證 |

證據：[單元及接線紀錄](evidence/b2-b3-review-2026-11-29/unit-and-wiring.log)、[collector](evidence/b2-b3-review-2026-11-29/readonly-collector.log)、[瀏覽器摘要](evidence/b2-b3-review-2026-11-29/browser-summary.json)。[桌面預覽](evidence/b2-b3-review-2026-11-29/admin-preview-desktop.png)、[390×844 管理頁](evidence/b2-b3-review-2026-11-29/admin-mobile.png)皆是隔離假資料畫面。

三個所需索引先前使用者已回報 READY，本次不要求重建；新 collector 可再核對當前 metadata。Eventarc 實際投遞／服務代理權限、目前八支 observer 是否存在與 deployment revision、正式網站與指定營運帳號 claims 尚未由本工作區直接取得。不以單元或瀏覽器通過替代這些證據。

## 6. 下一步：唯讀取得缺失 metadata

工具：[scripts/review-statistics-hosting-readonly.py](/workspace/kids-checkin/scripts/review-statistics-hosting-readonly.py)。只用既有 gcloud 登入，以 GET 讀八個台灣函式、三個 API 狀態、三組索引及 Hosting metadata；不讀玩家文件或 Auth users、不保存 access token、不設 quota project、不改 IAM／target、不下載 live 私人 source、不部署。每次新的私人輸出目錄，小檔案；不需安裝 Node/npm 或佔用 HOME 大量空間。

在已含本次審查 commit 的**發布分支** checkout 執行（不要切換 main 或對 main pull）：

```bash
(
  set -euo pipefail
  umask 077
  NEXUS_REVIEW_OUT="$(mktemp -d /tmp/nexus-b2-b3-metadata.XXXXXX)"
  python3 scripts/review-statistics-hosting-readonly.py \
    --output "$NEXUS_REVIEW_OUT/result"
)
```

若 Cloud Shell 仍使用 `/tmp/.../checkout` 的舊候選，不必更新或污染該固定部署目錄：可將本次發布分支的工具以**固定審查 commit**下載至新 `/tmp` 後執行。交付訊息提供精確 commit 及下載命令；不要用 main 取代候選。

工具輸出 `METADATA_COLLECTED_REVIEW_REQUIRED` 永遠不是部署 GO。若遇到 403，保留對應缺口，不自動 enable API 或加角色。Hosting 檔案查詢有 10 頁／10,000 metadata 上限，達上限保持未完成。metadata 不等於網站備份、角色實際可用或新 trigger 的投遞測試。

取得結果後逐項核對：已有 trigger 就不盲目重建；沒有 trigger 則先完成永久錯誤處置及事件驗收計畫；Hosting 若同站相容則準備既有版本回復與僅 Hosting 的明確範圍。**本次到此停止，不執行 B2／B3。** B1 與已完成的備份、索引、人工驗收維持完成；其餘精煉移轉及開放仍未授權。
