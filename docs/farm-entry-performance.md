# 咕咕村落載入與切村第一輪修正

2026-12-04。使用者回報初次載入／切村卡頓、到100%仍進不了村落。完成檢查、前端修正與隔離驗證後，使用者明確要求提交GitHub main；已以2032a77為父，僅發布8個效能修正前端檔及client-release版本檔，共9檔，提交e7bcabef22b3b4e2cbcf06a6bc6cb57eb1b98acf。不改後端、交易規則、玩家存檔、精煉、白名單或移轉。

## 已確認的程式問題

1. 所有拜訪呼叫farmPresentationAssets(...,{liveBreeds:true})，沒有該雞種也會下載silkie/bresse/onagadori完整atlas和蛋圖。改為只取實際hensState所需雞種。只有普通母雞的村落可省5,309,018 bytes（5.06 MiB）壓縮圖片／atlas JSON；三張未壓縮RGBA atlas合計約18 MiB，不等同實際GPU總用量或量測FPS。
2. 進場仍在等安全同步時可直接progress(100)，而載入進度條沒有長等待提示。現在一般progress最多99%，只有complete才顯示100%；再次錯誤也不沿用前次完成的100%。20秒尚未完成時顯示可等待／手動重新載入的提示，不自動重播交易。錯誤原有retry callback仍保留。
3. Visit建立100ms後便下載非必要偷蛋／清潔結果視窗素材，可能與必要進場素材及認證同時競爭。結果視窗預熱改為至少3秒後、進場已核對及idle時才執行；離開場景取消，使用者真正操作時仍由原lazy loader載入。
4. FarmAssetScene.pump遇到queue/start/動畫註冊例外可讓runningJob持續true、後續ensure永久等待。未知key先拒絕；job完成／失敗都卸下loader handlers、清除runningJob並處理下一項。沒有重送經濟請求。

## 即時更新與安全

Visit新收到的雞種／場景素材先載入，再提交視覺狀態；targetAssetsPending期間保留農場操作閘門。每個snapshot有revision及scene token，較晚的舊載入不得覆蓋新資料、離開場景後也不能更新新場景。資產失敗可重試最新snapshot，成功後解除該素材錯誤畫面。原群組資格／讀取權限／進場授權／怪物時鐘／交易ID與去重均保留。

Phaser.Game目前只在main建立一次；同頁切scene原本已共用texture cache，所以沒有把整個引擎重載當成已證實的原因。本次沒有改成可跳過授權的假快取頁面，也不強行開放等待中的操作。

## 隔離驗證

- 8項單元測試通過：必要素材、主題歸屬、進場操作閘門、原ID重試與拜訪流程。
- 真實Chromium／Phaser village presentation通過：延遲主題時留在列表、第一幀就是正確村落、回自己村落、反覆切村快取不重下載、未飼養雞種不預載、即時新雞種素材等待／新版snapshot優先、未知資產拒絕後queue可用、loader.start例外後下個有效job可恢復，缺圖不啟動怪物時鐘。所有Firebase／交易均使用隔離SDK及MemoryDB。
- 真實載入殼測試通過：未完成停99%、20秒顯示手動恢復、完成才100%、錯誤保留原callback與清理timer。
- 原client認證／相同交易ID逾時去重／延遲Auth不得送出過期交易瀏覽器測試通過。

完整farm-private-backend-browser回歸在戰鬥結算後等待清潔完成逾時；以f0eeeb4原版七個前端檔案覆蓋執行的基準也在相同位置逾時，故不列為本次新增回歸，也不宣稱整套已通過。COOP_CLEAN_TESTS新版在手動確認結果後等待視窗關閉逾時；原版則在同一逾時恢復情境、等待「確認結果」按鈕時逾時。這條整合測試尚不能證明前後完整行為一致。沒有為讓測試變綠去改交易或結算行為。

命令與輸出：

```
node --test tests/farm-presentation.test.mjs tests/farm-entry-encounter.test.mjs tests/farm-visit-entry.test.mjs
node tests/farm-loading-readiness-browser.cjs
node tests/farm-entry-client-recovery-browser.cjs
PRESENTATION_TESTS=1 node tests/farm-private-backend-browser.cjs
FARM_ENTRY_PERF_BASELINE=1 node tests/farm-private-backend-browser.cjs
```

需靜態伺服器localhost:8032、/tmp/kids-phaser.js及Chromium。presentation摘要與截圖在/tmp/nexus-village-presentation；測試warm visit數字僅為此隔離環境，不當成手機或正式Functions延遲保證。未在正式玩家裝置重現，未測正式後端cold start，不能保證所有100%等待或所有掉幀已根治。

下一輪正式驗收要看手機冷載入、弱網、連續切村、20秒後的實際等待階段；若等待來自後端授權／未確認交易，需依實際分段耗時另查，不關掉交易保護。

## main發布核對

2026-12-04：遠端main已核對為e7bcabe，client release為20261204-village-entry-performance-v1。以實際main候選在localhost:8036重跑village presentation與載入殼瀏覽器測試均通過；保留main原有首頁與其他來源。公開Pages檔案請求為URLError，不能宣稱CDN檔案已核對或手機已驗收。完整9檔SHA及範圍見farm-entry-performance-publication.json。未重送部署、未自動回復。
