# 略過額外測試農場後的發布審查

日期：2026-12-01，台灣。使用者明確要求略過額外1～2個具名測試農場，繼續下一步。不再索取這些測試帳號；驗收矩陣記為SKIPPED_BY_USER_NOT_TESTED，不改成PASS，不擅自把原農場准入擴為全服。

## 已完成與目前狀態

- B1雙區相容callable、B2八個關閉統計觸發器、B3營運中心，部署後核對與原功能人工驗收已完成；不重做。
- 原農場移轉、個體倉庫被動驗收、精煉石來源／跨裝置／群組隔離已完成。
- 原農場大鐵鎚+9，receipt／wallet／state對帳無錯誤；石頭已觀測54產出-47消耗=7。完整金幣歷史來源仍未證明，不能以石頭算平代替全部資產對帳。
- 使用者回報按實際區間查得戰鬥後端300攻擊、20%兩率、獎勵一次；保留為使用者回報實測證據，未在本機冒稱重播正式事件。
- 原農場恢復精煉已由唯讀輸出讀回revision4、release-f00f74aa6f407c7caa2cbcf4209889531553b5834170fb1097f10d5f3677b7fe；23筆receipt/wallet、pending0、8個統計gate重新核對false。只開instances/refinement/combat/stoneSources，reset=false。
- 玩家倉庫UI已main f5cd360發布；使用者Cloud Shell核對9/9公開檔案符合，再回報畫面驗收正常。介面調整結案，不需再跑發布／人工驗收。
- 新增測試農場：使用者略過；不當成跨玩家驗收已完成。

## 下一步：自動唯讀盤點其他農場

工具`scripts/review-refinement-rollout-inventory.cjs`，不是資料移轉工具。從正式homebasedb的users collection-group讀最多501份投影文件，分析前500份；只投影farm武器schema／migrationState／generation、7項付費武器數量、裝備種類。**不讀玩家金幣、精煉石餘額、密碼、對話或完整Profile。** 根users文件只因collection-group出現，投影不含帳號／名稱；不能把根Profile當農場。

分類legacy/V2/staging/uninitialized/invalid，統計武器數量及目前單農場release准入是否仍保持。完整groupId+accountId路徑只存私人farm-inventory.private.json，summary只印聚合數量／問題，不含原始玩家識別。V2表示schema形狀，不代表owner/allocation/state已核對，不能自動列入可開放農場。

同一個readOnly transaction執行有界投影查詢及current release點讀；沒有set/create/update/delete、沒有migration、沒有requestId或有效寫入批准。最多501查詢文件+1點讀，重試可能另計；碰上限complete=false，不把部分數量當全服數量。不新增正式索引，權限／索引錯誤就停止。

原私人prepared只用來驗證SDK依賴與已知原scope，不延長舊移轉批准，也不授權移轉任何其他玩家。模型用已固定的前次pinned-model逐檔SHA驗證，不改原prepared。

測試3項通過：同帳號不同群組不合併、schema／負數／staging／查詢截斷保持明確問題、snapshot只投影指定farm欄位且readOnly／limit501，CLI拒絕apply。本機fixture非正式查詢，不虛構目前全服農場數量。

## 擴大正式開放前的具體門檻

1. 依這次盤點確定V1農場數與影響武器量，不能拿早期隔離備份27個farm當現況。
2. 尚未移轉的農場必須先完成正確Profile解析、backup時效及安全回復條件、來源指紋、裝備／數量dry-run。略過額外測試不代表略過其他玩家資料的移轉審核。
3. 現有移轉計畫每份最多50 scopes；現有release allowlist最多100，沒有global wildcard／穩定分群准入。可在既有規格內按明確農場批次，不得把all／*塞成uid；若超過100，需另設計與隔離測試，不擅改上限。
4. 完整金幣歷史、正式簽到第3／7天與新舊寶箱逐項結果、實機PWA／Safari證據缺口仍需列明或取得相應風險決策，不因略過1～2個帳號而全部自動解除。
5. 下一份具體方案分開：只讀dry-run→備份→批次移轉→資產對帳→准入預覽→單獨核准發布。這一輪沒有執行後五項。
6. 解除精煉、統計維持關閉；目前單農場正常精煉／已得能力／精煉石來源維持。不停用原玩家，也不將所有武器還原+0。

本階段結論：可繼續唯讀盤點與方案準備，**尚未核准或執行全服開放**。下一步依真實盤點結果提出具體批次，不要求使用者重新挑測試帳號，不重做已完成B1/B2/B3／原農場與倉庫驗收。
