# 指定單農場移轉、對帳與條件式回復審核

日期：2026-11-29（台灣）。狀態：指令準備完成，等待 Cloud Shell 唯讀前檢及獨立移轉核准。沒有執行正式移轉、回復、部署或功能啟用。B1／B2／B3與使用者已完成的玩家驗收不重做；metadata漂移防護僅為本次操作的唯讀前置條件。

## 固定範圍與證據

只允許已修正 Profile 歸屬的原指定農場，不接受命令列改 scope、project 或資料庫。原始 UID／groupId／accountId 僅讀私人 plan，不提交 Git。

| 綁定 | 值 |
| --- | --- |
| Project／database | homebasedb／(default) |
| scopeHash | `7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e` |
| 新 planHash | `be1919e5f586015859a35911e5bf975a9307d1d9fc25ab41f47553fba8f89d88` |
| 來源指紋 | `19b45ac04f0c59264d825f29a481773887d9192a1ee79974655832f199cb7f98` |
| 完整本機快照 SHA256 | `196136e390b640d17b4c564fa0a6a459b1016ba10c628b0a3c417bf57936f71c` |
| 原移轉核心候選 | `19002b89d2a5bfe6874ffc8b3a95f62253a9b837` |
| 正式玩家相容前端 | `34fbba302f1d2357a1840edb9e34557d4dade885` |
| 來源 readTime | 2026-11-29T15:37:32.658149Z（台灣23:37:32） |

本次兩把付費武器：雙手斧 battleaxe 1、獵弓 huntingbow 1；原近戰及弓槽均保留。其他七種付費武器清單中的數量為0。系統原本免費木棒仍沿用虛擬預設武器，不額外產生一把付費個體。確定性 generation／allocation／instance ID 由原計畫與核心生成，不新造 generation 避開重送紀錄。

## 程式與資料變更界線

新增獨立 prepare、runner、guard 三個操作工具，不修改正式遊戲、Rules、Functions來源或原移轉核心。prepare 複製七個已固定雜湊的核心檔案，另下載同候選的 SDK loader／package.json，重用既存 Node22 與 firebase-admin 13.x；不安裝全域工具、不改 IAM、不產生憑證。輸出必須在 Git checkout 外，權限0700／0600。SDK入口與全部工具來源逐次核對SHA。

未經核准不產生有效寫入授權。prepare 只處理本機檔案與公開固定來源；preflight 可讀取指定農場、必要歸屬／移轉狀態與雲端metadata，不寫資料。拒絕 Emulator環境、其他project/database、過期plan、來源或裝備數量漂移及進行中戰鬥。只讀postcheck可核對過期計畫的原結果，不延長寫入效期。

guard 僅容許原farm的六個schema／裝備欄位、原owner、原journal、兩個確定性allocation及同scope隔離報告。禁止刪除或其他玩家寫入。每次可寫Transaction內讀取有效戰鬥狀態，並在讀取farm當下雜湊所有非schema欄位；SDK原生時間、座標、bytes、文件參照均保留。金幣、精煉石不得為負數，武器數量、金幣及其他進度不得被移轉修改，異常整筆中止。

原核心分stage及resume兩個原子Transaction：stage三次文件寫入，final resume兩個allocation建立加journal／owner／farm共五次寫入，正常合計八次文件寫入。staging期間既有後端阻擋衝突武器操作；非武器並行更新以最新farm保留。不將這兩個Transaction誤稱為一次跨全程原子提交；中斷可能停在staging，必須對帳後再決定續跑。

## 備份與安全回復條件

既有PITR時間2026-11-28T22:41:00Z，完整匯出及隔離還原已成功，但距本次readTime約16小時56分33秒。新同readTime完整farm本機快照已保存並綁定SHA，**尚未異機保存、尚未獨立還原驗證**。不得將舊PITR的 restoredVerified=true 說成新快照已還原。

舊隔離庫與最新13個選定欄位比較僅coins不同，可能為正常遊玩變動；不是完整歷史對帳。本方案不將任何備份整份覆寫正式farm。移轉前審核須明確接受此次兩把+0武器、有限schema變更的保護範圍與最新快照仍僅在本機的風險；若不接受，另準備／核准新備份與隔離還原，不能偽填證據。

條件式回復只撤銷本次schema切換，保留最新金幣、雞蛋、日常進度及allocation歷史，不退款、不刪資產。必須同generation、指紋未變、revision=0、無有效戰鬥、未啟用combatInputProtocol1。若已發生購買、出售、裝備等後續個體交易而revision改變，停止簡易回復，另行向前修復，不得抹去新成果。

## 現在執行：準備及唯讀前檢

三個操作檔案須由同一發布分支commit下載，放在同一目錄並保留lib子目錄。以下參數為已知Cloud Shell私人路徑；工具不掃描其他玩家：

```bash
python3 "$NEXUS_SCOPE_DIR/prepare-single-farm-migration.py" \
  --original-review "$HOME/nexus-migration-review.jdqwRi/review.py" \
  --refresh-dir "$HOME/nexus-migration-refresh.NvVw5e/result" \
  --publication-dir "$HOME/nexus-player-publication.ZOqNtQ/result" \
  --output "$NEXUS_SCOPE_DIR/result"
bash "$NEXUS_SCOPE_DIR/result/preflight-only.sh"
```

預期準備摘要 `SINGLE_FARM_COMMANDS_PREPARED_NOT_EXECUTED`，唯讀前檢 `SINGLE_FARM_PREFLIGHT_READY_FOR_APPROVAL`、兩把及原裝備正確、productionWritesAttempted=false。只提供summary，不上傳private檔案。過期、SDK缺失、metadata或來源改變即停止；不可手改plan、指紋、雜湊或批准檔繞過。preflight以既有ADC讀取，gcloud登入與ADC執行身分可能不同，摘要明確保留 `actualAdcPrincipalIndependentlyVerified=false`；只讀成功不保證未來IAM寫入授權成功。

## 未來獨立核准後才可執行的操作

下列不是本輪執行授權。`NEXUS_SCOPE_DIR`必須仍為同一已審核準備目錄，不能重新準備不同plan來繞過席位。實際單次移轉前讓測試農場離開戰鬥並暫停武器操作。

```bash
# 只在使用者另行明確核准此計畫的單農場移轉後
NEXUS_SCOPE_MIGRATION_APPROVAL=APPROVE_REVIEWED_SINGLE_FARM_MIGRATION \
  bash "$NEXUS_SCOPE_DIR/result/migrate-after-approval.sh"
# 完成或逾時／中斷都先只讀回原狀態，絕不盲目重送
bash "$NEXUS_SCOPE_DIR/result/postcheck-only.sh"
```

HOME有不可覆寫的一次性migration marker；批准檔只在明確操作後建立，效期最多1小時且不得超過原plan。Firestore自動Transaction重試沿用原generation／IDs；只有已提交回呼的非武器保留證據列入audit。網路中斷後不能透過另建工具目錄自動重送。

對帳需核對 schema2、owner active、兩個確定性allocation／兩個instance、數量與雙槽、revision、journal，以及提交交易中的非武器欄位保留。之後正常V2交易造成合法數量變化時，區分「目前V2一致」與「原計畫數量已變」，不自動回復。先做V2倉庫被動顯示核對，若仍需保留簡易回復資格，先不要裝備／出售。全域准入仍false，不開精煉、精煉石獎勵、戰鬥加成、解除或統計。

```bash
# 只在postcheck證實同計畫staging，經審閱及明確確認續跑後；原授權仍有效
NEXUS_SCOPE_RESUME_APPROVAL=CONFIRM_REVIEWED_SAME_PLAN_STAGING \
  bash "$NEXUS_SCOPE_DIR/result/resume-after-reviewed-status.sh"
# 只在另行核准條件式回復，且重新核對全部回復條件後
NEXUS_SCOPE_ROLLBACK_APPROVAL=APPROVE_CONDITIONAL_SINGLE_FARM_ROLLBACK \
  bash "$NEXUS_SCOPE_DIR/result/rollback-after-separate-approval.sh"
bash "$NEXUS_SCOPE_DIR/result/postcheck-only.sh"
```

staging對帳驗證已提交的合法prefix及journal，不把尚未完成的第二階段誤報為資產遺失；不符合條件就保留證據、向前修復。回復亦有獨立一次性marker，禁止重複退款／整份資料還原。若前檢或尚未提交時停止，先檢視failure與marker，不自行刪除席位。

## 測試、費用及仍待證據

- 10項guard單元測試通過：冪等／並行、非武器保留、讀後原地竄改、跨scope／刪除拒絕、只讀禁止寫入、回復條件、有效重試僅記錄提交、雜湊與效期、防重送。
- 6項prepare測試通過：固定綁定一致、來源雜湊、SDK重用、輸入錯誤中止、只準備CLI。未擁有使用者私人原始快照，因此不宣稱完整正式prepare happy path已在工作區通過。
- 官方Firestore1.19.8、Admin SDK13.10.0、Node22、demo專案的3項實際SDK交易測試通過；含原生欄位、重送、回復保存較新資產及非法變更原子中止。[證據](evidence/single-farm-commands-2026-11-29/firestore-summary.json)。這是guard＋原移轉核心的SDK驗證，不是正式CLI／ADC／IAM端到端寫入驗證。
- 正常移轉八次文件寫入；回復一般三次文件寫入。前後歸屬／狀態／allocation核對另有數十級讀取，衝突重試會增加，未量測正式帳單。不掃全服；原有farm mirror與關閉的統計trigger仍可能因事件產生呼叫費，不能承諾零Functions成本。
- 尚待Cloud Shell真實私人證據前檢及獨立單農場寫入核准；本次不核准其他玩家或全面發布。
