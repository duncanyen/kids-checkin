# B2已核准：統計關閉的八支觸發器單次部署

> 實際首跑更新：CLI因首次retry政策的非互動確認限制中止，exit1／verified0；原後檢另有未分類基準差異。已承認工具缺漏並提供[只讀差異診斷](b2-retry-confirmation-diagnostic.md)，不加force、不重送或刪journal。下方原執行器屬e7078c4歷史流程；新版診斷器暫停該非互動執行路徑。B2原核准維持，B3仍未核准。

2026-11-29（台灣）。使用者已明確核准B2，並要求繼續；不重問同一核准。[授權範圍](evidence/b2-authorized-2026-11-29/authorization.json)。B3仍未核准，無Hosting部署、統計啟用、玩家新功能、Auth/IAM／Rules或玩家資料變更。

**目前狀態：執行工具準備完成、15項隔離測試通過；尚未取得使用者Cloud Shell的實際部署結果。** 工作區沒有該正式登入，不能把本機測試或程式準備冒稱部署完成。固定應用7209a85730d6d42b1c067e8f6f9fd9700f9b5d38；工具／證據發布分支可以推送，不合併main。

## 工具如何執行核准範圍

`scripts/deploy-approved-b2-closed.py` 是獨立Python標準函式庫工具，project與八個函式名稱固定，沒有可擴大專案／region／selector的CLI參數。`--execute-approved-b2` 才送出單次部署；`--postcheck-only` 完全不部署。

1. 找到既有Node22及Firebase CLI14.18.0，不重裝全域、不裝工具到HOME，不清舊備份。若只剩Node26或版本不符就停止，回報再處理。
2. 從固定審核commit26b20f732c13f6a7791ed3783d741e93e4144868下載manifest，核對SHA256 789dc375c9cf7ecb98784759abab32ef4e10af3fa754ca5b8d9440b913ad4aee；新/tmp按固定應用7209a85準備來源，含generated game／identity helpers。逐檔核對後才繼續，沒有git pull main或覆寫B1目錄。
3. 在新/tmp安裝Functions依賴：npm ci --ignore-scripts、私人/tmp cache，使用Node22 PATH。需/tmp至少1GiB、證據目錄至少32MiB；不清理備份以硬湊空間。安裝後再核對manifest全部檔案，不能讓npm改source後直接部署。
4. 四個runtime參數為identity=true、farm=true、release-control=false、statistics=false；六個原程式旗標的false常數也保留。來源與SDK設定已在審核驗證。
5. 唯讀盤點整個project Functions。八支任一已存在（包含其他region）便停止，不能把新建授權當更新授權；B1四callable兩區必須ACTIVE，既有Firestore事件服務必須存在，八項必要API都已啟用。缺API時不自動enable。
6. 保存其他Functions metadata／Cloud Run IAM signature、project IAM signature及Hosting live release基準。不保存或列印原runtime未知secret明文。若project已有全域public run.invoker需先重審，不讓新事件服務繼承公開存取。
7. 證據目錄鎖防同目錄並發；HOME的`.nexus-b2-closed-attempt.json`以O_EXCL保留單次執行席位，跨新作業目錄也不能重送。journal先fsync，再送部署；不得刪journal來繞過。
8. 命令只有八個`functions:nexus-ops:gameOpsRefinement...` selector，project=homebasedb、standalone functions config、non-interactive。沒有--force或Hosting／Rules。Firebase CLI預期不需新增project IAM：既有Firestore事件服務已存在；部署後仍逐項比對IAM，任何差異不得當通過。

新標準Gen2／Eventarc基礎設施會依此次八支建立；不授權額外專案IAM擴權、別的API啟用或修改其他服務。工具不使用monkeypatch改Firebase CLI，也不自動建立cleanup policy；若CLI因cleanup等回exit非0仍先做後檢，不直接重送。

## 部署後自動後檢

- 八支僅asia-east1，ACTIVE／Node22／maxInstances3；FUNCTION_TARGET／entryPoint及runtime Compute身分符合預期，沒有未預期secret binding或HTTP signature。
- 四個runtime參數確實true/true/false/false；不是只靠source default推斷關閉。
- Firestore written事件、文件path pattern、default database、triggerRegion及retry policy正確；Eventarc trigger存在且conditions沒有錯誤。這是控制面驗證，不是實際事件投遞。
- 以實際GCS source generation讀回source ZIP、核對62個應用／package／generated檔案，以及六個程式旗標false。manifest的第63個functions檔為.env，可能不放進ZIP，改由live runtime參數驗證。記錄archive SHA256及generation，不將npm/node_modules或平台生成檔當作候選應用檔數。
- 新事件服務不得顯式公開給allUsers/allAuthenticatedUsers；原服務、project IAM與Hosting必須與基準相同。新增Functions集合恰好八支，不能有其他新增／刪除／修改。

完整結果私存`postcheck.json`，終端只輸出精簡摘要，避免長報告截斷。成功標準：`B2_CLOSED_DEPLOYMENT_VERIFIED`、verifiedFunctions=8、allFunctionsVerified=true、protectedServicesProjectIamHostingUnchanged=true、exactNewResourceScope=true、statisticsEnabled=false、cliExitCode=0。

來源及單函式核對會先checkpoint至`target-checks.json`；後續既有服務／IAM讀取失敗也保留已完成結果，globalPostcheckError明列，不假裝通過。npm安裝輸出私存`npm-ci.log`，不要把私人完整log或metadata一併提交公開Git；終端摘要足以先判斷狀態。

若八支都核對成功但CLI回非0／未捕捉exit，標`B2_FUNCTIONS_VERIFIED_CLI_REVIEW_REQUIRED`，保留實際資源成功事實，另看CLI原因，不重新部署。部分／不明則`POSTCHECK_REQUIRED_NO_RESUBMIT`。不因後檢失敗自動rollback、刪trigger或改IAM。

## Cloud Shell操作與證據

交付訊息提供固定工具commit的下載及執行命令。大型source／npm cache放新/tmp，小型證據放新HOME私人目錄，避免Cloud Shell重啟遺失attempt。舊B1目錄、私人Auth備份、準備好的B3網站目錄保持原樣。

執行後請貼終端最後的精簡摘要。若中斷／結果未明，保留原evidence-dir；**不要換新目錄重跑deploy，不刪HOME單次席位檔**。可使用原下載工具做唯讀後檢：

```bash
python3 /原作業目錄/deploy.py \
  --evidence-dir /原作業目錄/result \
  --postcheck-only
```

此模式不需要/tmp來源／npm依賴，也不讀玩家文件或發出部署；如果部署程序還在持有鎖，回報OPERATION_IN_PROGRESS，不能開第二個部署。Cloud Shell restart後也應用同一證據目錄查回。任何在source準備階段就停止且尚未attempt的情況先回報，不能盲目猜權限或加角色。

## 測試與限制

[15項工具測試](evidence/b2-authorized-2026-11-29/launcher-tests.log)涵蓋固定manifest、63檔來源重建、破損hash阻擋、不覆寫舊目錄、八個精確selectors／無force、runtime與事件設定檢查、實際ZIP比對62檔、ZIP traversal拒絕、IAM policy排序穩定、禁止非核准cloud POST／外部主機、同目錄及跨目錄重送防護、成功八支＋ZIP重用、CLI非0時不重送，以及其他服務漂移時即使八支正確仍不得通過。

測試是本機fixture／合成metadata與ZIP，不是正式部署或真正Eventarc投遞。應用runtime沒有變動；既有742單元／66真實Firestore來源proof仍符合。正式新事件投遞／通知送達仍未驗證；統計停用仍可能產生呼叫費。本步不啟用收集、不補算略過事件，也不自動開始B3。
