# 蝕月烏鴉射擊同步恢復修正

2026-12-04，使用者回報戰鬥途中仍會拉弓無法射擊，要求確認修正。此次只修改玩家端 verified-input-client，不改後端驗算、傷害、冷卻、血量、獎勵、准入或正式玩家資料；本次未發布 main／Pages。

## 可重現原因

射擊輸入控制器 flush 將 ops/recovery-pending 視為永久錯誤，令 blocked=true。原請求即使稍後可由原編號找回，也會在發送前被 INPUT_CLIENT_BLOCKED 擋住。另一條路徑是輸入超過伺服器 3000ms 時限而明確拒絕 INPUT_TIME_WINDOW／INPUT_EVENT_TIME，舊版同樣永久鎖住。本次兩個新增測試在修正前均失敗，修正後通過。這證明兩種實際程式故障路徑，不代表已取得使用者當時裝置的錯誤紀錄或排除所有網路／觸控原因。

## 恢復界線

ops/recovery-pending 維持可恢復，保留同一批 payload 與 requestId。逾時／未知結果仍不可丟棄或另建編號；只有 invalid-argument 且 reason／message 精確為上述兩項時間拒絕，才移除已明確拒絕的批次，清除過期未送輸入，沿已確認序號接受新的手勢。取消尚未確認的命中視覺去重記錄，避免下一支真正命中的箭沿用 hitIndex 而不顯示命中效果。權限／序號／規則錯誤仍會阻擋，不略過後端驗證，不補算或重播過期傷害。

網路未恢復期間無法保證伺服器即時接受攻擊；修正目標是恢復後可繼續操作，而非偽造離線傷害。

## 隔離驗證

- node --test tests/verified-input-client.test.mjs tests/farm-archery.test.mjs tests/verified-combat.test.mjs：23 項通過。
- node tests/farm-archery-repeat-browser.cjs：真實 Chromium／Phaser／滑鼠及觸控，既有16組三種弓與內外釋放／resize／失焦等情境通過；新增真實 raven input controller，在原請求已提交但回覆遺失、等待收據、恢復後以觸控再次拉弓放箭，不切換武器即可接受第二箭，已確認序號為2，原批次維持原ID。
- 零正式請求／玩家資料寫入。尚未在玩家原裝置人工驗收。
