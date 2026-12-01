# 武器精煉儀式動畫

2026-12-01（台灣）。依使用者要求，完成近戰／弓箭兩種精煉畫面，接入精煉、成功與失敗動作。只修改玩家端視覺、素材與版本，沒有改後端、機率、成本、精煉結果、戰鬥能力、准入或正式資料；實作階段不發布main／GitHub Pages、不部署；後續使用者追加核准的正式前端發布見末節。

## 視覺與流程

- 共用原木框彈窗及羊皮紙內頁，保留目前武器原圖、名稱與精煉等級；不新增首頁入口或多層Modal。
- 近戰：木底座鐵砧、鎚擊、火花，武器在原圖上輕微受力回彈。木棒、狼牙棒、雙手斧、大鐵槌、武士刀共用近戰儀式。
- 弓箭：木製弓架、青綠符文環、弓弦聚能與匯聚光點；短弓、獵弓、聖騎士弓按既有ranged商品設定分流。
- 按下開始立即送出既有交易並顯示等待儀式，不猜結果、不顯示假的完成百分比。普通快速回應至少保留約260ms起手，後端確認後才顯示對應成敗，結果動畫500ms；慢網路不額外補等起手時間。
- 成功：金色光環／放射光、武器升起，顯示後端回傳的新等級。+3／+6／+9結果特效1200ms並有44px略過按鈕。
- 失敗：武器小幅震動落定、光芒散去，保留原圖及等級，不使用碎裂／毀損暗示。
- 網路逾時／未知結果不播放失敗；仍交由既有原交易ID恢復。恢復模式使用「確認精煉結果」，不暗示再次扣款。
- 解除精煉保留既有表現，不套用鍛造儀式。關閉／離開視窗清除DOM、定時器及visibility監聽，不取消或重送經濟交易。
- 減少動態效果時停用動態CSS，使用短暫靜態成敗回饋；背景分頁不等待裝飾動畫完成。按鈕沿用busy鎖定，略過不影響交易。

動畫元件沒有Firebase呼叫、隨機抽獎、價格或能力計算。原refinement-client與後端程式沒有修改。武器圖優先重用已載入Phaser貼圖，否則使用既有目錄圖；不為精煉另載大型戰鬥圖集。新JS為既有UI依賴，兩張工作台SVG在操作時載入，加入既有公開素材manifest，可在重複進入／離線快取重用。

## 修改檔案與新素材

- `js/farm/refinement-animation.js`：獨立裝飾控制器，pending／checking／success／failure及取消生命週期。
- `js/farm/weapon-refinement-ui.js`：接入原execute／animate流程及dialog.onClose清理，保留原交易與錯誤恢復。
- `css/farm-chest.css`：限定武器彈窗的儀式樣式、兩類動畫、減少動態效果；橫向低高度改左右配置並修正武器彈窗寬度，避免標題／按鈕被高度比例擠壓。其他倉庫分類不變。
- `js/farm/client-release.js`：`20261201-refinement-ritual-v1`。
- `assets/farm/refinement/ui-v1/forge-workbench.svg`：新320×160透明鐵砧木底座。
- `assets/farm/refinement/ui-v1/bow-cradle.svg`：新320×160透明弓架及青綠寶石。
- `assets/farm/cache-manifest.json`、`js/farm/art-cache-revision.js`：新增兩張公開SVG及更新art revision；沒有覆蓋既有武器或精煉石圖。

未來正式發布需要上述8個runtime檔一起發布；不能只更新UI JS而漏掉新動畫模組或SVG。先依原安全更新流程驗收，不整支合併含營運工具的發布分支。

## 隔離驗證

```sh
python3 -m http.server 8032 --bind 127.0.0.1
REFINEMENT_ANIMATION_TESTS=1 node tests/farm-private-backend-browser.cjs
REFINEMENT_UI_TESTS=1 node tests/farm-private-backend-browser.cjs
node --test tests/refinement-client.test.cjs tests/farm-art-cache.test.cjs
node tests/farm-public-art-cache-browser.cjs
```

結果：16項客戶端／快取單元測試通過；真實Phaser＋隔離後端瀏覽器動畫流程通過，原Phase5 UI／交易恢復完整流程通過，真實Service Worker公開素材快取測試通過。全部使用合成帳號／MemoryDB／隔離SDK，直接前端Firestore寫入會被測試拒絕，沒有正式資產操作。

新流程涵蓋近戰／弓箭等待與成功、失敗等級保留、雙擊一筆請求、+3可略過、減少動態、關閉時清理且交易只提交一次、未知網路結果不誤播失敗；320×568、390×844、402×874、440×956與852×393畫面內文／關閉鈕不被覆蓋或裁切。原回歸另驗證解除取消／單次退款、斷線重載查原ID不重扣、舊報價、資源不足、+9與出售原價格。快取在禁用HTTP快取後首載9個選定素材（含新2 SVG），再進入下載0，離開返回0；單檔更新只下載1，API仍每次取新。

可選錄影：設定 `REFINEMENT_ANIMATION_VIDEO=1`，Playwright需有ffmpeg。工作區使用既有 `/usr/bin/ffmpeg` 配合暫存Playwright路徑，沒有安裝或修改全域套件。驗證用Chromium，沒有宣稱實體iPhone／Safari已測，也沒有重跑與本次無關的全套後端Emulator。

隔離產出：`/tmp/nexus-refinement-ritual/summary.json`、各階段PNG與WebM；可分享MP4：`/workspace/exports/gugu-refinement-ritual.mp4`。影片及截圖只含測試村落，未將私人玩家快照或營運證據包加入畫面或Git。

## 正式網站發布（使用者追加核准）

2026-12-01（台灣），使用者明確要求「發布正式網站」。以當時遠端main `5415cb39e50e9716f07e64a4a3b28aeaad85845b` 為父，建立獨立發布提交 `80c0469c7dbc6a0f0e8a156294983863ffdeb928`，已以非force快轉推至main；遠端ls-remote確認一致。實作來源為 `5882706bcb80c568c5d845f433f5403c6546a62d`。

正式提交僅包含上述8個runtime檔，逐檔bytes與已驗證來源一致；沒有整支合併發布分支。發布工作樹驗證JS語法、248筆art檔案hash與revision一致，並確認首頁dashboard.js／style.css內容完全保留。沒有部署Functions／Hosting／Rules、操作玩家資料、修改准入或接續移轉；main不包含本輪測試、文件或營運工具。

公開網站：`https://duncanyen.github.io/kids-checkin/farmgame.html`。本環境對8個公開artifact GET皆無法建立連線，原因為 `Tunnel connection failed: 403 Forbidden`；GitHub Pages latest-build API亦Forbidden。故已確認Git發布，**尚未從本環境確認Pages建置完成、公開8檔雜湊或已安裝PWA更新**。沒有因讀回失敗重送發布，亦沒有繞過網路限制。待使用者正常更新／重開遊戲後驗收近戰、弓箭與成敗儀式；不要清除尚未完成交易的本機資料來強迫更新。
