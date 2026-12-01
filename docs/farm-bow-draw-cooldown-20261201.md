# 弓箭連續拉弓中斷修正（2026-12-01）

## 重現與原因

使用真實 Phaser 3.60.0 與 Chromium 指標事件載入正式 `ArcheryControls`，沒有連線 Firebase。正常每次間隔超過250ms的射擊可持續操作，觸控取消後也能重新按住；改為上一箭放開後立刻開始下一次拉弓，即可重現。

原 `pointerdown` 在 `scene.time.now < nextShot` 時直接返回，沒有建立drag。冷卻結束後，移動／放開事件仍因缺少drag被忽略；持續按住不會恢復。原始碼測得第二次按下時now=582.6、nextShot=799.2，ready=true、bow.input.enabled=true，仍無drag。切換武器所耗時間通常已越過冷卻；實際恢復並不需要重設武器或重新載入資料。

新獨立測試先在未修正程式執行，於`shortbow/mouse/false: cooldown must not discard the next draw`明確失敗。這是已重現的輸入問題；不代表排除所有實機、網路或特定裝置上的其他原因。

## 修正

- `js/farm/archery.js`：開始拉弓時不阻擋冷卻，立即顯示預估彈道；放箭時才檢查原250ms間隔。未滿間隔就放開會取消該箭，不排隊、自動補射或新增請求。
- 冷卻內開始、持續拉弓至冷卻結束後放開，可以正常射出，不用切換武器。
- 未裝備弓、戰鬥未就緒／已結束仍拒絕；維持原後端射速及命中驗算、原合併攻擊方式。
- `js/farm/client-release.js`：相容版本標記為`20261201-bow-draw-cooldown-v1`，供後續安全更新識別。

## 隔離驗證

新增`tests/farm-archery-repeat-browser.cjs`：真實Phaser與滑鼠／CDP觸控，覆蓋短弓、獵弓、聖騎士弓，舊射箭路徑及inputProtocol 1路徑，共12組通過。

每組檢查第一次射箭、10ms後開始下一次瞄準並持有至250ms放箭、過早放箭不能增加箭數，以及再連射12箭全程不切換武器。另測縮放取消與重新拉弓、觸控中斷後再次拉弓。此獨立測試的協定1傳輸使用stub，只證明UI及放箭閘門；後端權威與實際戰鬥另由既有整合測試覆蓋。

以下32項單元測試通過：

```sh
node --test tests/farm-archery.test.mjs tests/verified-combat.test.mjs tests/verified-input-client.test.mjs tests/combat-entry-hit.test.mjs tests/farm-safety.test.mjs
node tests/farm-archery-repeat-browser.cjs
```

初跑發現`verified-input-client.test.mjs`既有案例仍要求「抵達前109999ms拒絕」，與先前已上線「畫面可見即可攻擊」規則衝突；僅調整測試為startedAt前99999ms拒絕，接著109999ms可正常命中及合併送出。沒有修改進場戰鬥程式。

既有`farm-archery-browser.cjs`初跑在商店買弓的`Bow shop prices/inventory`斷言失敗，尚未建立射箭控制；該舊fixture與目前商店／玩家架構不相容，此測試不列為通過，也沒有為通過它改變正式商品流程。本輪以新增獨立UI測試與目前可信任戰鬥整合測試分別驗證。

目前可信任戰鬥整合也已通過：本機8032靜態伺服器配合`VERIFIED_INPUT_TESTS=1 node tests/farm-private-backend-browser.cjs`，真實Phaser、現行後端service及MemoryDB，九種怪物皆完成一般村落進場、即時預測、後端命中與原合併傳輸核對；包含飛行怪物實際拉弓、320／390／768寬度、勝利單次獎勵與離場不發獎。沒有使用正式Firebase資料，也不宣稱這是正式或iPhone實機結果。

## 發布範圍與驗收

目前只提交原發布分支，沒有更新main／GitHub Pages、Functions、Rules、Hosting、玩家資料或精煉設定。後續正式發布僅需`js/farm/archery.js`與`js/farm/client-release.js`兩個玩家檔案，以當時main為父保留已上線武士刀商品、排行與其他更新；不需重部署B1／B2／B3或兩區FarmTransaction。

正式前端另經核准發布後，安全更新並驗收：對飛行怪物連續拉弓，上一箭剛放開即可重新瞄準；冷卻後放箭有效，快速點放不會繞過射速，戰鬥傷害與獎勵仍由原後端確認。Chromium不代替iPhone／Safari實機驗收。

## 本次正式前端發布紀錄

使用者後續明確核准發布main／GitHub Pages。以當時遠端main `4a3f4e41a6834537188f9d46b8f1463dd44b06cf`為父，建立獨立兩檔提交`84a7093f4e023f229e0970e8963443da4f143e40`，已推main且git ls-remote確認一致。兩檔blob與已驗證修正`b72ceb7958b94a5e37f8a53a91b9fb7f07c38385`完全相同，其他檔案沿用當時main，沒有整支合併發布分支。

GitHub Pages兩個公開檔案GET均在CONNECT階段被目前環境代理403拒絕，未取得網站HTTP回應；此結果不代表網站回403，也不代表Pages更新成功或失敗。公開artifact核對及玩家實機連射驗收仍待確認，不自行重送發布或回復。

預期SHA256：`js/farm/archery.js`＝`3d269ccd327c3b6dc57f27b361ddd0e39694c9e752d96a1ed7a863e92238c5e7`；`js/farm/client-release.js`＝`d1051433a68dd9e379383aff28dc31992ac5affe71e3363662382a30336b4a58`。未部署Functions／Rules／Hosting，未變更正式資料、設定、白名單或功能開關。
