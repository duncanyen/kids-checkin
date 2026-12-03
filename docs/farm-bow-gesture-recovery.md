# 怪物戰鬥拉弓途中失效修正

2026-12-03（台灣）。使用者回報各怪物戰鬥常拉弓到一半失效。先確認遠端main已為8d8e22f741e630a179f3cfc5d6a0ed6f44aaf58c，包含先前網路逾時／deadline輸入恢復修正；本輪不能把問題當成尚未發布前次修正。

## 重現與修正

原ArcheryControls.layout收到farm-viewport-resize一律cancel；真實Phaser測試在按住滑鼠／觸控拉弓中發送相同尺寸通知，立即清掉drag、放開不發箭，新增回歸在舊程式確實失敗。本輪改為保留同一pointer，重定位弓與origin後重新瞄準，實際canvas改高也不丟棄正在拉住的手勢。

此外原gameout及任何pointerupoutside都取消手勢；現在忽略其他pointer，按住時離開canvas仍保留，原pointer放開可發射一次。OS touchcancel或遊戲失焦安全取消，不自動發箭，下一次正常手勢可繼續。第二個pointer不能覆蓋第一個拉弓指標。

原verified pull直接採用projection.from(pointer)，拉超過canvas轉成y>844或x越界會被原伺服器INPUT_SHOOT_ORIGIN拒絕。前端boundedArenaPull限制在原390x844邏輯場地，彈道預覽及送出用同一pull，保留1050速度上限與250ms射速；不放寬伺服器驗證。新增測試同一越界pull原始值被伺服器拒絕、前端限界後按原協定成功。

弓圖示每幀setTexture且未隨263x272／282x295／320x320原圖重設互動範圍，造成顯示尺寸與可按範圍不一致；改僅換裝時更新，統一88x88及整個新frame互動區域，不讓可見弓一部分點不到。

這些條件均可隔離重現；沒有使用玩家裝置／正式錯誤堆疊，不能斷言涵蓋所有平台或所有斷線。原安全分頁／同步阻擋／戰鬥期限／武器持有與冷卻保留，沒有解除服務端拒絕。

## 驗證

- node --test tests/farm-archery.test.mjs tests/verified-input-client.test.mjs game-admin/tests/raven.test.cjs：20項通過，含原長延遲固定batch恢復、越界輸入限制及核心／身體傷害、去重與期限。
- node tests/farm-archery-repeat-browser.cjs：16組真實Phaser／滑鼠與觸控通過。三種弓legacy/verified各12組，每組18次正常發射、250ms冷卻、通知重算與實際resize保留、另一pointer/gameout不取消、失焦與OS取消不偷射且可恢復；另4組真實canvas外放開只射一次、verified pull仍合法。圖示88x88與frame互動區亦核對。
- VERIFIED_INPUT_TESTS=1 FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs：九種原怪物正常村落進場、共享位置／預測／原批次輸入／放棄頁面與手機平板尺寸通過。
- RAVEN_TESTS=1同工具：蝕月烏鴉實際滑鼠按住時插入viewport通知仍可放箭，後端確認扣血、390/320px、無pageerror通過。所有SDK／資料均隔離MemoryDB，不連正式玩家。

## 發布範圍

本輪只將js/farm/archery.js、archery-core.js、client-release.js三個前端runtime檔以現行main為父獨立提交。版本20261203-bow-gesture-resize-v6。保留main其餘樹，不整支merge發布分支，不部署Functions／管理站／Rules，不改鴉王數值／獎勵／精煉／白名單／統計／移轉或玩家資產。發布後以Git遠端及公開檔案核對，尚未完成的檢查需如實說明。

## main發布紀錄

修正來源da94a20b0a3ad5da31ca280d0e5a4ba0475c28c5。以8d8e22f741e630a179f3cfc5d6a0ed6f44aaf58c為父，在獨立worktree只提交三檔，發布2032a7731f8f3234e99a91108b83056d008f18d4並推main，遠端readback吻合。沒有合併開發分支，保留main首頁待辦卡片css/style.css與js/dashboard.js已發布變更（開發分支與main原有差異不帶入）。玩家遊戲runtime與已測來源逐檔相同。

GitHub Pages三個公開檔案查詢均URLError，執行環境無法連線，publicArtifactsVerified=false；不能將main成功推送當作已完成CDN／PWA實機驗收。證據及三檔SHA見farm-bow-gesture-publication.json。沒有重部署任何Functions、Hosting、Rules或讀寫正式玩家資料；玩家需重新載入／依原安全更新流程取得新前端。
