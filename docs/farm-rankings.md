# 偷蛋王與打怪王排行榜

本期記錄期間：**2026/11/30 06:00:00～2026/12/07 00:00:00（Asia/Taipei）**。包含開始時間、不包含截止時間；UTC為2026-11-29T22:00:00Z～2026-12-06T16:00:00Z。11/30午夜至06:00不累積本期分數。

兩榜共用 `js/farm/ranking-core.js` 的時間與欄位設定；偷蛋王使用 `farm.stolenEggs20261130`、打怪王使用 `farm.monsterKills20261130`。缺欄位視為0，首次有效成功結算加1，不批次清空玩家文件。上期1123與更早欄位保留，不帶入新榜、不回填發布前的成功紀錄、不新增自動發獎。

偷蛋沿用有效成功偷蛋計數；怪物包含大野狼、老虎、地鼠、烈火龍、巨飛鷹、毒牙眼鏡蛇王、大金剛、遠古巨人、虎頭蜂，共九種。原公開村落資格、群組＋帳號區隔、Top10、同分排序、移除帳號排除、收據冪等與獎勵規則保持。舊週期收據在新週期重送不加分，也不重發雞蛋／戰利品。

## 修改與發布範圍

時間、欄位與文字只改共用ranking-core；更新客戶端release marker，避免舊分頁在正式更新後默默繼續操作。既有 `scripts/prepare-game-admin.cjs` 將共用模型封裝至Functions，前後端需同版本；兩者scoreField不符時既有UI顯示同步提示，不能回退全服掃描。相關測試fixture改為新週期，舊週期資料另明確保留作跨週回歸測試。

正式發布需要既有 `gameOpsFarmTransaction`（可信任累計）與 `gameOpsAnnouncements`（排行查詢）的相容版本，並更新玩家GitHub Pages。正式服務實際region清單及固定來源需於部署方案核對；這次沒有部署Functions、推main、修改正式資料或啟用精煉／統計。原B1/B2/B3成果不重做；新的排行榜更新不能聲稱已在正式區生效。

## 兩個本期索引

需要users collection-group、DESCENDING：

- `farm.stolenEggs20261130`
- `farm.monsterKills20261130`

既有獨立工具會從共用設定取得兩欄，先唯讀檢查，另行核准後用 `--apply` 新增並保留各欄既有索引；不部署整份indexes.json，不刪上期索引。

```bash
node scripts/ensure-farm-ranking-index.cjs --project homebasedb
# 另行核准本期兩個索引後才執行
node scripts/ensure-farm-ranking-index.cjs --project homebasedb --apply
# 重複此唯讀檢查直到兩個均READY，未READY不可發布榜單查詢
node scripts/ensure-farm-ranking-index.cjs --project homebasedb --require-ready
```

## 驗證

全部765項單元測試通過；其中相關50項單元／後端整合／索引測試通過：台灣起訖毫秒邊界、六小時空窗、1123成績保留、舊偷蛋與打怪收據跨週重送不加分、九種怪物、公開資格、Top10及索引保留。

```bash
node scripts/prepare-game-admin.cjs
node --test tests/farm-ranking.test.mjs tests/farm-ranking-index.test.cjs game-admin/tests/farm-ranking-query.test.cjs game-admin/tests/farm-backend-integration.test.cjs game-admin/tests/combat-v2.test.cjs
WEEKLY_RANKING_TESTS=1 node tests/farm-private-backend-browser.cjs
```

隔離瀏覽器從原遊戲排行榜入口通過：兩頁籤日期、上期歸零、實際後端驗證擊殺／重送、1025隻顯示、公開資格及320/390/768px。使用真實Phaser＋Chromium與MemoryDB／隔離SDK，沒有正式登入或資料寫入。截圖／記錄見 `docs/weapon-refinement/evidence/weekly-rankings-20261130/`。

更新release marker後，同版本安全恢復測試fixture改讀目前FARM_CLIENT_RELEASE，避免把正常版本誤當舊版而提前停止；沒有放寬實際更新檢查。此次新source已不同於上一輪精煉66項Emulator證據的雜湊，不可拿舊source proof直接核准這個新候選。
