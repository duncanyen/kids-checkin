# 七農場准入發布審查（唯讀）

本工具準備發布及暫停方案，沒有發布、暫停、移轉、上傳、IAM／claims 修改或部署入口。正式查核須在既有 Cloud Shell 登入執行；開發環境測試不代表正式查核已通過。

## 固定範圍

| 群組 | 帳號 |
| --- | --- |
| `wJOpq0uAnXvO4ezZ1IK9` | cindy、duncan、ethan、nelson |
| `SJxQm2XqOt7pl366Igcg` | Nick、mama、papa |

Profile ID 從已核對的私人候選計畫取得，不使用 Firebase Auth 管理員 UID 代替農場 Profile ID。已完成的三批移轉收據與來源仍綁定原雜湊；舊移轉快照過期不會使已完成移轉失效，不重做移轉或匯出。

## 查核內容

- 固定第三批完成入口及其上游第二、首批來源／完成收據，正式區重新讀取三份收據與第二、第三批 rollout slot。
- 只查指定七農場的武器投影、owner、generation、journal、allocation、裝備與成員歸屬。有合法購買收據的後續買賣變動可通過；不能把目前武器還原成移轉時的數量。發現精煉狀態、未結算戰鬥、查詢上限或數量不一致則停止。
- 三組生效設定：精煉、材料來源、解除，核對 revision、版本、內容雜湊、生效時間及伺服器語意驗證。保留舊材料設定的形狀，沒有 raven 規則也不重新發布或補發。
- 現行白名單發布與不可變版本一致；預期仍為 revision 4、原測試農場一個 scope，四項開啟、解除關閉。若不同，停止重新審查。
- 台灣／新加坡四個 Transaction／Admin Functions 的主開關、來源參照、revision、環境雜湊；八個統計 Functions 仍關閉。使用既有 gcloud OAuth，核對實際 principal、既有權限與私人備份證據，不建立 ADC、不修改憑證。
- 指定營運管理員在 Firebase Auth 未停用，現有 read/edit/publish/risk 權限俱全。不修改 claims，也不宣稱已驗證瀏覽器的 ID token。
- 用固定伺服器發布模組執行本機預覽，強制 SDK readOnly transaction，只提供 get/getAll；任何寫入方法會被拒絕。預覽後再次核對設定與七農場資產，避免審查過程中的變動被忽略。

輸出目錄在 Git 外，檔案權限 600。`controls-before.private.json` 保存參數完整內容；各 `farm-*.private.json` 保存資產證據；`admission-proposal.private.json` 保存新 `reviewHash`、預覽 `confirmationHash`、精確 scope、發布及暫停 payload。摘要不輸出 Profile ID、登入 Token 或完整金流資料。

## 預定發布方案（仍須獨立核准）

保留原測試農場、加入指定七農場，總共八個 scope。共享旗標維持：

| 能力 | 發布後 |
| --- | --- |
| instances 個體准入 | 開 |
| refinement 新精煉交易 | 開 |
| combat 可信任戰鬥能力 | 開 |
| reset 新解除精煉 | 關 |
| stoneSources 新精煉石來源 | 開 |
| 八個統計 runtime | 關 |

這不是只開材料來源。現行共享旗標同時適用原測試農場與新增七農場，不修改參數價格、怪物數值、來源機率或發放既往獎勵。

審查通過後才提供新 `reviewHash`、正式生效參數雜湊、八個 scope 差異及預覽雜湊，單獨請使用者核准。當次不建立核准檔、不預先指定正式 requestId，也不執行 publish。

核准後的發布執行器仍須重新比對當時的資產／未結算戰鬥、設定與 runtime 雜湊、權限及 expectedRevision，再經正式 Admin 驗證流程執行 `refinementPublishRelease`；不可直接寫 Firestore 繞過發布流程。正式預覽不同則停止重新審查。單一固定 requestId 保留冪等收據；網路失敗只先查結果，不盲目重送。

發布後唯讀核對：current 與 immutable version／request receipt 一致、revision 只加一、舊 scope 保留且只增加七個、旗標精確一致、三組參數未變、統計與其他服務未變。人工驗收先做登入、材料顯示與無扣款的精煉報價；實際扣款交易另由玩家決定。

## 暫停方案（仍須另外核准，不自動執行）

使用既有 `refinementPauseRelease`，以當時最新 revision，關閉新精煉與解除，保留 instances／combat／stoneSources；若材料來源也有問題，另外明確選擇 `pauseStoneSources: true`。**這個暫停影響所有八個 scope，包含原測試農場。**

不移除白名單、不關閉後端主開關、不還原農場資產。`weapon-abilities.cjs:equippedAbilities` 以伺服器個體狀態讀取既得能力，沒有讀准入旗標；`farm-transactions.cjs` 在建立戰鬥快照時使用此能力，所以不能以回復舊農場快照處理開放後的合法交易。

發布後若尚無其他發布，預期暫停 expectedRevision 為 5；實際操作仍重新查 revision。停止新交易不撤銷已完成交易、既有加成或已鎖定的舊寶箱獎勵。發生資產疑義時另作唯讀調查與單獨修復方案。

## 驗證與限制

執行 `node --test tests/seven-farm-admission.test.cjs`；Emulator 測試使用專案 `demo-nexus-private-farm`、`127.0.0.1:8095`：

```bash
FIRESTORE_EMULATOR_HOST=127.0.0.1:8095 GOOGLE_CLOUD_PROJECT=demo-nexus-private-farm node --test tests/seven-farm-admission.emulator.cjs
```

測試涵蓋真實 Emulator 中後續購買收據、未結算戰鬥、投影漂移、三份完成收據、不可變發布、舊材料版本、預覽不寫入資產／發布／審計文件、過期 revision 及參數內容被修改。這不構成正式交易或所有裝置快取驗證，也不證明完整金流歷史。
