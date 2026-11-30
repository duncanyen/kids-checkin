# 原測試農場：精煉與戰鬥同步開放前審查

日期：2026-11-30，台灣。此文件與獨立工具只準備／執行唯讀審查，不是開放、扣款、補發或部署批准。不得執行正式精煉、建立正式報價、建立戰鬥、修改白名單、解除或統計。既有開放的精煉石來源保持。

## 已有證據及尚待讀回

使用者主開關後檢8/8通過，版本ops-28cb6746…三組contentHash已讀回，來源／IAM／既有服務／Hosting未變。使用者發布單農場release-26daa89864a1f3e81ad5c9cf2189342f3151206442399475bd949c922acd2395、revision1；其後確認每日全部任務增加1顆精煉石、刷新與跨裝置一致、同帳號其他群組未共用。簽到3／7天及新／舊寶箱正式逐項驗收未取得明確結果，不能寫為全部完成。

精確scope hash：7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e。正確actor只從原已綁定私人移轉計畫解析，不拿管理員Auth UID代替Profile ID，也不把原始actor提交Git。

## 唯讀工具

`scripts/review-single-farm-paid-opening.cjs`只接受prepared-dir、runtime-dir、全新output。原prepared只作經固定SHA驗證的身份／SDK綁定；過期移轉計畫僅用postcheck模式讀取，不續期或重授權。

由Cloud Shell既有Google登入讀取兩區八個callable metadata，要求與主開關後檢時revision相同、master=true；另讀台灣八個統計觸發器metadata，要求statistics明確false。若修改了來源／服務revision則停止，先重新審閱，不自動部署。

固定19002b89模型檔案逐檔SHA下載到新的本機私人pinned-model目錄，不修改原prepared（原prepared只含移轉用最小依賴）。九個玩家端關鍵公開JS檔以固定候選SHA核對，HTTP錯誤／不同則列缺口；不是已安裝PWA或開啟中分頁快取驗證。

Firestore只有一個readOnly transaction及允許清單內的文件get，不允許查詢、set/create/update/delete。讀取目前農場、Profile／群組成員、owner、戰鬥／可信任ready、目前release、combat設定、三組參數pointer／版本、兩個已裝備instance的allocation及稀疏state。allocation與state路徑只從該owner裝備欄位推導，並由Repository重新檢查歸屬、generation、removed位置。

三組參數必須各revision1且version ops-28cb6746cd3db8c3a5c422d1cf07bdb3696bfe1358fda9df47f54d7b12857af3；驗證已讀回的實際contentHash、有效時間。release必須是上述revision1、僅一個原scope、instances／stoneSources=true，其餘false。任何偏離停止。

### 報價的界線

實際`refinement-service.cjs`的`previewRefinement`會寫`ops_refinement_quotes`，因此**本次不呼叫正式preview API**。只使用實際Core.baseSnapshot／preview／eligibility及weapon-abilities計算；輸出`OFFLINE_PREVIEW_NOT_SERVER_QUOTE`，不含可執行quoteId、不產生扣款批准。之後正式開放經單獨核准後，仍需由玩家UI取得新報價（現有TTL120秒），設定／裝備／等級／release版本變更時重新確認，不拿這份試算直接扣款。

報告保留各slot instanceId於私人檔，顯示原能力、下一級、差異、100%成功率／成本／資源、combat版本及對所有現行怪物的相容性／試算。非裝備武器、全部歷史交易與資源帳本沒有全掃；不得稱為全服或全資產對帳。

## +1 核對（預設值範例，正式以新讀回為準）

| 武器 | +0攻擊 | +1攻擊 | 成本 | 成功率 | 基礎／連續爆擊率 |
| --- | ---: | ---: | --- | ---: | --- |
| 雙手斧 | 120 | 124 | 1000金幣、1石 | 100% | 各5%→6% |
| 獵弓 | 160 | 165 | 1000金幣、1石 | 100% | 各5%→6% |

原始能力×1.03後用既有Core半入取整；不逐級相乘。傷害浮動±10、爆擊倍率1.5與武器／怪物相容性不變。上一擊爆擊後，本擊有效率為1-(1-0.06)^2=11.64%；基礎與連續同時中也僅乘一次1.5。

資源是共用的：如果只有1石，兩把都能單獨預覽不代表能同時成功各精煉一次。先選一把，扣1石後另一把需自然取得下一石。不得為測試直接補發或改金幣。正在戰鬥、資源不足、已非+0、所有權／projection異常都列缺口，不改資產解決。

## 擬議准入（不發布）

只保留原allowlist一筆：instances=true、stoneSources=true、refinement=true、combat=true、reset=false。同一revision原子發布refinement與combat；統計runtime保持false。輸出私人proposalHash及expectedRevision=1，只做審閱，不帶requestId、confirm或confirmationHash。

**現行准入並無「此農場只可+1／只可指定武器」額外限額。** 一旦開放refinement，該農場可依已發布配置精煉所有符合條件武器及+1～+9；是否接受這個範圍須在後續開放批准中明確。若要求伺服器硬性只准一次+1，需另做受限准入設計／測試／相容部署，不能用前端隱藏代替。

## 戰鬥安全與效能審查

沿用equippedAbilities取得可信任instance/state，applyAbilities產生V5快照；不相容攻擊仍0，monster HP、倍率、手勢及速度不變。現有session須支援refinementDamageProtocol5，否則拒絕帶精煉武器開戰；必須驗證舊PWA更新、跨頁未完成交易恢復。

本次32項隔離測試通過：新增6項唯讀與模型完整性測試、現有19項准入／材料回歸、7項合併攻擊驗算測試。新增案例對接實際service生產准入分支，以MemoryDB、假身份／伺服器時鐘驗證雙手斧和獵弓+1成本及能力與離線試算一致；不是正式交易、官方Emulator或實機驗收。

verified-input現有測試覆蓋伺服器運動／碰撞重播、進場前攻擊限制、未命中不傷害、偽造及重送batch不重複傷害、原子結算不重複戰利品。新增測試亦比較所有怪物HP及相容性未變。即時回饋仍本機，後端沿用合併輸入，沒有新增每下一次Firestore查詢。

正式開放後的+1戰鬥實測尚未執行；不能在尚未開放且不扣款的審查中聲稱已完成。當前報告即使gaps=[]，也只表示本次自動唯讀條件通過，不代表正式發布批准。

## 暫停方案（本次不執行）

優先用營運中心既有「暫停新精煉與解除」，預期下一版：instances=true、refinement=false、combat=true、reset=false、stoneSources=true；保持同農場、既有能力與新石來源，不關閉後端master或刪除state。若石來源也異常才另核准pauseStoneSources=true；既有石與已鎖定舊箱獎勵保留。

暫停時必須以當下release revision重新預覽／驗證並由可信任API提交；不能回用revision1或主開關舊回復工具。既成交易同ID查詢／重送只回原receipt、不再扣款；新請求及舊報價拒絕。既有精煉裝備仍能買賣／換裝、戰鬥能力保留，當前戰鬥遵守原快照，不能回復+0／整庫還原。隔離測試已驗證，不替代開放後監控。

## 費用、證據與下一個門檻

metadata GET 16次、原始碼固定下載12份、公開artifact9次；metadata不計為Firestore文件讀取。Firestore讀取次數在報告`readCounts`列出；兩把裝備最多約25個不同文件，transaction若重試會增加，無全服掃描，無文件寫入、無每下攻擊查詢。金額依實際區域價格、讀取計費規則與重試量，不虛構帳單。

使用者在Cloud Shell執行唯讀工具後貼summary即可，不需貼私人proposal／Profile／Token。依報告確認資源、武器、配置版本、PWA及所有缺口，再提交具體單農場開放與暫停方案供獨立核准；本次不提供自動發布或扣款指令。B1/B2/B3、排行榜與資料移轉不重做。
