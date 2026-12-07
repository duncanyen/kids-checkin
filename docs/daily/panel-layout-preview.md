# 每日任務木框排版修正（僅預覽）

未部署、未推送 main，沒有變更後端或正式設定。

- 木框內頁留白改按面板本身的寬高計算，避免桌面 viewport 百分比與 600px media padding 造成任務表及獎勵框跨到木框上。
- 任務圖示、完成圖示及列高按比例縮小。所有原始美術檔保持不變，沒有重新壓縮、裁切或替換。
- 每日任務／簽到的額外精煉石列加入既有 `assets/farm/refinement/v1/refinement_stone.png`，裝飾圖 alt 為空，實際數量與名稱仍保留可讀文字。預覽和已領取結果共用同一顯示函式，數值與機率判定不變。
- 精煉石與金幣限制在獎勵框內，小螢幕三列任務含底框完整可見；低高度橫向螢幕保留內頁捲動。

驗證：20 項每日任務、群組隔離與預覽快取 Node 測試通過。真實 Phaser + DOM + 真實服務 + MemoryDB 的隔離瀏覽器檢查涵蓋 320×568、390×844、430×932、768×1024、1280×900、844×390。檢查任務／獎勵框左右與底部邊界、一般直向三列完整、圖示解碼與框內顯示、簽到頁、關閉解除輸入鎖。沒有送出任何 claim 請求，測試金幣與精煉石餘額不變。

畫面為隔離範例（第 3 天、三項已完成、600 金幣與 +1 精煉石），不是修改正式玩家或領取獎勵。預覽輸出 `/workspace/daily-panel-review/`，原始前後對照及六種尺寸幾何紀錄 `/tmp/daily-panel-review/`。

重現指令：啟動本機靜態伺服器後執行：

```
DAILY_PANEL_LAYOUT_TESTS=1 FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs
```

加 `DAILY_PANEL_BEFORE=1` 可讀取固定舊版 054b57f 的 CSS／daily-ui.js 作對照。所有 Firebase SDK 經隔離測試層，禁止連正式資料。


## 正式發布

使用者已核准上線。獨立發布提交 `63a0f047ce1927406a8e4b4ead2714d97be6d1ca`，父提交為本期排行榜版本 `55fc3cf1ee2e1dcdcca2184e7708be3509ca6c74`。只更新 css/farm-daily.css、js/farm/daily-ui.js 與 client-release.js，保留本期排行榜、圖鑑、Functions、Admin Hosting、准入與獎勵設定。現有精煉石 PNG 原樣使用，不重新壓縮。

唯讀工具 `scripts/verify-daily-panel-publication.py` 綁定三個變更檔案與既有精煉石圖示共四個公開檔案，成功狀態 `DAILY_PANEL_UI_ARTIFACTS_VERIFIED`。
