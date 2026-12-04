# 單人戰鬥結束一次驗算（2026-12-04）

使用者核准依第一階段稽核建議改造並上線：一般戰鬥本機即時運算，打完一次上傳輸入，後端沿伺服器開場快照驗算及原子發獎。不是信任前端勝利或傷害。

## 行為

- beginBattlePage請求completionProtocol:1；支援的後端在新challenge回傳completionProtocol:1與inputProtocol:1。未協商的舊頁、新前端遇舊後端，保持既有批次方式；已開場戰鬥不換協定。
- 新模式全部10種怪物、legacy與V2裝備皆由原snapshot、爆擊／連爆、移動與命中盒、核心／非核心傷害決定；不調任何數值、精煉／白名單或統計開關。
- completed-combat-client只從上一個狀態增量往前推，不每幀重播全場歷史；沒有request／timer；保留最多4096個原始tap/shoot/switch。攻擊不因網路未ACK被64筆pending或3秒窗口卡住。
- 結束唯一battleSettle送不可變事件紀錄；同一ID／同一body重試。伺服器驗時間、順序、射速、物理與傷害，最高512KiB request、4096事件。事件不得超過截止，接收可在deadline後30分鐘內（離線結算寬限，不是延長作戰時間），未達勝利且未到deadline不能提早領獎。未確認獎勵不入庫；跨日或排行榜截止後才送達時，任務／排行榜仍以原本伺服器實際結算時間判定，不回填客戶端時間。
- sessionStorage以Profile/群組/帳號scope保存結算outbox，必須成功存下才送出；當前頁斷線按1/2/5/10/15秒有界退避，online可提前喚醒，最多等待30分鐘。結果未知不丟紀錄或換ID；明確拒絕保存簡短diagnostic並解除該outbox。
- 有待確認結算時pagehide不送abandon，新頁先用原pageId/body/ID恢復，再登記新頁；已提交receipt可由同scope重新取得，不會復活舊session。未完成戰鬥而直接關頁仍沿原作廢規則，不提供跨裝置接力作戰；不同群組不共用outbox。

## 安全界線

放棄即時3秒證明後，合法速率內的輸入紀錄可由腳本合成；這是單人終局驗算的明確取捨。仍不可指定damage／勝負／獎勵，也不能繞過身份、session歸屬、時間或速率。client可改自己的畫面，資產僅後端結算改動。

不需要資料遷移／新索引／Rules。active session新增協商欄位屬既有會話文件。只更新既有FarmTransaction兩區，Admin／Daily／統計觸發器／Hosting不需重做。

## 已驗證

- 前端模型／頁面恢復／原批次及原產蛋治療回歸41項通過。
- 後端舊V4/V5/Input1、頁面、精煉戰鬥及新完成模式43項通過。
- 新完成模式真正Firestore Emulator 4項（內含10種怪物×+0/+1）：延遲15秒後終局比對、偽造／超速／早領拒絕、並行重送、新頁後讀原receipt、loss／寬限。
- 真實Phaser／Chromium觸控烏鴉：3支真實觸控箭＋70次本機箭，戰鬥途中0次battleAttack/battleSettle；之後實際擊殺，延遲3500ms並遺失提交回覆，原ID再次確認，只有一個獎勵事件與一箱。
- 舊協定真正Emulator另跑8項相容回歸通過（該輪Node24），新模式4項與41／43項及觸控測試另以正式相同Node22.23.5重新通過；結果見docs/weapon-refinement/evidence/combat-completion-20261204/summary.json；沒有正式實機FPS或正式部署後結果，不保證所有裝置完全零卡頓。

## 發布與回退

來源發布工具只替換farm-combat.cjs、farm-transactions.cjs、game/verified-combat.js，嚴格綁定已審舊SHA與新SHA。保留兩區before ZIP與metadata/IAM；Functions均核對後才發布backend-client.js、battle-page-client.js、completed-combat-client.js、verified-combat.js、client-release.js共5檔至main。未知部署結果先postcheck，不能重送；只允許續行沒有attempt marker的目標。

提供停止新協商的前端rollback commit：保留新結算／恢復程式，只將新頁completionProtocol請求改0。不能立即把後端換回不懂completion的舊ZIP，必須保留既有場次／outbox處理至期限。回退不自動執行，另看發布計畫的具體commit與命令。

目前工作區無gcloud與正式GCP登入，沒有代替Cloud Shell送出部署；main必須等後端後檢通過才推。既有授權已涵蓋此限定發布，不需重新核准相同操作。

限定發布腳本：scripts/release-completed-combat.py。原始來源c296379；只替換3檔後端、5檔前端。發布工具6項離線測試通過，含未知PATCH回覆不得重送、只續行未嘗試目標、仍UPDATING時停止、不准竄改來源或覆寫已變更main。

實際發布候選亦以main f83e971為父，只套五檔玩家前端，在Node22／真實觸控同一測試通過；沒有把開發分支的其他CSS／未上線內容混入。見publication-candidate-browser-node22.log。
