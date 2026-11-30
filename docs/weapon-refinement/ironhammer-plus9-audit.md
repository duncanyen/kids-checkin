# 大鐵鎚 +9：單農場唯讀對帳

使用者回報：duncan／測試群，大約11點操作大鐵鎚至+9並打怪，現金幣404615、精煉石7。暫停後release-4438c939323a6a69bf9c1a47a4a095dc7d9a6f32a34b9dfb990668ce9239f397、revision3。這些是玩家回報，不是本機已讀回正式資料。11點的日期／上午下午尚未確認，不擅自選時間窗排除紀錄，輸出台灣時間供核對。

開放所有已發布等級原本就是現有准入行為，+9本身不證明漏洞。上一份10950金幣／1石是歷史快照，不是整段期間都無收入的證據。優先保持暫停、保留資產及歷史，不解除、出售、刪除、回到+0、補扣、重送或回復正式資料。

## 工具與範圍

`scripts/audit-single-farm-refinement.cjs`固定原scope，從原prepared綁定正確actor，僅用既有SDK讀資料。要求原runner／guard與前次審查helper的SHA；模型使用前次審查的私人pinned-model並重新驗證12檔SHA，不修改原prepared。不接受apply/project／啟用參數。

單一Firestore readOnly transaction讀Profile／群組成員、farm／owner／active battle、release；只查此owner的精煉receipt／wallet／intent及states、此完整農場身份的daily grants／redemptions／verified events／farm transactions、scope下的boxes，以及groupId+accountId的報表事件。每類limit501，只分析前500，遇上限必列缺口。沒有全服查詢、不增加索引、不補算統計。

私人evidence包含完整相關紀錄（可能含禮包等內容），0600且不得貼聊天／提交Git。summary只列對帳所需資料，不含Token或玩家Profile；武器及交易ID為技術關聯用，可只貼errors/gaps/totals/ironhammers/stoneSources給審查。

## 檢查

- revision3與指定pause版本、單原scope、instances／combat／stoneSources=true，refinement／reset=false。若不符列PAUSED_RELEASE_NOT_VERIFIED；不替使用者改設定。統計runtime本工具不重新查，summary明示statisticsRuntimeRechecked=false，保留前次驗證基準，不把它寫成新的雲端核對。
- receipt ID／transactionId／owner、重複交易；與wallet的fingerprint、action、receiptPath、金額及扣款前後數值一致。
- 每筆精煉intent已完成且歸屬、fingerprint、instanceId、expectedLevel相同；成功升一級、失敗不升級；依stateRevision重組各武器等級鏈。
- 每把state歸屬／generation／schema合法；歷史成功和失敗消耗分別與successfulRefineCost、failedRefineCost一致。若包含解除epoch，不用簡單加總宣稱通過，改列獨立對帳缺口。
- 列大鐵鎚當前等級、原始能力快照／最終能力、成功及失敗消耗；正常初始費用下9次成功應累計35000金幣／16石，失敗另計，不拿目前設定反推實際扣款。
- 列簽到／任務、禮包、開啟寶箱已記錄的石頭數及禮包金幣，列怪物結算、尚留存戰鬥receipt中的V5／inputProtocol／能力快照。這不是歷史所有碰撞輸入的完整重播，不能冒稱完整防作弊驗收。
- 原報表、禮包與帳本可能重疊，不相加當成完整餘額來源。永久保留FULL_COIN_AND_STONE_HISTORY_NOT_PROVEN_BY_PARTIAL_SOURCE_RECORDS缺口：帳本對得上，不代表全資產歷史已證明完整。

## 測試與讀取成本

新增4項MemoryDB隔離測試通過：實際測試精煉服務9次成功正確對出35000／16且唯讀前後資料完全相同；缺wallet／竄改算式會被偵測；身份撤銷停止、pause不符列錯誤；來源跨群組隔離與大額禮包收入不被誤判為漏洞。連同既有審查、准入、材料及合併攻擊測試共36項通過，非正式API／官方Emulator或實機結果。

10個查詢最多各501份，外加6個點讀，單次最多約5016份返回文件；空查詢及重試可能另計，具體費用依FireStore實際計費。不自動分頁到無上限，也不因缺索引就建立正式索引；權限／索引錯誤停止後另審。查詢上限可能令資料鏈不完整，須根據gaps另規劃分段唯讀，不能把截斷誤認為資產遺失。

## 結果處理

取得summary後先確認pause，再解讀錯誤與缺口。只有該工具檢查範圍內的ledger一致才是SCOPED_LEDGER_CHECKS_PASSED_WITH_LIMITATIONS，不是重新啟用授權。若有錯誤保留暫停與證據，追加唯讀定位；修復／補償／退款／部署／恢復精煉均需具體方案及另行核准，不自動執行。
