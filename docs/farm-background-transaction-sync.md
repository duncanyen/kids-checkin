# 遊戲交易背景同步（2026-12-02）

使用者回報操作遊戲時出現「交易結果確認中／下一筆：先前操作／尚有1筆交易需要確認」，要求移除該確認頁。

程式確認的原因是：原安全層將逾時或舊 pending 記錄直接轉成阻擋式 modal，連常見暫時性回應遺失都要求玩家按「確認原交易／以原請求重試」。尚未取得該正式瀏覽器的 pending action 或原始錯誤，不能斷言其特定交易是否已提交。

## 修改

- 移除上述恢復 modal 及兩個手動按鈕，改為小型、無按鈕、不攔截觸控的「正在同步遊戲資料…」提示。
- 原操作逾時先查 getFarmTransactionResult；若收據已完成，直接將權威結果傳回原呼叫者。只有查詢，不補送買賣、精煉、獎勵等原操作。
- 暫時 pending/unknown 時保留原始 journal，有限次背景查詢；網路 online 或重新聚焦可再次喚醒查詢。結束頁面取消 timer。
- 排除目前還在正常執行的請求，避免將併發操作誤認成遺留交易；允許既有安全資料讀取。同步完成後自動恢復尚未完成的進場確認。
- 新建 journal 尚未進入 transport 就失敗時移除該未送出的新紀錄；既有未知紀錄不得因此刪除。
- 版本更新、跨分頁和失效戰鬥頁面仍保留其必要保護。

未知收據並非「沒有扣款」證據。若始終無法確認，部分寫入操作仍暫停，不能透過隱藏頁面就解除交易一致性保護。本次沒有清除正式紀錄，也沒有回復、補發、重送或資料移轉。

## 驗證

27 項 Node 測試通過：原ID保留、跨農場隔離、未知不重播、已提交回應遺失自動查回、並行正常交易、不影響進場/更新/舊頁面保護。

真實 Phaser 商店＋真實後端 service＋隔離 MemoryDB/SDK 瀏覽器測試：

- 買武器已提交但回應遺失，只扣一次 2,000 金幣，查回完成收據，不顯示確認 modal。
- 收據暫時回 unknown，顯示不攔截觸控的小提示，背景查回後自動結束；沒有第二次買武器呼叫。
- 重整帶有舊 pending 的頁面，查回已提交收據、自動進場，沒有再次扣款。
- 320px 畫面提示及原本版本更新保護正常。

執行：

```sh
node --test tests/farm-safety.test.mjs tests/farm-entry-encounter.test.mjs tests/farm-battle-page-client.test.mjs tests/farm-startup-diagnostics.test.cjs
node tests/farm-entry-client-recovery-browser.cjs
PWA_SAFETY_TESTS=1 FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs
ENTRY_RECOVERY_TESTS=auth FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs
```

這些驗證沒有連正式 Firebase 或操作玩家資料。截圖與測試摘要位於 /tmp/nexus-pwa-safety/game。

## 發布範圍

僅玩家前端 safety-runtime.js、safety-ui.js、MyFarmScene.js、client-release.js 四檔，以最新 main 為父建立獨立提交，不合併整個發布分支。client release：20261202-background-sync-v1。後端、Rules、管理站與功能准入不變。

發布紀錄：實作／測試提交 417da8a 已推原發布分支；獨立前端提交 6a6e53c718ba141778e43574542d6e0c898e7235 已推 main，ls-remote 核對一致。公開 Pages 的 client-release.js GET 回 HTTP 403，本環境無法確認 Pages 建置完成或玩家既有 PWA 快取；不能將 Git 推送等同公開檔案驗證。請從原遊戲入口重新載入驗收。未執行正式交易。
