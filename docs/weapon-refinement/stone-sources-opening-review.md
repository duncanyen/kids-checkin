# 精煉石：原測試農場漸進式開放準備

日期：2026-11-30（台灣）。排行榜已由使用者回傳RELEASE_VERIFIED，本輪不重做。原農場武器移轉、只讀對帳及玩家被動驗收已完成。這輪未部署、未發布設定、未新增精煉石或修改任何正式開關。

## 目前接續的範圍

沿用已修正Profile的原指定farm，scopeHash為 `7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e`；不使用管理員Auth UID推定遊戲Profile，不擴大其他群組或全服。

預備白名單只有一個完整{uid,groupId,accountId}，提案flags：

```json
{"instances":true,"stoneSources":true,"refinement":false,"combat":false,"reset":false}
```

不開新的武器精煉／解除，不產生新的精煉能力，統計保持關閉。已取得能力與已鎖定寶箱內容沿用既有保留機制；不以停止准入刪除資產。

## 來源與初始參數

若正式已有營運設定，全部保留，不重設成表格。未發布時，使用既有Stone.defaults草擬：

| 來源 | 新增精煉石 |
| --- | --- |
| 簽到第3天 | 1顆 |
| 簽到第7天 | 3顆 |
| 每日全部既有任務完成並領獎 | 1顆，每日一次 |
| 大野狼／老虎／大金剛寶箱 | 開箱額外10%獲得1顆 |
| 地鼠／烈火龍／巨飛鷹寶箱 | 開箱額外20%獲得1顆 |
| 毒牙眼鏡蛇王／遠古巨人寶箱 | 開箱額外50%獲得1～2顆 |
| 虎頭蜂 | 此版精煉石額外來源關閉 |
| 營運禮包 | 沿用既有商品／發放規則；不自動建立禮包碼 |

寶箱表是「已取得寶箱內的額外石頭機率」，不調整怪物原寶箱掉落率、金幣或戰利品。新箱於掉落當下鎖定stone版本／rule／hash；舊箱與已領取簽到／任務不追溯補發。若今天已領完原每日獎勵，開放來源後不重領，依原週期等下一次；不重置日期或任務來取得測試材料。

精煉石維持可堆疊、無期限、不可裝備／丟棄／出售／玩家交易／贈送／商店購買。唯一權威庫存仍為farm.refinementStones，只有可信任交易增加或扣除，不能從前端直接寫入。

## 已完成的隔離證據

- 40項來源／白名單與審查分析測試通過。其中新案例沿用production service、testAccount=false、無testEnvironment准入旁路，只有stoneSources開放；自然簽到第1～3天，第3天並行領取只發1顆、原金幣不變；同帳號另一群組第3天不發，暫停來源後不新增。
- 5項唯讀準備工具測試通過：固定來源／素材SHA、兩段內嵌Node程式語法、錯誤原reader在雲端操作前中止、CLI沒有apply／publish／scope覆寫。
- 官方Firestore1.19.8精煉石suite 2/2：真實原子每日領獎與Rules拒絕直接改石頭、設定及交易記錄。這輪只跑此suite，不拿它宣稱全套Functions／Auth已重跑。
- 真實Phaser＋隔離SDK／MemoryDB原每日入口及倉庫入口通過，320／390px精煉石藍色透明圖及不可裝備／丟棄。瀏覽器為了即時驗證顯示，使用僅限fixture的第1天額外1石及庫存5；正式預設仍第3／7天，不將fixture當成正式規則。

證據：[來源測試](evidence/stone-opening-20261130/source-and-scope-tests.log)、[Firestore](evidence/stone-opening-20261130/firestore-summary.json)、[倉庫圖](evidence/stone-opening-20261130/warehouse-390.png)。沒有操作正式玩家資產。

既有capabilities.combatBonusEnabled在已移轉V2時會為true，表達能讀取／保留既有能力，不等同release.flags.combat已開。隔離案例明確檢查正式release.flags.combat=false、+0及attackBonus=0、新精煉被拒絕，不以這個UI能力欄位誤判已啟用或擅改保留機制。

## 新唯讀工具

`review-single-farm-stones.py` 搭配 `lib/stone-opening-review.cjs`：

1. 驗證原prepared runner／guard及plan／快照，僅取原actor；舊計畫只用於歷史身分綁定，不延長任何寫入授權。
2. 使用原固定雜湊reader及Firestore batchGet projection，同一readTime讀指定farm／owner／成員／有效戰鬥、trustedReady、三個參數pointer與版本、目前release；不掃描玩家、不讀PIN或密碼，不執行SDK發獎。
3. 從固定f33c74d下載已核對SHA的原始驗證器，直接用既有後端validate／defaults／fingerprint驗證，拒絕無效或尚未生效的版本。正式已有參數保持原值，未建立才在本機放defaults。
4. 唯讀取得台灣／新加坡gameOpsFarmTransaction、gameOpsDailyChallenges、gameOpsRedeem、gameOpsAdmin共8筆runtime metadata。此為准入相依核對，不是重做B1或重部署。
5. 確認正式玩家5個精煉石相關JS／藍色PNG SHA；若已正確，不需額外玩家前端發布。這輪不包含木棒UI或排行榜發布。
6. 產生私人bundle-draft與stone-whitelist-proposal、公開summary；不呼叫管理寫入API、不發獎、不產生有效confirm／requestId。output必須在Git之外，檔案0600／目錄0700。

工作區無正式Google登入；實際設定／runtime／公開檔案新證據仍待Cloud Shell執行。只回傳summary，不上傳private檔案。指令不接受apply、publish或不同scope。

## 後續正式步驟（本輪尚未執行）

1. 審閱只讀summary與本機bundle，確認來源數值、八個master及公開素材。有缺口先處理，不直接發獎湊庫存。
2. **設定草稿與影響預覽**：沿用營運中心現有refinementSaveDraft／refinementValidateDraft。既有管理API採refining／reset／stones三部分bundle，首次發布可能同時建立三份參數版本，但不會因此開啟武器精煉或解除。必須保留已有設定，審閱expectedRevisions、validationHash與前後值後，另核准refinementPublishDraft。不能先開總開關繞過單獨publishStoneConfiguration的enabled要求。
3. **runtime控制主開關**：另固定最小變更與來源／權限／回復基準後核准；daily負責簽到／任務、farm負責新箱／倉庫、redeem負責禮包，admin顯示控制狀態，兩區需一致。只開NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED不代表已開玩家來源；此時完整release.flags先維持全false，allowlist未生效前不發石。
4. **單農場stone-only准入**：以新revision／參數hash預覽上述一個scope flags，另核准同份confirmationHash後才發布。不勾refinement、combat、reset，不改statistics。其他群組同帳號不准入。
5. **有效發獎驗收**：由原每日任務／簽到／新怪物寶箱入口自然領取；先記錄餘額與唯一grant／box收據，確認只增一次、舊金幣／物品不變、倉庫圖示可見。重送只回原結果。若今天已領或不在第3／7天，使用未領每日任務或等既有週期；任何補償另走具稽核營運交易並另核准，不直接改farm。
6. **暫停**：沿用refinementPauseRelease(pauseStoneSources=true)停止新來源，保留已取得石頭／武器能力與舊箱鎖定規則。停止後檢查無新增來源，不刪庫存、不整庫還原；既有關閉統計trigger仍可能有呼叫費。

本輪只把具體提案與唯讀核對工具準備好；正式設定、主開關與白名單寫入均待逐步審閱／核准，沒有默認全服開放。
