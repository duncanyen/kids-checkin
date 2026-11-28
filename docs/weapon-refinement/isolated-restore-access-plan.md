# 隔離還原：服務代理與桶讀取權限（準備版）

> 最新：隔離import已SUCCESSFUL，143,239文件與export相符；3筆重送作業均CANCELLED，回傳清單無活動import。下一步為[有界隔離資產基準](isolated-restore-validation.md)，不能把作業完成等同資產全部對帳或部署GO。

日期：2026-11-29（台灣）。正式export已SUCCESSFUL、overall_export_metadata物件已由使用者ls確認；隔離專案300594870235的Firestore服務代理在專案IAM綁定roles/firestore.serviceAgent亦已確認。[證據](evidence/production-readonly-2026-11-29/restore-agent-binding-verified.json)。

先前iam.serviceAccounts.get拒絕不再作為讀取帳號詳細資料的必要前置；不授Owner／Service Account Admin／Token Creator、不改服務帳號角色，不推論disabled狀態已獨立讀取。從既有專案binding已可核對預期服務代理；後續實際import如回報其他錯誤，先查具體錯誤再決定處理。

## 待核准的最小桶層讀取

只針對Firestore專用桶homebasedb-refinement-backup-476832900272，給隔離Firestore代理：

- roles/storage.objectViewer：讀取與列出匯出物件。
- roles/storage.legacyBucketReader：讀取bucket metadata及listing。此為Google預設桶角色；不是開啟legacy ACL。桶的uniform access與publicAccessPrevention保持原狀。

不授物件寫入／刪除，不在homebasedb專案層授角色，不取得來源Firestore權限。此桶專門存Firestore export，未混放Auth hash或照片，避免擴大讀取面。日後若更改桶用途，需重新審查。這兩個bucket IAM binding是正式配置寫入，與先前metadata唯讀／單次export授權分開，尚未執行。

```bash
# 僅在核准上述兩個桶層binding後執行；不包含import。
(
  set -euo pipefail
  NEXUS_BACKUP_BUCKET=gs://homebasedb-refinement-backup-476832900272
  NEXUS_IMPORT_AGENT=serviceAccount:service-300594870235@gcp-sa-firestore.iam.gserviceaccount.com

  gcloud storage buckets add-iam-policy-binding "$NEXUS_BACKUP_BUCKET"     --member="$NEXUS_IMPORT_AGENT" --role=roles/storage.objectViewer     --billing-project=homebasedb --format=none

  gcloud storage buckets add-iam-policy-binding "$NEXUS_BACKUP_BUCKET"     --member="$NEXUS_IMPORT_AGENT" --role=roles/storage.legacyBucketReader     --billing-project=homebasedb --format=none

  gcloud storage buckets get-iam-policy "$NEXUS_BACKUP_BUCKET" --billing-project=homebasedb --format=json | python3 -c '
import json,sys
p=json.load(sys.stdin)
m="serviceAccount:service-300594870235@gcp-sa-firestore.iam.gserviceaccount.com"
print(json.dumps([{"role":b.get("role"),"member":m,"condition":b.get("condition")} for b in p.get("bindings",[]) if m in b.get("members",[])],ensure_ascii=False,indent=2))
'
)
```

這些操作為add既有policy的兩項binding，不使用set-iam-policy整份覆蓋、不調整其他成員。--format=none避免把完整桶policy／其他人員資料輸出對話；最後只回傳此代理綁定。任一操作失敗停止，不自動授更大角色或啟用服務；如果第一項已完成第二項失敗，只核對未完成的部分，不刪除重建桶。

## IAM完成後仍需確認的還原前置

核對目標固定gugu-rf-restore-476832900272／300594870235，資料庫Native／asia-east1／default，目前應為專用空庫；尚未取得空庫的獨立查詢證據。匯入前以隔離庫listCollectionIds等受控查詢核對無既存業務資料，且沒有業務Functions／外發服務，不靠database存在就標空庫。

再另行核准單次import，只以已成功export的固定prefix匯入隔離專案。不得匯回homebasedb、不重export、不部署。import完成後以實際工作量與143,239份匯出文件作核對並做資產驗證；差異先查原因，不修改正式資產或補造帳本。計費包括約143,239筆import寫入與隔離核對讀取、儲存，依實際usage為準。

演練完成與留存窗口結束後，另核准撤除這兩個binding；本版不自動撤除，以免中斷import／驗證，也不刪備份或專案。

以上命令已做bash語法檢查，尚未執行IAM／import；此文件不是正式作業成功證據。

## 已執行結果：兩個桶層binding已確認

使用者已執行兩個add-iam-policy-binding並以修正後的metadata查詢回傳目標代理確有roles/storage.objectViewer與roles/storage.legacyBucketReader，condition均null。[證據](evidence/production-readonly-2026-11-29/restore-bucket-access-confirmed.json)。這是有授權的桶IAM寫入，不應再描述為整階段沒有IAM異動；沒有因此授予來源project層角色。

原gcloud storage buckets get-iam-policy不支援--filter，已修正文件為取得policy後在本機Python只輸出目標member。原錯誤發生於最後驗證，不重送已完成的binding或增加其他角色。

下一步以固定隔離database GET核對Native／asia-east1，並用documents:listCollectionIds（POST唯讀列集合，pageSize=1）確認此次未見既存根集合及後續pageToken。不讀來源玩家資料、不匯入、不改IAM。檢查不是鎖：核對後須避免其他程式同時寫入隔離庫，import前若目標／用途改變必須重新核對。實際空庫查詢結果尚待取得，不因database建立或IAM完成自動補PASS。
