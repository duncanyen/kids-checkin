# 水豚三倍行走速度／40秒

保持既有入場線段、雞舍前正弦往返及原本起跳路徑。進場5000ms縮短到1667ms（整數毫秒取整），巡邏相位時間乘3；同一巡邏路徑約以三倍速度走完。新戰鬥期限從出場起算40000ms，血量70000、5%出場、3級自家、橘1顆售1000、額外寶箱5%均未改動。

原圖集已有四張不同腳步（0–3），無需重畫。capybara_run從8fps提高24fps，攻擊、受擊與倒地速度不變。真實Phaser行走中採樣觀察到四個影格及改變的座標，並通過近戰與連續三次觸控拉弓；沒有逐次攻擊網路上傳。

## 新舊戰鬥相容

新 beginBattlePage宣告capybaraProtocol:2。後端session接受1/2，但只為2建立新版水豚。新挑戰保存capybaraMotionVersion:2；本機與伺服器同一純函式才使用三倍時間。未帶版本的既有戰鬥繼續舊路徑與原deadline，不能重新解釋正在飛行的箭矢。舊快取前端暫不生成新版水豚，更新後恢復生成；其他怪物與原先已產生的戰鬥照舊。版本值來自可信任後端挑戰，不接受客戶端修改結算參數。

## 發布範圍

基準main a147c83a7fe98872a9a3a385781d555706b42482。只更新asia-east1/gameOpsFarmTransaction來源中的farm-combat.cjs、farm-transactions.cjs、game/verified-combat.js；保留其餘所有ZIP檔案、環境、Secret、IAM、Rules、營運中心與參數。新加坡與背景觸發器均列為保護對象，不改動；這不是已完成區域退役。設定或main變動就停止。之後只發布四個前端：capybara.js、verified-combat.js、battle-page-client.js、client-release.js。

發布工具scripts/release-capybara-tuning.py只用現有gcloud登入，不用ADC；先準備/保存舊來源與參數，再單次來源PATCH，驗證後才推送明列前端至main。獨立提交標記.nexus-capybara-tuning-v1-attempt.json，和先前怪物上架標記分開；後者存在屬已完成的前次發布，不應阻止本次新調整。同一本次標記存在則只後檢，不刪除或重送。

## 驗證

- `node --test tests/farm-capybara-speed.test.mjs`：5項，路徑重參數等價、進場端點、既有快照、不影響其他怪、四影格與fps。
- `python3 scripts/test-release-capybara-tuning.py`：6項，使用相容來源基準/tmp/capybara-current-validation/game-admin/functions（可由CAPYBARA_RELEASE_TEST_BASELINE指定），完整prepare、非修改來源逐位元保留、未知來源拒絕、不確定部署禁止重送、後端驗證先於前端。
- 相容完整後端fixture /tmp/capybara-speed-validation，以已上架水豚後端增補本次三個模組，34項後端測試通過。game-admin/tests/capybara-tuning.test.cjs須在完整相容後端中執行；Git main裡的舊backend工作目錄不是正式來源替身。
- fixture使用tests/helpers/capybara-tuning-browser.cjs配合既有farm-private-backend-browser harness，在本分支HTTP服務真實Phaser測試。腳步採樣與畫面在/workspace/capybara-speed-review；伺服器使用MemoryDB與隔離SDK，未存取正式玩家資料。

正式人工驗收仍需出場、移動/腳步、40秒逾時、近戰/連續弓箭、勝利獎勵不重發。回退需要原來源與前端四檔一起審查；新版戰鬥進行期間不得直接恢復無法解讀motionVersion:2的舊後端。先阻止新的新版水豚產生，等待40秒期限及既有結算寬限，查無未結算新版戰鬥，再執行經核對的來源回退。工具不自動回退或刪除任何資產。
