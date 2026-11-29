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
