/** Unforgeable per-process permit for this exact new second-batch plan. */
const D=require('../../game-admin/functions/domain.cjs');
const PLAN='526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e',BATCH='9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a',permits=new WeakMap();
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
function environment(env){if(env.FIRESTORE_EMULATOR_HOST||env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_REJECTS_EMULATOR');for(const k of ['GOOGLE_CLOUD_PROJECT','GCLOUD_PROJECT'])if(env[k]&&env[k]!=='homebasedb')throw Error('ENV_PROJECT_MISMATCH');if(env.FIRESTORE_DATABASE_ID&&env.FIRESTORE_DATABASE_ID!=='(default)')throw Error('ENV_DATABASE_MISMATCH');}
function admit({binding,entryBindingHash,operation,live,env=process.env,now=Date.now()}){
 environment(env);if(!['migrate','resume'].includes(operation))throw Error('OPERATION_NOT_AUTHORIZED');
 if(D.fingerprint(binding)!==entryBindingHash||binding.mode!=='REBASED_SECOND_BATCH_FINAL_WRITE_ENTRY'||binding.planHash!==PLAN||binding.batchPlanHash!==BATCH||binding.project!=='homebasedb'||binding.database!=='(default)'||binding.batchNumber!==2||binding.farmCount!==5||binding.attemptId!=='rebased-second-'+BATCH)throw Error('EXACT_REBASED_ENTRY_REQUIRED');
 if(['sourceManifestHash','operationSpecHash','baseOperationHash','preflightHash','snapshotProofHash','snapshotArchiveSha256','previousBatchReceiptHash','runtimeHash'].some(k=>!hex(binding[k]))||!hex(binding.operator?.adcPrincipalSha256)||binding.operator.adcPrincipalSha256!==binding.operator.gcloudPrincipalSha256||!/^\d+$/.test(binding.snapshotGeneration||'')||binding.offMachineNewPlanVerified!==true)throw Error('COMPLETE_BOUND_EVIDENCE_REQUIRED');
 if(!Array.isArray(binding.snapshotHashes)||binding.snapshotHashes.length!==5||new Set(binding.snapshotHashes.map(r=>r.scopeHash)).size!==5||binding.snapshotHashes.some(r=>['scopeHash','farmPlanHash','sourceFingerprint','snapshotSha256','fileSha256'].some(k=>!hex(r[k]))))throw Error('EXACT_FIVE_SNAPSHOT_BINDINGS_REQUIRED');
 if(!Number.isSafeInteger(binding.planExpiresAt)||!Number.isSafeInteger(binding.snapshotExpiresAt)||now>=binding.planExpiresAt||now>=binding.snapshotExpiresAt)throw Error('FRESH_SNAPSHOT_AND_PLAN_REQUIRED');
 const key=operation==='resume'?'NEXUS_REBASED_BATCH_RESUME_APPROVAL':'NEXUS_REBASED_BATCH_MIGRATION_APPROVAL',prefix=operation==='resume'?'APPROVE_REBASED_SECOND_BATCH_RESUME:':'APPROVE_REBASED_SECOND_BATCH_MIGRATION:';
 if(env[key]!==prefix+entryBindingHash)throw Error('EXPLICIT_SEPARATE_ENTRY_APPROVAL_REQUIRED');
 if(live?.permissionsVerified!==true||live.bucketPrivate!==true||live.backupsVerified!==true||live.freshSnapshotVerified!==true||live.previousBatchAssetsVerified!==true||live.previousBatchReceiptHash!==binding.previousBatchReceiptHash||live.runtimeHash!==binding.runtimeHash||live.adcPrincipalSha256!==binding.operator.adcPrincipalSha256||live.gcloudPrincipalSha256!==binding.operator.gcloudPrincipalSha256)throw Error('CURRENT_LIVE_EVIDENCE_NOT_VERIFIED');
 const permit=Object.freeze({entryBindingHash});permits.set(permit,{...structuredClone(binding),entryBindingHash});return permit;
}
function check(permit,{design,batchNumber,project,db,operation='migrate',attemptId,now=Date.now(),env=process.env}){
 environment(env);const p=permits.get(permit);
 if(!p||project!=='homebasedb'||db.projectId!=='homebasedb'||db.databaseId!=='(default)'||batchNumber!==2||design.planHash!==PLAN||design.batch?.batchPlanHash!==BATCH||operation!=='migrate'||attemptId&&attemptId!==p.attemptId||now>=p.planExpiresAt||now>=p.snapshotExpiresAt||design.plan.previousBatchReceiptHash!==p.previousBatchReceiptHash)throw Error('TRUSTED_FRESH_REBASED_PERMIT_REQUIRED');
 const rows=design.plan.farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,sourceFingerprint:r.sourceFingerprint}));
 if(D.fingerprint(rows)!==D.fingerprint(p.snapshotHashes.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,sourceFingerprint:r.sourceFingerprint}))))throw Error('PRODUCTION_FIVE_SCOPES_CHANGED');
 return{entryBindingHash:p.entryBindingHash,expiresAt:Math.min(p.snapshotExpiresAt,p.planExpiresAt),previousBatchReceiptHash:p.previousBatchReceiptHash};
}
module.exports={PLAN,BATCH,environment,admit,check};
