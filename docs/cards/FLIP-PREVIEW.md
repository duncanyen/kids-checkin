# 村落圖鑑翻面設計（先預覽，未上線）

依使用者要求，這次只完成可驗收的前端，不推送 main、不部署、不更動正式卡片或掉落設定。

## 正面與互動

- 移除所有卡面等級標籤；未解鎖卡面不顯示「未知圖鑑卡」與「尚未收集」。保留問號格子、「取得後解鎖」及卡面外持有張數、合成規則。
- 已持有或曾解鎖的卡片可點擊翻面；合成消耗為零也保留既有解鎖。未解鎖卡不建立翻面控制或背面，不載入雞圖，點擊無效果。
- 650ms CSS 3D 旋轉正面到背面；點背面或「返回卡面」返回。原生按鈕支援鍵盤，非顯示面使用 inert 與 aria-hidden，焦點保持在有效面；減少動態效果偏好下直接切換。
- 背面顯示名稱、等級、母雞類型、介紹與能力。長介紹可捲動，能力與返回按鈕固定在卡背內；觸控捲動不翻回正面。
- 卡背按普／銀／金／白金／鑽石呈現使用者提供的紅羽土雞／烏骨雞／布雷斯雞／日本長尾雞／梵天雞資料。白金卡原欄位描述混置，依前文雞種整理為「母雞類型：日本長尾雞」，長段落列為母雞資訊。原卡面插畫不變。
- 識別與介紹存在前端 card-art.js；能力仍由既有目錄取值 1/2/3/5/10%。沒有改後端目錄、配方、收費、最高階效果或持有數量。

## 驗證

- 卡片／養殖／交易安全 40 項 Node 測試通過。
- 真實 Phaser、真實前端與服務、隔離 SDK + MemoryDB 瀏覽器流程通過：未知卡不翻、移除標籤、五階類型與能力精確、點擊／鍵盤翻回、長文字觸控捲動不翻回、320/390/430/768/1280px 卡背無水平越框、減少動態偏好、原合成及逾時恢復。
- 翻面前後卡片持有文件相同，沒有新增 listCards 或 mergeCards 請求。測試中的領卡／合成均為原有隔離測試流程，沒有連正式資料。
- 動畫 GIF 由真實 CSS transform transition 暫停取樣 0–650ms 的畫面組成，保留實際變形與透視；不是手工替代幀。

預覽：`/workspace/card-flip-review/front-desktop.png`、`back-desktop.png`、`back-mobile.png`、`locked-mobile.png`、`flip-preview.gif`。圖片持有量是隔離測試資料。畫面先交使用者確認，再另行發布。

重現：

```
node scripts/prepare-game-admin.cjs
CARDS_TESTS=1 FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs
```

未來發布必須從當時 main 隔離選取 card-art.js、cards-ui.js、farm-cards.css，另更新 main 現行 client release 標記。不得合併整個開發分支，以免蓋回已上線的村落通知、每日任務及排行榜。


## 正式發布核准

使用者已於預覽後核准部署。上方未上線描述為當時驗收狀態。介面來源 `a64567cd33e252b0805c685538077b7bc63b04bd`，以正式 main `1d958fbf05112174c74a669e40a0451d02784dae` 為父提交，獨立加入四個玩家檔案，發布提交 `38ec0da3a83b103245370b5d55b9c655c8303d2b`。其餘功能檔案、素材 manifest 與卡片目錄都保留，沒有 Functions／Admin Hosting 部署或設定、玩家文件寫入。

公開檔案唯讀後檢 `scripts/verify-card-flip-publication.py`，綁定四檔 SHA-256，成功狀態 `CARD_FLIP_UI_ARTIFACTS_VERIFIED`。GitHub Pages 建置狀態與公開檔案雜湊分別驗證；PWA 實際安裝快取及玩家端操作仍須人工驗收。
