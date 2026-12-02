# 載入音訊裝置 InvalidStateError 修正

2026-12-02（台灣）。使用者回報game-module/unhandledrejection、InvalidStateError、code 11、Failed to start the audio device，要求修正並上線。

目前js/farm沒有load.audio、sound.play/add或其他音效播放，main.js未指定audio設定時，Phaser 3.60會建立WebAudioSoundManager。實際引擎的onFocus對suspended/interrupted context呼叫resume沒有接Promise rejection；音效裝置無法啟動時，會進入既有全域載入診斷。原診斷不是根因，不移除或吞掉全域錯誤。

在Phaser config加入audio:{noAudio:true}，使用NoAudioSoundManager，避免未使用的音效子系統接觸AudioContext。沒有硬體／系統暫時不允許音訊時也不會嘗試constructor/resume。不修改其他頁面的音訊、Phaser引擎版本、存檔、交易、戰鬥、素材或Functions。若未來加入實際音效，需另做使用者手勢啟用及可恢復的async錯誤處理，不直接恢復未處理的預設resume。

## 驗證

- 真實HTML/entry/main與Phaser聲音管理器、隔離dummy Scene/UI：負對照將noAudio改回false，注入拒絕resume的原生AudioContext子類並呼叫實際WebAudioSoundManager.onFocus，重現相同unhandledrejection/name/code11/message。
- 修正後注入constructor失敗與resume拒絕兩種情境，均確認AudioContext constructor/resume呼叫數為0、NoAudioSoundManager啟用、Scene正常建立、無音訊載入診斷；另注入非音訊Promise拒絕仍顯示原診斷。
- 完整實際Phaser農場+隔離MemoryDB/可信任服務，FARM_AUDIO_DEVICE_FAILURE=1 MASTIFF_ONLY=1流程通過：在constructor必定拋出同錯誤的環境，實際載入遮罩隱藏、商店週租／倉庫啟用、步行幀／手機桌面／回家坐睡／跨場景正常，音訊建立次數0。
- 既有startup diagnostics三項unit通過；既有真實載入模組失敗browser回歸通過（alert詳細資訊/重試/dedup/ready後清理保留）。

瀏覽器為隔離Chromium，使用Phaser真實sound路徑與錯誤注入；沒有實體iPhone/Safari硬體驗收，沒有查正式玩家資料。初次測試遇本機HTTP服務未啟動，啟動後重新執行通過；負對照先呼叫unlock僅註冊手勢監聽，不會直接resume，因此改用實際onFocus路徑重現，未把未觸發的注入算通過。

## 發布範圍

僅js/farm/main.js與js/farm/client-release.js，以最新main為父建立獨立發布，不整支合併、不部署後端或修改資料/開關。client版本20261202-audio-startup-fix-v1。正式公開檔案與Pages狀態以發布後讀回結果為準。

發布結果：f23a4968f6c74e932d890e784361967a9e89f499已推main，以e72f9a0為父，僅上述2檔，ls-remote確認一致。實作155ef7b。兩個公開Pages GET皆遭工作區CONNECT 403，未確認Pages建置完成/正式公開檔案hash/實機Safari，不因讀回限制重送發布。後端與玩家資料未變。使用者需關閉舊遊戲頁後重新開啟，驗證新前端；不要求清除本機未完成交易紀錄。
