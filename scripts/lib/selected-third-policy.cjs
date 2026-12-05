/** Exact user-selected third migration. Permits are private to this process. */
const D=require('../../game-admin/functions/domain.cjs'),W=require('../../game-admin/functions/weapon-repository.cjs'),
 M=require('../../game-admin/functions/migrations/weapon-instances.cjs'),Shape=require('../prepare-rebased-second-batch.cjs');
const CANDIDATE='6bf523c0051013fb59935868de52f2e58338683e07848e1f03f2a8c67792ac8f';
const SELECTION='cc7dac0ad5a8e3897999b752690c2847535a6bffe6a4a0b5975b1a420620bdad';
const SECOND_PLAN='173fe47cab3a1277463f6a85da5121d71fa502eea1ef8aadb7018a4f8a713cc8';
const SECOND_BATCH='aaf88d3107f3f4c7e0b078ad3bb7f84ba7be5e42143861d8e1f88178380c54a0';
const SECOND_SOURCE='36226cd0f03b6f55f51b2b00fbc5efe9ef34f57e80f099b726112b969f5336e0';
const SECOND_ENTRY='a7a950e55ab6e3c987500e7980f90cfcd7247117c11e31fbdf3c45ace9587f51';
const FIRST_PLAN='32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd';
const FIRST_BATCH='772de6c8293158a895e15d8a22f3a16ab22d20256fc0c409e761a2a910ba3882';
const TARGETS=Object.freeze([
 'e062beb1b54f8718f5138a9614e5ec64ab85115d4060371247f9d0bf51798df3',
 '8e6a192130890763a31ecb54d35dcde3d53c1964910f6a52a2c70d57f45a5927',
 'abeb47817a7e7f8cdc7182fa5d9a917bf79aa04a2a5ee92dbafe28e2bf9e09fe',
 '9f1c3af98d01072d373dbdab2b775025f8ab65e7805194ffefd141a57fed0980',
 '86c0af2d72c5e0a0306c51ddd5e7776227de601cbf3f51057a7fb8155ab18c70'
]);
const SKIPPED=Object.freeze(['36a9588dd0e1d9d970c80af6728e08ad2c1cc179dcb2d66c09169c782121ea3b','267403162c8b4196ec52146a33b455dbbabe8c43cd2b2dff9eaee9ed7dbc4ab9']);
const REQUESTED=Object.freeze(['cindy','duncan','ethan','nelson'].map(accountId=>({groupId:'wJOpq0uAnXvO4ezZ1IK9',accountId}))
 .concat(['Nick','mama','papa'].map(accountId=>({groupId:'SJxQm2XqOt7pl366Igcg',accountId}))));
const OPENING_SCOPES=Object.freeze([SKIPPED[0],TARGETS[0],TARGETS[1],TARGETS[2],SKIPPED[1],TARGETS[3],TARGETS[4]]);
const permits=new WeakMap(),hex=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
function attemptId(batchHash){if(!hex(batchHash))throw Error('VALID_BATCH_HASH_REQUIRED');return D.requestId('third-v1-'+batchHash);}
function environment(env){if(env.FIRESTORE_EMULATOR_HOST||env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_REJECTS_EMULATOR');
 for(const key of ['GCLOUD_PROJECT','GOOGLE_CLOUD_PROJECT'])if(env[key]&&env[key]!=='homebasedb')throw Error('ENV_PROJECT_MISMATCH');
 if(env.FIRESTORE_DATABASE_ID&&env.FIRESTORE_DATABASE_ID!=='(default)')throw Error('ENV_DATABASE_MISMATCH');}
function candidate(raw){
 const p=raw.plan;if(raw.planHash!==CANDIDATE||D.fingerprint(p)!==CANDIDATE||p.kind!=='user-selected-third-cohort-readonly'||
  p.requestedSelectionHash!==SELECTION||D.fingerprint(p.requestedSelection)!==SELECTION||D.fingerprint(p.requestedSelection)!==D.fingerprint(REQUESTED)||
  p.project!=='homebasedb'||p.database!=='(default)'||p.writeExecutorPrepared!==false||p.migrationAuthorized!==false||p.admissionAuthorized!==false||
  D.fingerprint(p.migrationFarms.map(r=>r.scopeHash))!==D.fingerprint(TARGETS)||
  D.fingerprint(p.alreadyMigratedVerifiedScopes)!==D.fingerprint(SKIPPED)||
  D.fingerprint(p.requestedOpeningScopes.map(a=>({groupId:a.groupId,accountId:a.accountId})))!==D.fingerprint(REQUESTED)||
  D.fingerprint(p.requestedOpeningScopes.map(W.scope))!==D.fingerprint(OPENING_SCOPES))throw Error('EXACT_SEVEN_FARM_CANDIDATE_REQUIRED');
 for(const r of p.migrationFarms){const i=M.inspect({...r.expectedCounts,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow});
  if(r.issues.length||W.scope(r.actor)!==r.scopeHash||W.farmPath(r.actor)!==r.farmPath||!i.valid||i.fingerprint!==r.sourceFingerprint||
   i.total!==r.expectedPaidWeapons||i.allocationCount!==r.expectedAllocationCount)throw Error('CANDIDATE_WEAPONS_OR_SCOPE_CHANGED');}
 return p;
}
function validate(d){Shape.validateDesign(d);const p=d.plan;
 if(p.project!=='homebasedb'||p.database!=='(default)'||p.batchNumber!==3||d.batch.batchNumber!==3||p.candidateHash!==CANDIDATE||p.requestedSelectionHash!==SELECTION||
  p.previousPlanHash!==SECOND_PLAN||p.previousBatchPlanHash!==SECOND_BATCH||p.priorReceipts?.length!==2||
  p.priorReceipts[0].planHash!==FIRST_PLAN||p.priorReceipts[0].batchPlanHash!==FIRST_BATCH||
  p.priorReceipts[1].planHash!==SECOND_PLAN||p.priorReceipts[1].batchPlanHash!==SECOND_BATCH||
  p.previousBatchReceiptHash!==p.priorReceipts[1].receiptHash||p.priorReceipts.some(r=>!hex(r.receiptHash))||
  !Number.isSafeInteger(p.createdAt)||p.expiresAt!==p.createdAt+86400000||
  D.fingerprint(p.farms.map(r=>r.scopeHash))!==D.fingerprint(TARGETS)||
  D.fingerprint(p.skippedMigratedScopes)!==D.fingerprint(SKIPPED)||
  D.fingerprint(p.requestedOpeningScopes.map(a=>({groupId:a.groupId,accountId:a.accountId})))!==D.fingerprint(REQUESTED)||
  D.fingerprint(p.requestedOpeningScopes.map(W.scope))!==D.fingerprint(OPENING_SCOPES))throw Error('EXACT_SELECTED_THIRD_DESIGN_REQUIRED');
 for(let n=0;n<5;n++){const r=p.farms[n],i=M.inspect({...r.expectedCounts,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow});
  if(W.scope(r.actor)!==r.scopeHash||W.farmPath(r.actor)!==r.farmPath||!i.valid||i.fingerprint!==r.sourceFingerprint||i.total!==r.expectedPaidWeapons||i.allocationCount!==r.expectedAllocationCount||
   D.fingerprint(d.batch.farms[n])!==D.fingerprint({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation}))throw Error('FIVE_MIGRATION_SCOPES_CHANGED');
  D.requestId(r.generation);}
 return d;
}
function approval(env,hash,operation){const resume=operation==='resume',key=resume?'NEXUS_SELECTED_THIRD_RESUME_APPROVAL':'NEXUS_SELECTED_THIRD_MIGRATION_APPROVAL',
 prefix=resume?'APPROVE_SELECTED_THIRD_RESUME:':'APPROVE_SELECTED_THIRD_MIGRATION:';
 if(env[key]!==prefix+hash)throw Error('SEPARATE_EXACT_THIRD_APPROVAL_REQUIRED');}
function admit({binding,entryBindingHash,design,live,operation,env=process.env,now=Date.now()}){
 environment(env);validate(design);approval(env,entryBindingHash,operation);D.requestId(binding.attemptId);
 if(!['migrate','resume'].includes(operation)||D.fingerprint(binding)!==entryBindingHash||binding.mode!=='SELECTED_THIRD_FINAL_ENTRY'||
  binding.planHash!==design.planHash||binding.batchPlanHash!==design.batch.batchPlanHash||binding.attemptId!==attemptId(design.batch.batchPlanHash)||
  binding.farmCount!==5||binding.candidateHash!==CANDIDATE||binding.requestedSelectionHash!==SELECTION||
  binding.previousBatchReceiptHash!==design.plan.previousBatchReceiptHash||binding.priorReceiptsHash!==D.fingerprint(design.plan.priorReceipts)||
  binding.runtimeHash!==design.plan.runtimeHash||binding.operatorPrincipalSha256!==design.plan.operatorPrincipalSha256||
  binding.sourceManifestHash!==D.fingerprint(design.plan.sourceHashes)||live?.runtimeHash!==binding.runtimeHash||
  live.operatorPrincipalSha256!==binding.operatorPrincipalSha256||!live.permissionsVerified||!live.bucketPrivate||!live.backupsVerified||!live.priorAssetsVerified||
  !binding.offMachineVerified||!/^\d+$/.test(binding.snapshotGeneration||'')||
  ['operationSpecHash','sourceManifestHash','preflightHash','snapshotArchiveSha256','snapshotProofHash'].some(k=>!hex(binding[k]))||
  !Number.isSafeInteger(binding.snapshotExpiresAt)||binding.snapshotExpiresAt>design.plan.expiresAt||binding.snapshotExpiresAt>now+900000||
  now>=binding.snapshotExpiresAt||now>=design.plan.expiresAt||
  D.fingerprint(binding.scopes)!==D.fingerprint(design.plan.farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,sourceFingerprint:r.sourceFingerprint}))))throw Error('COMPLETE_FRESH_THIRD_ENTRY_REQUIRED');
 const permit=Object.freeze({entryBindingHash});permits.set(permit,{...structuredClone(binding),planExpiresAt:design.plan.expiresAt});return permit;
}
function check(permit,{design,batchNumber,project,db,operation='migrate',attemptId:attempt,now=Date.now(),env=process.env}){
 environment(env);validate(design);const p=permits.get(permit);
 if(!p||operation!=='migrate'||batchNumber!==3||project!=='homebasedb'||db.projectId!==project||db.databaseId!=='(default)'||
  design.planHash!==p.planHash||design.batch.batchPlanHash!==p.batchPlanHash||attempt&&attempt!==p.attemptId||
  now>=p.snapshotExpiresAt||now>=p.planExpiresAt||design.plan.previousBatchReceiptHash!==p.previousBatchReceiptHash)throw Error('TRUSTED_THIRD_PERMIT_REQUIRED');return p;
}
module.exports={CANDIDATE,SELECTION,SECOND_PLAN,SECOND_BATCH,SECOND_SOURCE,SECOND_ENTRY,FIRST_PLAN,FIRST_BATCH,TARGETS,SKIPPED,REQUESTED,OPENING_SCOPES,
 attemptId,environment,candidate,validate,approval,admit,check};
