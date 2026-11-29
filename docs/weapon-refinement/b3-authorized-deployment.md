# B3 已核准單次營運中心 Hosting 部署

2026-11-29（台灣）。使用者在「僅固定候選營運中心網站、保持開關不變」的確認後要求執行下一步，視為本範圍核准；不再詢問同一授權。B2已通過，保持既有結果。**本工作區完成工具及隔離驗證，正式部署尚待使用者已登入的 Cloud Shell 執行，沒有宣稱已上線。**

## 固定內容與命令範圍

來源 `7209a85730d6d42b1c067e8f6f9fd9700f9b5d38`，沿用 `/home/duncan_yen/nexus-admin-approved.IH6XC5/run/hosting-prep` 的十個網站檔。工具內固定逐檔 SHA256、完整 hosting 設定與 target JSON；有缺檔、額外檔、symlink、Functions 或 rewrites 設定即停止。只接受 Node22／Firebase CLI14.18.0，不安裝 npm、不用 force。

實際命令只有 `firebase deploy --project=homebasedb --config=<獨立目錄>/firebase.json --only=hosting:nexus-game-admin --non-interactive`。不重送 B1、B2，不改 Auth、IAM、Rules、玩家 GitHub Pages、玩家資料或營運設定／功能開關。公開精煉管理頁不等於開啟精煉交易。

## 單次執行與後檢

工具 `scripts/deploy-approved-b3-hosting.py` 使用 SHA 固定的 B2 core 作為唯讀工具庫；可將相同 core 下載為同目錄 `b3-core.py`。不使用該庫會排除 B2 的舊 snapshot；本次包含**所有** Functions，保護 B1、B2 及其他既有服務。

部署前核對 site、live version 仍是 `sites/homebasedb/versions/a1c8db8ea7bb3871`，回復版本為 FINALIZED。保存所有 Functions canonical metadata（僅 eventFilters 排序正規化）、每個 Cloud Run invoker policy 與 project IAM 的雜湊；八個 B2 observer 必須 ACTIVE 且四個 runtime 參數符合已驗證值，包含 statistics=false、release-control=false。這是 metadata 讀取，不掃玩家資料。

將紀錄保存於私人證據目錄，以 HOME `.nexus-b3-hosting-attempt.json` 及跨程序鎖防重送。標記在真正命令前落盤；中斷、CLI 失敗或結果不明皆不自動重試／回復。不應刪除標記來重送。

部署後核對新 live／FINALIZED version、舊回復 version 仍存在、所有應用檔 gzip hash、實際公開 URL 的未壓縮 SHA、CSP／headers／routing，以及全部受保護服務與 IAM 未變。gzip hash 使用相同 Node zlib level9，已與 CLI 的 stream 演算法對照，不能誤用未壓縮 SHA 比對 Hosting API。只容許額外 Firebase 保留 init.js/init.json，不用總檔案數假定內容。

成功狀態 `B3_HOSTING_DEPLOYMENT_VERIFIED` 只代表此範圍自動後檢通過，人工新版登入驗收仍 PENDING；不能標成精煉正式發布或實際事件／通知測試通過。若 CDN 尚未更新、REST 權限／網路異常或發現其他變更，保存錯誤，僅對原 evidence-dir 使用 `--postcheck-only`（同樣指定 hosting-prep），不能再部署。正式並行操作若改了任何服務會觸發停止，需人工判讀，不能改 hash 補成 PASS。

## 工具測試

`python3 tests/b3-hosting-deploy-tests.py`：10 項通過。涵蓋固定內容、格式相容、額外／遺失／變更／symlink、其他 target／Functions／rewrite 阻擋、精確 Hosting-only 命令、單次標記、所有九個測試服務含八個 B2 的保護及統計關閉、API 分頁與 hash／額外檔案、後檢成功／漂移且不部署、固定 core、真正 Node gzip stream 對照。

測試使用本機固定 Git 來源與假雲端 metadata，不是假造正式結果。遊戲與網站 runtime 未更動，既有真實 Firestore proof 應持續符合；沒有為工具變更重做正式交易或網站登入。

## 新版網站人工驗收與回復

自動後檢通過後，開 `https://homebasedb.web.app`，用原指定管理帳號登出再登入（更新 token），確認原管理功能可用、精煉管理頁與統計頁可讀，無資料時正確顯示無資料，刷新後沒有模組／CSP 錯誤。**不按發布、初始化、補算、啟用、發獎或修改設定。** 管理讀取可能有既有節流／稽核寫入，不宣稱 UI 驗收完全零 Firestore 寫入。

如有異常保留 console、release/version 與證據，另取回復授權後才執行 `firebase hosting:clone homebasedb@a1c8db8ea7bb3871 homebasedb:live --project=homebasedb`。不自動 clone、不回灌 Firestore、不回退 B1/B2 或撤銷原已授權 claims。
