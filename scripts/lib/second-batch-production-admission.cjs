/** Local trusted-operator admission. No callable API or SDK side effects. */
const D=require('../../game-admin/functions/domain.cjs');
const permits=new WeakMap();
const PLAN='32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd',BATCH='b4e2b6d3ae632eedef8370ce6841790036515d2b64fe90d6109168056079b0b4';
function admit({binding,entryBindingHash,approval,live,operation,env=process.env,now=Date.now()}){
 if(D.fingerprint(binding)!==entryBindingHash||binding.planHash!==PLAN||binding.batchPlanHash!==BATCH||binding.batchNumber!==2||binding.farmCount!==5||binding.project!=='homebasedb'||binding.database!=='(default)'||binding.mode!=='SECOND_BATCH_WRITE_READY')throw Error('EXACT_SECOND_BATCH_ENTRY_BINDING_REQUIRED');
 const hex=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);if(['localBindingHash','sourceManifestHash','preflightHash','evidenceProofSha256','snapshotProofSha256','previousBatchReceiptHash','operationSpecHash'].some(k=>!hex(binding[k]))||!hex(binding.operator?.adcPrincipalSha256)||!hex(binding.operator?.gcloudPrincipalSha256)||binding.attemptId!=='second-'+BATCH||!Array.isArray(binding.snapshotHashes)||binding.snapshotHashes.length!==5||new Set(binding.snapshotHashes.map(r=>r.scopeHash)).size!==5||binding.snapshotHashes.some(r=>['scopeHash','farmPlanHash','sourceFingerprint','snapshotSha256','fileSha256'].some(k=>!hex(r[k]))))throw Error('COMPLETE_FIVE_SCOPE_EVIDENCE_REQUIRED');
 if(env.FIRESTORE_EMULATOR_HOST||env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_REJECTS_EMULATOR');
 for(const name of ['GOOGLE_CLOUD_PROJECT','GCLOUD_PROJECT'])if(env[name]&&env[name]!=='homebasedb')throw Error('ENV_PROJECT_MISMATCH');
 if(env.FIRESTORE_DATABASE_ID&&env.FIRESTORE_DATABASE_ID!=='(default)')throw Error('ENV_DATABASE_MISMATCH');
 if(!['migrate','resume'].includes(operation))throw Error('PRODUCTION_OPERATION_NOT_AUTHORIZED');
 const expected=(operation==='resume'?'APPROVE_SECOND_BATCH_RESUME:':'APPROVE_SECOND_BATCH_MIGRATION:')+entryBindingHash;
 if(env[operation==='resume'?'NEXUS_BATCH_RESUME_APPROVAL':'NEXUS_BATCH_MIGRATION_APPROVAL']!==expected||approval?.entryBindingHash!==entryBindingHash||approval.operation!==operation||approval.attemptId!==binding.attemptId||approval.explicitApproval!==expected)throw Error('EXPLICIT_ENTRY_BOUND_APPROVAL_REQUIRED');
 if(!Number.isSafeInteger(binding.planExpiresAt)||!Number.isSafeInteger(binding.snapshotExpiresAt)||now>=binding.snapshotExpiresAt||now>=binding.planExpiresAt||!Number.isSafeInteger(approval.expiresAt)||approval.expiresAt>Math.min(binding.snapshotExpiresAt,binding.planExpiresAt,now+3600000)||approval.expiresAt<=now)throw Error('FRESH_APPROVAL_AND_SNAPSHOTS_REQUIRED');
 if(live?.permissionsVerified!==true||live.adcPrincipalSha256!==binding.operator.adcPrincipalSha256||live.gcloudPrincipalSha256!==binding.operator.gcloudPrincipalSha256||live.runtimeHash!==binding.runtimeHash||live.backupsVerified!==true||live.bucketPrivate!==true||live.previousBatchReceiptHash!==binding.previousBatchReceiptHash||live.previousBatchAssetsVerified!==true)throw Error('CURRENT_OPERATOR_RUNTIME_OR_BACKUP_NOT_VERIFIED');
 const permit=Object.freeze({entryBindingHash});permits.set(permit,{entryBindingHash,planHash:PLAN,batchPlanHash:BATCH,attemptId:binding.attemptId,expiresAt:Math.min(approval.expiresAt,binding.snapshotExpiresAt,binding.planExpiresAt),previousBatchReceiptHash:binding.previousBatchReceiptHash,snapshotHashes:structuredClone(binding.snapshotHashes)});return permit;
}
function check(permit,{design,batchNumber,project,db,operation='migrate',attemptId,now=Date.now(),env=process.env}){
 const p=permits.get(permit);if(!p||project!=='homebasedb'||db.projectId!=='homebasedb'||db.databaseId!=='(default)'||batchNumber!==2||design.planHash!==p.planHash||design.batches.find(b=>b.batchNumber===2)?.batchPlanHash!==p.batchPlanHash)throw Error('TRUSTED_PRODUCTION_PERMIT_REQUIRED');
 const expected=design.batches.find(b=>b.batchNumber===2).farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash}));if(D.fingerprint(expected)!==D.fingerprint(p.snapshotHashes.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash}))))throw Error('PRODUCTION_SCOPE_HASHES_CHANGED');
 if(operation!=='migrate'||attemptId&&attemptId!==p.attemptId||now>=p.expiresAt||env.FIRESTORE_EMULATOR_HOST||env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_PERMIT_EXPIRED_OR_WRONG_OPERATION');return{entryBindingHash:p.entryBindingHash,expiresAt:p.expiresAt,previousBatchReceiptHash:p.previousBatchReceiptHash};
}
module.exports={admit,check,PLAN,BATCH};
