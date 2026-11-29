# 關閉功能的相容版本發布包（準備完成，未授權執行）

> 最新：使用者已於/tmp完成固定候選準備，READY_FOR_CLOSED_DEPLOY_REVIEW、六個開關關閉、既有後端保留、8個實例檢查通過；尚未部署。下一步僅提交[B1四函式雙區部署授權審核](closed-compat-deploy-approval-review.md)，不是全服精煉GO或自動部署授權。

> 已確認額外名稱只有平台FUNCTION_TARGET／FUNCTION_SIGNATURE_TYPE與GOOGLE_NODE_RUN_SCRIPTS；值仍需核對。下一步合併至[關閉部署準備工具](closed-compat-preparation.md)，核對實際值與revision、保存invoker policy、準備固定363621c及關閉env；不執行deploy。

> 最新：修正版隔離農場基準已由使用者回報通過（27個V1農場、無錯誤／缺口、三個精煉集合為0）。匯出／隔離還原及限定基準前置已完成；尚未部署或開功能。下一步為[原正式Functions來源保全](closed-function-source-archive.md)，仍須審閱回退與其他前置，不把基準PASS當全服發布GO。

> 最新：隔離import已SUCCESSFUL，143,239文件與export相符；3筆重送作業均CANCELLED，回傳清單無活動import。下一步為[有界隔離資產基準](isolated-restore-validation.md)，不能把作業完成等同資產全部對帳或部署GO。

> 最新：正式匯出已SUCCESSFUL、metadata物件存在、隔離Firestore服務代理的專案角色已確認。下一步為待核准的[兩項桶層讀取binding](isolated-restore-access-plan.md)；尚未修改IAM、核對空庫或執行import／部署。下方先前未匯出的狀態保留為歷史。

> 最新：使用者回傳隔離Firestore及私人備份桶metadata均HTTP200；台灣區、Native、桶屬正式project且uniform access／禁止公開均符合。先前403本輪未再出現，未改IAM。下一步只產生PITR匯出計畫，正式export／import／部署尚未執行；見[資源核對](backup-resource-creation-plan.md#8-資源metadata核對成功準備pitr計畫)。

> 使用者已確認備份桶及隔離專案尚未建立；[資源建立方案](backup-resource-creation-plan.md)已準備，先核對來源parent／billing metadata。資源名稱只是提案，未建立、未連結計費、未備份或部署。

日期：2026-11-29（台灣）。本次只依使用者要求固定版本、部署範圍及備份／隔離還原與部署指令；沒有正式資料讀寫、備份、還原、移轉、IAM操作、部署、合併main或功能啟用。使用者先前已完成三個索引建立並回報READY；不重建。

## 1. 固定版本與證據

**原始碼候選固定為 `363621ced38e9ca704b16ee61ff2213866766510`**，位於release/weapon-refinement-compat-20261128，不取最新main或動態branch HEAD。這個commit已包含前面相容實作及索引工具修復；本次新增發布文件與離線checker不需要放進正式Functions。

- [closed-release-manifest.json](closed-release-manifest.json)：176個來源／lock／封裝來源／管理網站檔案SHA256、專案、四個函式、兩區、預期env及排除範圍。
- `scripts/check-closed-release.py`：離線核對checkout HEAD、176檔、六個literal false開關及選用部署env；不使用憑證或雲端API，不寫入資料。
- 本次確認既有HTTP proof仍吻合來源，27/27；Firestore source proof吻合，既有57項結果保留。本輪沒有重新執行雲端Emulator或假稱正式交易驗收。
- npm lock必須使用候選的game-admin/functions/package-lock.json，Node 22、Firebase CLI 14.18.0。npm ci而不是npm install任意更新依賴。尚未執行Cloud Build；建置runtime image與遠端打包時間不宣稱bit-for-bit重現，部署後保留build／revision metadata。
- Windows/iPhone實機仍DEFERRED_BY_USER；不補為PASS。

## 2. 第一批B1：只部署四個相容callable

| 函式 | 相容整合範圍 | 區域 |
|---|---|---|
| gameOpsFarmTransaction | 舊買賣／裝備／戰鬥及新個體、精煉／解除查詢與交易端點；新准入關閉 | 新加坡＋台灣 |
| gameOpsAdmin | 既有管理／補償與精煉管理後端，使用Auth即時權限 | 同上 |
| gameOpsDailyChallenges | 保留原簽到／任務與尚未啟用的新材料來源 | 同上 |
| gameOpsRedeem | 保留原兌換與尚未啟用的新材料／武器交付相容 | 同上 |

四個名稱共更新8個區域實例。舊用戶可能仍呼叫新加坡，不能只部署台灣後宣稱相容完成；本次不搬動現有背景trigger／RTDB。

**明確排除**：gameOpsAnnouncements、gameOpsGuardDog、nexus-live codebase、現有report／feed triggers、8個新增精煉統計觀測器、Hosting／GitHub Pages、Rules、索引、正式武器移轉、營運設定文件初始化、玩家准入及Auth／IAM修改。只使用四個精確--only selector，不使用`functions:nexus-ops`全codebase。

新增8觀測器即使玩家開關關閉仍可能處理既有事件並增加讀寫成本，因此列B2另核准；名稱為gameOpsRefinementReceipt／DailyStone／GiftStone／ChestStone／Economy／Battle／State／FarmSnapshot（各名稱均以前綴gameOpsRefinement開頭）。不得宣稱未部署它們也已上線完整統計。

營運中心Hosting列B3另核准：homebasedb site存在，但尚未核對目前live release內容與回退artifact。直接發布到homebasedb可能覆蓋既有網站，不能僅因site ID相符就發布。玩家前端在GitHub Pages；合併或推main屬另一項發布，本次不做。

## 3. 關閉狀態

game-admin/functions/weapon-instance-config.cjs六個開關全部false：weaponInstanceEnabled、weaponRefinementEnabled、refinementResetEnabled、refinementCombatBonusEnabled、refinementStoneRewardEnabled、refinementReleaseControlEnabled。js/farm/weapon-instance-client.js亦維持false，不發布新玩家前端。

部署參數必須維持：

```dotenv
NEXUS_PRIVATE_IDENTITY_ENABLED=true
NEXUS_FARM_BACKEND_ENABLED=true
NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED=false
```

前兩項是目前正常遊戲所需的既有開關，不能為了「全關」改false。最後一項是新精煉發布主開關。Release/current與三種設定pointer保持目前未初始化；不因部署自動建立，不發布白名單、權限、設定版本，也不把testEnvironment設true。預設關閉不代表精煉已開放可用。

## 4. 正式備份及隔離還原計畫

須先確認兩個實際資源，現在均**未指定／未建立／未核准**：

- 私人GCS備份桶，與Firestore相容，建議asia-east1，uniform bucket-level access、禁止公開、核准加密及保留天數。使用專用唯一prefix，不用既有Storage bucket根路徑當輸出。
- 專用隔離GCP專案及空的asia-east1 Firestore default database，project ID及number都不得等於homebasedb／476832900272，沒有live玩家、對外Hosting、業務Functions／排程／外發Webhook。不能把正式Firestore dump當成Emulator JSON匯入。

| 備份內容 | 方法／限制 |
|---|---|
| 全部Firestore（含nested collections） | Managed export，不加collection-ids過濾；含groups/users、公開users、ops個體／收據／quotes/intents／wallet／versions／daily／chests／redemptions／audit／stats等實際存在資料。不憑清單只備份部分 |
| Firestore時間一致性 | 目前PITR啟用；優先CLI支援的snapshot-time，選PITR可用範圍內的完整UTC分鐘並記錄。先看databases describe的earliestVersionTime；不把一般export完成宣稱為單一時間點 |
| Auth | firebase auth:export JSON，含UID／claims／停用與密碼雜湊；另封存密碼hash設定需要的敏感參數，限制存取。還原演練不將正式使用者登入身分／session直接帶入測試App |
| RTDB | 核准後對現有新加坡default instance做伺服器授權root GET及Rules原文保存；不更換區域、不將資料發布成網頁。這和Rules metadata唯讀盤點不同，涉及正式內容，須獨立備份授權 |
| Storage | 複製目前物件及metadata至私人prefix，不使用delete／delete-unmatched。rsync最新物件不等於歷史generation備份或跨服務原子快照，需清單與版本政策另核對 |
| 設定／部署回退證據 | 已發布Rules原文／hash、所有索引、各區Functions revision／build／service account／env參數名稱與值的私人封存、Hosting live release／既有原始碼artifact。服務帳號私鑰不放Git |

資料備份、Auth憑證、還原資料均不得回傳公開聊天室或提交Git；僅回傳過濾後job狀態、counts、hash及異常數。備份桶讀取權授給隔離import所需服務身分前須另行核准，工具不授IAM角色。

### 核准後的Firestore匯出／隔離匯入指令範本（目前不要執行）

三個變數必須填入核准資源；prefix需新建且不可覆蓋舊證據。命令是準備範本，尚未在本環境gcloud實測；先確認已安裝CLI支援snapshot-time。

```bash
set -euo pipefail
umask 077
: "${NEXUS_BACKUP_URI:?核准的私人gs://桶/唯一prefix}"
: "${NEXUS_RESTORE_PROJECT:?核准的隔離專案ID}"
: "${NEXUS_SNAPSHOT_UTC:?PITR有效範圍內的完整UTC分鐘，例如YYYY-MM-DDTHH:MM:00Z}"
test "$NEXUS_RESTORE_PROJECT" != homebasedb
test "$NEXUS_RESTORE_PROJECT" != 476832900272
NEXUS_BACKUP_DIR="$(mktemp -d "$HOME/nexus-backup-proof.XXXXXX")"
gcloud firestore export --help

gcloud firestore databases describe --project=homebasedb \
  --database='(default)' --format=json > "$NEXUS_BACKUP_DIR/source-database.json"
# 人工核對snapshot-time的有效範圍，再提交；不自動回退成沒有snapshot-time。
gcloud firestore export "$NEXUS_BACKUP_URI/firestore" \
  --project=homebasedb --database='(default)' \
  --snapshot-time="$NEXUS_SNAPSHOT_UTC" --async --format=json \
  > "$NEXUS_BACKUP_DIR/export-operation.json"
```

記錄export-operation的name，用`gcloud firestore operations describe OPERATION_NAME --project=homebasedb --format=json`查詢到done=true且沒有error，再確認實際outputUriPrefix及export metadata存在。RUNNING不是成功。不要在此時直接執行import。

確認隔離project number／database位置、目標為空且無業務服務，備份對該專案的讀取權及**隔離還原授權**完成後，另一步執行：

```bash
# 匯入會寫入隔離專案；以下不是現在已取得授權的操作。
gcloud projects describe "$NEXUS_RESTORE_PROJECT" --format=json
gcloud firestore databases describe --project="$NEXUS_RESTORE_PROJECT" \
  --database='(default)' --format=json
gcloud functions list --project="$NEXUS_RESTORE_PROJECT" --format=json
# 人工核對專案ID/number不等於正式、目標為專用空庫、functions清單為空。
gcloud firestore import "$NEXUS_BACKUP_URI/firestore" \
  --project="$NEXUS_RESTORE_PROJECT" --database='(default)' \
  --async --format=json > "$NEXUS_BACKUP_DIR/import-operation.json"
```

以隔離專案查import operation直到done=true且無error。核對匯入doc count／metadata與匯出文件數，並在隔離資料上驗證每scope武器堆疊／個體數、owner／裝備參照、coins／stones非負、+0能力、等級0～9、歷史成本與退款／wallet收據對帳、原有非武器資料存在。舊資料缺完整帳本者列缺證據，不補造PASS。現有武器audit工具只接受自己的JSON格式，**不能直接讀managed export二進位目錄**；在核准的隔離專案需準備受控匯出adapter或私人Admin SDK唯讀驗證，這仍是待實際演練項，沒有假稱已完成。

Auth／RTDB／Storage可先只封存、人工抽查可讀與hash；若要演練完整跨服務災難還原，必須使用無外發服務的隔離專案、測試登入映射及額外核准，不能把Firestore匯入成功等同全部服務恢復。

### 費用與回復

未取得文件數N／物件bytes／Auth數量，不填假金額。Managed export約N筆文件讀取、import約N筆文件寫入，隔離核對另計讀取／aggregate、備份儲存與跨專案／區域傳輸及隔離庫儲存另計，依實際asia-east1 SKU與當日免費額度判斷，不能假設每個clone都有獨立免費額度。備份／還原完成後設定核准留存與隔離刪除日期，不自動刪除證據或專案。

不把備份整批匯回正式作為一般rollback。部署相容版本後若有問題，先保留關閉狀態、比較既有函式revision與可用回退artifact，在未移轉／未新增精煉資產條件下經授權回退相容程式；已新增資產則依rollback-runbook向前修復。

## 5. 核准後部署指令（目前僅準備，不執行）

前置證據：正式備份job成功、隔離還原與資產驗證已通過，回退artifact可取得；明確授權本文件B1四支函式／雙區，不含B2/B3與玩家前端。不要用某JSON布林值自行宣稱通過。

先將本次發布包中的checker與manifest下載至私人`NEXUS_PREP_DIR`（最後提交的固定連結於對話提供），它們不在候選363621c內，不能用候選checkout內不存在的檔案。既有tools必須是Node22與Firebase14.18.0；不設定FUNCTIONS_EMULATOR／任何Firebase Emulator host。

```bash
# 程式準備可先完成，不會部署，但npm ci會安裝官方鎖定依賴。
set -euo pipefail
umask 077
: "${NEXUS_PREP_DIR:?本次checker及manifest的絕對資料夾}"
NEXUS_CANDIDATE=363621ced38e9ca704b16ee61ff2213866766510
NEXUS_REPO="$HOME/gugu-full-review.2FKOds/source"
NEXUS_RELEASE_DIR="$HOME/nexus-closed-release-$NEXUS_CANDIDATE"
git -C "$NEXUS_REPO" fetch --depth=1 origin "$NEXUS_CANDIDATE"
git -C "$NEXUS_REPO" worktree add --detach "$NEXUS_RELEASE_DIR" "$NEXUS_CANDIDATE"
python3 "$NEXUS_PREP_DIR/check-closed-release.py" \
  --checkout "$NEXUS_RELEASE_DIR" --manifest "$NEXUS_PREP_DIR/closed-release-manifest.json"
cd "$NEXUS_RELEASE_DIR"
node -e 'if(process.versions.node.split(".")[0]!=="22")process.exit(1)'
test "$(firebase --version)" = 14.18.0
npm ci --prefix game-admin/functions
node scripts/prepare-game-admin.cjs
# 新的獨立checkout，只建立所需env檔，不複製舊.env或憑證。
python3 - <<'PY'
import os
p='game-admin/functions/.env.homebasedb'
with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:
    f.write('NEXUS_PRIVATE_IDENTITY_ENABLED=true\nNEXUS_FARM_BACKEND_ENABLED=true\nNEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED=false\n')
PY
python3 "$NEXUS_PREP_DIR/check-closed-release.py" \
  --checkout "$NEXUS_RELEASE_DIR" --manifest "$NEXUS_PREP_DIR/closed-release-manifest.json" --check-env
# 完成準備後停止。下一段需要正式B1部署授權。
```

Firebase載入env與程式封裝會產生本機generated檔，不提交回Git；若已有同路徑worktree／env，先核對不要用reset --hard或覆寫來解決。若部署工具要求刪除其他函式、IAM授權、API啟用或強制遷區，停止並回報，不加--force。Firebase的API檢查／build／registry cleanup可能需要額外權限，不能把本段授權視為任意基礎設施變更。

```bash
# 僅正式B1授權後執行，仍在固定checkout。
python3 - <<'PY'
import os
names=['FUNCTIONS_EMULATOR','FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST','FIREBASE_DATABASE_EMULATOR_HOST','FIREBASE_STORAGE_EMULATOR_HOST']
if any(os.environ.get(k) for k in names):raise SystemExit('發現Emulator變數，停止正式部署')
PY
python3 "$NEXUS_PREP_DIR/check-closed-release.py" \
  --checkout "$NEXUS_RELEASE_DIR" --manifest "$NEXUS_PREP_DIR/closed-release-manifest.json" --check-env
cd "$NEXUS_RELEASE_DIR"
firebase deploy --project homebasedb --config game-admin/firebase.json \
  --only 'functions:nexus-ops:gameOpsFarmTransaction,functions:nexus-ops:gameOpsAdmin,functions:nexus-ops:gameOpsDailyChallenges,functions:nexus-ops:gameOpsRedeem' \
  --non-interactive
```

部署後先逐支describe兩區4函式，驗證ACTIVE、build／revision／時間、service account及三個非敏感env參數。保留私人完整metadata，不把env dump貼到對話。重新執行正式唯讀盤點，確認既有身分與農場ready仍true、新精煉主開關false、發布設定仍未初始化。OPTIONS只算CORS，不當作登入／交易通過。

玩家原有收蛋／偷蛋／清潔／買賣／簽到／任務／兌換驗收若使用正式帳號，會改正式資產，必須限事先核准的專用scope；沒有指定scope就只核對metadata與無資產的權限拒絕測試，不臨時挑真實玩家測。交易ID與結果保留，出錯不重複扣款或自動補償。

## 6. 下一步所需資料與授權分離

需要提供：私人備份桶URI及保留政策、隔離GCP project ID/number、備份時間窗、操作身分、既有回退artifact、專用驗收scope。若資源不存在，先準備建立方案，另核准建立，不虛構已存在。

依序：審閱本包 → 核准正式備份 → 核准隔離還原並驗證 → 核准B1關閉功能部署 → 核准專用scope核心驗收。B2/B3、設定初始化、移轉、玩家准入均後續另議。所有項目準備完成不等於正式全服GO。

## 本次準備驗證

離線checker核對固定候選176檔及六個關閉開關成功；6項新安全檢查及Node包覆測試通過；本文件4段bash命令通過bash -n語法檢查。這些檢查不驗證gcloud線上旗標、IAM、匯出還原、Cloud Build或正式服務交易；雲端作業尚未執行。

## 7. 使用者回傳正式PITR匯出成功

正式export已由使用者執行並回報done=true、operationState=SUCCESSFUL、無error，outputUriPrefix與審閱計畫相同；[過濾證據](evidence/production-readonly-2026-11-29/firestore-export-success.json)。snapshot為UTC2026-11-28 22:41:00／台灣2026-11-29 06:41:00，開始06:47:34、結束06:48:22（台灣），約48.19秒。

完成143,239文件、124,156,899 bytes（124.2MB十進位），高於初始估算123,191／97,428,474；採completedWork，不以估計冒充完成。這是Firestore snapshot匯出完成，不是最新時間點、整平台備份、可還原演練或上線通過；匯出後的正式遊玩成果保留原庫，不以備份覆蓋。

下一步只讀檢查overall_export_metadata物件是否存在，以及隔離project 300594870235的Firestore服務代理（預期service-300594870235@gcp-sa-firestore.iam.gserviceaccount.com）是否存在及disabled狀態。不要因帳號查不到直接建私鑰或加Owner；確認實際服務身分後，列出最小跨專案桶讀取binding與空庫驗證供另行授權。隔離import／IAM／資產驗證仍未執行；Auth／RTDB／Storage封存也未因本次Firestore成功而標完成。B1相容部署繼續等待還原驗證與授權。
