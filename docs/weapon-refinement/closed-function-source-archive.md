# 四個相容Functions的舊版來源保全

> 已確認額外名稱只有平台FUNCTION_TARGET／FUNCTION_SIGNATURE_TYPE與GOOGLE_NODE_RUN_SCRIPTS；值仍需核對。下一步合併至[關閉部署準備工具](closed-compat-preparation.md)，核對實際值與revision、保存invoker policy、準備固定363621c及關閉env；不執行deploy。

日期：2026-11-29。隔離還原舊農場基準27/27、無錯誤／缺口已由使用者回傳；B1候選固定363621ced38e9ca704b16ee61ff2213866766510未改。下一步只備妥原正式程式回退檔案，不部署。

工具 `scripts/archive-closed-function-sources.py` 僅對gameOpsFarmTransaction／gameOpsAdmin／gameOpsDailyChallenges／gameOpsRedeem的asia-east1與asia-southeast1（8實例）執行gcloud functions describe，並把原始GCS source archive固定到generation後複製到Cloud Shell私人本機目錄。不是正式Firestore匯出，不讀玩家文件、不寫雲端bucket、不調整IAM、不啟用API、不改服務或deploy。

- 正式project固定homebasedb（API resource number別名476832900272亦允許）；名稱／區域／ACTIVE不符則停止。
- 從sourceProvenance.resolvedStorageSource或buildConfig.source.storageSource取得固定generation；缺失不自行用最新物件冒充原部署來源。
- metadata只保留3個已知布林參數與非值的其他env名稱；未知runtime／build env及secret binding會列gaps，不能以SOURCE_ARCHIVES_SAVED宣稱部署風險全解除。不輸出／保存其他明文env值。Secret Manager binding metadata不是secret值。
- 原程式檔與metadata可能含私有程式／設定，只放0700私人資料夾、0600檔案，不能提交GitHub或上傳整包聊天。回傳過濾summary即可：每函式區域、狀態、三個參數、archive bytes／SHA256、gaps。
- storage cp目標固定本機新檔，不用remote-to-remote複製，不解壓或執行下載來源，輸出不含CLI登入Token。
- 任一缺權限／讀取失敗／零bytes即INCOMPLETE，保留先前成功檔案；不自動授更高角色或重建。這只是保全來源，不證明已演練rollback deploy、保存完整invoker IAM或資料備份。

執行方式：下載固定commit工具後 `python3 archive.py --output NEW_EMPTY_PRIVATE_DIR`。只需既有gcloud登入與Python，不裝Node／Firebase。雲端metadata讀取與source物件下載可能有少量API／傳輸費；不列為零費用保證。

8項離線Python測試與Node包覆通過，涵蓋8個明確scope、錯project／region拒絕、generation固定、resolved provenance／數字project別名、秘密值過濾及開關異常標示。尚未取得實際8份來源檔，不能標部署GO。

保存完成後再次核對四函式雙區舊參數true／true及新主開關false或未提供、回退artifact與metadata完整性，才進B1部署授權審閱。統計trigger／Hosting／玩家前端、Auth／RTDB／Storage的完整災難還原、設定初始化及正式移轉等不因來源保全自動完成。

## 使用者實際來源保全結果：8份完成，env仍待審閱

使用者回傳[SOURCE_ARCHIVES_SAVED摘要](evidence/production-readonly-2026-11-29/deployed-source-archives-saved.json)：archivesCompleted=8、error=null；4個callable兩區均ACTIVE／nodejs22。每個函式兩區的原source archive hash一致，但不同函式hash不同，不能把單一舊source zip當所有函式的回退版本。私人檔案位於使用者Cloud Shell的nexus-function-rollback.ZwSr1y/result，不上傳或提交來源檔。

8份來源均有OTHER_ENVIRONMENT_VALUES_REQUIRE_PRIVATE_REVIEW與BUILD_ENVIRONMENT_VALUES_REQUIRE_REVIEW。這不是來源下載失敗，但表示設定保全／部署相容性仍未確認；不能只見SOURCE_ARCHIVES_SAVED就把發布審查改成GO。已知身分與農場參數均true、新精煉主開關UNSPECIFIED；未知名稱／值尚未審閱，與前面已知三項不能混為一談。

下一步只讀已保存的*-metadata.json，輸出name、otherRuntimeEnvironmentVariableNames、buildEnvironmentVariableNames，不查雲端、不印其他值或secret binding。確認變數名稱後再判定哪些是平台生成參數、哪些必須私人保留／補進部署環境；不直接刪除、覆蓋或一律忽略。B1候選363621c與所有新功能關閉要求不變，正式部署尚未執行。
