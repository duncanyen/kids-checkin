# 蝕月烏鴉：名稱、弓箭恢復、完整圖集與身體傷害

2026-12-03（台灣）。使用者要求統一改名、修正反覆拉弓後無法發箭、移除飛行下方殘影／補完整圖片、非核心也造成三分之一傷害。保留raven內部ID、50000HP、120秒、新戰鬥出場可射擊、現行出場／獎勵設定及精煉／材料／統計／白名單／移轉狀態。

## 修正

- 玩家戰鬥、離場、寶箱／獎勵及後端怪物顯示名稱統一蝕月烏鴉，內部索引／收據ID／既有資產不改。
- verified-input-client可重現：回應遺失超過3秒後advance重新驗算過舊pending，會把INPUT_EVENT_TIME變成永久blocked，連原固定ID收據重查都無法繼續。既有送出batch與requestId完全保留，重試不先重算過期輸入；僅丟棄從未送出的過期手勢，重新連接seq至已確認狀態，不自動補射、不重播經濟交易。不放寬伺服器時間／序號／速率防護。兩項測試驗證6秒遺失回應後同ID恢復、不重扣、新射擊可繼續及未送出過期輸入不佔後續seq。無法宣稱所有裝置上的未知輸入問題均已涵蓋。
- 使用imagegen重繪／去背完整16格（降落／拍翅／受擊／擊敗）；技術切格固定16px透明邊距、不重畫像素，來源保存docs/art-source/raven/repaired-review.png，發布assets/farm/raven/v2。移除原下方shadow與半血clone sprites；半血仍變色，沒有分身傷害或獎勵變動。角色下方放血條與說明，避免遮擋胸口／翅膀。圖集／快取／敗北幀映射同步更新，不引用舊36格位置。
- 新戰鬥snapshot ravenRulesVersion=3：核心全傷害，身體與翅膀外圍傷害floor(實際該箭傷害/3)、最低1。例如該箭原傷害300則外圍100；既有浮動／暴擊先照原公式算，再按部位縮放。同箭先接觸身體時暫存接觸直到離開／到期／戰鬥期限前，若途中穿過核心只算一次全傷害，不先扣1/3再扣全額。空白區域／近戰不傷害，純外觀不新增額外命中實體。舊version1/2會話仍核心限定，不中途改既有戰鬥規則。

## 驗證

node scripts/prepare-game-admin.cjs後執行node --test tests/raven-art.test.cjs game-admin/tests/*.test.cjs tests/verified-input-client.test.mjs tests/farm-archery.test.mjs：402/402通過。含server實際非核心扣血／重送去重、核心優先只一擊、空白miss、舊規則保留、超時結算、名稱與素材映射。圖集16格每格外緣alpha=0、每格有完整角色像素，無相鄰格污染。

node tests/farm-archery-repeat-browser.cjs：真實Phaser／滑鼠及觸控、三種弓、legacy/verified共12情境通過，每組持續14箭及resize/cancel恢復。RAVEN_TESTS=1 FARM_BASE_URL=http://127.0.0.1:8032 node tests/farm-private-backend-browser.cjs：真實Phaser／MemoryDB伺服器／實際拉弓確認扣血、390/320px、無shadow/clones、新名稱／版本3、血條及說明不遮角色、無pageerror通過。截圖/tmp/nexus-raven/raven-hit-390.png及raven-320.png。未連正式玩家資料，未部署、推main、更新Hosting或移轉。

## 發布範圍

僅兩區FarmTransaction替換farm-combat.cjs、chests.cjs、encounters.cjs、game/raven-core.js、game/verified-combat.js；兩區Admin替換chests.cjs、encounters.cjs。保留完整原封包其他檔案及所有env/secrets/IAM、材料相容修正。後端來源／設定與非目標服務後檢通過後，才推12個玩家檔案（含2個新圖集）；既有main其他內容保留，管理站Hosting不變。正式需使用者Cloud Shell執行固定工具，不能宣稱本機完成正式發布。

固定後端來源2ba8c1acaae23244f57a635a7770a273937f4cb5；玩家候選615441d83b1281d5a7a759ff4f04d573c23e8110；main父版本ec19d244f0a64a0ad4d4113f16046d3497c54786。補充Firebase functions/deadline-exceeded同樣沿固定batch ID重試；隔離測試確認長延遲後可恢復，不因暫時逾時永久鎖弓。共402項模型／後端／圖集回歸通過。

scripts/release-eclipse-raven-repair.py保存目前四份設定fields/updateTime，整體hash前後保持；不要求出場／寶箱回最初預設。依原來源zip限定替換Farm五檔/Admin兩檔，核對四支及既有env/IAM/non-target後再推十二檔玩家前端，玩家候選包括最後的deadline修正。獨立exclusive單次marker，中斷只postcheck。9項離線工具測試通過，核對精確檔案範圍、固定來源hash、跨時間ZIP一致、私人基準變更拒絕、現行main父版本及原村落／弓箭按鈕／精煉UI保留，自訂設定保留且只GET，設定變動在任何reserve/upload前停止。正式完成需回傳ECLIPSE_RAVEN_REPAIR_RELEASE_VERIFIED；本地沒有雲端部署。

## API 401後限定續行

使用者於/home/duncan_yen/nexus-eclipse-raven-repair.pUjXwN遇API_HTTP_401；原工具唯讀後檢已證實台灣FarmTransaction/Admin完成，新加坡兩支來源未驗證，main尚未發布，其他Functions/Hosting及設定保留。原準備的publicationCommit為8d8e22f741e630a179f3cfc5d6a0ed6f44aaf58c，planHash 4e88eaf07bb41f0018ebb3ca2e2187ae22bf9e7ed9e9f009925f6933e7e07f5e。不能從未驗證直接推斷可重送。

新增continue-eclipse-raven-singapore.py，固定原release.py SHA f3a88a3d6ec71a5b45f55bcc28311349d6993df08b93546b73c85906b312fe37；以原bindings核對私有ZIP/manifest/plan/工具/player commit。要求原全域marker同目錄同plan、原24h期限未變、台灣兩支已驗證且有attempt、新加坡兩支無attempt/operation且完整來源／metadata／IAM等於原before、原四份設定hash／non-target／Hosting／main一致、無既有push attempt。新exclusive continuation marker防止第二終端重送；原任何marker不刪。

只送出原新加坡FarmTransaction與Admin兩次source PATCH，逐次核對已完成來源與未送出基準；upload後metadata再核對。四支後端全部驗證後，使用原publish_player推原commit，不產生替代前端提交或整支merge；只做Pages唯讀輪詢，最後原postcheck。每次API request前把helper token cache清空，讓gcloud提供目前token；不輸出token、不重播失敗POST/PATCH、不改原工具及封包。遇401／中斷只原postcheck。

10項mock隔離回歸通過：僅新加坡兩支、臺灣不重送、四支通過後才推原commit、後端驗證失敗不推、來源／設定／Hosting／global marker／期限／已有target或push attempt拒絕，以及新token每次邊界取得且401不重送、中斷marker防重送。沒有讀寫正式環境或操作玩家資料。本步沿用原四支修正後十二檔前端發布授權。
