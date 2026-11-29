# 交易逾時恢復結案與指定農場白名單開放審查

日期：2026-11-30（台灣）。本輪只修改隔離測試、獨立唯讀工具與文件；沒有新增正式資料寫入、部署、補發或功能啟用。

## 恢復失敗的根因與修正

已重現舊測試：精煉成功提交、回應延遲超過本機100ms測試期限；重新載入後，共用 `safety-runtime.js` 先用 `getFarmTransactionResult` 查詢原requestId，得到completed後，`transaction-journal.js` 正確清除共用journal與同內容的精煉專用pointer。舊測試仍等待精煉專用「確認原交易結果」按鈕，15秒超時。重現紀錄顯示查回同一ID、pending清單為空；不是重複扣款或收據遺失。

修正 `tests/helpers/refinement-ui-browser.cjs` 的期待流程，以現在的共用安全恢復為準。`tests/farm-private-backend-browser.cjs` 增加原action觀測及僅在隔離測試啟用的到達前失敗注入。沒有放寬交易保護、延長等待秒數來掩蓋失敗，也沒有在正式程式加入測試開關。

新增三條實際遊戲倉庫路徑：

1. 精煉成功扣款、回應遺失：重新載入查回原ID，金幣與材料只扣一次，武器為+1，舊pointer與journal清除。
2. 解除成功退款、回應遺失：查回原ID，退款只發一次，武器為+0，紀錄清除。
3. 精煉請求尚未到達後端便中斷：重載及「確認原交易」只讀，不消耗；唯有玩家按「以原請求重試」才重送同ID並扣款一次。測試期間的 `ops/recovery-pending` 為此情境預期阻擋，不是假裝農場已載入成功。

完整原流程仍驗證成功／失敗、連點、版本過期、資源不足、+3/+6/+9外框／能力、解除取消／確認、精煉後出售價格與損失提示，以及320/390/402/440/768畫面。

## 驗證結果與限制

| 驗證 | 結果 |
| --- | --- |
| 完整Phaser倉庫精煉UI回歸（含三條新恢復路徑） | 通過 |
| PWA安全瀏覽器流程：跨分頁交接、同ID、離線／重連、安全更新 | 通過 |
| 原遊戲倉庫白名單路徑（testAccount=false）、暫停新交易保留已得能力 | 隔離驗證通過 |
| 精煉客戶端及安全journal單元測試 | 22/22 |
| 新白名單唯讀審查工具純邏輯測試 | 5/5 |
| 官方Firestore1.19.8、candidate Rules與14組SDK交易測試 | 66/66；source proof吻合 |

[原重現](evidence/refinement-recovery-2026-11-30/reproduction.log)、[完整UI](evidence/refinement-recovery-2026-11-30/browser.log)、[恢復摘要](evidence/refinement-recovery-2026-11-30/recovery-summary.json)、[Firestore證據](evidence/refinement-recovery-2026-11-30/firestore/summary.json)。瀏覽器使用真實Phaser／Chromium與MemoryDB／隔離SDK；66項另由真正Firestore Emulator執行，不把MemoryDB冒充真實Rules證據。不是實體iPhone或正式Auth全套驗證；這輪沒有登入正式環境操作。

## 已完成正式證據（使用者提供，不重做）

原指定scope `7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e`、plan `be1919e5f586015859a35911e5bf975a9307d1d9fc25ab41f47553fba8f89d88` 已完成兩把+0武器移轉、獨立只讀對帳，並由使用者確認登入後雙手斧／獵弓個體、裝備、重整保存正常。原農場完整備份／指紋綁定見single-farm-migration-runbook.md。最新本機快照仍未異機保存／獨立還原，不因UI或本次測試變為已完成。

B1／B2／B3及原玩家驗收不重做。最新畫面改善commit `87fe9cf9f3ed7c8d90a4e2da3e280d1cf8b82ca3` 只在 `release/weapon-refinement-compat-20261128`；[手機圖](evidence/weapon-inventory-ui/mobile-390.png)。未合併main或更新正式GitHub Pages，因此正式網址不會因分支push而立即換圖。

## 本輪完成的白名單審查準備

工具：`scripts/review-single-farm-refinement.cjs`。

- 只接受原private prepared目錄及新本機output，不接受project、scope或apply選項。核對原runner／guard SHA，再用原plan／snapshot／source固定綁定載入同一actor；不將管理員Firebase Auth UID當遊戲Profile ID。允許過期計畫只作歷史唯讀對帳，不延長原寫入批准。
- 以既有ADC、`writeAllowed:false` guard及readOnly Transaction讀取指定農場／owner／歸屬／有效戰鬥、目前release、精煉pointer與其唯一版本；用原job執行verify，沒有移轉或新授權檔。
- 唯讀取得台灣／新加坡 `gameOpsFarmTransaction`／`gameOpsAdmin` 四筆runtime metadata，不重送部署。報告實際server gate與statistics狀態，不憑本機預設推定正式值。
- 檢查schema2 active、歸屬與數量／裝備投影、設定版本／內容hash／生效時間、+1可用性、金幣／精煉石餘額。若既有精煉state、進行中戰鬥、設定未發布或材料不足，列出缺口，不初始化、不補發。
- 所有來源原始資料只在記憶體；scope／提案私人檔0600、資料夾0700，禁止output在Git checkout。公開summary只列scopeHash、版本／狀態與資源摘要，不列原UID或雲端憑證。gcloud與ADC身分未獨立核對如實標false；只讀成功不代表未來擁有寫入權限。
- 產出 `proposal.private.json` 綁定現行release revision、先前version、精煉config hash及單一scope proposalHash。它沒有requestId、confirm、confirmationHash，不是有效發布請求，`publicationAuthorized=false`。

用原準備工具選定的Node22執行：

```bash
"$NEXUS_NODE" "$NEXUS_REVIEW/review.cjs" \
  --prepared-dir "$HOME/nexus-single-farm-plan.pfBzTt/result" \
  --output "$NEXUS_REVIEW/result"
```

目前工作區沒有Cloud Shell憑證或原私人快照；尚待使用者執行此只讀工具，不能宣稱正式參數、材料與開放條件已核對。只回傳summary，不上傳private檔案。四筆runtime metadata、設定readOnly Transaction與資產verify不是跨所有服務的單一快照；正式啟用前仍需由既有後端以revision／版本／歸屬重新驗證。

## 建議首次開放範圍（尚未核准）

提案只有原農場，其他群組的同帳號不開放：

```json
{"instances":true,"refinement":true,"combat":true,"reset":false,"stoneSources":false}
```

先開放一個農場的精煉與戰鬥能力，兩者在同一release版本同步生效；解除、精煉石新來源及統計先維持關閉。這是建議審查範圍，不是已收到核准。若使用者需要同時驗收解除或材料來源，需另列範圍與必要版本，不能暗中擴大。

正式尚待核對／授權：

1. **固定生效參數**：實際精煉pointer／version／hash、+1費用／能力；不存在時先由管理流程準備草稿與預覽，另行核准發布。不能跳過後端驗證。
2. **材料與消耗意願**：先讀目前持有量。第一版+1依初始設定為1000金幣＋1石，但正式必須以已發布報價為準。不足時另審既有來源或具稽核營運補償，不能直接改farm；不得借此開全服掉石。
3. **runtime master**：若 `NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED` 仍false，單改Firestore白名單不會生效。後續需另審最小runtime變更範圍、固定來源與回復方案；本次沒有任何Functions重部署。即使未來master開啟，也先保持完整發布flags關閉／allowlist受控，再經批准發布同一份proposal；不得無白名單先讓全服使用。
4. **單農場發布**：以最新revision與同一config hash預覽，保存confirmationHash；明確核准後才用管理員可信任API發布。版本／revision變動需重新預覽。四項管理細權沿用先前已驗證的權限，不再授權或擴大UID。
5. **首次有效操作**：建議先雙手斧+1，須確認玩家願意消耗實際金幣／石。以原始120為例，+3%按既有取整為124，兩項5%→6%；實際以現行後端base與報價為準。先無戰鬥時精煉，再新開戰鬥驗證快照與命中，不能在舊戰鬥套新能力。
6. **停止與向前修復**：優先暫停新精煉／解除、保留已取得能力與正常武器操作，必要時停止新石來源。精煉後revision不再0，不可再用舊schema條件式回復或全庫還原；異常以收據／wallet紀錄對帳及具稽核補償處理。
7. **正式成本與監控**：此次無新增統計啟用；已有trigger仍可能被事件呼叫計費。首次只記錄一筆有效精煉、一次扣款與材料、同ID重送、武器／戰鬥快照及收據一致性，不掃描全服。

## 下個決策點

取得新只讀summary後審閱實際缺口，固定參數與最小runtime／發布範圍，再由使用者分別核准。當前結論是「隔離恢復測試已通過，指定農場開放前正式只讀證據待取得」，不是精煉已開放或全面上線GO。
