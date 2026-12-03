# 新入口憑證更新失敗：只做身分診斷，保留原入口

2026-12-03：使用者已建立41497e4固定18檔私人入口，但review回報 Cannot create property refresh_token on string。這次只有review，沒有執行migrate/resume；報錯本身不足以確認是initial ADC provider、Firestore metadata或暫時OAuth回應異常。

固定現有入口：`/home/duncan_yen/nexus-rebased-second-write.8wsDps/result/prepared`，baseOperationHash dfd35229f7528aabd6913263ded71c4b310dfd494b218c63aa9cb417ac0364da，sourceManifestHash ebec4059eefbb175b1fecbd850dac32e2946cee2a4a77313bea1cf2e34072f17。不得改原source/op、重建計畫、延長expiry或取得新快照。

`scripts/diagnose-rebased-write-adc.cjs`：先在require任何prepared模組前核對固定spec hash與全部18檔SHA，再用原bootstrap/E.load驗證SDK及歷史證據。新輸出必須在原prepared之外，不能執行migrate/resume/login或指定任意auth source。

逐一診斷：

1. 原SDK applicationDefault provider與已固定ADC bridge的初始取Token、Google tokeninfo身分／cloud-platform scope核對。
2. 獨立 `gcloud auth application-default print-access-token --quiet`（ADC）。
3. 獨立 `gcloud auth print-access-token --quiet`（目前gcloud登入）。
4. 若SDK能建立bridge，使用實際Firestore gRPC credentials metadata產生流程核對橋接路徑，沒有Firestore文件查詢或交易。

所有Token只在記憶體使用；CLI stdout/stderr不直接列印或保存。Tokeninfo只輸出email的SHA與是否有cloud-platform scope，絕不列印email、Token、憑證JSON或原始OAuth例外。取得Token與tokeninfo核對失敗分開標示phase。前次失敗目錄只列各checkpoint檔案是否存在，不回傳任何原始錯誤內容。SDK失敗不自動改用gcloud登入身分，也不自動選擇CLI ADC作正式入口transport。

工具不執行登入、set-quota-project、切換帳號或修改憑證設定；CLI／SDK正常Token快取由各自管理。正式來源與寫入入口不變，診斷結果不可用於移轉核准。下一個修正依診斷結果決定，不能先聲稱已查明根因。

隔離測試：`node --test tests/rebased-write-adc-diagnostic.test.cjs tests/second-batch-adc-bridge.test.cjs`，11項通過，包含空refresh回應重現、區分兩套gcloud命令、敏感錯誤遮蔽、email雜湊／scope、禁止寫入參數，以及原實際SDK gRPC metadata測試。開發環境沒有使用者Cloud Shell ADC，尚未在該環境完成診斷。
