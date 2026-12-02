# 進場怪物確認失敗：連線恢復與原始診斷

2026-12-02（台灣）。使用者回報game-module／Error／「進場怪物確認失敗，請重試；尚未開放農場操作」，要求修正並上線。

這是MyFarmScene.startEntryEncounter的統一catch提示：未傳原error至farmLoading.error，診斷只看到新建立的generic Error，無法由使用者這則訊息判斷是認證、短暫網路、權限、更新或素材失敗。本輪沒有正式Cloud Functions錯誤日誌／該玩家原始error，**不能斷言此次個案的實際後端拒絕原因**。已確認並修正可重現的前端缺陷，不以略過進場驗證解決。

## 修正

- operations-client的farm通道在ops/timeout或functions/unauthenticated後清除失效的連線Promise，下次明確呼叫重建隔離Firebase Auth橋接。原版本guard/redeem已有類似恢復，farm缺少，會持續沿用失效連線。
- farm呼叫記錄deadline，Auth橋接拖到逾時才完成時，不得在背景補送過期交易。已送出但回覆遺失仍按原收據恢復，不新建扣款ID。通用farmTransaction不自行重送經濟操作。
- 只有MyFarmScene純homeEncounter({})進場授權遇明確timeout／unauthenticated／unavailable／deadline-exceeded，延遲600ms後最多重試一次。farmCommand原session pending ID保持不變；頁面或scene已離開就不重送。不是收蛋、偷蛋、精煉、買賣的自動重試。
- 更新、分頁移交、交易恢復等farmSafety已有專屬介面時，維持entryChecked=false與原操作鎖，讓既有介面處理，不再覆蓋generic alert。明確permission-denied／failed-precondition等不自動重試。
- 其他錯誤保留原error，標明entry-encounter/authorize或entry-encounter/assets，既有診斷會遮蔽憑證／URL query再呈現原code/message。沒有把所有錯誤當成功，沒有刪交易紀錄或登入資料。

## 驗證

24項unit回歸通過：進場／全部怪物／HUD與戰鬥操作鎖、bounded retry、權限與更新不重試、scene離開停止、battle-page註冊及舊頁面失效、原ID journal／分頁協調／更新與未知交易恢復、載入診斷清理與去敏。

6組隔離瀏覽器流程通過：

1. 真實operations-client+entry helper、隔離SDK/Auth，認證第一代連線持續unauthenticated，第二代橋接後成功；原ID重試；已提交回覆遺失只生成一次模擬狀態；權限拒絕不重試；Auth逾時後不得送buyWeapon。
2. 真實Phaser+可信任服務+MemoryDB，homeEncounter認證錯誤一次，原ID重試後entryChecked，載入遮罩隱藏；資產不變。
3. 真實進場提交後回應遺失，重查同ID、原權威ops_farm_transactions收據存在，正常進場且沒有收蛋／買武器／結算等經濟請求。
4. 持續permission-denied只送一次，操作保持鎖住；原碼、原訊息及entry-encounter/authorize顯示於診斷。
5. 後端要求更新，專屬「遊戲需要更新／檢查並更新」可操作，不出現generic native alert，仍不開放農場。
6. 既有ENTRY_ENCOUNTER_TESTS完整進場戰鬥回歸：自家及原村落入口進場先顯怪物，戰鬥期間收蛋／偷蛋／清潔／菜園受阻擋；結算後不重抽怪物，原獎勵與流程保持。

原始測試的SDK config需隔離firebaseConfig而非實際identity module，已修正fixture後通過；未使用該初次失敗當產品根因。實體iPhone與正式帳號登入尚待使用者驗收，未操作正式資料。

## 發布

只發布js/farm/MyFarmScene.js、entry-encounter.js、operations-client.js、client-release.js四檔，以現行main為父，不整支合併發布分支。保留先前noAudio修正與獒犬修正，不部署Functions／Rules／Hosting，不修改怪物、報酬、玩家資產或功能准入。

本次新增entry helper export，MyFarmScene對該相依使用固定版本query（v=20261202-entry-recovery），避免快取中的舊helper缺少新export而讓整個module graph無法初始化。版本v2；版本化相依後實際認證失效進場恢復再驗通過，不加載兩套Phaser或重置交易。

發布記錄：941ce8bc7daf734dcedcf4f91d8f24e702f6d5ff（父f23a496，4檔）及後續相依版本化f88c11be9cf4d1c4ebebfd59d404771c9ec1eef1（父941ce8b，2檔）已推main，ls-remote確認最新版f88c11b。沒有合併發布分支或部署Functions。公開4檔GET皆因工作區CONNECT 403無法讀回，Pages建置/公開hash及該使用者實機狀態尚未確認，不因讀回受限重送。若更新後仍拒絕，應取得新版entry-encounter/authorize或assets的原始code/message再處理真正後端或素材原因，不能用generic訊息推測並任意放寬驗證。
