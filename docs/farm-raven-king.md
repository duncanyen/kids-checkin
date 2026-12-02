# 蝕月鴉王與左右武器控制

2026-12-02：使用者確認先以5%抽鴉王，沒中才抽其他怪物，要求修改程式並上線。授權限新怪物/獎勵及玩家攻擊介面、既有兩區FarmTransaction/Admin相關來源與限定玩家前端；不變更精煉准入、統計、Rules、管理站Hosting或移轉資料。

## 最終規格

- 自家雞舍等級3以上、支援ravenProtocol 1的新頁面：先獨立抽5%，未中再走原里程碑及互斥抽選。已進行中的戰鬥、原收蛋/偷蛋verifyOnly許可、原ID重送都不重抽。
- 每個農場抽選後保存180秒冷卻，避免刷新/重登反覆抽。冷卻內原怪物仍沿既有流程；不靠前端時間判斷。
- 100,000 HP、180秒。只接受權威inputProtocol 1弓箭輸入；舊client不會抽出尚不能呈現的鴉王。
- 拍翅與橢圓飛行共享伺服器模型；只在露出核心時，由連續箭矢軌跡與38px核心碰撞扣血。羽翼/分身不構成碰撞，近戰及舊命中數協定拒絕。
- 半血進入第二階段，羽翼變色並出現兩隻沒有核心的半透明分身。受擊幀不內嵌箭矢；箭矢沿既有實際射擊呈現。
- 擊敗必掉一個鎖定內容的寶箱：1000–3000金幣與1顆月光石，開箱才交付。月光石佔一般物品容量、可於商店出售1000金幣；容量不足保留寶箱，不能丟失或補發。逾時王離開，未另設扣金幣/清雞蛋懲罰。
- 左側近戰、右側弓，飛行怪物左側灰化「近戰無效」。右弓一直顯示；未裝備弓時明示。下方實際拉弓位置保持不變。地面怪物也支援弓，原戰鬥快照不回溯修改。

180秒、半血、每次1顆月光石採用上一輪提出的設計；刷新防重抽具體落實為180秒伺服器冷卻。既有掉寶設定若已有raven自訂覆寫，正式工具停止要求檢查，不擅自覆寫。

## 素材

保留使用者審閱的兩張動作草圖與控制圖於docs/art-source/raven。build-raven-atlas.cjs只切格/等比例裝箱，不重繪；輸出36幀及劍/弓/月光石。正式美術以小螢幕實機呈現再驗收；尚未聲稱實機iPhone測試。

## 隔離驗證

- 完整game-admin Node套件：385項通過。
- 玩家交易安全、原始進場、弓箭與輸入模型：35項通過；戰鬥頁面另4項。
- 真實Phaser鼠標/觸控連續拉弓：12個情境通過。
- 鴉王服務測試包含機率邊界、雞舍等級/舊client、刷新冷卻、原ID去重、只射核心、不能偽造近戰/命中數/勝利、開箱/出售去重、逾時無額外損失。
- 實際Phaser農場＋真實service＋MemoryDB/替身SDK：390/320px、圖集/左右按鈕及無pageerror。截圖/tmp/nexus-raven；實際鼠標拖曳拉弓命中並查到後端已確認扣血；正式交易完全未連線。

舊測試預期弓不能射地面怪與9種怪物已按新需求更新，鴉王另以權威輸入測試，不能把舊命中數測試套在新boss。修正了一個原本仍預期武士刀未販售的過期測試，沿用已上線30000價格，未修改武士刀商品數值。

## 正式發布順序

本機無gcloud與正式憑證。提供Cloud Shell單次來源限定工具：保存兩區gameOpsFarmTransaction/gameOpsAdmin四支來源、設定、IAM及非目標Functions/Hosting基準；只替換經固定雜湊核對的相關檔案。FarmTransaction新增共用raven-core，Admin僅更新商品/怪物/寶箱模型。後端來源及環境/IAM全部通過後，才推以當前main為父的限定玩家前端提交。

若操作中斷，只做postcheck，不自動重送或回復。來源不符、main已改、設定已改均停止；不把未知正式版本當作已驗證。保留所有既有精煉及統計runtime參數。回復需要取本次保存的來源基準另行審查，不把資料回寫成發布前快照。

## 固定發布工具

候選實作：5aea2b7fd325dfab1b8b2664355bdf2ebbece512。玩家發布父版本：6a6e53c718ba141778e43574542d6e0c898e7235，僅31個玩家檔案。scripts/release-raven-king.py 的 --prepare 不部署；--execute-approved 使用本輪已授權的 NEXUS_RAVEN_RELEASE_APPROVAL=APPROVE_RAVEN_FOUR_FUNCTIONS_THEN_PLAYER_FILES；--postcheck 只讀，不能重送部署。

四項離線發布工具測試通過（tests/raven-release-tool.test.py）：每支函式差異範圍、新模組唯一性、未知來源/替換檔篡改拒絕、固定31檔雜湊、以main為父建立選定檔案提交。沒有在隔離測試中使用雲端憑證、部署或推送正式main。

操作：在Cloud Shell的新私人目錄下載固定版本的 release-raven-king.py，先 --prepare --output "$NEXUS_RAVEN/result"，再用同一目錄 --execute-approved。若中斷，保留目錄，只執行 --postcheck。正式是否完成仍須以回傳 RAVEN_RELEASE_VERIFIED 與公開檔案雜湊為準。

2026-12-02 後續介面調整：依使用者指示，兩個選取按鈕改在左下角垂直排列，劍上弓下，保留下方中央實際拉弓。按鈕最少48 CSS px，與中央拉弓/拉弦區分離。僅調整玩家前端，原後端候選不變；未回傳正式發布結果，main仍為6a6e53c。

左下角版玩家候選：31c1a18be127a458096fe5f6e58be227ec303160。發布工具分開固定後端COMMIT 5aea2b7與PLAYER_COMMIT 31c1a18，沿用同一單次後端attempt標記，不能藉佈局更新重送後端。31個玩家檔案範圍不變、僅archery/client-release兩個雜湊更新；舊準備目錄保留，不能用新工具覆蓋已執行中的舊計畫。

左下角版驗證：390px/320px真實Phaser與實際鼠標拉弓、後端確認核心扣血通過；12個弓箭連續鼠標/觸控情境通過；4項固定來源/範圍/提交父版本工具測試通過。正式main未更新。

## main更新後重新綁定發布

使用者回傳舊df6d39a工具在--prepare因PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION停止。該保護位於任何Functions來源上傳/PATCH與main push之前，舊目錄保留；不能用postcheck修復不存在的完整計畫，也不能直接只換PLAYER_BASE覆蓋已上線修正。重新以c58528f為父整合目前玩家來源，保留村落進場/場景預載/結算提示三項修正與左下角劍弓排列。後端候選/四支範圍/既有單次attempt標記保持，驗證後提供新固定工具與新目錄prepare/execute指令。

重新綁定驗證完成：玩家候選8c261f0400aaadb5ac55b1b25fd488b5807fd21a、main父版本c58528f4c9fee0d0ee8107cf1fea378bd179bd93；後端仍固定5aea2b7。五項離線發布工具測試通過，新增main變動時在任何雲端查詢前停止；31檔獨立發布提交核對保留村落功能與左下角控制。整合後候選真實Phaser核心拉弓命中／伺服器確認扣血、村落首幀背景／素材失敗不啟戰、原Lobby點擊進場／快速重點／取消及重啟保護均通過。測試使用隔離MemoryDB與替身SDK，未操作正式資料。新工具準備失敗明示未送部署，要求新目錄；正式執行中斷仍只後檢，不重送。

## ZIP時間造成私人基準誤判修正

使用者於/home/duncan_yen/nexus-raven-release.2pWLsH完成prepare後，execute回傳PRIVATE_BASELINE_CHANGED。離線以相同來源、不同wall clock重建可重現：來源manifest完全相同，但新增game/raven-core.js的ZipInfo預設時間不同造成ZIP SHA不一致。bindings位於Cloud初始化、單次attempt保留、upload及PATCH之前，此錯誤未送出部署。修正為新增項目固定1980-01-01 ZIP時間與檔案屬性；原來源zip entries metadata照舊保留，仍逐位元核對保存ZIP／重建ZIP、來源manifest及metadata，未放寬任何基準。prepare報告就緒前也重跑完整bindings。

七項離線工具回歸通過，包含跨日跨秒兩種函式重建ZIP完全相同、保存四支計畫跨時間bindings成功，以及保存ZIP遭修改仍拒絕。僅發布工具／測試／文件變更，固定後端及玩家候選、main父版本與單次attempt標記不變。舊證據目錄保留，新工具重新建立新私人計畫；原工具SHA綁定計畫不可覆寫或直接換工具續行。仍沿用原四支後端後玩家前端授權，正式完成須回傳RAVEN_RELEASE_VERIFIED。

## 50,000血量／120秒／出場即射擊

2026-12-02使用者要求將鴉王血量改5萬、戰鬥二分鐘、一出場即可攻擊。新戰鬥後端固定health/maxHealth=50000、deadline=startedAt+120000、approachEndsAt=startedAt；snapshot新增ravenRulesVersion=2。共用ravenPose在此版本核心全程可命中（保留降落／弧線／半血分身動畫），仍只接受弓箭對月之核心的權威輸入，羽翼／分身／近戰不扣血。未標示version2的舊戰鬥保留原核心開放週期；已存血量／deadline不改。

雞舍3級／優先5%／三分鐘防重抽／寶箱1000–3000與月光石均不變；精煉主開關／白名單／統計／移轉／原材料相容修正不動。預備發布後端只修改兩區FarmTransaction的farm-combat.cjs、game/combat-rules.js、game/raven-core.js及兩區Admin的game/combat-rules.js；玩家僅raven-core.js、raven.js、combat-rules.js、client-release.js四檔。須先部署並核對後端才推main。

隔離驗證：先執行prepare-game-admin同步共用模型，389項後端測試全通過。新服務測試在出場50ms送弓箭、伺服器確認扣血及重送不重扣、兩分鐘結算、所有出場階段核心開放、舊戰鬥遮蔽週期保留；新規則不接受偽造近戰或命中數。真實Phaser／MemoryDB及滑鼠拉弓390/320px通過，確認50000、120秒、立即開始、伺服器扣血及左下控制位置。第一輪與後端全套併行時實際移動核心的單箭未命中，單獨回歸實際命中通過；不更改遊戲命中寬度來迎合測試。尚未正式部署。

固定調整來源de606b66209bc1f787c8e73197633f6d658c663a、玩家父版本1613f407073dd3ecfc3334de6b5a18d153813af5。scripts/release-raven-tuning.py沿用來源限定發布保護；FarmTransaction三檔、Admin一檔，完整zip其餘內容（含材料相容修正）逐檔保留。四支來源／設定／IAM及非目標服務／Hosting／main後檢通過後才推四檔玩家提交。原鴉王／精煉石修正attempt均不碰，新操作獨立單次marker；中斷只postcheck。7項離線發布guard測試通過：精確兩類函式範圍、來源／替換篡改拒絕、跨時間ZIP一致、完整保存計畫bindings／竄改拒絕、main變動先停止、以現行main為父且僅四檔變更、村落修正與archery／精煉UI保持。正式狀態以RAVEN_TUNING_RELEASE_VERIFIED及公開檔案核對為準。

### 調整工具保留正式自訂出場／寶箱設定

使用者以b8858d7工具在/home/duncan_yen/nexus-raven-tuning.8xMY2n --prepare遇EXISTING_RAVEN_ENCOUNTER_OVERRIDE_REQUIRES_REVIEW。此檢查源於首次新增鴉王的發布工具，只允許最初3級／5%等預設；此次調整只替換戰鬥／HP模型，並不改encounters.cjs或chests.cjs，不應要求既有設定回預設。刪除tuning工具的三項首次發布預設比對，原始首次鴉王工具不改。

保留四份正式設定完整fields/updateTime快照及releaseSettingsHash，準備／執行前／後檢均要求完全一致，正式原始欄位不經decode改寫。仍固定同一來源de606b6、同四個前端檔、main父版本1613f40與同單次attempt marker。舊目錄保留，新工具使用新私人目錄；不要求新增設定發布、不覆寫出場機率／寶箱。9項隔離工具測試通過，新增自訂metadata逐字保留且僅GET，以及正式設定變動在reserve/upload前停止。未部署或推main。
