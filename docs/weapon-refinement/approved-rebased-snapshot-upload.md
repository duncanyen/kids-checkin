# 已核准的新第二批單包上傳

2026-12-03：使用者明確核准只上傳目前這包至提案proposedUri，下載同一版本並核對全部8檔；不含移轉／IAM／功能啟用。

工具 `scripts/upload-approved-rebased-second-snapshots.py` 固定：

- Cloud Shell包路徑：`/home/duncan_yen/nexus-rebased-second-snapshots.JxeBon/result/package/second-batch-snapshots.private.tar.gz`
- 大小22392；SHA256 `0a23f2c557eda7b1a4ddab6bcbab6b5d4298a372d9b6feceb81ff25def4e029d`
- manifest SHA256 `4641d0923a63267cb8b72ce11c8b7fedf3c21ff16abf9e81a7e70c631d67304c`
- proposal hash `7361ada93d32da2fb473eb22c654fbcc0b9208b61aae2e75b92af2b7efe3e0f6`
- new plan526fba2c／batch9b4ed78b／preflight1460e9ff 的精確私人桶物件路徑，禁止任意參數替換。

`--execute-approved` 先核對本機proposal canonical hash、完整cp參數、目的地、archive SHA/bytes及全部8檔，再exclusive建立attempt marker，單次以generation-match=0上傳。若有marker便拒絕再次上傳，不自動重試。`--verify-only` 不含任何上傳步驟，可用於中斷／未知結果後確認物件。

物件metadata必須符合固定bucket/name/size及數字generation，下載URI明確加上#該generation；再核對SHA、manifest、7個manifest entries及其實際bytes/hash。tar只在記憶體讀取，拒絕symlink／非檔案／重複／多餘／缺漏／路徑穿越，展開大小有上限。沒有extractall。每次將object.json、readback.private.tar.gz、verification.json留在新私人目錄。

原expiresAt不更動，逾期仍可保存歷史證據並標示preflightExpiredAtVerification。無批准檔、移轉／IAM／設定API，沒有自動續跑或回復。開發環境沒有使用者Cloud Shell包與正式登入，本次不宣稱雲端已上傳；需使用者回傳正式verification。

隔離測試：`python3 tests/approved-rebased-snapshot-upload.test.py`，5項通過，覆蓋8檔包、內容篡改、外層與manifest hash、缺漏／symlink／重複／路徑穿越、mock CLI單次cp與#固定版本下載、重複attempt拒絕以及verify-only不寫雲端。不把mock當成真實GCS上傳驗證。
