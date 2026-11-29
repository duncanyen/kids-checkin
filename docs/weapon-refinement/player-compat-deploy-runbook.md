# 玩家相容前端：單次發布、後檢與獨立回復指令

2026-11-29（台灣）。本輪僅準備與審核指令；**未推main、未發布玩家網站、未執行回復、未移轉或啟用精煉**。B1／B2／B3保持已完成狀態，以下只有必要唯讀metadata保護檢查，不重部署或重做原人工驗收。

## 固定範圍與本機產物

base `0233ffd632d82ac0cede326d508718ea3cdbe734`、應用候選 `19002b89d2a5bfe6874ffc8b3a95f62253a9b837`、[38檔manifest](evidence/player-compat-gap-2026-11-29/player-patch-manifest.json)。不合併整條發布分支。

`scripts/prepare-player-compat-commands.py` 搭配SHA固定的`build-player-compat-review.py`，以Git alternate index從固定base替換38個核對過的blob，建立新發布commit；其parent必為base。回復候選是以發布commit為parent、tree等於base的**另一個新commit**，不reset、不force push。所有未列入的backend／Rules／Hosting／其他頁面都維持base內容。

準備動作只建立本機Git物件、`refs/nexus-player-compat/{uuid}`、新私人輸出目錄，不改目前分支、工作樹或main，不讀暫存中的使用者改動。輸出必須在repo外的新目錄：

- `plan.json`：實際發布／回復commit與tree、38檔SHA及固定base。Cloud Shell重新準備會因commit時間而有不同commit ID，但tree及38檔內容必須一致。
- `original-files/`：23個原本存在檔案，逐檔核對base SHA；15個新增檔在manifest記錄原先不存在。
- `artifact/candidate-files/`、`artifact/player-compat.patch`：完整候選檔與binary patch。
- `prepared-commits.bundle`：已verify的小型增量bundle，以base commit為prerequisite；不是全repo／全庫備份。base是Git歷史必要來源，原檔與manifest另行保留。
- `preflight-only.sh`：唯讀main／Pages／公開檔／Functions／B3 metadata前檢，無push。
- `publish-after-approval.sh`、`postcheck-publication.sh`：分開的單次發布與唯讀後檢。
- `rollback-after-separate-approval.sh`、`postcheck-rollback.sh`：另一個獨立核准與新鮮安全證據閘門。
- 三類讀取／防重送helper及預設全false的`rollback-evidence-template.json`。

本工作區準備產物：`/tmp/nexus-player-command-review-final-20261129`。本機審查publication `d8863de2b2925ca6d1195467c134f177cfcb3241`、rollback `4c1965bcb0c37e37c4d01bf953fd565d15109079`僅為本機物件，沒有推送GitHub；不可當作使用者Cloud Shell的實際commit或正式發布證據。

## 現在可做：準備與唯讀前檢

需要現有repo擁有兩個固定Git commit物件。可從官方GitHub fetch這兩個hash（只下載、不checkout／merge／push），再在repo外執行：

```bash
python3 prepare-player-compat-commands.py \
  --repo "$HOME/kids-checkin" --output /新的私人準備目錄/result
bash /新的私人準備目錄/result/preflight-only.sh
```

準備只需git／python3。前檢另需**既有**GitHub CLI（gh）登入能讀該repo Pages設定、既有gcloud登入能讀homebasedb Functions／Hosting metadata；工具不安裝軟體、不要求Token、不授權或改IAM。Git推送權限仍由實際GitHub權限決定，唯讀成功不保證有推送權。

前檢保護：

1. origin只能是指定GitHub repo URL；Pages GET metadata必須是legacy branch build、source恰為`main /`。其他部署模式、缺API權限或不明設定都停止，不擅自改Pages設定／新增Actions。
2. 遠端main仍須是固定base，公開38個受影響檔案的base SHA／原先404狀態必須符合。這不是只看3個舊入口就認定整批未漂移。
3. GET完整Functions inventory（有分頁上限，unreachable即失敗），檢查B1四支兩區＋B2八支台灣共16項ACTIVE、release-control runtime false，B2 statistics false。原六程式預設與其他未更動來源依已驗證B1／B2證據，不用本輪metadata冒充重新驗證全部程式預設或玩家准入設定。
4. 只保存每個Function canonical metadata雜湊及B3 live release雜湊，Token不落盤；沒有Functions／Hosting／Auth／Rules／玩家資料寫入或遊戲callable呼叫。只將eventFilters的排列正規化，沒有刪掉真實版本、來源、參數。
5. `backend-before.private.json`已存在時必須與重讀相同，不能覆寫舊基準；重跑唯讀前檢不授權發布或清除一次性標記。

成功為`PLAYER_COMPAT_PREFLIGHT_READY_FOR_APPROVAL`，**仍沒有push**。將實際publicationCommit、準備目錄與結果提交審查，再取得僅38檔相容前端的明確發布核准。Functions、B3、資料移轉、精煉／材料／統計開關不在核准範圍。

## 另行核准後：只送出一次發布

**本輪不要執行本節。** 核准實際Cloud Shell產物及commit後才使用：

```bash
NEXUS_PLAYER_APPROVAL=APPROVE_PLAYER_COMPAT_38_CLOSED \
  bash /已審閱私人準備目錄/result/publish-after-approval.sh
```

腳本重讀Pages設定、遠端main、公開base及關閉／保護metadata，然後以HOME `.nexus-player-compat-publication-attempt.json` O_EXCL保留單次席位，才執行精確commit→`refs/heads/main`推送。不使用force、reset、不整分支merge，Git fast-forward會拒絕並行的其他main變更。標記也會在push失敗／網路不明時保留，不能刪除重送。

這會觸發GitHub Pages正式玩家站發布，**不是Firebase Hosting部署**。main此次僅增加38個前端差異，Functions source不會順便更新成已部署B1／B2候選；不能因此從main再跑Firebase全量deploy。

推送成功不等於Pages已上線；推送中斷也可能已抵達GitHub。不自動重送或回復，先做下節唯讀後檢。

## 唯讀發布後檢與驗收

```bash
bash /原私人準備目錄/result/postcheck-publication.sh
```

核對遠端main正是已審閱發布commit、Pages仍使用main/root、最新build的commit相同且status=built、38個公開檔逐位元符合候選、Functions及B3 metadata與原基準完全一致，關閉master參數仍false。任何尚未build、CDN延遲、錯誤或其他人改動會停止；只可稍後重跑**postcheck**，不重送push。

成功是`PLAYER_COMPAT_ARTIFACTS_VERIFIED`。仍需指定測試裝置從原遊戲入口驗收V1登入／收蛋／偷蛋／清潔／買賣／裝備／每日任務、原交易恢復與安全更新。閉合舊分頁前先處理未完成交易；不刪localStorage／sessionStorage／已保存收據。尚未移轉的正式農場應維持V1，不為了驗收前端擅自改schema。

公開檔案相符不證明安裝PWA或舊分頁已換版。指定測試裝置確認更新完成後，才可另行審查新scope dry-run與備份保護，再核准測試農場移轉；不啟用精煉作為本批驗收手段。

## 獨立回復：不是自動rollback

回復到缺少V2模組的base前，必須另行核對：沒有任何已移轉V2農場受影響、沒有未完成新交易、相關新舊分頁已安全停止並重新載入、base仍適用。若有V2農場／精煉資產、未完成交易或無法確認全體受影響玩家狀態，**不可直接用舊版回復；保留相容模組並採向前修復**。

`rollback-evidence-template.json`預設false／空值，不能直接執行。實際審查者需提出證據引用、操作者、15分鐘內的verifiedAt、與這次publicationCommit綁定的獨立回復核准。這些是人員審核聲明，**不等於工具已自動掃描所有V2玩家／每台裝置journal**；不得只為通過檢查而把模板改true。本輪沒有產生有效回復聲明。

符合條件且取得獨立回復核准後，才可：

```bash
NEXUS_PLAYER_ROLLBACK_APPROVAL=APPROVE_REVIEWED_PLAYER_ROLLBACK \
NEXUS_ROLLBACK_EVIDENCE=/已審閱的私人rollback-evidence.json \
  bash /原私人準備目錄/result/rollback-after-separate-approval.sh
```

它要求遠端main仍正是本次發布commit、公開候選尚未漂移、Functions／B3與關閉master不變、回復證據有效，另以HOME `.nexus-player-compat-rollback-attempt.json`保留一次性席位；推送的是parent=publication、tree=base的新commit。若main已有其他變更，停止重新審查，不覆蓋或強推。

回復推送後只做：

```bash
bash /原私人準備目錄/result/postcheck-rollback.sh
```

核對rollback commit及built狀態、38檔恢復base狀態（新增15檔應404）、Functions與B3仍未變。仍須遊戲人工驗收。不還原Firestore、不撤銷claims、不回退B1/B2/B3、不刪武器／精煉能力。回復命令亦不自動重送。

## 測試證據與仍未驗證項目

`python3 tests/player-compat-commands-tests.py`：5項隔離測試通過。包含精確38檔／parent／tree／原23檔備份／bundle verify、未核准即停、false或過期回復聲明拒絕、本機bare Git實際唯讀前檢→單次發布→阻擋重送→獨立回復、遠端並行變更遭Git拒絕、所有shell bash -n與helper編譯。網路helpers與GitHub CLI在傳輸測試中使用fixture；真正遠端是臨時本機bare repo，沒有正式GitHub/GCP操作。

候選程式與上一輪相同，沒有runtime改動，不為指令準備重跑已通過的Phaser或真實Emulator。正式Pages API設定、實際推送能力／保護分支政策、關閉master前檢、公開38檔base及新build狀態仍待使用者Cloud Shell實際結果。不得把本機5項測試當成正式發布／回復PASS。
