# 已核准七農場准入：單次正式 API 發布

綁定唯一核准審查 `46db63b7dc2108753d48921369123c3c6ddc56f38e9dccaf564903e90a2213e1`；原私人審查目錄 `$HOME/nexus-seven-admission.MJJI4q/result/review`。

## 使用者指定的表單流程（目前優先使用）

改用 Cloud Shell `form` → 營運中心按鈕 → Cloud Shell `form-postcheck`。**不需要 F12、Console、下載或執行 JavaScript。** 原核准範圍、旗標、原因與雜湊不變，也不需再要求同一份核准。

`form` 用固定 15 檔來源重檢原私人審查，沿用同一套「只容許查核時間及 readTime 不同」的比較。輸出八列 Profile ID／群組／帳號，原有一列標示保留，新增七列按照原審查選取順序排列；同時列出核准旗標、發布原因、revision 4 → 5 及應一致的 confirmationHash。私人 txt／json 以 600 權限保存於 Git 外，不產生瀏覽器程式、不發布。

重新整理營運中心 → 武器精煉管理 → 白名單與發布控制。確認只有原有一列，依輸出新增七列並完整複製原因，保持四項開啟、解除關閉。填好表單後、按預覽前再執行一次 `form` 唯讀重檢；可重複執行，未發布時只做讀取。若檢查結果變動即停止，不自動變更原核准。按「預覽白名單發布」，核對八列與 confirmationHash，再按一次「確認白名單發布」及網站原有確認視窗。

表單沒有可強制執行的本機五分鐘期限，工具不宣稱能替手動按鈕鎖住農場。正式 Admin API 仍在其交易內核對成員、V2 owner 投影、前提與 revision；Cloud Shell 的完整資產指紋核對與後來的按鈕發布並非同一原子交易。不要改寫舊到期時間，也不要繼續使用舊 Console 程式。

`form-postcheck` 不猜測 UI 的 UUID requestId。它從 current 的確切版本讀取該版本審計，核對原核准管理員、`release-sha256(adminUid:requestId)`、request receipt fingerprint／response、不可變版本 before、審計 before／after／時間、全部八 scope、旗標與原因、三組設定、戰鬥設定、三批收據及 runtime。收據原始 config 的 allowlist 排序須符合列出的表單列序；也接受原已準備程式的排序，但不放寬旗標或 scope。尚未發布的 revision 4 不會被誤判通過；對帳錯誤只回報，不發布、不重送或回復。

只有出現 `SEVEN_ADMISSION_PUBLICATION_VERIFIED` 才表示正式後檢完成。發布之後不再使用 `form`；結果不明直接使用 `form-postcheck`。以下舊 Console 流程僅保留歷史說明。

前檢失敗診斷會同時保留 code、message、details、停止階段、來源 stack frame 及已完成的唯讀檔案，不再用 `code || message` 丟失數字 gRPC 錯誤的訊息。診斷會遮蔽 Bearer／access_token／refresh_token／id_token，寫入私人 `failure.private.json` 並由 launcher 顯示安全欄位。數字 10 本身不能用來判定是哪份資產改變；先取得詳情，不加自動重試，也不放寬資產或發布檢查。

若正式 current 已超過預期 revision 5，舊 `form-postcheck` 的 early-return 不代表正式收據不存在。改用 `history-postcheck`：只讀取從核准 baseline revision 4 至 current 的最多 11 個版本（額外查詢上限 12），核對基準、每版 before／after、管理員與 requestId 派生版本、request fingerprint／response、時間、現行不可變版本與參數／移轉收據。發布與暫停分別重建 payload；顯示各版旗標與農場 scope，不以白名單八個就推論精煉已開啟。

此模式固定回報 `SEVEN_ADMISSION_HISTORY_REVIEW_ONLY`，即使歷史完整且當前設定符合，也列出 `additionalPublicationCount` 及 `singlePublicationApprovalSatisfied`。revision 6 不會被當成原單次發布的自動核准；不會重送、暫停、回復或清除任何證據。baseline 的收據不重查，會標示 `requestReceiptChecked: false`；revision 5 起才實際查 request 收據。完整金流與玩家後續資產操作不包含在此次歷史查核。

原始 receipt fingerprint 保留前端 allowlist 列序，發布後的不可變設定則會正規化排序。分兩次填表時，第二次前端會保留上一版已排序的三列，再追加其餘五列；這與從一列開始一次填完八列不同。歷史查核另比對 `PREVIOUS_ROWS_PLUS_NEW_FARMS`：保留前版仍存在的列序，依原審查的指定農場順序加入新增列。仍逐位元核對完整 payload fingerprint，不忽略旗標、scope、原因、confirmationHash 或 revision。輸出 `rawRequestMatchedOrdering` 記錄實際吻合的候選；找不到吻合仍不通過。這只補足收據重建方式，不把兩次發布或不同原因文字改判為符合原單次核准。

若新增五列的輸入順序不同，對保留的前版列序之後的新增列作有限排列重建（最多八個 scope、七個新增列、5,040 組候選），標示 `PREVIOUS_ROWS_PLUS_NEW_FARMS_REORDERED`。仍必須完整命中正式 receipt 的 SHA-256 fingerprint；不接受僅語意相同但雜湊未吻合的收據，也不修改收據或原核准。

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
