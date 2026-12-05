# 已核准七農場准入：單次正式 API 發布

綁定唯一核准審查 `46db63b7dc2108753d48921369123c3c6ddc56f38e9dccaf564903e90a2213e1`；原私人審查目錄 `$HOME/nexus-seven-admission.MJJI4q/result/review`。

此工具不部署網站、Functions、Rules 或索引，不移轉／補發玩家資產，不修改 IAM／claims。公開 Git 分支只放工具與假資料測試；實際八個 Profile scope 僅放私人作業目錄。

## 為何分成 Cloud Shell 與營運中心

gcloud OAuth 登入與 Firebase 營運管理員登入是不同身分驗證。工具不建立管理員 custom token、不冒用 request.auth、不把本機服務模組當作正式發布，也不直接寫 `ops_refinement_release/current`。Cloud Shell 完成唯讀重檢後，產生一段只能在已登入 `https://homebasedb.web.app` 執行的私人瀏覽器程式。它使用網站現有 `/runtime.js?v=20261116-taiwan` 的 Firebase callable 及既有管理員登入；Token 留在網站 SDK 中。

## 已核准範圍及執行順序

1. `prepare` 驗證原審查檔雜湊與固定 12 檔來源，再重跑唯讀審查。只容許查核時間、個別 readTime 不同；七農場資產證據、revision、generation、所有 scope、三組參數、runtime、管理權限、現行發布等其他綁定都必須完全相同。改變即停止，不自動重新定義核准內容。
2. 若固定 requestId 的正式收據／版本／審計已有任一文件，停止，改查 `postcheck`。不刪除 attempt 證據。
3. 產生 `publish.browser.js`，有效時間五分鐘。請先登入營運中心，再執行 Cloud Shell 前檢以便在期限內完成。這是發布前查核，不是鎖住七農場；最後 API 交易另驗成員、V2 投影與 revision。不能宣稱跨機器查核與發布是同一個 Firestore 原子交易。
4. 在營運中心的開發者工具主控台執行產生的程式。瀏覽器核對 HTTPS origin、原審查／設定證據雜湊、指定 Firebase 管理員、未過期前檢，取得正式 `refinementReleaseStatus`、兩次 `refinementOverview`、正式 `refinementPreviewRelease`。所有旗標、參數及預覽雜湊需吻合原核准。
5. 寫入瀏覽器本機 attempted 標記後，**僅一次**呼叫 `refinementPublishRelease`。不再詢問同一核准，不自動暫停或回復。每次 API 仍由正式服務核對最新 Auth 帳號及 publish/risk claims，保留既有節流計數。不同裝置共用固定 requestId，由後端交易收據保證不重複發布。
6. 成功或回應不明均只查一次正式發布狀態。若 browser attempted 標記存在，拒絕重新送出；不清除此標記繞過流程。結果顯示 `PENDING_CLOUD_POSTCHECK` 代表尚需 Cloud Shell 對帳。
7. `postcheck` 是純讀取：核對 revision 5、固定預期 version、完整八個 scope、五旗標、不可變版本、固定 request receipt、audit、三組設定及戰鬥設定、三批移轉收據、四個 runtime 與八個統計仍關閉。只有全數符合才標示 `SEVEN_ADMISSION_PUBLICATION_VERIFIED`。

原測試農場保留，新增：`wJOpq0uAnXvO4ezZ1IK9` 的 cindy／duncan／ethan／nelson；`SJxQm2XqOt7pl366Igcg` 的 Nick／mama／papa。instances／refinement／combat／stoneSources 保持 true；reset false；統計不改。

## requestId 及中斷處理

固定 requestId 為 `seven-` 加原審查雜湊，70 字元，符合 8–80 限制。固定 version 為 `release-` 加 `sha256(adminUid + ':' + requestId)`。核准不會因前檢讀取時間更新而變成另一份核准，條件變動則不沿用。

前檢過期且**尚未執行瀏覽器發布**：原包保留，可另產新私人輸出重新跑前檢。已送出／結果不明：只能 `postcheck`，不得清除標記、自動重試、重建 requestId 或執行暫停／回復。若對帳顯示未發布，也需先確認原因，不能直接重新送出。

發布後玩家可能合法精煉或買賣，因此後檢不把後續玩家資產差異當成必須恢復舊快照，也不宣稱再次證明完整資產／金流歷史。暫停方案仍需另外核准，且會影響全部八農場。

## 測試

- `node --test tests/approved-seven-publication.test.cjs`：真實雜湊驗證、唯讀時間差、變動阻擋、身分／origin、五分鐘期限、正式預覽一致、一次送出、lost response 只讀對帳、不自動暫停／回復。
- `FIRESTORE_EMULATOR_HOST=127.0.0.1:8095 GOOGLE_CLOUD_PROJECT=demo-nexus-private-farm node --test tests/approved-seven-publication.emulator.cjs`：正式 Admin **服務層**與 Firestore Emulator，核對 current／version／request／audit、一致八 scope、玩家資產保留、冪等，以及使用舊 token 時最新 risk 被撤銷或帳號停用仍拒絕。測試不冒稱已對正式 Firebase callable 執行發布。
