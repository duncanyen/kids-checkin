# 已核准：單一營運帳號權限及新Hosting準備目錄

> 完成更新：使用者已回傳APPLIED_AND_READBACK_VERIFIED、otherClaimsPreserved／legacyAccessPreserved／localTargetBound均true，並確認原有營運功能正常。[實際結果與人工驗收](evidence/b2-b3-approval-2026-11-29/admin-completion-and-user-acceptance.json)。本次Auth與本機target任務已完成，不要重跑；下方「待Cloud Shell」保留為準備階段歷史。後續只有分開的[B2](b2-observers-deployment-review.md)／[B3](b3-admin-hosting-deployment-review.md)審核，未授權部署或開功能。

2026-11-29（台灣）。使用者已明確授權指定UID補上read/edit/publish/risk、保留其他claims與原有營運能力，並在新準備目錄建立本機Hosting綁定。資源限定homebasedb、UID SHA256=`aa59c361b9db39ad6a3ba5f5858eadac457d01e5fabaec5b69854e320293c062`；原UID不寫入公開Git。

**狀態：工具已準備並通過15項隔離測試；正式Auth變更尚未由本工作區執行。** 本工作區沒有使用者Cloud Shell憑證，實際完成須以Cloud Shell工具讀回結果為準。這項已核准操作不再要求重複授權；也不是B2/B3部署或精煉啟用的授權。

## 工具與範圍

`scripts/apply-approved-refinement-admin.py` 為單檔Python標準函式庫工具，不需npm、Firebase CLI、私鑰或新登入。只能處理該UID與homebasedb；其他UID在任何網路操作前被拒絕，不能經參數變更專案。使用既有gcloud登入取得Token，不記錄或列印Token。

先在新私人作業目錄下載固定候選7209a85730d6d42b1c067e8f6f9fd9700f9b5d38的10個網站檔及Hosting設定，逐檔驗證內建SHA256。Github下載不帶OAuth。新`hosting-prep/firebase.json`只保留原hosting區塊；`.firebaserc`在同一有效目錄，target只對應homebasedb。不含Functions、Rules或環境變數，沒有deploy指令、沒有改舊目錄。不需要再下載整個116MB repository或重裝Node。

接著只查指定Auth帳號：必須未停用、已有role=admin；不升級member為admin。備份原custom claims至0600私人檔，保留所有非目標欄位，將四項權限合併至原陣列、不清除原有其他權限項目。異常陣列格式或超過1000 UTF-8 bytes便停止。

保留原legacy能力：新增陣列前原本可用其他營運模組者，必要時設`opsLegacyAccess=true`維持原能力；原本已受限制者不順便解除限制。role與其他claims不變。此條件對應service.cjs既有細分帳號隔離，避免只增加陣列導致舊營運功能被鎖住。

最後再查一次claims核對未變；有異動便停止。只送一筆accounts:update，body只含localId與customAttributes；不修改密碼、email、disabled、token有效期或其他帳號欄位。Firebase Auth沒有此操作的CAS／transaction，因此兩次查詢間的偵測不能消除最後查詢到更新間的競態；請勿同時使用其他claims設定工具修改該帳號。這不是可宣稱跨管理員原子合併的API。

## 單次執行、備份與結果未明

寫入前將attempt journal fsync保存，再送Auth請求。成功後重新查詢並比較**整份預計claims**；不能只看到四個布林就當其他欄位保存成功。summary只顯示hash／狀態、是否讀回及目錄，不顯示完整claims。

- `APPLIED_AND_READBACK_VERIFIED`：已確認合併結果。
- `ALREADY_MATCHED_NO_WRITE`：已符合，沒有重送更新。
- `RESULT_UNCONFIRMED_NO_RESEND`：結果未明，不重送、不自動回復。
- 相同作業目錄已存在attempt時，再執行只查原計畫結果，不再發送更新；以同一UID的相同claims再次新建作業也不會重複增加權限。

若程序中斷或結果未明，保留原目錄，貼回summary／錯誤，不要換新目錄盲目重送。需要查回時可對原output重新執行同一工具／UID，工具自動進入readback-only。不要刪除attempt journal或修改通過旗標。

私人`claims-before.private.json`、`claims-planned.private.json`只存於使用者作業目錄，不可貼到聊天或提交Git。任何未來撤回須另取授權並比對當時最新claims，不可直接整份回灌舊備份蓋掉後續權限變動。本工具沒有自動撤回入口。

Hosting檔案只準備在私人新目錄，沒有改live release；回復版本a1c8db8ea7bb3871不受本次操作影響。不需要還原玩家Firestore或再次匯出。原B1來源及資料備份保留。

## 隔離驗證與後續

15項測試涵蓋單一UID限定、保留自訂claims、原legacy開放／限制、權限陣列合併、非法值／大小上限、一次更新與讀回、重送／已符合不寫、逾時後成功／未明、讀取期間異動、已停用／不再admin、dry-run、新目錄候選檔案hash及無Functions、錯誤素材停止，以及禁止密碼／刪除／列舉其他帳號。使用FakeAuth及本機檔案，不是正式Auth或真實Auth Emulator結果。

命令：`PYTHONDONTWRITEBYTECODE=1 python3 tests/approved-refinement-admin-tests.py`。結果見[evidence](evidence/approved-admin-2026-11-29/tool-tests.log)。玩家／後端應用檔沒有變動，既有66項真實Firestore測試來源proof仍符合；沒有為新工具重跑或冒稱新的正式交易驗收。

Cloud Shell執行指令由交付訊息提供固定工具commit；output建議置於HOME新私人目錄，備份只有小檔案、網站約數百KB，不需清除既有回復檔。使用`--apply`執行已核准範圍；未加時只準備本機目錄及權限預覽，不寫Auth。不得把dry-run輸出改旗標當作正式完成。

完成後請只回傳summary。再由使用者重新登入營運中心刷新token，檢查既有管理功能；這不需要變更玩家功能開關。B2/B3部署與正式通知仍須另外核准，不能因帳號已具risk權限自行發布設定。
