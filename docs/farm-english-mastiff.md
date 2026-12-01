# 英國獒犬

2026-12-02（台灣）。使用者核准新增並正式發布英國獒犬：攔截50%、對該雞舍禁偷3小時，日租80／週租300金幣。其他犬種及精煉准入維持。

## 功能

新增mastiff共用模型，後端租用／catalog、FarmTransaction偷蛋判定及Admin商品管理使用同一guard-dog-core.js。沿既有最省日週組合（4天可用300週租方案）、待命不扣時、啟用後按絕對時間到期、同品種一隻、同時一隻值勤、解除保存剩餘租期。休息不影響50%攔截與3小時禁偷，不依前端動畫判定防守。

新mastiff-routine.js僅控制呈現：固定60秒慢步環繞雞舍及菜園並返回家點，抵達後完整20秒休息。使用有圓角的外緣封閉路線，避免橢圓切角穿入菜園；路徑長度等速，出發及返程都在60秒內。20秒休息包含坐下過渡1秒、坐姿8秒、趴下過渡1秒、睡眠10秒。警戒吠叫暫停行為計時，完成後續接。依game/leaseId保存狀態，換場景不重設，縮放重算路線；移除update listener與sprite/timer保持清理。逐幀計算只有本機位置，沒有新增每幀Firestore讀取。

## 美術

保留先前生成原稿於docs/art-source/mastiff/actions.png與rest.png，不覆蓋大白熊犬。build-mastiff-atlas.py透過ImageMagick機械裁格／等比縮小／統一腳底與透明留白打包，不重繪角色。新guard-mastiff-sheet.png/json為1584×1584，6×6共36格，每格256且4px透明邊界，腳底224。動作：待機0–3、步行4–11共8格、跑步12–15、警戒16–19、坐下20–23、坐姿24–27、趴下28–31、睡眠32–35。步行6FPS，身體104px。新192px catalog icon按商店需求載入，不強制載入完整犬圖集；公開art/client cache版本同步更新。

## 驗證

30項護衛犬模型／新巡邏模型／柯基回歸／可信任租用服務測試通過：80/300、50%邊界、3h、忽略偽造價格、原ID重放不重扣、啟用／暫停／到期、同時一犬、60/20週期、警戒與跨場景狀態、路徑閉合及36格圖集。

MASTIFF_ONLY=1的實際Phaser瀏覽器流程通過：真實服務+隔離MemoryDB及合成私有登入，完成週租扣300、UI50%/3h、倉庫啟用、步行幀持續變化、手機390×900與桌面1180×820巡邏、家點20秒休息、坐姿與睡眠、跨場景保存。測試舊harness缺少新battle-page共用交易服務，已在MASTIFF_ONLY模式補齊isolated identity/credentials與farmTransaction入口，等待載入遮罩真正隱藏才驗收。未隱藏遮罩的早期截圖不作驗收證據。照片見docs/images/farm-mastiff。

## 正式發布

工作區沒有gcloud／正式憑證。依既有Cloud Shell流程，準備來源限定更新兩區gameOpsGuardDog、gameOpsFarmTransaction、gameOpsAdmin共6支，僅替換game/guard-dog-core.js，保留其餘壓縮檔內容、所有既有env、IAM、精煉主開關、統計及白名單。不重做B1/B2/B3，不部署Rules／Hosting／其他函式，不操作玩家文件。

部署工具先私人保存六支現行來源與metadata，核對完整inventory／IAM／Hosting及main。後端全部後檢通過才單次推12檔玩家素材/JS至main，父提交固定現行main，不整支合併。公開Pages逐檔hash核對失敗僅保存pending，不自動重送。中斷後只跑postcheck；來源／main／設定漂移停止。正式部署與公開網站結果待Cloud Shell回傳，不宣稱已上線。

### 單次正式發布工具

`scripts/release-english-mastiff.py` 固定候選c1a44e03e81e9daab31d590bc25d738d6b7a3e55、main父c0ac20e0f8216ac149e2f0f791fba04ab433f996與12份前端hash。在既有checkout以獨立GIT_INDEX_FILE/commit-tree準備限定檔案提交，不動工作目錄或整支合併。6支舊來源須game/guard-dog-core.js hash96a4bb74a7d5f7dca873bcd1a97962c1f8864039eb35e84da7d1f18df126c930，替換為14f22304b7a0a8b4cc31264b77beca8e8f3d10f250968b9436086c399a91993a；來源不符停下，不猜測其他版本。

另唯讀投影ops_game_config/guard-dogs的mastiff覆寫及revision、ops_settings/global的租用開關與revision，確認沒有衝突價錢或停租；只讀兩個營運設定文件，不讀玩家。設定投影/metadata hash在執行前及後檢比對，絕不修改營運覆寫或自動打開停租。master/統計、其他breed與租約不變。已讀回核對固定metadata helper的下載SHA。

8項發布工具隔離測試通過：僅變更一個來源檔、12檔提交保持舊main樹、6後端source-only PATCH完成才推前端、無核准不寫、後端後檢失敗不推、公開Pages待核對不重送、main漂移拒絕，以及只查營運設定與停租/價錢衝突拒絕。Google API只做mock，並非正式後檢。使用者已授權正式上線，可在Cloud Shell單次--prepare後以NEXUS_MASTIFF_RELEASE_APPROVAL=APPROVE_MASTIFF_SIX_FUNCTIONS_THEN_PLAYER_FILES執行--execute-approved。若曾中斷，保留私人目錄，只用--postcheck，不重送整段。

## 正式畫面修正：體型與大白熊犬路徑（2026-12-02 台灣）

使用者回報英國獒犬太小，要求體型參考大白熊犬、所有行走路徑沿用大白熊犬。接續同一犬種正式上線工作，僅修改3個玩家JS檔，不重部署6支後端。

英國獒犬顯示畫布由104放大為128（約23%），固定原腳底錨點與原精靈圖，讓可見犬身更清楚；沒有把模型中所有犬種的96px基準改大。其他犬種尺寸不變。

移除獒犬獨立菜園環繞路徑，與大白熊犬共用calmGuardDestination、wander、goHome流程：在getHenWalkArea左右範圍、home().y固定雞舍前道路散步，回同一雞舍休息點。獒犬保留慢走35場景單位/秒及8格步行動畫；大白熊原有隨機跑步與休息機率不變。獒犬60秒後返回，到家才計完整20秒休息，避免把路程當作休息或瞬移回家。坐下、趴下與睡眠、吠叫暫停、跨場景保存仍保留。

22項犬種/租期/攔截與柯基/獒犬行為回歸通過；實際Phaser+隔離服務瀏覽器驗證尺寸128、步行至少3個實際幀變化、雞舍前固定y、手機/桌面、回家及坐姿/睡眠/換場景。回家測試用Tween.complete模擬抵達，再核對home錨點與完整休息，沒有耗時等待整段道路。新截圖位於docs/images/farm-mastiff-coop-route，舊版證據保留。

發布範圍：js/farm/guard-dog-art.js、mastiff-routine.js、client-release.js；以已發布0951080為父建立獨立提交，不整支合併。正式部署的共用犬種價格/攔截模型、租約、資產與准入均不變。

本次正式Git發布提交e72f9a0ceadd34c8ec1c38897747b7465059c7b6，以0951080為父，僅上述3檔；已推main並由ls-remote核對。發布分支實作9f2f4f9。工作區對3檔Pages GET皆遭CONNECT 403，未能確認公開檔案或Pages完成，不因讀回受限重送發布。此前0951080的Cloud Shell後檢仍保留作舊版本證據；舊發布工具的main精確比對現在會因新前端版本不同而停止，不應拿舊--execute-approved重部署來追平前端。未部署後端／操作玩家資產。
