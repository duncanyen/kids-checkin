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
