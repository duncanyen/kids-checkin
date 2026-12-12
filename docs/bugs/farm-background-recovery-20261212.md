# 主頁「正在同步遊戲資料」長駐修正

> 此為第一版歷史紀錄，已部署但保留全域交易鎖，不能完整修復舊 unknown 阻塞。後續修正見 [逐筆交易恢復](transaction-recovery-locks-20261212.md)。

第一版準備時：正式 main 查核版本 `f0a9695cf286f8b59222fb3d48e0ef50dd857344`。分析可重現下列程式缺口；未讀取受影響玩家的瀏覽器紀錄或正式收據，不能聲稱已定位每個玩家的個別原因。

## 可重現的原因

1. `transaction-journal.js` 會保存 acceptMerchantOrder／deliverMerchantOrder，但目前已審查的部署版 `farm-recovery.cjs` WRITES 缺少這兩種動作。已完成的商人交易因此仍可能收到 invalid-argument，不能取回原收據。
2. `safety-runtime.execute` 在進入 work 以前就 journal.begin；work 裡的 send 又會先等待 battlePage.open、Auth 橋接及頁面協定準備。準備逾時時，真正的購買／收蛋尚未送出，卻留下原操作的待確認紀錄，後端一直找不到收據。
3. 背景 recover 的 for 迴圈遇到一筆錯誤就直接 throw，後面其實已完成的收據也無法清理。showRecovery 則會把一般背景查核顯示為持續掛在主頁的同步提示。

## 修改

- `createBattlePage.prepare()` 複用同一個 open Promise，不會額外註冊另一個戰鬥頁面。backend-client 把 prepare 傳給 safety runtime，在持久化經濟交易之前完成前置驗證。原操作仍只送一次，頁面、版本及分頁所有權檢查保留。
- 查核流程會繼續確認其他收據。一筆 unsupported／temporary failure 不阻止後面 completed／rejected 的收據清理；更新、過期頁面、身分範圍、Auth／權限及限流錯誤仍立即停止。
- 收據查核改為安靜背景作業，不再掛「正在同步遊戲資料」主頁提示；既有重試次數保持有限，沒有新增逐擊呼叫、定時永久輪詢或自動重播經濟操作。
- pagehide 後的晚到成功／失敗都不再修改舊頁面的日誌或重新開啟提示。
- `scripts/lib/receipt-recovery-source-patch.cjs` 只在部署來源的 WRITES 補上兩個商人操作，不改查詢的所有權／fingerprint 驗證及 unknown 語意；未知上下文與重複套用會停止。

**真正不明的交易不會直接刪除、當成成功或自動重新扣款。** 已存在的舊 unknown 紀錄仍須由伺服器收據核對；沒有足夠證據時，相關經濟操作保留安全限制。前端修正能避免新的 preflight 假待辦，但不能證明每一份舊 unknown 都沒有執行。

## 驗證

- 43 項 Node 測試通過，含原分頁協調／進場／戰鬥頁面測試、新增的前置逾時無假收據、異常收據隔離、晚到回應清理，以及後端商人原收據查詢、範圍／指紋防偽與前後端操作清單相容。
- 瀏覽器測試使用真實 safety UI、進場方法及 page preflight，模擬舊收據與 Auth 逾時：可進入農場與戰鬥，首頁沒有同步提示；新經濟操作未在準備失敗時送出，原收據未被自動重播，無頁面錯誤。
- 後端測試在隔離環境執行保留的已部署讀取器 fixture 與受限修正，不連正式 Firebase。fixture 依賴的私有武器／精煉模組以只供測試的路徑 stub 隔離；這些測試不宣稱重測完整精煉結算。

```bash
node --test tests/farm-safety.test.mjs tests/farm-entry-recovery.test.mjs tests/farm-battle-page-client.test.mjs game-admin/tests/receipt-recovery.test.cjs
node tests/farm-entry-recovery-browser.cjs
```

## 發布範圍

後續須對現行台灣 FarmTransaction 的來源 ZIP 執行受限補丁並後檢，再發布 safety-runtime.js、battle-page-client.js、backend-client.js、client-release.js。沒有必要更新營運中心或其他 Functions。保留玩家資料、活動開關、精煉白名單及所有原交易編號；不能只刪除玩家 localStorage 或重跑舊發布工具。
