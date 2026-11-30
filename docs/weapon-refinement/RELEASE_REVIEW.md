> 2026-12-01 最新狀態：玩家倉庫UI已驗收，原農場精煉恢復與對帳通過；使用者略過額外測試農場，接續[自動唯讀盤點與發布審查](rollout-review-after-test-skip-20261201.md)。下文早期未部署／主開關全關為歷史，不覆蓋已完成事實；本輪未授權全服移轉或開放。

恢復後單農場觀察與下一批審查（2026-12-01）：[single-farm-observation-20261201.md](single-farm-observation-20261201.md)。使用者已回報+9戰鬥與恢復精煉正常，最新開放版本及觀察結果待唯讀讀回；不擴大、不開解除／統計。

目前原測試農場精煉／戰鬥開放前審查：見 [paid-opening-review-20261130.md](paid-opening-review-20261130.md)。只允許唯讀與隔離試算，正式開放仍未批准。

# 武器精煉相容版本：發布分支審查入口

> 最新：使用者已回報參數版本ops-28cb6746…於11/30 21:32 published，並核准先開主開關、白名單／准入仍關閉，後檢後原農場stone-only。已準備[僅env最小變更、8份來源／設定／IAM基準與條件式回復](stone-runtime-gate-plan.md)，19項准入／service及10項工具隔離測試通過；正式參數hash、私人plan與實例新讀回待Cloud Shell，不宣稱已開啟。


> 最新：排行榜已由使用者確認正式上線，接回[精煉石原農場開放準備](stone-sources-opening-review.md)。40項來源／准入與分析、5項準備工具、官方Firestore精煉石2項及原每日／倉庫瀏覽器通過；準備stoneSources-only白名單、三通道參數與8筆runtime唯讀工具，不開精煉／戰鬥／解除／統計、不補發或重做排行發布。正式新證據仍待Cloud Shell，不宣稱精煉石已開。


> 最新：指定農場移轉、只讀對帳及玩家被動驗收已由使用者確認通過。已完成[逾時恢復測試修正及白名單審查準備](refinement-recovery-and-single-farm-review.md)：舊測試仍等待被共用journal正確清除的精煉pointer；現完整UI與PWA安全流程通過，22客戶端／安全＋5審查工具單元、14組66項真實Firestore測試通過。木棒／按鈕87fe9cf已提交發布分支，未上main；新增唯讀審查工具，正式版本／材料／runtime新證據仍待Cloud Shell，不啟用／補發／部署。


> 最新：完成[同一農場移轉／對帳／條件式回復指令審核方案](single-farm-migration-runbook.md)，固定新be1919e5 plan、19b45ac0指紋與196136e3本機快照；10項guard、6項prepare、3項官方Firestore SDK測試通過。只準備指令，尚待Cloud Shell唯讀前檢及獨立移轉核准；未移轉／回復／啟用，最新快照未異機保存或隔離還原，B1/B2/B3及既有玩家驗收不重做。


> 最新：使用者已回傳玩家前端34fbba3正式檔案後檢通過，並明確確認V1全部實際驗收正常；不重做發布或原操作驗收。依要求準備[更新單農場dry-run與備份保護](migration-refresh-review.md)：固定原唯讀工具、同readTime完整farm本機私人快照／雜湊、新planHash與原PITR差異審查，7本機測試通過。正式新讀回仍待Cloud Shell；沒有移轉、異機新備份或功能啟用，不把snapshot保存當成移轉核准。

> 最新：依玩家前端『單次部署與回復指令』準備要求，已完成[操作Runbook](player-compat-deploy-runbook.md)與準備工具。以alternate index建立只改38檔的發布commit／回復候選、23原檔備份及小型bundle，不變更工作樹或main；5項本機bare-Git實際傳輸／漂移／防重送／回復條件測試通過。準備產物不會執行發布，正式Pages設定與關閉參數仍待Cloud Shell唯讀前檢，發布／回復未授權也未執行，B1/B2/B3不重部署。

> 最新正式審查：玩家站21檔中9個V2／安全模組404、倉庫／商店／backend-client三檔為舊版且SHA與新fetch的main 0233ffd一致，**移轉NO-GO**。備份metadata及隔離同scope13欄位比對通過，但快照早14時45分，非完整當前回復證據。已建立[前端相容更新審核範圍](player-compat-publication-review.md)：固定base→候選38檔、manifest及本機patch、3項產物／相依測試通過；未推main／部署／移轉／啟用。

> 目前：修正Profile後的單農場真實dry-run已通過（雙手斧1／獵弓1，各已裝備），不移轉。已完成[V2前端與備份／回復程式審查](v2-client-backup-review.md)，新開關false的實際Phaser隔離UI通過、5項回復測試及7項唯讀工具測試通過；正式玩家網站21檔與既有備份／隔離農場metadata尚待Cloud Shell讀回。舊PITR與dry-run相差14時45分32秒，不把舊快照或B3當成玩家端／移轉GO。

> 最新單農場dry-run：使用者實際回傳REVIEW_REQUIRED／PROFILE_ACCOUNT_MISMATCH_OR_REMOVED，無plan或寫入。尚未核對真正遊戲Profile ID，不把營運Auth UID直接等同；已準備[原快照診斷＋指定accountId唯一Profile查找](migration-preflight-review.md#首次正式唯讀結果身分歸屬不符未產生計畫)，7新測試＋11原review通過。舊報告保留，新的lookup與dry-run仍待Cloud Shell；不移轉或啟用。

> 目前：B3自動後檢及使用者四項人工驗收均通過，[完成證據](evidence/b3-completion-2026-11-29/user-acceptance.json)。B1/B2/B3相容部署完成，不代表玩家精煉已開放。依新指示準備[單農場唯讀移轉審查](migration-preflight-review.md)：11新工具＋9既有移轉測試通過，核心與B1相符；使用者已指定單一測試農場，僅存scopeHash於Git；實際歸屬尚未核對，尚未讀取正式資產／執行移轉。

> 最新B3：使用者已核准『僅固定候選營運中心Hosting、保持所有開關不變』並要求執行。已備妥[單次部署及唯讀後檢](b3-authorized-deployment.md)，10項隔離工具測試通過；尚待已登入Cloud Shell執行及新版網站人工驗收。B2完成不重送，歷史未核准記錄保留，不表示現在仍需重問。

> B2完成：使用者已回傳八項create成功、CLI exit0、B2_CLOSED_DEPLOYMENT_VERIFIED／8，統計false、原服務／IAM／Hosting未變，errors空。[B2完成報告](b2-completion-report.md)。不重送或重做核對；實際事件／通知仍未測，B3仍未核准，沒有自動部署網站或開功能。

> 最新：使用者唯讀診斷確認B2目標0、IAM／Hosting未變，四舊metadata即時重讀不穩定。已完成[條件式續行](b2-conditional-continuation.md)：只用filter排列精確還原原整份hash後才橋接canonical基準，再由正常CLI確認已核准retry；不force、不弱化真實漂移檢查。14續行＋19回歸及真正CLI/PTy互動測試通過，尚待Cloud Shell單次執行，B3仍未核准。

> 最新B2結果：首跑被Firebase CLI14.18.0 retry政策非互動確認擋下，CLI exit1／verified0；整體protected基準有差異尚未分類。已本機重現真正CLI guard、修正分項診斷與缺少目標分類，19項工具測試通過。[下一步僅唯讀診斷原作業](b2-retry-confirmation-diagnostic.md)，保留證據／席位、不force、不重送、不自動rollback。不能宣稱B2完成，也不開始B3。

> 最新：B2八支台灣observer關閉狀態部署已獲明確核准，並再次要求繼續。已完成[單次部署／來源後檢工具](b2-authorized-deployment.md)與15項隔離測試，固定7209a85及26b20f7 manifest，HOME持久化席位防重送；尚未取得正式執行結果，不冒稱已部署。B3保持未核准，其他權限／玩家資料與開關不改。

> 最新：使用者已確認Auth更新後原營運功能正常，單帳號權限／新本機target任務完成。已分開完成[B2台灣八observer、統計先關閉](b2-observers-deployment-review.md)與[B3僅營運中心Hosting](b3-admin-hosting-deployment-review.md)部署審核，固定7209a85應用來源、63檔B2／10檔B3網站與逐檔manifest、明確排除及驗收／回復範圍；4項產物測試通過。不部署、不啟用、不合併main，等待各自明確核准。

> 最新：指定UID補四項權限／保留原claims與legacy能力及新本機Hosting target已獲使用者明確授權；已備妥[單次執行工具及備份／讀回方案](approved-admin-claims-and-local-target.md)、15項隔離測試通過。不重問授權；目前尚待使用者Cloud Shell實際結果，沒有部署、移轉或啟用精煉，不能將工具準備完成當作Auth已更新。

> 最新指定帳號唯讀結果：site與目前FINALIZED回復版本均確認，UID為啟用中admin，但四項精煉權限全缺；B1準備目錄有效Hosting target未綁。已記錄[結果與最小變更提案](statistics-safety-and-admin-readiness.md#最新指定帳號與hosting結果唯讀完成權限及target尚缺)，包含新增細分權限時保留原legacy存取的相容性處理；未授權、未部署或修改正式claims。

> 最新：已完成[統計安全修正及營運中心核對準備](statistics-safety-and-admin-readiness.md)：永久來源錯誤冪等隔離＋structured ERROR、刪除／九位時間排序、獨立預設false統計旗標。742單元、14套66項真實Firestore／Rules、5項唯讀工具測試通過；最終source proof匹配。八observer正式尚未部署、API已啟用的使用者回報已記錄。指定UID與Cloud Shell路徑未提供，權限／target／正式告警／回復能力仍待核對；沒有部署或改正式資料／開關。

> 最新metadata片段：三個精煉所需索引再次確認READY；Hosting回傳FINALIZED版本a1c8db8ea7bb3871、11檔完整metadata，可列回復候選。附件缺少functions/services，不能宣稱八個observer或API已驗證。修正唯讀工具site GET路徑、過濾無關索引，新增零網路本機摘要模式，7測試通過；[詳細核對](b2-b3-predeploy-review.md#最新使用者回傳的-metadata-片段核對)。不部署、不改權限／開關。

> 最新：完成[B2 統計觸發器／B3 營運中心部署前審查](b2-b3-predeploy-review.md)。原單元30項、新接線5項、唯讀工具4項與營運中心隔離瀏覽器流程通過；重現統計不受玩家開關停止、hard delete 未同步 view、永久來源錯誤重試等限制。尚待正式 Hosting／服務 metadata、細分管理權限與處置計畫，不部署、不改資料／開關；B1 完成狀態不變。

> 最新：使用者已回報原有登入／收蛋／偷蛋／清潔／買賣裝備／每日／重登保存全部正常。B1相容部署、8/8來源驗證及人工驗收已完成；後續B2/B3與移轉／精煉開放未執行，不自動擴大授權。詳見[B1人工驗收收尾](b1-completion-report.md#使用者原有功能人工驗收通過b1收尾完成)。

> 最新：B1四個callable雙區部署已完成，使用者postcheck於11/29 11:03台灣回8/8 ACTIVE／新revision／60來源檔匹配／六個開關關閉／invoker未改。詳見[B1完成報告](b1-completion-report.md)。不用重送部署；原遊戲正式交易驗收及後續精煉開放尚未進行。

> 最新：使用者已完成B1 Firebase部署，exit0（11/29 10:55:52台灣）。不再標尚未執行；下一步僅[部署後metadata／實際source ZIP核對](b1-readonly-postcheck.md)，allFunctionsVerified仍待實際結果，不重送部署或啟用新功能。

> 最新：使用者已明確授權B1四callable雙區相容部署、所有新功能關閉；不再以舊的「待授權」段落阻擋此範圍。已準備[單次守門部署入口](b1-authorized-deployment.md)，工作區尚未執行正式deploy，等待Cloud Shell實際回傳。

> 最新：使用者已於/tmp完成固定候選準備，READY_FOR_CLOSED_DEPLOY_REVIEW、六個開關關閉、既有後端保留、8個實例檢查通過；尚未部署。下一步僅提交[B1四函式雙區部署授權審核](closed-compat-deploy-approval-review.md)，不是全服精煉GO或自動部署授權。

> 最新：八個函式的平台變數值／revision／invoker與176個候選檔已核對，僅卡home剩676MB、不足npm ci前門檻。下一步改/tmp工作區與快取，不降低門檻、不刪回退檔；準備仍INCOMPLETE，未部署或改IAM。

> 最新準備阻擋為Cloud Shell磁碟滿，不是正式部署失敗。已修正完整搜尋既有Node／Firebase工具、安裝前空間檢查及ENOSPC摘要；13項測試通過，待僅清可重建快取後重跑。既有備份／回退來源保留，不部署、不改IAM。

> 已確認額外名稱只有平台FUNCTION_TARGET／FUNCTION_SIGNATURE_TYPE與GOOGLE_NODE_RUN_SCRIPTS；值仍需核對。下一步合併至[關閉部署準備工具](closed-compat-preparation.md)，核對實際值與revision、保存invoker policy、準備固定363621c及關閉env；不執行deploy。

> 最新：4個callable兩區共8份原正式來源已保存，同函式跨區hash一致；每個實例仍有runtime／build env待審閱，不因SOURCE_ARCHIVES_SAVED宣稱部署GO。下一步只讀本機metadata列出變數名稱，不能上傳來源備份或明文變數值。見[來源保全結果](closed-function-source-archive.md#使用者實際來源保全結果8份完成env仍待審閱)。

> 最新：修正版隔離農場基準已由使用者回報通過（27個V1農場、無錯誤／缺口、三個精煉集合為0）。匯出／隔離還原及限定基準前置已完成；尚未部署或開功能。下一步為[原正式Functions來源保全](closed-function-source-archive.md)，仍須審閱回退與其他前置，不把基準PASS當全服發布GO。

> 隔離資產首次核對為REVIEW_REQUIRED：45文件／0農場，確認為audit混用HTTP URL與resource name的解析錯誤。工具及fixture已修復、14測試通過，等待實際隔離重跑；不推定資產遺失，不重匯或部署。詳見[修復紀錄](isolated-restore-validation.md#首次雲端核對未通過資源名稱解析錯誤已修復)。

> 最新：隔離import已SUCCESSFUL，143,239文件與export相符；3筆重送作業均CANCELLED，回傳清單無活動import。下一步為[有界隔離資產基準](isolated-restore-validation.md)，不能把作業完成等同資產全部對帳或部署GO。

> 最新：使用者已完成並確認隔離import代理的兩個備份桶讀取binding，condition均null；來源project角色未擴大。修正gcloud桶policy不支援--filter的查詢方式。下一步僅核對隔離庫是否有既存集合，import與部署尚未開始。

> 最新：正式匯出已SUCCESSFUL、metadata物件存在、隔離Firestore服務代理的專案角色已確認。下一步為待核准的[兩項桶層讀取binding](isolated-restore-access-plan.md)；尚未修改IAM、核對空庫或執行import／部署。下方先前未匯出的狀態保留為歷史。

> 最新：使用者回傳單次正式Firestore PITR export已SUCCESSFUL，143,239文件／124,156,899 bytes。尚未確認metadata物件／隔離import與資產驗證，不等於全平台備份或部署GO。詳見[匯出成功紀錄](closed-compat-release-plan.md#7-使用者回傳正式pitr匯出成功)。

> 最新：使用者回傳隔離Firestore及私人備份桶metadata均HTTP200；台灣區、Native、桶屬正式project且uniform access／禁止公開均符合。先前403本輪未再出現，未改IAM。下一步只產生PITR匯出計畫，正式export／import／部署尚未執行；見[資源核對](backup-resource-creation-plan.md#8-資源metadata核對成功準備pitr計畫)。

> 資源建立最新：使用者已建隔離專案300594870235及台灣Firestore、已連結計費；桶建立命令返回，metadata未完成核對。隔離Firestore後續describe為403，先唯讀診斷，不重建或改IAM；備份／匯入／部署尚未開始。詳見[部分結果](backup-resource-creation-plan.md#7-使用者實際建立結果部分驗證待完成)。

> 使用者已確認備份桶及隔離專案尚未建立；[資源建立方案](backup-resource-creation-plan.md)已準備，先核對來源parent／billing metadata。資源名稱只是提案，未建立、未連結計費、未備份或部署。

> 已準備[關閉功能相容發布包](closed-compat-release-plan.md)：固定363621c、B1四個callable雙區、備份／隔離還原與關閉狀態部署命令。176來源檔與既有測試proof相符，尚未執行正式備份／還原／部署；B2觀測器、B3 Hosting及玩家開放另行核准。

> 最新（2026-11-29）：使用者已執行審閱後的三個索引新增，回傳全部READY，索引前置條件通過。先前未建立／MISSING為歷史；整體發布仍NO_GO，未授權部署、參數初始化或移轉。詳見[完成紀錄](production-readonly-results.md#正式索引建立完成使用者回傳三項ready)。

> 三個索引的[新增操作計畫](index-addition-runbook.md)與預設唯讀工具已就緒，8項隔離測試通過；正式建立／等待READY尚待授權，沒有執行。

> 最新結論（2026-11-29）：正式限定範圍唯讀盤點已完成，400／403解除，Firestore／Storage／RTDB Rules均與候選一致。確認缺3個索引、精煉參數尚未初始化；發布仍NO_GO，沒有部署或正式寫入。詳見[最終補查](production-readonly-results.md#最終補查唯讀盤點範圍已完成)。下文未取得結果等狀態保留為歷史。

> 第二輪正式補查仍為兩個索引400、RTDB403；前次候選修正未解除錯誤。改取過濾後錯誤說明定位，不修改正式環境。詳見[第二輪結果](production-readonly-results.md#第二輪修正尚未解除錯誤)。

> 最新：已收到第一輪正式唯讀結果；服務與Rules部分核對完成，複合索引400、RTDB403待修正工具後補查。詳見[盤點結果](production-readonly-results.md)。下文尚未取得正式結果為先前狀態；發布仍NO_GO。

> 2026-11-29 正式唯讀盤點已獲使用者授權；[盤點工具與邊界](production-readonly-inventory.md)已完成。本機無可用GCP登入，尚未取得正式結果，須由既有Cloud Shell執行；不把候選檔當成正式狀態。此授權不包含任何正式寫入或部署。


> 2026-11-29 新增：新精煉／解除與營運 API 的真實 Auth HTTP 驗收 **27/27** 通過（新增21情境），單元725項、Firestore57項通過且來源proof符合。詳見 [HTTP驗收](refinement-http-acceptance.md) 與 [更新後發布前審查](predeploy-review-refinement-http.md)。正式發布仍NO_GO，沒有部署或操作正式資料。


> 2026-11-29 最新：使用者已在修正版 `e7e4fd5`、Node 22.23.4 的 Cloud Shell 環境完成完整 Emulator 合約 **9/9 通過**，證據為回傳的終端摘要。先前下載／Registry 阻擋為歷史狀態；其餘正式驗收與授權不因此解除。詳見 [Cloud Shell 完整驗收](cloudshell-full-acceptance.md)。


分支：`release/weapon-refinement-compat-20261128`。基底為Phase1盤點commit `8dbae59e619cc5382853dfeb0e6397eccddd209a`。本分支提交工作目錄中的Phase2～8與後續隔離修復，**供審查，不合併main、不部署、不執行正式資料操作**。

程式與測試集中在commit `fa74b6a`；文件及歷史證據為另一提交。原始log保持原樣，gitattributes僅把大量機器紀錄標為generated／不展開diff，未移除失敗紀錄或改寫通過結果。

## 審查範圍

- 武器個體與舊數量相容層、具scope／指紋／分批及續跑保護的移轉、資產對帳。
- 精煉／解除、成功成本與能力快照、原ID收據、精煉石與原獎勵整合、倉庫UI及戰鬥能力。
- 獨立營運中心的版本設定、權限、查詢、非同步統計及補算設計。
- 進場限制、共用運動／碰撞模型、inputProtocol1與後端合併輸入驗算；新物理准入仍僅隔離fixture，不能當成正式開放。
- PWA安全更新、同瀏覽器分頁操作權、唯讀原交易查詢與固定ID恢復。
- 獨立iPhone／Windows MemoryDB驗收站與可攜產包工具，不初始化正式SDK或讀寫正式資料。

## 證據及限制

- 最新719項單元測試通過；正式六項預設開關皆為false。
- 真正Firestore57項／13檔suite的來源hash重新核對符合。本證據只涵蓋本機Firestore與candidate Rules，不是正式Rules或完整Auth／Storage／Functions E2E。
- 前階段11組瀏覽器流程最終通過，另有獨立lab預檢；初跑失敗與時序紀錄一併保留於evidence，不把重跑通過說成從未失敗。
- Windows憑證／iPhone／Safari／行動網路由使用者明確要求本輪略過，記DEFERRED_BY_USER，未轉為PASS。
- 正式環境／索引READY／備份隔離還原／歷史資產對帳與舊PWA artifact未在本次取得新證據。部署審查仍NO_GO。
- 有一份不相關的`docs/NEXUS_PLATFORM_ADMIN_ASSESSMENT.md`保留在本機，未納入此分支提交。

## 建議閱讀順序

1. [最新部署前復核](predeploy-review-after-manual-skip.md)：本輪略過、Function範圍及索引差異。
2. [發布控制](release-control-report.md)、[移轉與對帳](migration-and-reconciliation-report.md)。
3. [共用物理協定](verified-input-report.md)、[PWA安全層](pwa-safety-report.md)。
4. Phase02～08報告與[evidence](evidence)。早期文件包含歷史阻擋，與後續修復分層閱讀。
5. [發布順序](release-plan.md)、[回復方案](rollback-runbook.md)：僅規劃，Step B～F未授權。

本分支推送不包含merge/main push、Firebase部署、索引發布、正式備份／移轉、旗標開放。使用者先前設定GitHub Pages由main/root發布，因此審查應留在此發布分支，避免main push影響正式玩家。

本輪後續修正與最新證據：[原交易重試與安全更新審查](release-branch-followup-review.md)。

最新多服務隔離驗收：[實際 Callable 整合結果](callable-emulator-integration-report.md)；核心 6 項通過，完整 RTDB／Storage 模式仍受官方下載 HTTP403 阻擋。草稿 PR 依使用者指示略過，不代表正式發布授權。

2026-11-29：[Full Emulator Registry 接線修正](full-emulator-registry-fix.md)；Cloud Shell 舊工具已觀察 7 項通過後在 Storage 中斷，新完整模式仍待重跑，不標為 9 項通過。
