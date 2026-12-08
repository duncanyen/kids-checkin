# 拜訪村落的暴走水豚王

## 修正

- 後端encounters.cjs原本validate禁止capybara.visit.enabled，故Admin無法儲存。改為啟用時最低雞舍等級不可低於3，自家限制不降低。未設定過capybara的預設拜訪配置為enabled=true/minLevel=3/rate=5。
- farm-combat原本只在homeEncounter產生capybara。新增visitEncounter的獨立5%特別抽選，使用**目標村落雞舍等級**（玩家自身1級拜訪3級也可遇到）；先抽水豚，未抽中才原里程碑／一般怪物。拜訪不引入蝕月烏鴉，維持其自家專屬條件。
- VisitScene新增CapybaraEncounter建立、初始化、偷蛋及同時出怪阻擋、場景關閉清理；沿用即需素材載入及共同戰鬥HUD。40秒、70000血、三倍速度、24fps腳步、橘1顆售1000、5%寶箱維持。
- 新前端宣告capybaraProtocol3。原2仍可在自家遇到水豚，但拜訪水豚只提供給3，避免舊VisitScene收到不支援怪物後無法操作；進行中戰鬥及motionVersion2不改動。

## 發布與設定

main基準a2e425b6b7fbcf543206c02074164b0384e2612b。只更新台灣gameOpsFarmTransaction三個模組（encounters.cjs、farm-combat.cjs、farm-transactions.cjs），台灣gameOpsAdmin只更新encounters.cjs。Admin有不同舊共用程式，不部署其farm-combat、ranking或任何其他檔案。兩者來源及環境／權限後檢通過後只發布VisitScene.js、battle-page-client.js、client-release.js。不改營運中心Hosting；既有通用表單本來就支援拜訪開關，問題出在後端validator。

**保留所有既有儲存設定。** 若ops_game_config/encounters.monsters.capybara已儲存拜訪關閉或0%，發布不會自動把它改成開啟；發布後在「怪物出現 · 條件與機率」→「暴走水豚王」→「編輯出現條件」將拜訪設啟用／最低等級3／機率5%，填原因後儲存。怪物總開關也需為啟用；自家欄位保留現況。此操作由既有Admin授權、revision及稽核交易處理，不以Cloud Shell直接寫設定。

設定只影響下一次進場，不在偷蛋verifyOnly時重新抽選，也不改已鎖定戰鬥／寶箱。新加坡服務保持原樣，區域整併仍另案待正式inventory。

## 驗證

完整相容fixture /tmp/capybara-visit-validation（自已上線三倍速度/40秒來源增補本次policy）執行capybara-visits、capybara、encounters、theft-chests、chests、completed-combat、entry-encounters共48項後端測試通過。涵蓋同群組／跨群組、自己1級／目標3級、目標2級不出、設定停用、舊前端門檻、恰5%抽選、逾時不損目標雞蛋、禁止戰鬥中偷蛋、勝利獎勵只給挑戰者與冪等、Admin實際儲存及低等級拒絕。

`python3 scripts/test-release-capybara-visits.py`七項離線發布工具測試，以/tmp/capybara-speed-validation/game-admin/functions作正式來源相容基準（CAPYBARA_RELEASE_TEST_BASELINE可指定）。包括Admin僅改encounters且保留其較舊戰鬥來源、完整prepare、未知來源拒絕、後端驗證先於前端、不確定PATCH後不重送。

真實Phaser手機瀏覽器在VisitScene進場水豚：四個腳步影格輪播、40秒快照、真實近戰、三次觸控拉弓、不逐擊上傳、戰鬥中偷蛋不送出、scene.stop後destroyed=true均通過。使用MemoryDB與隔離SDK，不讀寫正式玩家；helper保存在tests/helpers/capybara-visits-browser.cjs，須配合相容完整後端的farm-private-backend-browser harness。畫面及影格紀錄在/workspace/capybara-visit-review。

工具有獨立.nexus-capybara-visits-v1-attempt.json，source/環境/設定/權限/main差異就停止；操作不明只postcheck，無自動重送或回復。

## 回退

若需暫停，先用Admin將capybara.visit.enabled設false，保留自家設定；已開戰仍可結算。待現存拜訪水豚的40秒與結算寬限結束、核對無未結算會話，再同步回退前端與FarmTransaction、Admin來源。若設定還保存visit.enabled=true，舊validator會拒絕載入設定，不能直接回退Admin到禁止拜訪版本。回退不刪除已取得橘、寶箱，不重發獎勵。

## 自訂寶箱機率相容修正

原發布工具沿用首次上架檢查，要求既有水豚寶箱機率等於5%，誤擋本次純拜訪功能發布。現改為接受並保留既有合法0–100%機率，拒絕非法值，部署前後仍比對完整設定指紋；後檢從保存的設定讀取實際機率，未儲存才顯示來源預設5%。本機完整prepare測試使用既有75%設定重現並確認不再阻擋，八項發布工具測試通過。本修正不改任何正式寶箱設定、抽選程式或已取得寶箱。
