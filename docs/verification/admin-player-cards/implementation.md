# 玩家圖鑑卡管理與禮包圖鑑卡

狀態：開發／隔離驗證完成，尚未部署。基準main64d1cab1a4b8f5a48bbd72cb5604cc5d95fddb92。

## 使用流程

營運中心「玩家管理」查accountId →「查看／管理」→選定群組農場的「圖鑑卡現況／修改」。顯示所有卡種五階數量與最高持有能力，選卡種後填五階目標數量與原因。群組／帳號從users與group.members驗證，不信任呼叫者提供accountId。只調整指定農場，不移轉跨群組資產。

卡片數量0–1000000000整數，所有五階完整提供；前端顯示上限沿用權威Cards.MAX_COPIES。從0增加會解鎖對應階級，減少至0保留曾解鎖紀錄。最高持有階能力重新計算：提升／降低產蛋速度或髒亂減免前，先按舊能力結算先前產蛋，避免回溯套用。Farm能力欄只是投影，卡冊ops_farm_cards才是權威。

管理員重新讀取後帶expectedRevision，若玩家已合成／領卡或另一管理員先改則拒絕。固定requestId＋內容指紋，逾時重試同內容只回原收據。與其他管理寫入共用ops_admin_requests命名空間；成功同交易保存操作人、原因、時間、作用域、修改前全卡冊及修改後選定卡種數量與能力。沒有自動回復；需回復時仍應重新讀取目前狀態，不能直接覆蓋後續獲得的卡片。

禮包新增kind=card，cardId、tier0–4、amount1–1000。可純卡片或混合金幣、雞蛋、母雞、道具。白金／鑽石可由管理員明確發放，此能力不改怪物寶箱的高階卡限制或掉落設定。禮包與既有兌換限額、對象、有效期間、成功收據及失敗紀錄共用原流程。兌換時獎勵進入當次選定群組農場，既有每帳號兌換限額並未改成每群組額外一次。

混合獎勵的卡冊、農場、禮包累計、領取紀錄與收據在同筆交易，倉庫／雞舍容量不足或卡片超上限會全部失敗，不先發卡或金幣。取得卡片不占倉庫格；一般道具仍檢查容量。已兌換過禮包仍不得改獎勵內容。玩家端兌換文字會顯示卡名、階級與張數。

## 原始碼與部署邊界

兩個新內部模組：game-admin/functions/admin-player-cards.cjs、card-adjustments.cjs。沒有新增公開callable，路由經既有service.adminAPI的Auth即時admin驗證、撤銷檢查及精煉限定帳號限制。沒有修改Rules、IAM、索引或任何玩家現有資料。

Git主線backend工作目錄仍早於多次正式來源部署。不可把它整包覆蓋正式Functions。scripts/admin-player-cards-patches.json列出service.cjs/domain.cjs的精確局部修改；scripts/prepare-admin-player-cards-source.py只接受已驗證正式來源解壓目錄，拒絕上下文漂移或已存在新模組，離線輸出兩個修改檔＋兩個新增模組，保留其餘來源，不呼叫任何雲端API。

需部署的既有入口為gameOpsAdmin與gameOpsRedeem；兩區仍存在，實際範圍應以最新正式inventory綁定。其他FarmTransaction、DailyChallenges、報表、戰鬥及鏡像不需更新。新卡資料格式沿用原有cards/unlocked/revision，既有玩家API與能力驗證可讀取。

scripts/admin-player-cards-hosting-patches.json只允許營運中心app.js/management.js的獎勵列與玩家管理局部修改、styles.css追加新區塊、index.html及app.js的cache版本更新。既有卡池設定頁、報表、排序、精煉、遊玩時間與其他Hosting檔案／配置須保留。直接發Git中的舊版完整Admin站點會覆蓋正式既有功能，禁止如此部署。

玩家main／Pages只需operations-rewards.js與client-release.js；兩個新模組、source patch與管理介面不得混入玩家限定發布。正式順序為後端Admin/Redeem驗證 → Admin Hosting局部覆蓋驗證 → 玩家獎勵文字兩檔 → 人工驗收。尚未建立或執行正式變更計畫，不代表此分支已上線。

## 驗證

完整相容來源基準/tmp/clean-card-current-validation/game-admin/functions，套用局部patch及新模組後在/tmp/admin-cards-validation執行。

- 新admin-player-cards.test.cjs八項：群組隔離／Profile綁定、數量及能力、舊產蛋先結算、revision／冪等／稽核、非管理員及撤銷拒絕、全階卡片禮包、混合獎勵原子失敗重試、未知卡／超量拒絕。
- 加既有卡片、合成、掉落、偷蛋、戰鬥與拜訪等套件共75項；另service、management、refinement-service共54項，合計129項測試通過。MemoryDB隔離，不是正式壓測或Emulator併發證據。
- tests/admin-player-cards.browser.cjs以真實Admin前端、隔離runtime與真實後端service驗證：查看alice/A、調整愛乾淨鑽石卡2張、能力30%、建立豐收鑽石卡3張禮包、320/390寬度無頁面溢出、無pageerror。
- 手機現況改為五欄數量摘要，鑽石數量及能力不需橫向捲動。畫面在/workspace/admin-player-cards-review。
- 離線overlay實際輸出與Node語法檢查通過；Hosting局部patch在保留額外既有內容的基準上通過context驗證。

## 回退

未發放卡片前可回復本次Admin/Redeem來源與介面。若已有card類型禮包，先停用這類禮包的新兌換，再處理在途請求與收據；不能恢復到不認識kind=card的後端又保留啟用中的卡片禮包。已取得卡片、能力及解鎖沿用既有資料格式，不刪除或回滾玩家資產。若已有成功調整，不因回退程式而還原舊數量。

## Production release preparation

`release-admin-player-cards.py` pins the reviewed feature source at
`b01bbdd5b678d623bf7f3d293463ae248d78093a` and the player baseline at
`64d1cab1a4b8f5a48bbd72cb5604cc5d95fddb92`.

The authorized sequence is four existing Admin/Redeem Functions across the two
retained regions, a bounded four-file Admin Hosting overlay, then two player
reward-label files on main. Each downloaded function archive is patched locally;
all other source files and service settings remain bound to the live baseline.
Hosting retains every other file and its current config. Preparation creates
private local evidence without cloud mutations. Execution reserves attempt
markers before mutation; uncertain outcomes permit only a read-only postcheck.
The deploy tool does not write player assets, card configuration, gifts, feature
gates, IAM or Rules. It records the old Hosting version and original source ZIPs;
there is no automatic rollback.

Thirteen offline release tests cover source/module bindings, missing globals,
custom card pools, all four source patches, unrelated source preservation,
Hosting overlays and configuration preservation, low disk space rejection,
read-only preparation, and stopping after an uncertain first Function update.
These are mocked release tests, not a production deployment or manual acceptance.
