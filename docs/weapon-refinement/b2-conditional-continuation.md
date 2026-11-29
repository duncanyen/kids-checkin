# B2 條件式續行：證明metadata僅順序變動，再確認既有retry政策

日期：2026-11-29（台灣）。B2原核准有效；B3未核准。使用者[實際診斷](evidence/b2-continuation-2026-11-29/user-diagnostic.json)已確認八個目標皆不存在，沒有非預期新函式，受保護Run IAM／project IAM／Hosting皆未變；四個舊函式metadata在立即重讀也變動，更新時間均早於此次操作。這證明raw metadata不穩定，**尚不能只憑摘要斷言一定是eventFilters排列**。

本次交付將「證明」及「續行」串成條件式工具；不需要使用者再取一次完整私有metadata，也不降低原先保護。若任何證明失敗，就停在唯讀階段，不送部署。

## 基準橋接的嚴格條件

1. 只接受原project/homebasedb、7209a85來源、八個函式、CLI exit1，且原log恰有首次retry確認錯誤、沒有create/update及source upload成功訊息的作業。原manifest必須通過既有固定SHA。
2. 完整inventory仍無八支，沒有額外新增／刪除，Run IAM／project IAM／Hosting與**原baseline**完全相符。
3. 每個舊函式，先比原metadata hash。不同時只排列eventTrigger.eventFilters（最多6個filter、720種排列），計算整份metadata hash；必須有一個排列**精確重現原hash**。其餘欄位、revision、環境值、secret binding、其他陣列全不改，不靠「時間看起來舊」放行。
4. 再讀完整inventory，所有函式在只排序此filter陣列後必須相同；其他值或資源真的有變就停止。
5. 成功後在新子目錄保留canonical eventFilters基準，模式CANONICAL_EVENT_FILTERS_V1；原baseline、attempt、CLI log、HOME單次席位及舊報告均不改。baseline-bridge.json逐項記錄原hash精確匹配或排列還原的證明。

這不是略過hash檢查，也不是把現況直接當新的可信基準。排序只針對無順序意義的Firestore filters，重複項目與所有值都保留。後檢依新mode排序，其他所有 metadata／IAM／Hosting仍做嚴格比對。

## 續行仍只有原核准B2

`scripts/continue-approved-b2.py`與SHA鎖定的`b2-core.py`配對使用。原root為`/home/duncan_yen/nexus-b2-evidence.qjERSB/result`。僅原HOME席位所指的作業可續行，需真實Cloud Shell TTY（不能pipe/tee/yes），CI非互動環境會拒絕。

- 仍使用Node22／Firebase CLI14.18.0、固定7209a85來源、原63檔manifest及四個true/true/false/false參數。只移除舊命令的--non-interactive，**沒有--force**、沒有新增selector或Hosting。
- 同codebase nexus-ops必須已有Firestore written服務，避免CLI將此視為首次整合服務而自動補project IAM。既有gcf-artifacts cleanup policy／opt-out也必須存在；不順便建立policy。必要API都只檢查已啟用。
- 重用原/tmp source；若已消失才重建新的/tmp。逐檔驗證，npm ci --ignore-scripts只在/tmp、cache亦在/tmp，不改B1／B3目錄。安裝後及送部署前再次驗證來源與完整橋接基準。
- 續行前以O_EXCL寫原root/retry-prompt-continuation.json及新retry-confirmed/attempt.json；同目錄鎖防並發。續行席位已存在時只允許postcheck，不因換目錄重送。
- CLI直接繼承終端stdin/stdout，**由使用者只對列出八支的已核准retry政策回答y**，不是再要求新的ChatGPT授權。若出現額外擴權、刪除、cleanup或其他詢問，Ctrl+C停止，不自動答所有問題。
- CLI結束／中斷都保存新exit code，再執行完整唯讀後檢。八支台灣ACTIVE、來源62檔、六個false常數、四個runtime參數、Eventarc條件、私有invoker及所有舊服務/IAM/Hosting皆須通過；收集仍false，實際事件與通知不冒充已測。

## 結果與保全

新證據在原root/retry-confirmed；原第一次失敗證據保留。成功為B2_CLOSED_DEPLOYMENT_VERIFIED、verifiedFunctions=8、statisticsEnabled=false。CLI非0但實際資源核對通過時仍分開標CLI_REVIEW_REQUIRED，不自動重送。

若途中停止／中斷，保留所有目錄，不刪HOME席位或續行marker。後續只用相同工具的`--postcheck-only`（仍傳原root）讀retry-confirmed結果，不需/tmp來源。基準證明失敗的訊息要先分析，不能自行force或覆寫baseline。

正式執行仍需使用者Cloud Shell；本工作區未取得正式憑證，**尚未續行部署**。交付訊息給兩份固定commit下載及單次執行命令，與以前的非互動工具不同，不要再次執行舊e7078c4原段落。

## 已完成隔離驗證

- [14項續行測試](evidence/b2-continuation-2026-11-29/continuation-tests.log)：core hash、filter排列還原、revision/filter值/其他陣列更動拒絕、重複filter保留、排列上限、原baseline保全、兩讀真實漂移拒絕、目標已存在／IAM變動拒絕、同codebase條件、精確命令／無force、續行防重、TTY及已知首次中止限定，以及完整語意後檢在順序變動通過／真實revision變動失敗。
- [19項原工具回歸](evidence/b2-continuation-2026-11-29/core-regression.log)通過。
- [真正CLI互動路徑](evidence/b2-continuation-2026-11-29/real-interactive-cli-contract.json)：未修改的Firebase CLI14.18.0／Node22.23.4在本機PTY上，以demo假backend實際顯示retry確認，輸入y後exit0。沒有force或非互動flag、沒有實際deploy或cloud API；避免只靠自製mock推測提示流程。
- 應用runtime沒有改動，既有66項真實Firestore來源proof仍符合；以上工具測試不是正式Eventarc或真實新八支部署的證據。
