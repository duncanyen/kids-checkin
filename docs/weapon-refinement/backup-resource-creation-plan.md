# 備份桶與隔離還原專案建立方案（尚未執行）

> 最新：使用者回傳單次正式Firestore PITR export已SUCCESSFUL，143,239文件／124,156,899 bytes。尚未確認metadata物件／隔離import與資產驗證，不等於全平台備份或部署GO。詳見[匯出成功紀錄](closed-compat-release-plan.md#7-使用者回傳正式pitr匯出成功)。

日期：2026-11-29（台灣）。使用者確認資源尚未建立，授權先準備建立方案。**本文件不是建立專案、連結計費、啟用API、建立桶／資料庫、IAM授權、正式備份／隔離還原或部署的執行授權。** 本次只提交文件及指令語法驗證。

## 1. 建議資源

| 項目 | 建議值 | 狀態 |
|---|---|---|
| 正式來源 | homebasedb／476832900272／Firestore(default) asia-east1 | 已由前輪metadata確認 |
| Firestore備份桶 | gs://homebasedb-refinement-backup-476832900272 | 僅提案，尚未查可用性或建立；全域名稱若被占用需重新指定，不採用未知擁有者的桶 |
| 桶所屬project | homebasedb | 便於來源Firestore服務存取；建立屬正式project配置寫入，須核准 |
| 桶區域 | asia-east1 | 與Firestore相容；不在新加坡建桶 |
| 隔離專案 | gugu-rf-restore-476832900272 | 僅提案，尚未查可用性或建立，不假設project number |
| 隔離Firestore | (default)，Native，asia-east1 | 僅作還原／私人驗證，須先建空庫 |
| 計費 | 建議經同意沿用來源目前啟用的billing account | 尚未查證；不自動選其他帳戶或連結 |
| 組織／folder | 由homebasedb的parent metadata確認 | 不自動複製組織IAM，不任意在組織外建專案 |
| 保留 | 建議至少涵蓋30天觀察及回復窗口，待核准 | 本版不設定自動刪除lifecycle、不lock retention；軟刪除／版本儲存費須另核對 |

備份桶本階段只存Firestore export，不混放Auth密碼雜湊、RTDB或照片，避免隔離import服務身分獲得多餘敏感資料。其他服務封存依closed-compat-release-plan另行規劃私人archive位置，不宣稱單一Firestore桶已是全平台備份。

## 2. 現在先做的metadata核對

以下只讀homebasedb的project parent及billing metadata，不列出其他專案／帳單、不讀玩家文件、Token或支付明細：

```bash
(
  set -euo pipefail
  gcloud projects describe homebasedb \
    --format='json(projectId,projectNumber,parent)'
  gcloud billing projects describe homebasedb \
    --format='json(projectId,billingEnabled,billingAccountName)'
)
```

billingAccountName是作業資源識別，不是付款資料，但可選擇遮去帳戶ID回傳，只告知billingEnabled與是否同意沿用；實際連結時由使用者在Cloud Shell私人填入。若403／未啟用，不當成沒有billing，不自動授權、啟用API或改帳戶。

後續再以metadata核對候選名稱是否可用。project／bucket不存在與無權存取要區別；不能因describe失敗就直接建立或取用。若source parent為folder，使用folder ID；若為organization，使用organization ID；沒有parent時確認是否允許無組織建立，不能自行猜測。

## 3. 核准後分步建立（現在不要執行）

所有變數均需經核准；指令各段分開執行並回報，不是一鍵執行整份文件。以--project明確指定，不改gcloud預設project。下列為已做bash語法檢查的範本，雲端權限／CLI實際支援尚未驗證。

### A. 建立隔離專案與計費連結

```bash
set -euo pipefail
NEXUS_RESTORE_PROJECT=gugu-rf-restore-476832900272
: "${NEXUS_BILLING_ACCOUNT:?核准後私人填入billing account ID}"
test "$NEXUS_RESTORE_PROJECT" != homebasedb
# 先核對候選ID未被使用，再依已確認的parent只選一行。
# parent為folder時：
gcloud projects create "$NEXUS_RESTORE_PROJECT" \
  --name='Gugu refinement restore' --folder="$NEXUS_PARENT_FOLDER"
# parent為organization時，改用 --organization="$NEXUS_PARENT_ORG"。
# 不同parent類型不可照抄folder命令；沒有parent須另確認。
# 專案建立成功且ID/parent符合，才另外核准連結：
gcloud billing projects link "$NEXUS_RESTORE_PROJECT" \
  --billing-account="$NEXUS_BILLING_ACCOUNT"
```

不複製來源IAM角色、Auth使用者或業務服務；隔離專案只讓核准操作人與必要服務代理存取。若組織政策／project quota／billing權限阻擋，停止回報，不授Owner或換計費帳戶繞過。

### B. 啟用隔離Firestore與建立空庫

```bash
gcloud services enable firestore.googleapis.com \
  --project="$NEXUS_RESTORE_PROJECT"
gcloud firestore databases create --project="$NEXUS_RESTORE_PROJECT" \
  --database='(default)' --location=asia-east1 --type=firestore-native
```

不建立Firebase Web App、不部署Functions／Hosting／排程，不讓瀏覽器連入還原資料。後續import前核對project ID/number不同於正式、資料庫Native／台灣／空庫、Functions清單空，並留存metadata。若已存在資料庫，不清空、不直接覆蓋，重新審查用途。

### C. 建立私人Firestore備份桶

```bash
NEXUS_BACKUP_BUCKET=gs://homebasedb-refinement-backup-476832900272
gcloud storage buckets create "$NEXUS_BACKUP_BUCKET" \
  --project=homebasedb --location=asia-east1 \
  --uniform-bucket-level-access --public-access-prevention
# metadata核對：位置、uniform access、publicAccessPrevention、soft-delete與IAM。
gcloud storage buckets describe "$NEXUS_BACKUP_BUCKET" --format=json
```

不加allUsers／allAuthenticatedUsers、不建立公開網址、不設定自動刪除。採Google預設加密；若組織要求CMEK，先確認專用key與兩方服務權限，再另提方案，不能在建立時任意選擇他專案KMS。

### D. 最小跨專案匯入權限（與建立資源分開核准）

來源服務代理預期為 `service-476832900272@gcp-sa-firestore.iam.gserviceaccount.com`；隔離服務代理需等Firestore API／database建立後，以實際project number核對是否存在，不能把不存在的帳號當成已就緒。若來源仍使用舊App Engine服務身分，要先核對export設定，不能一律假設代理。

同project的來源export先核對既有服務權限，不重複授予廣泛Storage Admin。隔離import代理只取得上述Firestore專用桶的物件讀取與必要bucket metadata／listing，候選桶層角色為roles/storage.objectViewer及（若metadata需要）roles/storage.legacyBucketReader。這些都不在project層授予、不取得來源Firestore讀寫、不授權修改備份物件；實際最小權限依API錯誤／官方IAM需求核對，不因403直接擴大成Owner。

本階段不附自動IAM寫入腳本；先列出實際代理與桶policy差異供審閱，再核准具體binding。不建立／下載服務帳號私鑰，不將人員ADC複製給測試App。

## 4. 建立後驗收及下一個授權

建立資源後僅表示備份目的地就緒，須保存：

- bucket實際name／projectNumber／location、publicAccessPrevention=enforced與uniform access；IAM無公開成員。
- 隔離project ID／number／parent／billingEnabled、空Firestore(default)位置與type。
- 無live Functions／Hosting／外發排程；必要操作身分的具體IAM最小差異。
- 留存期限、費用承擔者及演練後隔離資料撤除日期；不自動刪除。

完成後才核准正式PITR export，使用唯一prefix與固定snapshot-time；接著另核准隔離import／資產驗證。沒有成功備份／還原證據之前，不執行相容部署。固定程式版本仍為363621c，三個索引READY證據不受此次文件更新影響。

## 5. 成本與未執行狀態

project本身不代表固定月費，Firestore、GCS實際儲存、export讀、import寫、驗證讀、soft-delete／版本與資料傳輸會計費。資料量未取得，不虛構金額；不得保證新的隔離project必有可用免費額度。可規劃budget alert，但不是支出硬上限，本次不建立budget。

目前唯一可請使用者執行的是第2節metadata核對；其餘建立、計費連結、API啟用、IAM及備份／還原全為待核准步驟。沒有資源已存在或已建立的宣稱。

## 6. 來源計費／parent已核對：無parent版具體命令

使用者回傳homebasedb／476832900272且billingEnabled=true，存在billingAccountName；本次輸出沒有parent欄位。過濾紀錄見[evidence](evidence/production-readonly-2026-11-29/backup-prerequisites-redacted.json)。計費帳戶ID不提交Git。先前「尚未查證billing」為歷史，本節取代。

以下提案沿用來源現有billing，projects create不帶folder／organization。沒有parent欄位不保證執行人有建專案權限，也不允許繞過組織政策；遭拒就停止。**尚未取得資源建立授權，未執行**；核准範圍需包含建立隔離project、計費連結、隔離Firestore API／空庫、正式project下私人備份桶。不包含正式export、import、IAM變更或Functions部署。

```bash
(
  set -euo pipefail
  NEXUS_RESTORE_PROJECT=gugu-rf-restore-476832900272
  NEXUS_BACKUP_BUCKET=gs://homebasedb-refinement-backup-476832900272
  test "$(gcloud billing projects describe homebasedb --format='value(billingEnabled)')" = True
  NEXUS_BILLING_NAME="$(gcloud billing projects describe homebasedb --format='value(billingAccountName)')"
  NEXUS_BILLING_ACCOUNT="${NEXUS_BILLING_NAME#billingAccounts/}"
  test -n "$NEXUS_BILLING_ACCOUNT"

  gcloud projects create "$NEXUS_RESTORE_PROJECT" --name='Gugu refinement restore'
  gcloud billing projects link "$NEXUS_RESTORE_PROJECT"     --billing-account="$NEXUS_BILLING_ACCOUNT"
  gcloud services enable firestore.googleapis.com --project="$NEXUS_RESTORE_PROJECT"
  gcloud firestore databases create --project="$NEXUS_RESTORE_PROJECT"     --database='(default)' --location=asia-east1 --type=firestore-native

  gcloud storage buckets create "$NEXUS_BACKUP_BUCKET"     --project=homebasedb --location=asia-east1     --uniform-bucket-level-access --public-access-prevention

  gcloud projects describe "$NEXUS_RESTORE_PROJECT"     --format='json(projectId,projectNumber,parent)'
  gcloud billing projects describe "$NEXUS_RESTORE_PROJECT"     --format='json(projectId,billingEnabled)'
  gcloud firestore databases describe --project="$NEXUS_RESTORE_PROJECT"     --database='(default)' --format='json(name,locationId,type)'
  gcloud storage buckets describe "$NEXUS_BACKUP_BUCKET" --format=json
)
```

建立命令不是冪等續跑器；若有步驟失敗，不要整段重跑、不刪除已建立資源。先回報最後成功與失敗的步驟，核對部分完成狀態。名稱被占用時不要改用同名未知資源；重新選名並審閱。gcloud value布林值預期True，若CLI版本輸出不同導致檢查停止，先核對實際metadata，不跳過billing核對。

下一步只核對資源metadata，不開始備份。成功後再確認服務代理／必要跨專案讀取權，正式PITR export與隔離import仍分別需要授權。任何建立費用與存放費均依實際服務計費，不宣稱免費。上述範本只經本機bash -n，不宣稱雲端已驗證。

## 7. 使用者實際建立結果：部分驗證待完成

使用者已自行執行核准後建立指令並回傳輸出：[過濾後紀錄](evidence/production-readonly-2026-11-29/resource-creation-partial.json)。隔離project為gugu-rf-restore-476832900272／300594870235，project create完成，billingEnabled=true。Firestore create回應done=true、FIRESTORE_NATIVE、asia-east1，createTime為2026-11-28T22:37:25.441377Z（台灣11/29 06:37:25），PITR與delete protection預設關閉是隔離庫狀態，不代表正式庫PITR被關閉。

備份桶create命令後繼續執行了project describe，依set -e流程可知create命令未報非零；但Firestore followup describe回PERMISSION_DENIED，因而未執行最後bucket describe。尚未取得桶位置／private設定的獨立metadata驗證，不補為完成。沒有匯出、匯入或部署結果，不宣稱已開始備份。

建立成功不等於後續所有API已可讀；暫時的IAM／API傳播、驗證身分／quota及其他權限原因都待查證。此403未附Google ErrorInfo，不能直接斷定缺Owner、要求重新建立或自動加角色。

下一步僅對隔離Firestore(default)及已建立桶做GET metadata，沿用已核對的homebasedb作quota project，回傳過濾後error message／reason及安全metadata。不要重跑建立、刪除資源、改billing、授IAM或以正式專案作import替代。若確實需權限差異，取得明確錯誤及核准後再作最小調整。

## 8. 資源metadata核對成功，準備PITR計畫

使用者回傳兩個GET均HTTP200：[資源核對證據](evidence/production-readonly-2026-11-29/backup-resources-verified.json)。隔離Firestore確為Native／asia-east1；桶屬homebasedb編號476832900272、ASIA-EAST1，uniformBucketLevelAccess=true，publicAccessPrevention=enforced。先前403此次未再出現，不加IAM；不能僅憑成功就認定先前根因一定是quota或傳播。

uniform access的lockedTime不是物件備份retention lock，本次沒有設定retention lock或自動刪除。這份metadata未查詢隔離文件，故不能單憑它宣稱已實測空庫或還原成功。

新增 `scripts/plan-firestore-backup.py`，只檢查本機gcloud help與GET來源database metadata，以--billing-project=homebasedb明確指定quota。無export/import/deploy執行路徑，無Token或玩家內容輸出。選擇UTC現在減5分鐘、向下取整完整分鐘，並核對PITR已啟用、earliestVersionTime、可選latestRecoveryTime；不符則停止，不退回一般非時間點export。

計畫包含固定來源homebasedb/default、指定私人桶唯一prefix、UTC及台灣snapshot時間、完整資料庫匯出命令與費用／覆蓋範圍。只列出備份命令，不執行；snapshot以後的遊玩成果不在此次備份，不能拿來整批覆蓋正式庫。輸出資料夾0700、plan.json0600且拒絕覆寫。

7項Python離線測試及Node包覆測試通過；雲端planner尚待使用者執行。回傳具體plan後再核准單次正式export，export SUCCESSFUL與metadata確認後另行核准import。資源已就緒不等於備份／還原已完成，B1部署仍待前置證據。
