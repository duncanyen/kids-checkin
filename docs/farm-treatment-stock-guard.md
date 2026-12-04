# 咕咕活力飲零庫存停用（未發布）

2026-12-04：使用者回報病雞治療時藥品不足會卡住，要求先讓庫存0時「餵食咕咕活力飲」反白且不能按。本次只調整前端庫存閘門與按鈕狀態，不發布main／Pages、不改後端／價格／藥品消耗／玩家資料。

雞舍管理原按鈕只檢查dialog.busy，未檢查farm.medicines，且finally直接重新enable。現在refresh依最新存檔、busy與scene.isTreating控制native disabled；0、缺少或無效數量均不可治療。以data-coop-treat限定灰白背景／灰字，其他按鈕樣式不受影響。每次只需1份，並非必須備齊所有病雞的份量；仍有病雞但用完最後1份時，按鈕保留且停用。沒有病雞時仍依原規則移除治療選項。

點擊handler先refresh再檢查disabled，避免程式直接呼叫繞過；MyFarmScene.performTreatment也在鎖定及發送請求前檢查庫存。庫存0不送治療請求、不設定isTreating。請求結束時refresh目前housingDialog，修復治療中關閉／重開視窗後可能保留disabled的情況；交易異常仍走原finally釋放。清理與關閉功能保留，補貨即時刷新可恢復治療。

伺服器仍使用原treatmentPatch，在最新交易快照核對庫存並消耗1份；前端不能保證其他裝置同時消耗後的伺服器庫存不變。本次不修改未知交易恢復機制，也未宣稱已找出所有死當原因。

## 驗證

- `TREATMENT_STOCK_TESTS=1 node tests/farm-private-backend-browser.cjs`：真實Chromium觸控＋Phaser＋原後端service、MemoryDB與隔離SDK，通過。零庫存native disabled與灰白computed style、UI與直接呼叫均零treatHen請求；1份治療2隻病雞中的1隻；剩餘病雞時0份仍停用；補貨恢復；關閉待回覆治療並重開新視窗，在原請求完成後恢復正確狀態與場景input。
- `node --test tests/farm-housing.test.mjs tests/farm-poultry.test.mjs`：12項通過，包含室內外病雞、只耗1份、不足拒絕、產蛋／餵食等原模型規則。
- 原farm-housing-browser舊fixture使用直接Firestore交易而目前backend旗標已開啟，於治療前的放風寫入等待逾時；未列為通過。為驗證本次實際backend開啟路徑，新增上述原service整合情境，不關閉正式功能旗標來讓測試通過。

測試伺服器localhost:8032，沒有連線正式Firebase或扣正式玩家藥品。截圖 `/tmp/farm-treatment-zero-stock.png`。未執行正式手機人工驗收、未推main或部署。
