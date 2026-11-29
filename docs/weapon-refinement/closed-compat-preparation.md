# B1關閉功能部署準備：值核對、回退policy與固定checkout

日期：2026-11-29。使用者回傳8個實例的額外runtime名稱只有FUNCTION_TARGET、部分FUNCTION_SIGNATURE_TYPE；build名稱只有GOOGLE_NODE_RUN_SCRIPTS。[名稱分類證據](evidence/production-readonly-2026-11-29/platform-env-names-reviewed.json)。這些是標準平台變數，不能只憑名稱確認其值或一律刪除。下列工具合併私下值核對及本機準備，不再要求手動貼值。

工具：`scripts/prepare-closed-compat-deploy.py`；必要參數--rollback-dir（已保存8份舊source）及--output（新空私人目錄）。**沒有--apply或deploy執行入口**，僅在本機輸出待審閱的deploy命令JSON。user執行準備不等於正式部署授權。

## 會做的動作

1. 核對本機回退summary及8份原source SHA256，缺檔／變更停止；不重新匯出正式資料。
2. 讀兩區4個正式callable的metadata，revision必須與已保存舊版本一致。私下確認FUNCTION_TARGET及build entryPoint等於函式名，signature為http或省略預設，GOOGLE_NODE_RUN_SCRIPTS空字串或省略；有非空腳本、其他env／secret binding直接停止。
3. 核對true／true的既有身分與農場參數，新精煉主開關false或未設定。角色／API不夠不自動新增。
4. 讀取對應Cloud Run服務的IAM policy並保存在私人本機檔。只接受原本已有無條件allUsers roles/run.invoker的callable；若目前私有或僅有條件public，停止，不藉部署改成公開。summary不列其他成員身分。
5. 準備Node22／Firebase14.18.0；優先使用既有工具。缺失時只在本次私人tools目錄安裝node-linux-* 22.23.4、npm10.9.2與firebase-tools14.18.0，不改全域npm或Cloud Shell登入。
6. GitHub sparse clone只checkout後端、純遊戲模型、管理網站與scripts，再固定到 **363621ced38e9ca704b16ee61ff2213866766510**，不合併／推main、不取動態HEAD作部署版本；不checkout大型美術資料夾。首次需要網路下載。
7. 從固定準備commit d056d1c下載離線checker與manifest，核對176個檔案及六個false。執行npm ci與既有prepare-game-admin封裝，僅建立新的私人.env.homebasedb（true／true／false），不複製或覆寫其他env。
8. 再核對候選與env，輸出READY_FOR_CLOSED_DEPLOY_REVIEW，deploymentAuthorized=false。完整deploy命令及PATH放私人deploy-command-after-approval.json，不執行。只包含四個callable／雙區，不包含Hosting／統計trigger／Rules／索引／玩家前端／移轉／設定初始化／功能開放。

## 界線與結果

正式雲端只會讀function metadata及Cloud Run policy，原GCS來源不重抓、不做API啟用、IAM／billing修改、業務callable呼叫或玩家文件讀取。套件安裝、Git checkout與本機.env建立是本機準備，會寫本機檔案並可能執行已固定來源／鎖定依賴的必要安裝腳本；不是正式發布。

輸出目錄0700、檔案0600；policy、來源、env、套件目錄不提交GitHub。只回傳summary。保留其他部署者可能造成的revision變更；本次核對不是鎖，如果核對後其他人部署，須重審，不能拿舊計畫覆蓋新版本。

INCOMPLETE表示有步驟未完成，不刪資料、不重做restore、不自動部署。READY_FOR_CLOSED_DEPLOY_REVIEW只是B1待授權狀態，不代表完整全平台備份／災難演練、玩家功能GO或實機測試PASS。Auth／RTDB／Storage完整封存、白名單與移轉／個體驗證等原規格依後續範圍另核對，不因本步自動標完成。

9個Python單元測試及Node包覆通過：入口／HTTP／build scripts、revision漂移、secret／custom env、新舊開關、條件invoker、範圍與project／service保護。本次沒有執行實際雲端準備或Cloud Build，只準備工具與文件。固定候選runtime未改，原HTTP27／Firestore57來源proof仍需併讀既有證據，不把本輪單元測試冒充雲端部署成功。

## 首次實際準備被Cloud Shell磁碟滿阻擋

使用者回傳前8個函式metadata及invoker policy步驟均完成，之後到「安裝私人Node22／Firebase工具」，最後summary保存OSError errno28。[結果紀錄](evidence/production-readonly-2026-11-29/closed-preparation-disk-full.json)。未到checkout／npm ci／deploy，正式服務沒有因本次準備被修改。原summary可能為空或不完整，不手動補READY。

舊工具只把Node的bin加入PATH，沒有完整搜尋已存在工具根目錄的node_modules/.bin，可能忽略已安裝Firebase14.18造成重複安裝。修正為分別核對.nexus-test-tools與gugu-full-review.2FKOds/tools內的Node與CLI配對，最後才看原PATH；有符合版本者重用，不重新安裝、不改全域PATH。

若仍需新安裝，事前要求可用2GiB；checkout前512MiB，npm ci前768MiB。這是保守本機free-space檢查，不是雲端quota保證。summary因ENOSPC無法保存仍向terminal輸出INCOMPLETE／summaryFileSaved=false，避免原先traceback遮住狀態。工具不自動刪使用者檔案。

### 可重建資料的清理範圍

使用者可以只移除本次失敗的`$HOME/nexus-closed-deploy-prep.VSdQOw/result/tools`以及npm內容快取`$HOME/.npm/_cacache`，都是可重新下載的安裝資料；不刪result內其他policy證據，不刪.npmrc、不刪.nexus-test-tools或gugu-full-review既有工具，不動nexus-function-rollback.ZwSr1y、export/import證據、GCS備份、隔離庫及原repo。此清理是本機快取清理，不是雲端資料刪除或安全審查規避。

清理前後可用df -h "$HOME"盤點。若仍不足，不隨意刪其他資料，回傳空間使用量再處理。之後新空目錄執行修正版，只重新做安全的metadata核對與本機準備，不重跑任何Firestore export／import。

13項單元與Node包覆已通過，新增完整CLI搜尋、既有工具不重裝、空間不足先停止、磁碟滿仍輸出失敗摘要。這些測試未在使用者Cloud Shell清理或驗證已釋放空間，實際準備仍待重跑；新功能開關與B1部署授權沒有改變。

## 二次準備：已重用工具，home僅676MB，改用/tmp

使用者回傳home由100%／0可用，清可重建快取後為86%／676MB；修正版正確重用原Node22／Firebase14.18，8個metadata／revision／平台值／public invoker檢查全部通過，source sparse checkout及176檔核對也通過。停止在npm ci前768MiB的保守空間門檻，[原始摘要](evidence/production-readonly-2026-11-29/closed-preparation-home-space-guard.json)仍INCOMPLETE。

沒有部署或更改IAM。摘要sixNewDefaultsClosed／existingBackendParamsRetained為false是最後本機env／整體準備尚未完成，不代表正式新開關被打開或舊後端被關閉；每實例checks顯示既有後端保持true、新主開關關閉。不得改這些旗標偽造完成。

不再清理HOME或降低門檻。下一步將--output改至新建的`/tmp/nexus-closed-deploy-prep.XXXXXX/result`，並在該次subshell設定npm_config_cache到同一私人/tmp根目錄的npm-cache。只重用已下載的修正版prepare.py及HOME下的既有Node／CLI／8份回退來源；程式既有disk_usage(out)檢查會核對實際/tmp空間。若/tmp也不足仍停止，不自動移除其他檔案。

/tmp是暫存工作區，Cloud Shell重啟後可能消失。回退source及先前metadata保留在HOME，Firestore backup保留私人GCS；不要把/tmp的準備結果當永久備份。若工作區消失，只重做本機準備，不重做Firestore export／import。若需要繼續下一步部署，必須在工作區仍存在時核對manifest、env及版本；不指向不存在路徑或用另一個checkout冒充。

本次僅調整作業位置／npm快取環境變數，未更動工具或正式程式，沒有新的雲端／本機npm ci完成證據。等待使用者實際結果，不因平台檢查通過直接宣稱已達READY_FOR_CLOSED_DEPLOY_REVIEW。
