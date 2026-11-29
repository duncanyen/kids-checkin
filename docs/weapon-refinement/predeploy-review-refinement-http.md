# 更新部署前審查：新精煉與營運 API 真實驗收完成

> 最新：使用者已回報原有登入／收蛋／偷蛋／清潔／買賣裝備／每日／重登保存全部正常。B1相容部署、8/8來源驗證及人工驗收已完成；後續B2/B3與移轉／精煉開放未執行，不自動擴大授權。詳見[B1人工驗收收尾](b1-completion-report.md#使用者原有功能人工驗收通過b1收尾完成)。

> 最新：使用者已於/tmp完成固定候選準備，READY_FOR_CLOSED_DEPLOY_REVIEW、六個開關關閉、既有後端保留、8個實例檢查通過；尚未部署。下一步僅提交[B1四函式雙區部署授權審核](closed-compat-deploy-approval-review.md)，不是全服精煉GO或自動部署授權。

> 最新：修正版隔離農場基準已由使用者回報通過（27個V1農場、無錯誤／缺口、三個精煉集合為0）。匯出／隔離還原及限定基準前置已完成；尚未部署或開功能。下一步為[原正式Functions來源保全](closed-function-source-archive.md)，仍須審閱回退與其他前置，不把基準PASS當全服發布GO。

> 最新：使用者回傳單次正式Firestore PITR export已SUCCESSFUL，143,239文件／124,156,899 bytes。尚未確認metadata物件／隔離import與資產驗證，不等於全平台備份或部署GO。詳見[匯出成功紀錄](closed-compat-release-plan.md#7-使用者回傳正式pitr匯出成功)。

> 已準備[關閉功能相容發布包](closed-compat-release-plan.md)：固定363621c、B1四個callable雙區、備份／隔離還原與關閉狀態部署命令。176來源檔與既有測試proof相符，尚未執行正式備份／還原／部署；B2觀測器、B3 Hosting及玩家開放另行核准。

> 最新（2026-11-29）：使用者已執行審閱後的三個索引新增，回傳全部READY，索引前置條件通過。先前未建立／MISSING為歷史；整體發布仍NO_GO，未授權部署、參數初始化或移轉。詳見[完成紀錄](production-readonly-results.md#正式索引建立完成使用者回傳三項ready)。

> 最新結論（2026-11-29）：正式限定範圍唯讀盤點已完成，400／403解除，Firestore／Storage／RTDB Rules均與候選一致。確認缺3個索引、精煉參數尚未初始化；發布仍NO_GO，沒有部署或正式寫入。詳見[最終補查](production-readonly-results.md#最終補查唯讀盤點範圍已完成)。下文未取得結果等狀態保留為歷史。

> 第二輪正式補查仍為兩個索引400、RTDB403；前次候選修正未解除錯誤。改取過濾後錯誤說明定位，不修改正式環境。詳見[第二輪結果](production-readonly-results.md#第二輪修正尚未解除錯誤)。

> 最新：已收到第一輪正式唯讀結果；服務與Rules部分核對完成，複合索引400、RTDB403待修正工具後補查。詳見[盤點結果](production-readonly-results.md)。下文尚未取得正式結果為先前狀態；發布仍NO_GO。

> 2026-11-29 正式唯讀盤點已獲使用者授權；[盤點工具與邊界](production-readonly-inventory.md)已完成。本機無可用GCP登入，尚未取得正式結果，須由既有Cloud Shell執行；不把候選檔當成正式狀態。此授權不包含任何正式寫入或部署。


日期：2026-11-29（台灣時間）。僅 Step A 複核；沒有執行正式盤點、備份、部署、移轉、Rules／索引發布或開放玩家。

## 已解除的本機阻擋

新精煉／解除與營運中心的真實 Auth HTTP 權限、版本與交易驗收 **27/27**（其中新增21項）通過；8筆實際 demo 收據與8筆資源帳本一致。這份證據與原本直接呼叫 service 的測試分開，不使用假 Auth handler。詳見 [驗收報告](refinement-http-acceptance.md)。

本輪完整單元 **725/725**；FireStore 交易／候選 Rules **57/57** 重新執行。來源雜湊與目前測試版本相符。Cloud Shell 五服務既有合約9/9仍保留為使用者回傳的獨立證據，不混算為本機新30項組合已通過。

## 審查結果：NO_GO，尚不部署

| 項目 | 現況與後續 |
| --- | --- |
| 新 API 真實登入／權限／交易 | **通過**，審查工具 `refinementHttpVerification.verified=true` |
| Firestore 本機交易／候選 Rules | **通過**，審查工具來源 proof 符合 |
| 正式預設旗標 | 六項皆 false；本輪只對臨時副本及假scope開測試准入 |
| 正式專案／服務／已發布 Rules／索引 READY／Hosting target | 尚未正式唯讀核對；本機設定不能代替正式狀態 |
| 正式測試帳號與權限、移轉計畫來源綁定 | 程式與隔離工具已驗證，實際正式 scope／IAM／版本接受仍待核對 |
| 正式備份／隔離還原及資產對帳 | 尚未執行，需明確授權；demo 帳本不能冒充正式歷史證據 |
| 全階段回歸及版本相容簽核 | 保留先前瀏覽器時序、歷史 PWA artifact、舊 aggregate 戰鬥與新協定正式准入的限制 |
| 觀測器、App Check與正式成本 | 本輪未逐支驗收背景觀測器；Core HTTP 不驗證 App Check／正式網路或帳單 |
| iPhone／Safari／行動網路實機 | DEFERRED_BY_USER；不改為PASS，也不阻擋本輪隔離API驗收 |

自動審查的 `unitAndIntegrationPassed`、`allPriorPhasesAccepted` 是整體驗收簽核門檻，本輪不手動設成 true；本地單元／API通過由明確的獨立證據呈現。`immutableReleaseCommit` 也保留工作樹檢查，不隱藏尚未提交或無關的本機檔案；正式作業應使用凍結的乾淨 checkout。

## 下一個可審核動作

準備正式環境唯讀配置盤點：指定專案／兩區 Functions、已發布 Rules、Firestore索引、Hosting target、發布開關及實際測試scope。只讀 metadata 的命令也須遵守使用者 Phase8「正式環境操作需明確授權」的邊界；本輪沒有執行。

盤點通過後，再依原計畫處理核准的備份／隔離還原、相容版本部署、分批移轉與白名單驗收。每一正式步驟另取授權，不因27項通過就合併main或觸發GitHub Pages正式發布。
