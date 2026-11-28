# 隔離還原：服務代理與桶讀取權限（準備版）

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

  gcloud storage buckets get-iam-policy "$NEXUS_BACKUP_BUCKET"     --billing-project=homebasedb --flatten='bindings[].members'     --filter="bindings.members=$NEXUS_IMPORT_AGENT"     --format='json(bindings.role,bindings.members,bindings.condition)'
)
```

這些操作為add既有policy的兩項binding，不使用set-iam-policy整份覆蓋、不調整其他成員。--format=none避免把完整桶policy／其他人員資料輸出對話；最後只回傳此代理綁定。任一操作失敗停止，不自動授更大角色或啟用服務；如果第一項已完成第二項失敗，只核對未完成的部分，不刪除重建桶。

## IAM完成後仍需確認的還原前置

核對目標固定gugu-rf-restore-476832900272／300594870235，資料庫Native／asia-east1／default，目前應為專用空庫；尚未取得空庫的獨立查詢證據。匯入前以隔離庫listCollectionIds等受控查詢核對無既存業務資料，且沒有業務Functions／外發服務，不靠database存在就標空庫。

再另行核准單次import，只以已成功export的固定prefix匯入隔離專案。不得匯回homebasedb、不重export、不部署。import完成後以實際工作量與143,239份匯出文件作核對並做資產驗證；差異先查原因，不修改正式資產或補造帳本。計費包括約143,239筆import寫入與隔離核對讀取、儲存，依實際usage為準。

演練完成與留存窗口結束後，另核准撤除這兩個binding；本版不自動撤除，以免中斷import／驗證，也不刪備份或專案。

以上命令已做bash語法檢查，尚未執行IAM／import；此文件不是正式作業成功證據。
