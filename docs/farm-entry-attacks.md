# 怪物出現在畫面上即可攻擊

2026-12-01（台灣）。依使用者要求，恢復進場期間可攻擊，不需等待怪物到定點。只改攻擊可用時間與對應命中驗算，不改HP、武器傷害／精煉／爆擊／手勢、攻速、怪物進場動畫／路線／approachEndsAt、總時限、戰利品或准入。

## 修正

- `js/farm/combat-damage.js` 的共用 `battleAttackAvailable` 改以startedAt及deadline檢查有效戰鬥，不再把approachEndsAt當無敵時間；仍拒絕非數字時間、開始前／截止後與損壞的時間metadata，缺時間欄位的舊會話沿用相容行為。
- `js/farm/verified-combat.js` 的伺服器／前端共用物理模型移除箭矢抵達時間限制；可見怪物仍需真實掃掠碰撞，新增bodyOnScreen過濾，畫面外不能產生命中。近戰仍需合法畫面座標及hitbox，飛行怪物仍不能近戰。
- `js/farm/dragon.js`（共用多種BOSS）移除「進場中抵達後可攻擊」提示；保留安全更新／戰鬥時間、動畫狀態、近戰與弓箭限制。archery.ready與backend-client已沿用共用時間函式，無需新增每下一次Firebase讀取。
- `game-admin/functions/farm-combat.cjs` 同步不再拒絕進場命中，錯誤提示只針對未開始／失效；包內game/combat-damage.js、game/verified-combat.js由既有prepare-game-admin產生。
- 玩家release marker預備更新為20261201-entry-hit-v1，尚未發布。

## 驗證

37項單元／實際服務MemoryDB測試通過：九種怪物+0／+1在可見進場位置的近戰或弓箭命中，後端與純模型血量一致；V4／V5進場期可攻擊，開始前／截止後拒絕；箭矢確在arrival之前命中；畫面外點擊／空箭不扣血、飛行怪不能近戰；HP／deadline／arrival metadata不變；合併重送、過期／偽造／節奏與單次獎勵原防護保留。

實際Phaser +9公開村落入口瀏覽器情境通過：大金剛／虎頭蜂／遠古巨人第一下在arrival之前成功，傷害字立即出現、後端血量一致；合併請求、丟回應同ID恢復、混合武器與每日計數／各戰利品一次。測試fixture允許受控精煉亂數，不是正式資產。

新版verified input九怪物瀏覽器回歸亦通過：正常村落入口、即時預測／伺服器HP、320/390/768px投影、實際拉弓／合併輸入與離場不發獎。官方Emulator／正式環境未在本輪執行，不冒稱已通過。首次瀏覽器執行因本機8032伺服器未啟動而ERR_CONNECTION_REFUSED，啟動測試server後重跑通過，不是遊戲程式錯誤。

舊合併計數路徑仍沿用既有可信任時間／裝備／傷害計算與重送去重，不因移除arrival等待就變成完整碰撞驗證。真正碰撞與輸入重播由已實作的inputProtocol1路徑提供，正式准入狀態不由本次改變。

## 正式套用順序（本次不執行）

1. 從兩區現行gameOpsFarmTransaction不可變來源建立私人備份、保存環境／Secrets／IAM／revision，核對當前來源，不能拿舊env全關套件覆蓋已開原農場精煉。
2. 只更新兩區gameOpsFarmTransaction來源中farm-combat.cjs、game/combat-damage.js、game/verified-combat.js，保留排行及其他來源內容、所有env／Secrets／IAM和准入／統計；先後檢再更新前端。不重新部署Admin／Daily／Redeem／統計或Rules。
3. 玩家前端只發布combat-damage.js、verified-combat.js、dragon.js、client-release.js，保留main既有倉庫UI／排行。先後端再前端，避免新前端預測早期傷害卻被舊後端拒絕。舊前端接新後端仍只是等待原arrival，不影響原操作。
4. 安全更新後驗收進場移動期間近戰／實際拉弓、+0與精煉武器、期限與一次獎勵。現有會話仍使用原metadata，不重置戰鬥或玩家資產。

本輪僅完成程式修正與隔離驗證，沒有正式部署或改資料。原農場精煉狀態、其他26農場待審移轉及既有統計關閉狀態保持。

瀏覽器回歸初跑在多尺寸切換後，烈火龍拉弓等待逾時；測試使用80ms等待仍落在Phaser resize延後佈局期間。僅將fixture等待調為350ms後重跑九種全部通過，沒有改正式弓箭手勢或碰撞範圍。程式修改及測試證據見docs/weapon-refinement/evidence/entry-hit-20261201/。

## 台灣／新加坡後端部署腳本

使用者已明確要求更新兩區gameOpsFarmTransaction的script。工具 `scripts/deploy-entry-hit-backend.py` 固定78a3c2c三個修正檔SHA，先prepare只讀保存兩區現行不可變ZIP、完整metadata／env／secret綁定及invoker policy digest，再比對舊三檔SHA；來源不符就停止。新包與原包清單完全相同，只有這三檔內容不同，排名模型與其他所有檔案hash必須相同。

執行採Cloud Functions v2 `PATCH ?updateMask=buildConfig.source`，body只含name與buildConfig.source；不傳env、Secrets、IAM、codebase、Rules、Hosting，不執行Firebase CLI的預設全關設定。要求目前master=true、private/farm backend=true、statistics=false/absent；既有原農場精煉准入維持，不把此更正當成新功能開啟。

prepare與execute分開，24小時有效，私有out不在Git。第一次execute必須機器可讀核准字串；該字串只是對應使用者本次已核准的兩實例更新，不再詢問同一授權。HOME全域一次席位綁定原out及planHash、每實例attempt在上傳前保存；相同腳本不自動重送，錯誤／中斷只有postcheck。來源上傳後再讀一次metadata防止併發變更才PATCH；不是跨兩區原子交易，也不承諾能鎖住其他部署者，執行期間請勿另行部署。

後檢要求兩區ACTIVE、更新來源逐檔吻合新manifest、所有其他build/service/env／secret設定與invoker IAM未變；非目標Functions全量metadata（只對Eventarc filter無序欄位排序）／營運中心Hosting release／main SHA保持。部分或未知結果回POSTCHECK_REQUIRED_NO_RESUBMIT；都符合才為ENTRY_HIT_BACKEND_DEPLOYMENT_VERIFIED。沒有查寫玩家資料、參數或白名單，不自動回復。

四項Python隔離測試通過：精確3檔替換、未知基底／替換拒絕、接受現行master=true而不改原row、秘密綁定及自訂env保留、模擬API只送兩次source-only PATCH、後檢不寫、重送／無核准不操作。Google API為fixture，本機無正式登入，不代表正式部署已執行。已固定helper只重用metadata／ZIP／upload等函式，不執行它原本的排行、索引或前端發布main。

指令完成後貼摘要，才接續玩家前端發布；本輪不推前端main，也不自動回復。來源／環境私有備份留在Cloud Shell，不貼聊天或提交Git。

## 正式發布完成紀錄（使用者後端證據＋本機Git）

使用者已回傳兩區ENTRY_HIT_BACKEND_DEPLOYMENT_VERIFIED、functionsVerified=2；planHash 9b1e6679cfedcba73420288eaa4582ad00773bd46f676b1ab11487f8de2c31fc，證據在使用者Cloud Shell的nexus-entry-hit-backend.rZy0oT/result。其他Functions／管理Hosting／當時main保持，既有開關及設定保留，沒有玩家資料寫入。本工作區沒有另用Google憑證部署。

其後使用者明確核准四個已驗證前端檔案發布main／GitHub Pages。已建立以f5cd360為父的獨立提交3730d29cbb6581edb15841bc2cfcd408b58e3390，推main成功且git ls-remote讀回相同。只改combat-damage.js、verified-combat.js、dragon.js、client-release.js，取自已驗證78a3c2c；沒有整支合併release分支，原倉庫UI／排行／其他前端、後端均未變。

工作區對Pages的CONNECT代理回覆403（未取得網站HTTP結果），所以未宣稱公開artifact核對通過。新增verify-entry-hit-player-publication.py，固定此提交四檔SHA，只公開GET、不用憑證／部署／玩家API；全部吻合才ENTRY_HIT_PLAYER_ARTIFACTS_VERIFIED，人工進場命中與已安裝PWA更新仍待驗收。舊武器UI九檔檢查器綁定其舊release marker，不能拿它當本次四檔新版本檢查器。
