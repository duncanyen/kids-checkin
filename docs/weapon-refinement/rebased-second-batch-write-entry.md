# 新第二批正式寫入入口：先驗證入口，再安排新快照

2026-12-03。使用者授權完成新計畫正式入口、證據綁定與隔離測試，之後才重新取得最新快照／異機核對，最後單獨核准五農場。這次不取得正式新快照、不執行上傳、移轉、續跑、回復、部署或准入修改。

## 固定範圍

- 新計畫：526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e。
- 新第二批：9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a。
- 原五個scope與順序，保留cindy當前大鐵鎚／武士刀／聖騎士弓及裝備，其他四個農場沒有付費武器也要完成schema轉換。目標個體均+0，不開玩家新准入。
- 首批完成收據仍引用原26農場planHash32ad5a05與首批batch772de6c8；內容hash必須符合新計畫previousBatchReceiptHash。絕不假造新planHash的首批完成收據。
- 已保存歷史包0a23f2c5、generation1796309053253605，保留為歷史證據。它已過期，不能補成新有效快照。

## 入口與固定來源

`review-rebased-second-write-kit.py`核對固定公開manifest SHA後下載精確18檔來源；離線建立新私人prepared，再只執行review。不使用目前checkout或修改原prepared。

`prepare-rebased-second-batch-write-kit.cjs`：

1. `--inputs ... --output NEW`只做離線來源／新計畫／歷史包驗證，產生write-kit、operation.private.json、baseOperationHash、sourceManifestHash。
2. 未來`--write-kit BASE --snapshot-dir NEW --snapshot-proof-dir PROOF --output NEW`才將新快照與同版本下載核對證據綁入新入口。建立新目錄，不覆寫原review或來源；不產生移轉批准。

`run-rebased-second-batch-entry.cjs --prepared-dir PATH --operation review|postcheck|migrate|resume`：CLI bootstrap在require本機modules及SDK前驗證全部18檔SHA、runner本身與固定專案／資料庫。SDK與歷史來源另經原入口檢查。

review與postcheck僅讀。review重新核對ADC/gcloud同操作者、權限、私有桶、歷史／新快照固定generation的遠端metadata與MD5、四支既有runtime來源及環境hash、正式准入、首批資產、目前第二批來源。Nick採現有V2結構與引用收據核對，其他四個首批農場仍需舊嚴格後檢通過；不是完整金流歷史證明。

首次本機入口審查應顯示writeExecutorPrepared:true，但因尚未取得新快照，status為REBASED_WRITE_ENTRY_REVIEW_NOT_READY，blockers包含FRESH_SNAPSHOT_OFF_MACHINE_NEW_PLAN_AND_SOURCE_BINDINGS_REQUIRED。這是預期保護，不必現在重做快照。其他blockers則需先解決。

## 新快照與異機證據（這次不執行）

`snapshot-final-rebased-second-batch.cjs`已完成，供入口其他檢查通過後安排。它沿用原唯讀全farm前檢，在本機擴充成11檔包：原5份完整farm、binding、summary、manifest，加上新design、write-kit-binding及write-source-manifest。

新binding保留原readTime起15分鐘的expiresAt，綁定baseOperationHash、18檔來源hash、collectorSHA、runtime／操作者／首批收據、每農場fingerprint／snapshot SHA。新完整計畫與來源清單必須存在同一已下載驗證的異機包內。上傳需針對屆時實際包另行核准；此次沒有上傳新包。

E.archive只在記憶體讀取tar，核對確切11檔／所有manifest entries／SHA及大小，拒絕symlink、多餘或重複檔與路徑穿越。包的URI固定為新plan/batch/preflight/archiveSHA，不接受同桶任意路徑。離線綁定可保留過期證據，但review會報過期，admission與每次資產交易都拒絕過期permit。

## 正式寫入保護與未來獨立核准

Admission使用私有WeakMap發出不可偽造的本程序permit。需精確plan/batch、entryBindingHash、operationSpecHash、18檔sourceManifestHash、五份快照／generation／完整新計畫異機證據、同操作者與runtime、原首批收據／目前資產核對以及仍有效的plan／snapshot。

首次migrate與resume使用不同的明確核准前綴，皆綁定最終entryBindingHash；本次不填入可執行批准值。不提供自動續跑或回復。全home單次attempt marker以新batch為鍵，exclusive建立並fsync；再次migrate拒絕。resume只接受同一原entry、attempt及另行核准，先保存唯讀postcheck，再檢查目前legacy/staging/active狀態與lease。過期不能用resume繞過。

執行器限定新第二批；每次資產交易重新檢查permit期限、原第一批收據、准入、身分／群組歸屬、來源fingerprint、generation與戰鬥，舊第二批claim出現即停止。stage／resume分交易，回應遺失不重建allocation；當批第一個錯誤即停止其餘農場。

單農場guard只允許該farm的六個schema／裝備欄位變動、該owner/journal與預先計算的migration allocations。武器數量、金幣、材料、蛋及其他farm欄位使用每次交易當下的資料並驗證nonWeaponHash，不用舊快照覆蓋整份farm。正常五農場共10個資產交易、33次資產document writes（含3份allocation），另有batch收據與重試成本。

postcheck不需要寫入核准，也不因快照過期而停用；會另讀batch claim狀態。發生未知寫入結果只查postcheck，禁止重送migrate。正式CLI沒有rollback操作，permit也拒絕rollback；條件式回復邏輯只在demo隔離驗證，正式回復仍需獨立方案／核准。已購買、改裝備或產生精煉／戰鬥protocol的資料不能套用revision0條件式回復。

## 驗證與界線

- 36項Node隔離／SDK回歸測試通過：新admission、五scope／來源／操作者／runtime／期限、不同resume核准、不可偽造permit、exclusive attempt、Nick與其他首批差異、未備份入口必須阻擋、18檔SHA、require前拒絕竄改、11檔同版本包／plan／base operation／來源綁定與symlink拒絕，另含既有ADC實際gRPC metadata測試。
- 7項真實官方Firestore Emulator 1.19.8測試通過：demo-nexus-private-farm，127.0.0.1:8095。包含併發一次提交、逾時同ID明確續跑不重複、前批收據／資料不變、新katana與最新coins/stones/eggs/Timestamp保留、來源／戰鬥／收據／過期停止、三把武器加四個空庫、stage到resume間非武器資料變動保留、stage後到期停止其餘農場。
- 條件式回復測試僅在demo驗證revision0回復保留最新金幣，後續revision變動拒絕。另有production transport交易回查收據的測試，其permit checker採mock，底層仍是真實demo SDK；不冒稱真實GCP admission部署已測。
- 下載器固定manifest核對及篡改拒絕已離線驗證；未在開發環境取得使用者私有計畫原檔或正式憑證，因此實際私人入口準備與正式readonly審查需由Cloud Shell輸出確認。

測試命令：

```
node --test tests/rebased-write-entry.test.cjs tests/rebased-write-evidence.test.cjs tests/rebased-second-batch.test.cjs tests/current-batch-weapon-assets.test.cjs tests/second-batch-adc-bridge.test.cjs
FIRESTORE_EMULATOR_HOST=127.0.0.1:8095 GOOGLE_CLOUD_PROJECT=demo-nexus-private-farm GCLOUD_PROJECT=demo-nexus-private-farm node --test tests/rebased-write-entry.emulator.cjs
```

這次不推main、不部署B1/B2/B3或玩家前端，不改IAM／統計／玩家資料／白名單／正式參數。
