# B1相容後端部署與metadata／來源驗證完成

完成範圍：homebasedb的gameOpsFarmTransaction、gameOpsAdmin、gameOpsDailyChallenges、gameOpsRedeem，asia-east1與asia-southeast1，共8實例；固定候選363621ced38e9ca704b16ee61ff2213866766510。

Firebase CLI已於台灣2026-11-29 10:55:52回exit0。使用者11:03:18回傳postcheck **B1_METADATA_AND_SOURCE_VERIFIED／8**，[原始過濾證據](evidence/production-readonly-2026-11-29/b1-postcheck-verified.json)。本工作區已核對JSON各欄位一致性，沒有獨立登入正式GCP再查詢，不冒充直接雲端執行。

| 函式 | 台灣新revision | 新加坡新revision |
|---|---|---|
| gameOpsFarmTransaction | gameopsfarmtransaction-00021-wal | gameopsfarmtransaction-00033-lub |
| gameOpsAdmin | gameopsadmin-00010-buh | gameopsadmin-00034-yos |
| gameOpsDailyChallenges | gameopsdailychallenges-00006-vus | gameopsdailychallenges-00021-ruw |
| gameOpsRedeem | gameopsredeem-00005-voh | gameopsredeem-00029-haj |

全部ACTIVE／nodejs22，各自新revision，updateTime在部署開始後；每實例實際來源ZIP有60個應用檔／生成模型／identity helper匹配候選manifest，六個打包精煉const均false。8份source archive SHA256均為ceaa800ff926f281b7358a101b4923f41daab095852b546766f2d885997977c1。這是打包應用來源匹配，不擴大宣稱整個container image或第三方dependencies二進位完全相同。

實際三個參數均true／true／false：既有私人身分與農場後端仍開啟，新精煉發布主開關false。原Cloud Run invoker policy語意未改。postcheck零玩家文件讀取、零正式寫入、未重送部署或修改IAM。

## 本次已完成及未完成界線

**B1部署與metadata／來源驗證完成**，不再標為「等待部署」或要求重做同一筆發布。先前CLI_FINISHED_POSTCHECK_REQUIRED與allFunctionsVerified:false為當時過程證據，保持原檔，由本次postcheck補足，不改造舊紀錄。

依授權未執行Hosting、Rules、玩家前端、統計trigger、正式個體移轉、配置／白名單初始化或精煉啟用；這些不是本次B1完成宣稱。完整武器精煉玩家發布仍需後續階段，不能將本報告當全面GO。B1授權不自動授權C～F。

已保留的其他前置證據：3個索引READY、Firestore PITR export／隔離import143,239文件、27個V1農場的有界基準無錯誤、8個舊source archive及舊invoker policy。Auth／RTDB／Storage完整災難恢復、實機DEFERRED_BY_USER、實際正式交易與V2／精煉歷史對帳不因本步完成而補PASS。

## 下一步

先由使用者指定一個可進行交易驗收的帳號及group scope，在原遊戲入口確認登入／資料載入、收蛋、偷蛋／犬／零顆結果、雞舍清潔、武器買賣／裝備、簽到／每日任務及兌換原行為。不要由工具任選真實玩家或以POST假交易測試；操作會依既有規則影響該scope資產，需明確允許範圍，仍不啟用精煉。

透過user自身iPhone正常遊玩回報可作人工驗收；先前略過的完整實機更新／碰撞專項維持原記錄，不擅自混為全部通過。OPTIONS只證CORS，不代表Auth與交易正常。若發現核心異常，先保留request ID／錯誤／新revision，查紀錄不自動補償或重送交易。

/tmp來源及postcheck檔可能隨Cloud Shell重啟消失。請保留私人的原source／policy及部署作業證據；持久化到HOME或專用私人archive應先確認容量與內容，不放公開Git。正式GCS DB備份保持不變，不因B1完成而刪除。B1單次attempt journal不刪除以重送。

## 使用者原有功能人工驗收通過：B1收尾完成

使用者於台灣2026-11-29回報「以上都正常，都有驗證」，涵蓋登入／載入、收蛋、偷蛋、清潔、購買／裝備／出售、簽到／每日任務、重新登入後保存。[人工回報證據](evidence/production-readonly-2026-11-29/b1-user-gameplay-acceptance.json)。採信為本輪B1原有功能的使用者人工驗收通過，不要求重做相同驗收。

未提供群組、精確測試時間、裝置／瀏覽器、截圖／交易ID，這些欄位保持未提供；不虛構測試帳號或逐筆帳本，不把使用者回報改稱代理自動化測試。也不將既有Windows／iPhone完整PWA與碰撞專項DEFERRED_BY_USER改為PASS。

**本次已授權的B1四callable雙區相容部署、metadata／實際來源核對與原有功能人工驗收完成。** 目前不需要重送部署、重新備份或再次執行同一輪測試。

後續為獨立的B2統計觀測器、B3營運中心Hosting／權限之部署前審查，及之後的設定初始化、指定scope正式移轉dry-run／驗證／白名單測試。這些不得因B1完成自動部署或開放精煉。新功能開關維持上次8實例已確認的關閉狀態；本次文件更新沒有讀寫正式資料、修改開關或新增雲端部署。

全服精煉開放尚非GO；B1完成與後續階段未完成分開標記，避免用整體NO_GO否定已完成的相容部署，也避免以B1 PASS授權C～F。
