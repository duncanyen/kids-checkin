# 11/30偷蛋王／打怪王：已核准單次發布指令

使用者已明確核准本期排行榜上線與相關索引、Functions、玩家前端同步發布。這不是精煉或統計啟用授權。工作區無gcloud／正式Google登入，因此未從工作區執行雲端部署；提供可由既有Cloud Shell登入完成的單次操作工具。

## 固定範圍

- 專案 `homebasedb`；開始2026/11/30 06:00:00、截止2026/12/07 00:00:00，台灣時間、左閉右開。
- 新增users collection-group DESCENDING索引兩個：`farm.stolenEggs20261130`、`farm.monsterKills20261130`。沿用固定候選的ensure-farm-ranking-index.cjs保留每欄既有索引，不刪除歷史索引，不部署整份indexes.json。
- 台灣asia-east1、新加坡asia-southeast1，各更新 **gameOpsFarmTransaction、gameOpsAnnouncements**，共四個既有Gen2實例；不重新建立或更改其他Functions、trigger、Rules、Firebase Hosting、Auth或玩家資料。
- Functions從現行已部署的不可變generation來源zip製作私人備份，每包僅替換 `game/ranking-core.js`。原檔必須SHA等於舊main的 `c51536830ea753a6b2876cfdaa49c489e7151c26e6d53cc5f9c018a403e0c7ce`；新檔SHA必須為 `c7032b4470fcdf8d4c60ffa86326bd7d22726883db67d7089c7081bf74b64edd`。其餘每個檔案內容及來源中的關閉開關維持；不從main或發布分支全量重部署後端。
- 以Cloud Functions v2 source-only PATCH（updateMask=buildConfig.source）發布，不傳其他build／service設定；保留runtime、環境變數、密鑰綁定、服務帳號、資源限制與Cloud Run invoker IAM，逐一讀回比對。generateUploadUrl／ZIP PUT使用已安裝Firebase CLI相同的v2協定；不帶v1專用的x-goog-content-length-range header，不將Google token附在簽名上傳URL。
- 玩家以現有main `34fbba302f1d2357a1840edb9e34557d4dade885` 為parent，以alternate index組成**僅兩檔**的快轉commit：ranking-core.js及client-release.js（新標記20261130-weekly-rankings-v1）。內容取自固定候選 `667937576a260129f825ab25eb34f90ef6c1f576`。不切換使用者工作樹，不合併整個發布分支。這次不包含先前木棒／按鈕圖像變更，該UI仍有獨立發布分支commit供審閱。

## 流程與防重送

1. `--prepare` 只讀正式metadata、Cloud Run policy與來源，保存4份來源／設定、非目標服務／營運中心Hosting基準；建立兩檔玩家commit及私人plan。不部署、不建立索引、不推main。
2. `--execute-approved` 核對工具、原archive與單檔patch、候選兩檔及現行服務基準。只允許原main未變、目標ACTIVE／Node22／Gen2、發布控制與統計runtime關閉；農場交易保留既有private／backend參數。農場來源六個精煉預設仍false。
3. 保留HOME全域一次性席位，執行兩索引新增，唯讀等待兩個READY（最長120輪，每輪間隔10秒；另有CLI查詢耗時）。未READY不更新Functions，不推main。
4. 逐一上傳、source-only更新與等待4個Functions；原始碼逐檔、service/build設定與invoker IAM皆驗證，並核對非目標Functions與營運中心Hosting沒有改變。任何失敗都停止，不自動回復、不重送PATCH。
5. 再核對索引READY及main仍為原base，確認玩家commit只有兩個指定檔案且SHA吻合，才不帶force推main；等待GitHub Pages兩檔公開SHA吻合。Git push與後端部署分別保存attempt。
6. `--postcheck` 只讀索引、四實例的實際來源／設定／權限及非目標基準、main與公開兩檔。只在全部符合時列 `RELEASE_VERIFIED`。無Google登入、IAM不足、API錯誤、來源格式不同、其他操作者變更基準等皆停止，不自行授權或開API。

不是跨region／GitHub的原子發布：過渡期間，舊前端與新後端scoreField不符時，既有UI會提示服務同步，不把舊成績帶入。本期只計部署後在時窗內成功結算；不自動回填部署前事件。若需回填06:00後而部署前紀錄，另先唯讀核對事件及冪等補計方案。

## 執行方式

工具 `scripts/release-weekly-rankings-20261130.py` 與既有Cloud Shell倉庫 `$HOME/kids-checkin`；Node22沿用已存在的 `$HOME/nexus-single-farm-plan.pfBzTt/result/preflight-only.sh` 指定執行檔。不安裝npm／Firebase套件、不改全域工具。需要現有Google來源讀取／Functions更新／Cloud Run policy讀取權限，以及GitHub main推送權限。輸出必須位於Git checkout外的私人目錄。

```bash
python3 "$NEXUS_RANK_RELEASE/release.py" \
  --repo "$HOME/kids-checkin" \
  --output "$NEXUS_RANK_RELEASE/result" --prepare
python3 "$NEXUS_RANK_RELEASE/release.py" \
  --output "$NEXUS_RANK_RELEASE/result" --execute-approved
```

本次原授權已涵蓋上述精確範圍，不另要求重複核准。Cloud Shell只貼summary與作業目錄；不要上傳plan.private.json、來源zip、policy或憑證。

若錯誤或中斷，不再跑execute，也不另建目錄繞過席位。保存同一份release.py與result，執行：

```bash
python3 "$NEXUS_RANK_RELEASE/release.py" \
  --output "$NEXUS_RANK_RELEASE/result" --postcheck
```

後檢若仍有建置中／部分來源未更新／Pages傳播中，保留原operation／marker，再審閱是否需要條件式續行；不把CLI結束或prepare完成當成上線成功。不自動恢復舊週期或覆寫新玩法資料。私人來源備份是程式備份，不是新的玩家Firestore備份。

## 測試與剩餘驗收

- 固定應用候選既有765項單元測試與遊戲入口排行瀏覽器驗證通過，證據見farm-rankings.md。
- 操作工具10項隔離測試通過：單檔ZIP變更、路徑安全、關閉預設／runtime、service／密鑰設定保留、精確四資源、真Git alternate-index兩檔commit與工作樹不變、索引失敗不得部署／推main、四次source-only PATCH後才推送及持久席位拒絕覆寫。
- 測試中Google API為fixture；不能當成正式API／IAM／簽名URL已執行成功。實際source-only發佈、四個建置作業、索引READY、公開SHA仍由Cloud Shell腳本取得；沒有在工作區假造RELEASE_VERIFIED。
- 發布後人工重新登入／重新整理，從排行榜原入口查看兩頁籤新日期。已有本期有效成績可顯示，不要求所有人必須0；驗證不重送已完成移轉或啟用精煉。
