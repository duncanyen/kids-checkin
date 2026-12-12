/** Atomic receipt/intent fences: never replay an economic action or delete an unknown request. */
const RECOVERY_PATCHES=[
  {
    "before": " const p=request.data||{};if(Object.keys(p)",
    "after": " const p=request.data||{};D.enumValue(p.action,['getFarmTransactionResult','resolveFarmTransaction']);if(Object.keys(p)"
  },
  {
    "before": " if(row){if(refined?row.ownerId",
    "after": " const rejected=()=>({serverNow:now(),result:{status:'rejected',transactionId:p.transactionId,originalAction:a,reason:'RECOVERY_CANCELLED'}}),error={code:'failed-precondition',message:'原交易已中止，未提交資產變更，請重新操作',reason:'RECOVERY_CANCELLED'};\n if(row){if(refined?row.ownerId"
  },
  {
    "before": "if(row.fingerprint!==fingerprint)D.fail('already-exists','原交易內容不符，請保留紀錄');return{serverNow:now()",
    "after": "if(row.fingerprint!==fingerprint)D.fail('already-exists','原交易內容不符，請保留紀錄');if(!refined&&row.recoveryRejected===true)return rejected();return{serverNow:now()"
  },
  {
    "before": "if(intent.ownerId!==W.scope(actor)||intent.fingerprint!==fingerprint)D.fail('permission-denied','原交易內容或歸屬不符');return{serverNow:now()",
    "after": "if(intent.ownerId!==W.scope(actor)||intent.fingerprint!==fingerprint)D.fail('permission-denied','原交易內容或歸屬不符');if(p.action==='resolveFarmTransaction'&&intent.status==='pending'){t.update(db.doc(R.intentPath(actor,p.transactionId)),{status:'rejected',error,resolvedAt:now()});return rejected();}return{serverNow:now()"
  },
  {
    "before": " return{serverNow:now(),result:{status:'unknown',transactionId:p.transactionId}};",
    "after": " if(p.action==='resolveFarmTransaction'){\n  if(refined)t.create(db.doc(R.intentPath(actor,p.transactionId)),{ownerId:W.scope(actor),fingerprint,status:'rejected',error,action:a,requestId:p.transactionId,createdAt:now(),resolvedAt:now()});\n  else t.create(db.doc(path),{uid:actor.uid,groupId:actor.groupId,accountId:actor.accountId,fingerprint,recoveryRejected:true,error,createdAt:now()});\n  return rejected();\n }\n return{serverNow:now(),result:{status:'unknown',transactionId:p.transactionId}};"
  }
];
const FARM_BEFORE="    const response={...receipt.data().response,serverNow:stamp,replayed:true};";
const FARM_AFTER="    if(receipt.data().recoveryRejected===true)D.fail('failed-precondition','原交易已中止，未提交資產變更，請重新操作');\n"+FARM_BEFORE;
const SERVICE_BEFORE="request.data?.action==='getFarmTransactionResult'?farmRecovery";
const SERVICE_AFTER="['getFarmTransactionResult','resolveFarmTransaction'].includes(request.data?.action)?farmRecovery";
function once(source,before,after){if(source.split(before).length!==2||source.includes(after))throw Error('RECEIPT_FINALIZATION_SOURCE_REVIEW_REQUIRED');return source.replace(before,after);}
function recovery(source){if(source.includes("resolveFarmTransaction"))throw Error('RECEIPT_FINALIZATION_ALREADY_PATCHED');for(const p of RECOVERY_PATCHES)source=once(source,p.before,p.after);return source;}
module.exports={RECOVERY_PATCHES,FARM_BEFORE,FARM_AFTER,SERVICE_BEFORE,SERVICE_AFTER,recovery,farm:source=>once(source,FARM_BEFORE,FARM_AFTER),service:source=>once(source,SERVICE_BEFORE,SERVICE_AFTER)};
