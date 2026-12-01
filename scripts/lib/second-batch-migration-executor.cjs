/** Shared scoped core; production transport requires an unforgeable entry-bound local permit. */
const path=require('node:path'),crypto=require('node:crypto');
const W=require('../../game-admin/functions/weapon-repository.cjs'),D=require('../../game-admin/functions/domain.cjs'),M=require('../../game-admin/functions/migrations/weapon-instances.cjs'),G=require('./single-farm-migration-guard.cjs'),Design=require('./farm-batch-design.cjs'),Release=require('../../game-admin/functions/refinement-release.cjs');
function createExecutor({db,design,batchNumber,project,env=process.env,now=Date.now,hook=async()=>{},productionPermit=null,productionReadOnly=false}){
 const Admission=require('./second-batch-production-admission.cjs'),production=productionPermit!==null;
 if(productionReadOnly){if(project!=='homebasedb'||db.projectId!=='homebasedb'||db.databaseId!=='(default)'||env.FIRESTORE_EMULATOR_HOST||env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('FIXED_PRODUCTION_READ_ONLY_DESTINATION_REQUIRED');const raw=db;db={projectId:raw.projectId,databaseId:raw.databaseId,doc:p=>raw.doc(p),collection:p=>raw.collection(p),runTransaction:fn=>raw.runTransaction(t=>fn({get:r=>t.get(r)}),{readOnly:true})};}
 else if(production)Admission.check(productionPermit,{design,batchNumber,project,db,now:now(),env});
 else if(!/^demo-[a-z0-9-]+$/.test(project||'')||! /^(127\.0\.0\.1|localhost):[0-9]+$/.test(env.FIRESTORE_EMULATOR_HOST||'')||(db.projectId&&db.projectId!==project))throw Error('PRODUCTION_TRANSPORT_NOT_OPEN');
 Design.verifyDesign(design,{D});const batch=design.batches.find(b=>b.batchNumber===batchNumber);if(!batch||batch.farms.length<1||batch.farms.length>5)throw Error('EXACT_REVIEWED_BATCH_REQUIRED');
 const rows=batch.farms.map(f=>{const r=design.plan.farms.find(r=>r.scopeHash===f.scopeHash);if(!r||r.farmPlanHash!==f.farmPlanHash||r.generation!==f.generation||r.scopeHash!==W.scope(r.actor)||r.farmPath!==W.farmPath(r.actor)||r.scopeHash===design.plan.originalFarmExcluded)throw Error('SCOPE_BINDING_MISMATCH');return r;});
 const claimRef=db.doc('ops_weapon_migration_batch_runs/'+batch.batchPlanHash),audit=[];
 const assertFresh=(operation='migrate')=>{if(productionReadOnly)throw Error('READ_ONLY_OPERATION_CANNOT_WRITE');if(production)Admission.check(productionPermit,{design,batchNumber,project,db,operation,now:now(),env});if(now()>=design.plan.expiresAt)throw Error('PLAN_EXPIRED');};
 async function release(t){const r=await Release.createReleaseControl({db}).current(t);if(r.version!==design.plan.requiredRelease.version||r.revision!==design.plan.requiredRelease.revision||D.fingerprint(r.config.flags)!==D.fingerprint(design.plan.requiredRelease.flags)||r.config.allowlist.length!==1||W.scope(r.config.allowlist[0])!==design.plan.originalFarmExcluded)throw Error('LIVE_ADMISSION_CHANGED');
 if(production){const p=Admission.check(productionPermit,{design,batchNumber,project,db,now:now(),env}),first=design.batches.find(b=>b.batchNumber===1),receipt=first?(await t.get(db.doc('ops_weapon_migration_batch_runs/'+first.batchPlanHash))).data():null;
 if(receipt?.status!=='complete'||receipt.mode!=='migrate'||receipt.planHash!==design.planHash||receipt.batchPlanHash!==first.batchPlanHash||D.fingerprint(receipt)!==p.previousBatchReceiptHash)throw Error('BOUND_FIRST_BATCH_RECEIPT_CHANGED');}
 }
 async function claim(attemptId,resume){D.requestId(attemptId);assertFresh();if(production)Admission.check(productionPermit,{design,batchNumber,project,db,attemptId,now:now(),env});const worker=crypto.randomUUID();return db.runTransaction(async t=>{await release(t);if(batchNumber>1){const previous=design.batches.find(b=>b.batchNumber===batchNumber-1),proof=previous?(await t.get(db.doc('ops_weapon_migration_batch_runs/'+previous.batchPlanHash))).data():null;if(proof?.status!=='complete'||proof.planHash!==design.planHash)throw Error('PREVIOUS_BATCH_NOT_VERIFIED');}const old=(await t.get(claimRef)).data();if(old){if(old.planHash!==design.planHash||old.attemptId!==attemptId)throw Error('BATCH_ALREADY_CLAIMED');if(old.status==='complete'&&!resume)return{complete:true,worker:null};if(!resume)throw Error('POSTCHECK_BEFORE_EXPLICIT_RESUME');if(!['running','review-required'].includes(old.status))throw Error('BATCH_REQUIRES_NEW_REVIEW');if(old.mode!=='migrate'||old.status==='complete'||old.status==='running'&&old.leaseUntil>now())throw Error('BATCH_LEASE_HELD_OR_COMPLETE');}
 else if(resume)throw Error('NO_ORIGINAL_ATTEMPT');
 const value={planHash:design.planHash,batchPlanHash:batch.batchPlanHash,attemptId,worker,mode:'migrate',status:'running',leaseUntil:now()+60000,updatedAt:now()};if(old)t.set(claimRef,value);else t.create(claimRef,value);return{worker,complete:false};});}
 async function updateClaim(worker,patch){if(patch.status!=='review-required')assertFresh();return db.runTransaction(async t=>{const current=(await t.get(claimRef)).data();if(current?.worker!==worker||current.status!=='running')throw Error('LEASE_OWNERSHIP_LOST');if(current.leaseUntil<=now()&&patch.status!=='review-required')throw Error('LEASE_EXPIRED');t.set(claimRef,{...current,...patch,leaseUntil:now()+60000,updatedAt:now()});});}
 function primitive(row,worker,{write=true,rollbackRef=null}={}){
 const adapted={scopes:[{actor:row.actor,generation:row.generation,fingerprint:row.sourceFingerprint,counts:row.expectedCounts}]};
 const safe=G.protectDatabase(db,{core:path.resolve(__dirname,'../..'),plan:adapted,writeAllowed:write,audit});
 async function authorize(t,actor,operation){
  if(W.scope(actor)!==row.scopeHash)throw Error('WRONG_OWNER');
  if(write){assertFresh(operation==='rollback'?'rollback':'migrate');await release(t);if(production){const identity=(await t.get(db.doc('ops_identity_state/global'))).data();if(identity?.ready!==true||identity?.farmReady!==true)throw Error('TRUSTED_BACKEND_NOT_READY');}const current=(await t.get(rollbackRef||claimRef)).data();if(current?.worker!==worker||current.status!=='running'||current.leaseUntil<=now())throw Error('LEASE_EXPIRED_OR_REVOKED');if(rollbackRef){const b=(await t.get(claimRef)).data();if(b?.status==='running')throw Error('MIGRATION_STILL_RUNNING');}}
  const [profile,group,farmSnap,header,journal,battle]=await Promise.all([t.get(db.doc('users/'+actor.uid)),t.get(db.doc('groups/'+actor.groupId)),t.get(db.doc(row.farmPath)),t.get(db.doc(W.ownerPath(actor))),t.get(db.doc('ops_refining_migrations/'+row.scopeHash)),t.get(db.doc('ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId)))]);
  if(profile.data()?.accountId!==actor.accountId||profile.data()?.role==='removed'||!group.data()?.members?.includes(actor.accountId))throw Error('CURRENT_MEMBERSHIP_CHANGED');
  const farm=farmSnap.data()?.farm,h=header.data(),j=journal.data(),inspection=M.inspect(farm);
  if(!inspection.valid)throw Error('INVALID_SOURCE');
  if(write&&battle.exists&&!battle.data().result?.outcome)throw Error('BATTLE_IN_PROGRESS');
  if(write&&W.signature(farm)!==row.sourceFingerprint)throw Error('SOURCE_FINGERPRINT_CHANGED');
  if(h&&(h.generation!==row.generation||j?.generation!==row.generation||j.fingerprint!==row.sourceFingerprint))throw Error('OTHER_GENERATION');
  if(write&&h?.status==='rolled-back')throw Error('ROLLED_BACK_GENERATION_CANNOT_RESTART');
  if(write&&(!h||operation==='rollback')){const allocations=(await t.get(db.collection(W.ownerPath(actor)+'/allocations').limit(1))).docs,states=(await t.get(db.collection(W.ownerPath(actor)+'/states').limit(1))).docs;if(!h&&(allocations.length||states.length||j||farm.weaponSchemaVersion===2||farm.weaponGeneration||farm.weaponMigrationState==='staging'))throw Error('LEGACY_HAS_RESIDUAL_STATE');if(operation==='rollback'&&(states.length||h.hasRefinementStates||h.revision!==0||h.combatInputProtocol===1))throw Error('FORWARD_REPAIR_REQUIRED');}
 }
 return M.createWeaponMigration({db:safe,now,authorize});
 }
 async function inspectRow(row){
 return db.runTransaction(async t=>{const farm=(await t.get(db.doc(row.farmPath))).data()?.farm,h=(await t.get(db.doc(W.ownerPath(row.actor)))).data(),j=(await t.get(db.doc('ops_refining_migrations/'+row.scopeHash))).data(),battle=(await t.get(db.doc('ops_farm_active/'+D.hash(row.actor.uid+':'+row.actor.groupId)))).data();
 const allocations=(await t.get(db.collection(W.ownerPath(row.actor)+'/allocations').limit(10001))).docs,states=(await t.get(db.collection(W.ownerPath(row.actor)+'/states').limit(1))).docs;
 if(allocations.length>10000)throw Error('ALLOCATION_LIMIT');
 const profile=(await t.get(db.doc('users/'+row.actor.uid))).data(),group=(await t.get(db.doc('groups/'+row.actor.groupId))).data();if(profile?.accountId!==row.actor.accountId||profile?.role==='removed'||!group?.members?.includes(row.actor.accountId))throw Error('CURRENT_MEMBERSHIP_CHANGED');if(states.length)throw Error('INSTANCE_STATE_REQUIRES_REVIEW');
 const inspection=M.inspect(farm);if(!inspection.valid||inspection.fingerprint!==row.sourceFingerprint)throw Error('SOURCE_OR_LATER_OPERATIONS_CHANGED');
 if(!h){if(j||allocations.length||states.length||farm.weaponSchemaVersion===2||farm.weaponGeneration||farm.weaponMigrationState==='staging')throw Error('LEGACY_RESIDUALS');return{scopeHash:row.scopeHash,status:'legacy',valid:true,rollbackEligible:false};}
 if(h.ownerId!==row.scopeHash||h.profileId!==row.actor.uid||h.groupId!==row.actor.groupId||h.accountId!==row.actor.accountId||h.generation!==row.generation||j?.generation!==row.generation||j?.fingerprint!==row.sourceFingerprint||h.revision!==0||D.fingerprint(h.counts)!==D.fingerprint(row.expectedCounts)||D.fingerprint(j.counts)!==D.fingerprint(row.expectedCounts))throw Error('HEADER_OR_JOURNAL_MISMATCH');
 const expected=[];for(const id of W.WEAPON_IDS)expected.push(...W.allocations(row.actor,h,'migration',id,row.expectedCounts[id],h.createdAt));
 const completed=j.completed;if(!Number.isSafeInteger(completed)||completed<0||completed>expected.length||j.allocationCount!==expected.length)throw Error('INVALID_PROGRESS');
 const prefix=h.status==='active'?expected:expected.slice(0,completed);if(allocations.length!==prefix.length)throw Error('ALLOCATION_COUNT_MISMATCH');const byId=new Map(prefix.map(r=>[r.id,r]));
 for(const s of allocations)if(!byId.has(s.id)||D.fingerprint(s.data())!==D.fingerprint(byId.get(s.id)))throw Error('ALLOCATION_CONTENT_MISMATCH');
 const counts=Object.fromEntries(W.WEAPON_IDS.map(id=>[id,0]));for(const r of prefix)counts[r.weaponId]+=r.quantity;if(D.fingerprint(counts)!==D.fingerprint(j.validatedCounts))throw Error('VALIDATED_COUNTS_MISMATCH');
 if(h.status==='active'){if(farm.weaponSchemaVersion!==2||farm.weaponGeneration!==row.generation||farm.weaponMigrationState!=='complete'||farm.weaponInstanceRevision!==0||completed!==expected.length)throw Error('ACTIVE_SCHEMA_MISMATCH');W.assertProjection(farm,h);const repo=W.createWeaponRepository({db}),melee=await repo.get(t,row.actor,farm,h.equippedMeleeInstanceId,h),bow=h.equippedBowInstanceId?await repo.get(t,row.actor,farm,h.equippedBowInstanceId,h):null;if(melee.weaponId!==row.equippedWeapon||(bow?.weaponId||null)!==row.equippedBow)throw Error('EQUIPMENT_MISMATCH');}
 else if(h.status==='staging'){if(farm.weaponMigrationState!=='staging'||farm.weaponSchemaVersion===2)throw Error('STAGING_SCHEMA_MISMATCH');}
 else if(h.status==='rolled-back'){if(farm.weaponSchemaVersion===2||farm.weaponGeneration||farm.weaponMigrationState==='staging')throw Error('ROLLBACK_SCHEMA_MISMATCH');}
 else throw Error('UNKNOWN_STATE');
 return{scopeHash:row.scopeHash,status:h.status,valid:true,completed,rollbackEligible:['active','staging'].includes(h.status)&&!states.length&&!h.hasRefinementStates&&h.combatInputProtocol!==1&&!(battle&&!battle.result?.outcome)};
 },{readOnly:true});
 }
 async function postcheck(){const results=[];for(const row of rows){try{results.push(await inspectRow(row));}catch(e){results.push({scopeHash:row.scopeHash,status:'review-required',valid:false,code:e.message});}}return{planHash:design.planHash,batchPlanHash:batch.batchPlanHash,results,complete:results.every(r=>r.status==='active'&&r.valid),readOnly:true,assetAudit:audit};}
 async function run({attemptId,resumeConfirmation=null}={}){
 if(resumeConfirmation!==null&&resumeConfirmation!=='CONFIRM_REVIEWED_SAME_BATCH_STAGING')throw Error('EXPLICIT_RESUME_CONFIRMATION_REQUIRED');
 const c=await claim(attemptId,resumeConfirmation==='CONFIRM_REVIEWED_SAME_BATCH_STAGING');if(c.complete)return postcheck();
 try{for(const row of rows){const state=await inspectRow(row);if(state.status==='rolled-back')throw Error('ROLLED_BACK_GENERATION_CANNOT_RESTART');const p=primitive(row,c.worker);if(state.status==='legacy'){await p.stage(row.actor,{generation:row.generation,expectedFingerprint:row.sourceFingerprint});await hook({phase:'after-stage',row});}
 if(state.status!=='active'){const r=await p.resume(row.actor,{batchSize:20});if(r.status!=='active')throw Error('STAGING_REQUIRES_EXPLICIT_REVIEW');await hook({phase:'after-resume',row});}
 const checked=await inspectRow(row);if(checked.status!=='active')throw Error('POSTCHECK_FAILED');await updateClaim(c.worker,{lastVerifiedScope:row.scopeHash});}
 await updateClaim(c.worker,{status:'complete'});return postcheck();
 }catch(e){try{await updateClaim(c.worker,{status:'review-required',stopCode:String(e.code||e.message).slice(0,120)});}catch{}return{...(await postcheck()),complete:false,status:'POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY',stopCode:String(e.code||e.message).slice(0,120)};}
 }
 async function rollback({scopeHash,attemptId,confirmation}={}){
 if(confirmation!=='APPROVE_SINGLE_FARM_CONDITIONAL_ROLLBACK')throw Error('SEPARATE_ROLLBACK_CONFIRMATION_REQUIRED');D.requestId(attemptId);assertFresh('rollback');const row=rows.find(r=>r.scopeHash===scopeHash);if(!row)throw Error('OUTSIDE_BATCH');const check=await inspectRow(row),ref=db.doc('ops_weapon_migration_rollback_runs/'+row.farmPlanHash);if(check.status==='rolled-back'){const receipt=await db.runTransaction(async t=>(await t.get(ref)).data(),{readOnly:true});if(receipt?.attemptId===attemptId&&receipt.planHash===design.planHash&&receipt.status==='complete')return check;throw Error('ROLLBACK_ALREADY_ATTEMPTED_OR_RECEIPT_REVIEW_REQUIRED');}if(!check.rollbackEligible)throw Error('FORWARD_REPAIR_REQUIRED');
 const worker=crypto.randomUUID();await db.runTransaction(async t=>{await release(t);const b=(await t.get(claimRef)).data(),old=(await t.get(ref)).data();if(b?.status==='running')throw Error('MIGRATION_STILL_RUNNING');if(old)throw Error('ROLLBACK_ALREADY_ATTEMPTED');t.create(ref,{planHash:design.planHash,attemptId,worker,status:'running',leaseUntil:now()+60000});});
 await primitive(row,worker,{rollbackRef:ref}).rollback(row.actor);await db.runTransaction(async t=>{const current=(await t.get(ref)).data(),batchState=(await t.get(claimRef)).data();if(current?.worker!==worker||batchState?.status==='running')throw Error('ROLLBACK_LEASE_CHANGED');t.set(ref,{...current,status:'complete'});if(batchState)t.set(claimRef,{...batchState,status:'rollback-completed-review-required',lastRollbackScope:scopeHash});});return inspectRow(row);
 }
 return{run,postcheck,rollback,batchPlanHash:batch.batchPlanHash};
}
module.exports={createExecutor};
