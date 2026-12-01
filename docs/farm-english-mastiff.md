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
