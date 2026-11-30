# 精煉石後端主開關：最小變更與後檢／條件式回復

日期：2026-11-30（台灣）。使用者已核准「先開後端主開關，保持白名單與玩家准入關閉並完成後檢；再只讓原測試農場取得精煉石」。本輪準備第一步單次操作工具及後檢；工作區沒有正式Google登入，不冒稱已操作。原排行榜已上線，不重部署來源或前端。

## 本次精確範圍

只在homebasedb的台灣asia-east1、新加坡asia-southeast1，各調整四個既有Gen2實例的一個環境變數：

| Functions | 必要性 |
| --- | --- |
| gameOpsFarmTransaction | 新寶箱鎖定精煉石來源；倉庫相關交易 |
| gameOpsDailyChallenges | 簽到與每日任務材料來源 |
| gameOpsRedeem | 既有營運禮包交付驗證 |
| gameOpsAdmin | 既有管理控制狀態與精煉石禮包配置資格判定 |

合計8個實例，`NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED` 從false／未設定改為true。保留同一張環境變數map的所有其他值，包括private identity與farm backend；統計仍false。來源不換包、不傳buildConfig、不設定IAM／Secrets，不部署新trigger、不推main／Hosting／Rules，不寫玩家或營運設定資料。

為避免gcloud／Firebase重新封裝來源，執行採Cloud Functions v2 PATCH，唯一updateMask為 `serviceConfig.environmentVariables`；保留完整現行map，只改一鍵。會更新服務執行revision，可能冷啟動；不承諾跨8個實例原子切換。

## 綁定已發布參數

三組pointer／版本必須同時符合：

- version：`ops-28cb6746cd3db8c3a5c422d1cf07bdb3696bfe1358fda9df47f54d7b12857af3`。
- refining／reset／stones各revision=1、schemaVersion=1，指標與版本內容hash正確，生效時間已到。
- 實質業務參數（只排除各組version、effectiveAt）SHA：`b28be4f554ecb7feaf19b9edd8d29ad31c6917404d0fb8d43b97a7e40ba05be6`；這是已審閱草稿的數值，含UI補上預設enabled:true。
- release/current尚未建立：後端預設revision0、五個flags全false、allowlist空；不得把已存在而全關的新release記錄自動當成原基準。

prepare會重用固定6d87598唯讀工具，以原farm計畫／快照綁定正確Profile及群組，檢查實際三份版本hash、現行釋出、trustedReady與玩家端材料檔案。資料更新只讀，不延長原移轉批准或執行新移轉。實際contentHash、bundle、scope及expectedRevisions保存於私人plan／summary，不用截圖版本號冒充完整核對。

## 私人備份及plan

工具：`scripts/prepare-stone-runtime-gate.py`。`--prepare`無正式寫入，只保存：

1. 8份完整Functions metadata（含原環境map、來源位置／不可變generation、服務帳號、secret綁定等），0600。
2. 8份不可變來源zip與逐檔manifest，另有壓縮包及內容樹SHA。不會重新上傳這些來源作為啟用步驟。
3. 各實例原Cloud Run invoker policy及canonical hash。
4. 非目標Functions全量metadata canonical基準及營運中心Hosting release基準；Eventarc filter只依無順序語意排序，不忽略其他差異。
5. 固定參數、原release狀態、工具／相依來源SHA、建立時間及planHash。

plan預設24小時有效，正式執行仍即時檢查。輸出不在Git checkout，資料夾0700；備份不提交Git或上傳聊天。這是程式／設定回復基準，不是新玩家資料庫備份。

## 已核准的主開關執行

prepare後的具體plan由工具驗證：版本／業務hash／空白名單／全關准入／來源與metadata均不符即停止，不會開其他功能。既有使用者核准涵蓋上述精確環境變數更改，不重問同一授權。

```bash
python3 "$NEXUS_GATE_DIR/gate.py" \
  --output "$NEXUS_GATE_DIR/result" --prepare
NEXUS_STONE_RUNTIME_APPROVAL=APPROVE_PREPARED_STONE_RUNTIME_GATE_ONLY \
  bash "$NEXUS_GATE_DIR/result/execute-after-approval.sh"
```

第一個指令不部署；第二個才會修改正式8個環境變數。需要既有Google登入、Functions更新／來源讀取及Cloud Run policy讀取權限，不自動新增IAM或安裝npm／Firebase套件。重用原prepared內Node22。

執行前先確認全部8個原metadata未漂移，保存HOME一次性席位與planHash批准紀錄。每個PATCH前後重讀7個精確設定文件，確認同版本、同內容hash與release仍不存在；該階段不再讀玩家文件。來源／政策／其他環境及build/service設定逐一前後比對；送PATCH前再讀一次metadata偵測併發更新。錯誤／逾時後不重送、不自動回復。

執行期間請勿在營運中心發布其他參數或白名單。Firestore與Cloud Run不是單一原子交易；檢查可偵測漂移並停止，但不能鎖住其他管理員在最後檢查後另行發布。若有其他操作，停止並審閱已完成範圍，不覆寫新變更。

## 後檢與成功條件

自動後檢及可重複手動唯讀指令：

```bash
bash "$NEXUS_GATE_DIR/result/postcheck-only.sh"
```

只有下列全部成立才為 `RUNTIME_GATE_ENABLED_WHITELIST_CLOSED_VERIFIED`：

- 8個實例ACTIVE、gate=true，來源逐檔與原包相同。
- 其他環境、服務／build設定、Secrets綁定、服務帳號及invoker IAM保持；只允許執行revision／平台build識別更新。
- 非目標Functions及營運中心Hosting沒有改變。
- 三組參數仍是指定版本／hash，五項玩家准入仍全關、白名單仍空。

部分完成時列逐實例結果及 `POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY`，不宣稱全成功；只後檢，不能另建目錄繞過席位再送更新。`RUNTIME_GATE_CLOSED_BASELINE_VERIFIED` 表示全都仍為原關閉基準，不是啟用成功。

主開關開啟而白名單空時不准新石來源或精煉。19項隔離准入／實際service測試通過，新增案例在master=true、release不存在時自然簽到第1～3天，原金幣照常、精煉石0、新精煉被拒絕。操作工具10項隔離測試通過，涵蓋7文件guard、精確scope／版本、單一env PATCH、缺批准禁止操作、八實例及逆向回復；其中Google API為fixture，不是正式PATCH已成功的證據。

會有執行revision冷啟動，以及master開啟後部分請求新增release指標讀取；未量測正式帳單，不宣稱零成本。既有關閉統計trigger仍可能被事件呼叫計費；本次不啟用統計，也不增加每幀或每下攻擊的用戶端請求。

## 條件式回復（另行明確核准，不自動執行）

只在同參數／同業務hash、release仍不存在、來源／其他設定／IAM與基準一致時，才能將本次已開實例的這一鍵恢復為原值；原本不存在就移除該鍵，原本false就恢復false。已是原基準者只核對，不重新PATCH。部分開啟也可依實際狀態回復。保留所有其他env及玩家資料；不還原整份Firestore，不重部署舊來源。

```bash
NEXUS_STONE_RUNTIME_ROLLBACK_APPROVAL=APPROVE_CONDITIONAL_STONE_RUNTIME_ROLLBACK \
  bash "$NEXUS_GATE_DIR/result/rollback-after-approval.sh"
bash "$NEXUS_GATE_DIR/result/postcheck-only.sh"
```

若之後已發布白名單，這份舊回復工具會拒絕；先依後續准入版本的安全暫停方案處理新來源，保留已得石頭與能力。不同來源／其他環境值／參數版本有新變更時也拒絕覆蓋，另審向前修復。

## 接續原農場精煉石

使用者已授權「主開關後檢通過，再只讓原測試農場取得精煉石」。第一步腳本不會寫白名單；取得成功後檢後，才沿用已準備proposalHash `c456e630c9f16e2c0d03b910e823620fd0546982a40ba9438073b328cbc0d5a3` 的同一個完整農場scope，以現行revision／版本重新預覽，再由可信任管理API發布：instances=true、stoneSources=true，其餘refinement／combat／reset=false。不同預覽hash、scope或數值不得沿用此核准。

不自動開全服、補發或建立禮包。從原未領的每日任務、簽到第3／7天或功能生效後取得的新箱，自然驗證第一筆有效石頭入庫與原交易重送；倉庫／日常與舊箱既有規則保留。

## 2026-11-30 主開關後檢與准入表單問題

使用者回傳runtime.Q6lcY4：`RUNTIME_GATE_ENABLED_WHITELIST_CLOSED_VERIFIED`，8/8 gate=true，planHash c60e264d4de67943ba4941e3a8f1ad37869416e60af73edc607186b3ad6e442b；三組版本仍ops-28cb6746…，來源／其他設定／IAM／既有服務／Hosting未變，release仍revision0、空白名單、五開關false。這是使用者Cloud Shell證據，本機未另行取得正式憑證。

使用者在正式預覽持續收到開關相依400。本機既有完整准入瀏覽器案例通過，尚未取得該次正式request.flags，不能斷言根因是勾選錯誤或程式缺陷；本機讀公開Hosting檔案受HTTP403阻擋，也未核對目前正式bundle。

補強僅管理端refinement.js：新增「僅開放精煉石」表單快捷設定、實際送出五旗標摘要、送出前的具體相依錯誤。快捷按鈕只改表單，沒有API／正式寫入；後端驗證不變，未部署。資料歸屬仍由後端檢查，不能拿Auth UID替代原私人提案解析的Profile ID。

隔離驗證：新增stone-only-release.browser.cjs，以實際管理站DOM對接MemoryDB上的正式createService分支，驗證兩旗標精確送出、缺前提不呼叫預覽API、失敗保留Profile、預覽不發布、單農場發布、付費精煉仍拒絕、390px畫面與唯讀權限。該案例及既有refinement-release.browser.cjs皆通過；兩組後端測試19/19通過。所有發布／資產只在測試fixture，非正式驗收。
