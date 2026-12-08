# 愛乾淨母雞卡：現行版本發布

基準main 513335534844ee90de07935a06a82ba6914363bd；應用候選59218a819f589ddc7f1972777709445b972e0e70。舊工具PLAYER_BASE=663ed7a已過期，不提供舊版部署指令。新候選只更新13個圖鑑相關前端，素材快取以現行所有288個素材重新產生，保留水豚、拜訪、三倍速度、40秒、偷蛋寶箱及遊玩時間。豐收油畫卡面保留。

能力：減少**產蛋新增髒亂**10/15/20/25/30%，保留小數，不清除既有髒亂，也不直接修改生病機率。保護卡冊的最高階生效，不同類型分開，合成3/3/3/2且100%成功。未持有問號卡及翻卡資訊延用既有介面。

尚未完成台灣區域整併與舊客戶端退役；本次需要所有既有可能寫入產蛋／獎勵的服務理解新卡片和小數格式，所以更新兩區共8個既有FarmTransaction/Admin/Redeem/DailyChallenges。各自只更新card-catalog.js、poultry.js、cards.cjs；只有兩區FarmTransaction另外增加目標卡片可信任投影的guard。不將Admin/Redeem/DailyChallenges較舊的戰鬥交易檔覆蓋掉。來源之外環境、IAM、Rules、其他Functions、資料庫結構與既有遊戲參數不修改，不趁本次刪除新加坡。

發布依序為八個Functions來源／參數／權限後檢，再以既有Hosting內容為基準的三檔覆蓋（僅管理中心卡片編輯區及cache版本，保留報表等其他修改），最後選定13檔玩家前端推送main並核對Pages。保存每個來源ZIP及metadata的時機改為比對前，故準備失敗仍可診斷。已確認根工具與嵌入Hosting helper所有全域名稱完整；補齊舊工具缺少的rulesSha256綁定。移除與本次無關的王弓數值必須相等檢查，仍完整保存與比對原設定，不修改武器數值。

## 啟用

工具不會自動改卡片設定。發布成功後在營運中心「圖鑑卡掉落管理」編輯，按「套用共用5%・兩卡均分」，填原因後儲存。共用池每箱最多一張，豐收母雞卡單箱2.5%、愛乾淨母雞卡單箱2.5%，合計5%；各卡階級90/9/1/0/0。舊寶箱依原schema1快照，不追補新卡。

## 驗證

- 以/tmp/capybara-visit-validation相容的已上架水豚完整後端增補本次四個模組，新的/tmp/clean-card-current-validation通過67項測試：卡冊保護、共用5%單抽、五階小數髒亂、合成、拜訪水豚、近戰／弓箭、跨群組獎勵、偷蛋5%寶箱、舊寶箱結算與冪等；MemoryDB隔離，未存取正式玩家。
- `python3 scripts/test-release-clean-hen-card-current.py`：8項離線測試；完整prepare不寫雲端、所有全域名稱與Hosting helper、不確定部署不重送、八區後檢先於Admin與玩家發布、來源保留、現行水豚素材／前端保留。來源基準可用CAPYBARA_RELEASE_TEST_BASELINE環境變數指定。
- 卡片UI及美術沿用原愛乾淨母雞卡已驗證設計，本輪未宣稱重新完成正式瀏覽器或端到端驗收。部署成功仍需人工檢查卡面、卡冊翻卡／合成與生效說明。

獨立提交標記.nexus-clean-card-current-v1-attempt.json與.nexus-clean-card-admin-current-v1-attempt.json；執行前也檢查舊.nexus-clean-card*attempt.json，有任何提交證據先查原作業，不刪除標記或另建目錄重送。準備失敗不需postcheck。

回退不能直接恢復不認識clean_hen／小數髒亂的舊後端。先停新掉落，保留已取得卡片、解鎖、數量與髒亂小數，審查相容回退；不刪除卡冊、不重發寶箱或恢復舊餘額。工具不自動回退。
