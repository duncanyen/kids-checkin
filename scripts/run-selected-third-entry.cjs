#!/usr/bin/env node
/** Prepare/review/capture/bind never migrate; migrate/resume require the exact new approval. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
function read(file){const s=fs.lstatSync(file);if(!s.isFile()||s.isSymbolicLink()||s.size>33554432)throw Error('BOUNDED_REGULAR_FILE_REQUIRED');return fs.readFileSync(file);}
const json=p=>JSON.parse(read(p)),save=(dir,name,value)=>fs.writeFileSync(path.join(dir,name),JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
function verifySources(root,pins){if(Object.keys(pins||{}).length!==12)throw Error('COMPLETE_THIRD_SOURCE_GRAPH_REQUIRED');for(const[n,h]of Object.entries(pins)){
 if(!/^(scripts|game-admin)\//.test(n)||n.split('/').some(x=>!x||x==='.'||x==='..')||sha(read(path.join(root,n)))!==h)throw Error('THIRD_SOURCE_CHANGED');}}
if(require.main===module){try{verifySources(path.resolve(__dirname,'..'),json(path.join(__dirname,'selected-third-sources.json')).files);}catch(e){console.error('第三批來源核對停止：'+e.message);process.exit(2);}}
const D=require('../game-admin/functions/domain.cjs'),W=require('../game-admin/functions/weapon-repository.cjs'),M=require('../game-admin/functions/migrations/weapon-instances.cjs'),
 Release=require('../game-admin/functions/refinement-release.cjs'),G=require('./lib/single-farm-migration-guard.cjs'),
 Policy=require('./lib/selected-third-policy.cjs'),Core=require('./lib/selected-third-executor.cjs'),Packets=require('./selected-third-packets.cjs');
function output(dir){dir=path.resolve(dir);if(fs.existsSync(dir))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=dir;;p=path.dirname(p)){
 if(fs.existsSync(path.join(p,'.git')))throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}fs.mkdirSync(dir,{recursive:true,mode:0o700});return dir;}
function completedSecond(dir){
 const op=json(path.join(dir,'operation.private.json')),review=json(path.join(dir,'entry-review.private.json'));
 if(op.mode!=='REFRESHED_SECOND_WRITE_KIT'||op.project!=='homebasedb'||op.database!=='(default)'||op.planHash!==Policy.SECOND_PLAN||op.batchPlanHash!==Policy.SECOND_BATCH||
  D.fingerprint(op.sourceSha256)!==Policy.SECOND_SOURCE||review.entryBindingHash!==Policy.SECOND_ENTRY||D.fingerprint(review.binding)!==Policy.SECOND_ENTRY||
  review.binding.operationSpecHash!==D.fingerprint(op)||review.blockers.length)throw Error('EXACT_COMPLETED_SECOND_ENTRY_REQUIRED');
 for(const[n,h]of Object.entries(op.sourceSha256)){if(!/^(scripts|game-admin)\//.test(n)||n.split('/').includes('..')||sha(read(path.join(dir,'source',n)))!==h)throw Error('COMPLETED_SECOND_SOURCE_CHANGED');}
 const Second=require(path.join(dir,'source/scripts/refresh-second-batch-entry.cjs')),loaded=Second.load(dir);
 const prior=json(path.join(dir,'runs/postcheck-1796432565880-5595/postcheck.private.json'));
 if(!prior.result?.complete||prior.claim?.status!=='complete'||prior.claim.mode!=='migrate'||prior.claim.planHash!==Policy.SECOND_PLAN||prior.claim.batchPlanHash!==Policy.SECOND_BATCH)throw Error('SECOND_COMPLETION_PROOF_REQUIRED');
 return{Second,loaded,op,prior};
}
function seed(reviewDir,completed){
 const raw=json(path.join(reviewDir,'candidate-plan.private.json')),summary=json(path.join(reviewDir,'summary.json')),p=Policy.candidate(raw);
 if(summary.status!=='SELECTED_THIRD_COHORT_REVIEW_PASSED_NOT_AUTHORIZED'||summary.candidatePlanHash!==Policy.CANDIDATE||summary.blockers.length||
  p.previousBatchReceiptHashes[Policy.FIRST_BATCH]!==completed.loaded.design.plan.previousBatchReceiptHash||
  p.previousBatchReceiptHashes[Policy.SECOND_BATCH]!==D.fingerprint(completed.prior.claim))throw Error('CANDIDATE_PRIOR_RECEIPT_CHANGED');
 return p;
}
function load(dir){
 const op=json(path.join(dir,'operation.private.json'));
 if(op.mode!=='SELECTED_THIRD_WRITE_KIT'||op.project!=='homebasedb'||op.database!=='(default)'||op.candidateHash!==Policy.CANDIDATE)throw Error('EXACT_THIRD_KIT_REQUIRED');
 verifySources(path.join(dir,'source'),op.sourceSha256);const design=Policy.validate(json(path.join(dir,'design.private.json')));
 if(op.planHash!==design.planHash||op.batchPlanHash!==design.batch.batchPlanHash||D.fingerprint(op.sourceSha256)!==D.fingerprint(design.plan.sourceHashes))throw Error('THIRD_PLAN_SOURCE_BINDING_CHANGED');
 const completed=completedSecond(op.completedSecondDir),candidate=seed(op.reviewDir,completed);
 if(D.fingerprint(completed.op)!==op.completedSecondOperationHash)throw Error('COMPLETED_SECOND_OPERATION_CHANGED');
 const actual=candidate.migrationFarms.map(r=>({actor:r.actor,scopeHash:r.scopeHash,sourceFingerprint:r.sourceFingerprint,counts:r.expectedCounts}));
 const expected=design.plan.farms.map(r=>({actor:r.actor,scopeHash:r.scopeHash,sourceFingerprint:r.sourceFingerprint,counts:r.expectedCounts}));
 if(D.fingerprint(actual)!==D.fingerprint(expected)||D.fingerprint(candidate.requestedOpeningScopes)!==D.fingerprint(design.plan.requestedOpeningScopes))throw Error('SEVEN_SCOPE_CANDIDATE_CHANGED');
 return{op,design,completed,candidate};
}
async function controls(db,design,{allowOwn=false}={}){
 return db.runTransaction(async t=>{
  const release=await Release.createReleaseControl({db}).current(t),required=design.plan.requiredRelease;
  if(release.version!==required.version||release.revision!==required.revision||D.fingerprint(release.config.flags)!==D.fingerprint(required.flags)||
   release.config.allowlist.length!==1||W.scope(release.config.allowlist[0])!==design.plan.originalFarmExcluded)throw Error('LIVE_ADMISSION_CHANGED');
  const receipts=[];for(const p of design.plan.priorReceipts){const r=(await t.get(db.doc('ops_weapon_migration_batch_runs/'+p.batchPlanHash))).data();
   if(r?.status!=='complete'||r.mode!=='migrate'||r.planHash!==p.planHash||r.batchPlanHash!==p.batchPlanHash||D.fingerprint(r)!==p.receiptHash)throw Error('COMPLETED_BATCH_RECEIPT_CHANGED');receipts.push(r);}
  const claims=(await t.get(db.collection('ops_weapon_migration_batch_runs').limit(101))).docs;
  if(claims.length>=101||claims.some(s=>!design.plan.priorReceipts.some(p=>p.batchPlanHash===s.id)&&!(allowOwn&&s.id===design.batch.batchPlanHash)))throw Error('OTHER_BATCH_ATTEMPT_POSTCHECK_REQUIRED');
  const secondSlot=(await t.get(db.doc('ops_weapon_migration_rollout_slots/second-'+design.plan.secondFamilyHash))).data();
  if(secondSlot?.planHash!==design.plan.previousPlanHash||secondSlot.batchPlanHash!==design.plan.previousBatchPlanHash||secondSlot.attemptId!==receipts[1].attemptId)throw Error('SECOND_SLOT_MISMATCH');
  const ownSlot=(await t.get(db.doc('ops_weapon_migration_rollout_slots/third-after-'+design.plan.previousBatchPlanHash))).data();
  if(ownSlot&&(!allowOwn||ownSlot.planHash!==design.planHash||ownSlot.batchPlanHash!==design.batch.batchPlanHash))throw Error('THIRD_SLOT_ALREADY_BOUND');
  const identity=(await t.get(db.doc('ops_identity_state/global'))).data();if(identity?.ready!==true||identity?.farmReady!==true)throw Error('TRUSTED_BACKEND_NOT_READY');
  return{release,receipts,ownClaim:claims.find(s=>s.id===design.batch.batchPlanHash)?.data()||null};
 },{readOnly:true});
}
async function inspect(session,loaded,{allowOwn=false,legacy=true}={}){
 const{Second,loaded:old}=loaded.completed,live=await Second.metadata(session,old.old),before=await controls(session.db,loaded.design,{allowOwn});
 const first=await Second.inspectFirst(session.db,old.old.old.local.design);
 const second=await Second.inspectFirst(session.db,{plan:old.design.plan,batches:[old.design.batch]});
 const current=legacy?await Second.inspectLegacy(session.db,loaded.design):[];
 const after=await controls(session.db,loaded.design,{allowOwn});if(D.fingerprint(before)!==D.fingerprint(after))throw Error('RECEIPT_CHANGED_DURING_REVIEW');
 return{live:{...live,priorAssetsVerified:true},first,second,current,...after};
}
function build(candidate,completed,evidence,pins,now=Date.now()){
 const context={candidate:Policy.CANDIDATE,now,runtimeHash:evidence.live.runtimeHash,operator:evidence.live.operatorPrincipalSha256,pins};
 const farms=candidate.migrationFarms.map((r,i)=>{if(evidence.current[i]?.scopeHash!==r.scopeHash)throw Error('FIVE_LIVE_SCOPES_REQUIRED');
  const row={actor:r.actor,scopeHash:r.scopeHash,farmPath:r.farmPath,sourceFingerprint:r.sourceFingerprint,expectedCounts:r.expectedCounts,
   expectedPaidWeapons:r.expectedPaidWeapons,expectedAllocationCount:r.expectedAllocationCount,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow,
   readTime:evidence.current[i].readTime,generation:'migrate-'+D.fingerprint([context,r.scopeHash])};return{...row,farmPlanHash:D.fingerprint(row)};});
 const priorReceipts=[{planHash:Policy.FIRST_PLAN,batchPlanHash:Policy.FIRST_BATCH,receiptHash:candidate.previousBatchReceiptHashes[Policy.FIRST_BATCH]},
  {planHash:Policy.SECOND_PLAN,batchPlanHash:Policy.SECOND_BATCH,receiptHash:candidate.previousBatchReceiptHashes[Policy.SECOND_BATCH]}];
 const plan={schema:1,kind:'selected-third-production-entry',project:'homebasedb',database:'(default)',batchNumber:3,createdAt:now,expiresAt:now+86400000,
  candidateHash:Policy.CANDIDATE,requestedSelectionHash:Policy.SELECTION,requestedOpeningScopes:candidate.requestedOpeningScopes,skippedMigratedScopes:Policy.SKIPPED,
  originalFarmExcluded:completed.loaded.design.plan.originalFarmExcluded,requiredRelease:completed.loaded.design.plan.requiredRelease,
  secondFamilyHash:completed.loaded.design.plan.parentRebasedBatchPlanHash,previousPlanHash:Policy.SECOND_PLAN,previousBatchPlanHash:Policy.SECOND_BATCH,
  previousBatchReceiptHash:priorReceipts[1].receiptHash,priorReceipts,runtimeHash:evidence.live.runtimeHash,operatorPrincipalSha256:evidence.live.operatorPrincipalSha256,
  sourceHashes:pins,farms,policy:{migrationAuthorized:false,admissionAuthorized:false,preserveCurrentNonWeaponFields:true,automaticRetry:false,automaticRollback:false}};
 const planHash=D.fingerprint(plan),body={designPlanHash:planHash,batchNumber:3,farms:farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation})),authorized:false};
 return Policy.validate({plan,planHash,batch:{...body,batchPlanHash:D.fingerprint(body)},batches:[completed.loaded.design.batch,{...body,batchPlanHash:D.fingerprint(body)}]});
}
function copySources(root,dir,pins){verifySources(root,pins);for(const n of Object.keys(pins)){const out=path.join(dir,'source',n);fs.mkdirSync(path.dirname(out),{recursive:true,mode:0o700});fs.writeFileSync(out,read(path.join(root,n)),{flag:'wx',mode:0o600});}
 save(path.join(dir,'source/scripts'),'selected-third-sources.json',{schema:1,files:pins});}
function binding(loaded,proof=null){const p=loaded.design.plan;return{mode:'SELECTED_THIRD_FINAL_ENTRY',project:'homebasedb',database:'(default)',farmCount:5,
 candidateHash:Policy.CANDIDATE,requestedSelectionHash:Policy.SELECTION,planHash:loaded.design.planHash,batchPlanHash:loaded.design.batch.batchPlanHash,
 attemptId:Policy.attemptId(loaded.design.batch.batchPlanHash),operationSpecHash:D.fingerprint(loaded.op),sourceManifestHash:D.fingerprint(loaded.op.sourceSha256),
 priorReceiptsHash:D.fingerprint(p.priorReceipts),previousBatchReceiptHash:p.previousBatchReceiptHash,runtimeHash:p.runtimeHash,operatorPrincipalSha256:p.operatorPrincipalSha256,
 scopes:p.farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,sourceFingerprint:r.sourceFingerprint})),preflightHash:proof?.proposal.preflightHash??null,
 snapshotArchiveSha256:proof?.proposal.archiveSha256??null,snapshotProofHash:proof?.proofHash??null,snapshotGeneration:proof?.generation??null,
 snapshotExpiresAt:proof?.expiresAt??null,offMachineVerified:!!proof};}
function reviewBinding(loaded,evidence,proof=null,now=Date.now()){
 const blockers=[];if(now>=loaded.design.plan.expiresAt)blockers.push('PLAN_EXPIRED');
 if(evidence.live.runtimeHash!==loaded.design.plan.runtimeHash||evidence.live.operatorPrincipalSha256!==loaded.design.plan.operatorPrincipalSha256)blockers.push('RUNTIME_OR_OPERATOR_CHANGED');
 if(!proof)blockers.push('FRESH_FULL_SNAPSHOTS_AND_OFF_MACHINE_PROOF_REQUIRED');else if(now>=proof.expiresAt)blockers.push('SNAPSHOTS_EXPIRED');
 if(evidence.ownClaim)blockers.push('EXISTING_ATTEMPT_POSTCHECK_REQUIRED');const b=binding(loaded,proof);return{binding:b,entryBindingHash:D.fingerprint(b),blockers};
}
async function capture(db,design){const rows=[];await controls(db,design);
 for(const row of design.plan.farms)rows.push(await db.runTransaction(async t=>{
  const release=await Release.createReleaseControl({db}).current(t);
  if(release.version!==design.plan.requiredRelease.version||release.revision!==design.plan.requiredRelease.revision||
   D.fingerprint(release.config.flags)!==D.fingerprint(design.plan.requiredRelease.flags)||release.config.allowlist.length!==1||W.scope(release.config.allowlist[0])!==design.plan.originalFarmExcluded)throw Error('LIVE_ADMISSION_CHANGED');
  const profiles=(await t.get(db.collection('users').where('accountId','==',row.actor.accountId).select('accountId','role').limit(2))).docs;
  if(profiles.length!==1||profiles[0].id!==row.actor.uid||profiles[0].data().role==='removed')throw Error('CURRENT_PROFILE_CHANGED');
  const docs=await t.getAll(db.doc(row.farmPath),db.doc('groups/'+row.actor.groupId),db.doc(W.ownerPath(row.actor)),db.doc('ops_refining_migrations/'+row.scopeHash),
   db.doc('ops_farm_active/'+D.hash(row.actor.uid+':'+row.actor.groupId)),{fieldMask:['farm','members','ownerId','generation','status','result.outcome']});
  const[f,g,h,j,b]=docs,farm=f.data()?.farm,inspection=M.inspect(farm);
  if(!g.data()?.members?.includes(row.actor.accountId)||!inspection.valid||inspection.fingerprint!==row.sourceFingerprint||(farm.weaponSchemaVersion??1)!==1||farm.weaponGeneration||farm.weaponMigrationState==='staging'||h.exists||j.exists||b.exists&&!b.data().result?.outcome)throw Error('CURRENT_THIRD_SOURCE_OR_BATTLE_CHANGED');
  D.integer(farm.coins,0,Number.MAX_SAFE_INTEGER);D.integer(farm.refinementStones??0,0,Number.MAX_SAFE_INTEGER);
  for(const collection of ['allocations','states'])if((await t.get(db.collection(W.ownerPath(row.actor)+'/'+collection).limit(1))).size)throw Error('ORPHAN_INSTANCE_DATA');
  const snapshot={schema:1,project:'homebasedb',database:'(default)',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,farmPlanHash:row.farmPlanHash,
   actor:row.actor,sourceFingerprint:row.sourceFingerprint,readTime:f.readTime.toDate().toISOString(),updateTime:f.updateTime.toDate().toISOString(),fullFarm:G.nativeValue(farm)};
  return{snapshot,sha256:sha(JSON.stringify(snapshot)),scopeHash:row.scopeHash};
 },{readOnly:true}));
 await controls(db,design);const oldest=Math.min(...rows.map(r=>Date.parse(r.snapshot.readTime))),expiresAt=Math.min(oldest+900000,design.plan.expiresAt);
 if(Date.now()>=expiresAt)throw Error('FRESH_SNAPSHOTS_REQUIRED');
 const b={planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,expiresAt,
  scopes:rows.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.snapshot.farmPlanHash,sourceFingerprint:r.snapshot.sourceFingerprint,snapshotSha256:r.sha256,readTime:r.snapshot.readTime,updateTime:r.snapshot.updateTime}))};
 return{rows,raw:{binding:b,summary:{status:'SELECTED_THIRD_READ_ONLY_PREFLIGHT_PASSED',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,
  preflightHash:D.fingerprint(b),expiresAt:new Date(expiresAt).toISOString(),localFullFarmSnapshots:5,previousBatchReceiptVerified:true,
  productionWrites:false,migrationExecuted:false,migrationAuthorized:false,featureActivation:false}}};
}
async function main(args=process.argv.slice(2)){
 process.umask(0o077);const action=args[0],opts={};for(let i=1;i<args.length;i+=2){if(!args[i]?.startsWith('--')||!args[i+1]||opts[args[i]])throw Error('EXACT_ARGUMENTS_REQUIRED');opts[args[i]]=args[i+1];}
 const expected={prepare:'--completed-second-dir,--output,--review-dir',review:'--prepared-dir',capture:'--output,--prepared-dir',
  'verify-upload':'--output,--package-dir,--prepared-dir',bind:'--output,--package-dir,--prepared-dir,--proof-dir',
  migrate:'--prepared-dir',resume:'--prepared-dir',postcheck:'--prepared-dir','rollback-review':'--prepared-dir'}[action];
 if(!expected||Object.keys(opts).sort().join(',')!==expected)throw Error('EXACT_THIRD_OPERATION_REQUIRED');Policy.environment(process.env);
 if(action==='prepare'){
  const root=path.resolve(__dirname,'..'),pins=json(path.join(__dirname,'selected-third-sources.json')).files;verifySources(root,pins);
  const completedDir=fs.realpathSync(opts['--completed-second-dir']),reviewDir=fs.realpathSync(opts['--review-dir']),completed=completedSecond(completedDir),candidate=seed(reviewDir,completed);
  const temporary={completed,design:{plan:{...completed.loaded.design.plan,farms:candidate.migrationFarms,previousPlanHash:Policy.SECOND_PLAN,previousBatchPlanHash:Policy.SECOND_BATCH,
   secondFamilyHash:completed.loaded.design.plan.parentRebasedBatchPlanHash,priorReceipts:[{planHash:Policy.FIRST_PLAN,batchPlanHash:Policy.FIRST_BATCH,receiptHash:candidate.previousBatchReceiptHashes[Policy.FIRST_BATCH]},
    {planHash:Policy.SECOND_PLAN,batchPlanHash:Policy.SECOND_BATCH,receiptHash:candidate.previousBatchReceiptHashes[Policy.SECOND_BATCH]}]},batch:{batchPlanHash:'not-started'}}};
  const session=await completed.Second.connect(completed.loaded.old);try{
   const evidence=await inspect(session,temporary),design=build(candidate,completed,evidence,pins),dir=output(opts['--output']);copySources(root,dir,pins);
   save(dir,'design.private.json',design);const op={schema:1,mode:'SELECTED_THIRD_WRITE_KIT',project:'homebasedb',database:'(default)',candidateHash:Policy.CANDIDATE,
    reviewDir,completedSecondDir:completedDir,completedSecondOperationHash:D.fingerprint(completed.op),planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,sourceSha256:pins};
   save(dir,'operation.private.json',op);save(dir,'preparation-review.private.json',evidence);const loaded=load(dir),review=reviewBinding(loaded,evidence);save(dir,'entry-review.private.json',review);
   const report={status:'SELECTED_THIRD_ENTRY_PREPARED_READY_FOR_SNAPSHOT',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,entryBindingHash:review.entryBindingHash,
    farmCount:5,requestedOpeningFarmCount:7,alreadyMigratedSkippedCount:2,expectedPaidWeapons:design.plan.farms.reduce((n,r)=>n+r.expectedPaidWeapons,0),
    writeExecutorPrepared:true,blockers:review.blockers,productionWrites:false,migrationExecuted:false,featureActivation:false,preparedDirectory:dir};save(dir,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
  }finally{await session.close();}
 }
 const dir=fs.realpathSync(opts['--prepared-dir']),loaded=load(dir),{design,op,completed}=loaded;
 if(sha(read(__filename))!==op.sourceSha256['scripts/run-selected-third-entry.cjs'])throw Error('RUNNER_SOURCE_CHANGED');
 if(action==='bind'){
  if(op.freshInputs)throw Error('BIND_FROM_BASE_KIT_REQUIRED');const dest=output(opts['--output']);copySources(path.join(dir,'source'),dest,op.sourceSha256);save(dest,'design.private.json',design);
  const finalOp={...op,freshInputs:{packageDir:fs.realpathSync(opts['--package-dir']),proofDir:fs.realpathSync(opts['--proof-dir'])}};save(dest,'operation.private.json',finalOp);
  const final=load(dest),proof=Packets.localProof(final);const report={status:'SELECTED_THIRD_FINAL_BINDING_PREPARED_NOT_AUTHORIZED',offMachineVerified:true,
   snapshotExpiresAt:new Date(proof.expiresAt).toISOString(),productionWrites:false,migrationExecuted:false,featureActivation:false,preparedDirectory:dest};save(dest,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }
 const proof=Packets.localProof(loaded),write=['migrate','resume'].includes(action);let reviewed;
 if(write){reviewed=json(path.join(dir,'entry-review.private.json'));Policy.approval(process.env,reviewed.entryBindingHash,action);
  if(reviewed.blockers.length||!proof||Date.now()>=proof.expiresAt||D.fingerprint(binding(loaded,proof))!==reviewed.entryBindingHash)throw Error('FRESH_REVIEWED_THIRD_ENTRY_REQUIRED');}
 const run=output(path.join(dir,'runs',action+'-'+Date.now()+'-'+process.pid)),session=await completed.Second.connect(completed.loaded.old);
 try{
  if(action==='postcheck'||action==='rollback-review'){
   const result=await Core.createExecutor({db:session.db,design,batchNumber:3,project:'homebasedb',productionReadOnly:true}).postcheck(),claim=(await session.db.doc('ops_weapon_migration_batch_runs/'+design.batch.batchPlanHash).get()).data()||null;
   save(run,'postcheck.private.json',{result,claim});const report={status:action==='rollback-review'?'THIRD_CONDITIONAL_ROLLBACK_REVIEW_ONLY':result.complete&&claim?.status==='complete'?'SELECTED_THIRD_POSTCHECK_PASSED':'SELECTED_THIRD_POSTCHECK_REVIEW_REQUIRED',
    checkedFarms:result.results.length,byState:result.results.reduce((a,r)=>(a[r.status]=(a[r.status]||0)+1,a),{}),claimStatus:claim?.status||null,
    rollbackEligibility:action==='rollback-review'?result.results.map(r=>({scopeHash:r.scopeHash,eligible:r.rollbackEligible===true})):undefined,
    productionWrites:false,migrationExecuted:false,featureActivation:false,runDirectory:run};save(run,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
  }
  if(action==='verify-upload'){
   const dest=output(opts['--output']),report=await Packets.remoteDownload(loaded,fs.realpathSync(opts['--package-dir']),dest,session.token);console.log(JSON.stringify({...report,proofDirectory:dest},null,2));return report;
  }
  const evidence=await inspect(session,loaded,{allowOwn:action==='resume',legacy:action!=='resume'});save(run,'review-evidence.private.json',evidence);
  if(evidence.live.runtimeHash!==design.plan.runtimeHash||evidence.live.operatorPrincipalSha256!==design.plan.operatorPrincipalSha256)throw Error('RUNTIME_OR_OPERATOR_CHANGED');
  if(Date.now()>=design.plan.expiresAt)throw Error('PLAN_EXPIRED');if(proof)await Packets.recheckRemote(proof,session.token);
  if(action==='capture'){
   if(proof)throw Error('CAPTURE_FROM_BASE_KIT_REQUIRED');const dest=output(opts['--output']),snapshots=await capture(session.db,design),proposal=Packets.packageSnapshots({loaded,...snapshots,dir:dest});
   console.log(JSON.stringify(proposal,null,2));return proposal;
  }
  const current=reviewBinding(loaded,evidence,proof);
  if(action==='review'){
   save(run,'entry-review.private.json',current);const file=path.join(dir,'entry-review.private.json');if(!fs.existsSync(file))save(dir,'entry-review.private.json',current);
   else if(D.fingerprint(json(file))!==D.fingerprint(current))throw Error('REVIEW_CHANGED_NEW_BINDING_REQUIRED');
   const report={status:current.blockers.length?'SELECTED_THIRD_ENTRY_READY_FOR_SNAPSHOT':'SELECTED_THIRD_FINAL_READY_FOR_SEPARATE_APPROVAL',planHash:design.planHash,
    batchPlanHash:design.batch.batchPlanHash,entryBindingHash:current.entryBindingHash,blockers:current.blockers,productionWrites:false,migrationAuthorized:false,
    migrationExecuted:false,featureActivation:false,runDirectory:run};save(run,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
  }
  const permit=Policy.admit({binding:reviewed.binding,entryBindingHash:reviewed.entryBindingHash,design,live:evidence.live,operation:action});
  D.requestId(reviewed.binding.attemptId);const marker=path.join(require('node:os').homedir(),'.nexus-selected-third-v1-attempt-'+Policy.SECOND_BATCH+'.json');
  if(action==='migrate')G.reserveAttempt(marker,{entryBindingHash:reviewed.entryBindingHash,attemptId:reviewed.binding.attemptId,runDirectory:run});
  else{const saved=json(marker);if(saved.entryBindingHash!==reviewed.entryBindingHash||saved.attemptId!==reviewed.binding.attemptId)throw Error('EXACT_ORIGINAL_THIRD_ATTEMPT_REQUIRED');}
  save(run,'approval.private.json',{operation:action,entryBindingHash:reviewed.entryBindingHash,attemptId:reviewed.binding.attemptId});
  const result=await Core.createExecutor({db:session.db,design,batchNumber:3,project:'homebasedb',productionPermit:permit,
   hook:async()=>{load(dir);if(Date.now()>=proof.expiresAt)throw Error('SNAPSHOT_EXPIRED');}}).run({attemptId:reviewed.binding.attemptId,resumeConfirmation:action==='resume'?'CONFIRM_REVIEWED_SAME_BATCH_STAGING':null});
  save(run,'result.private.json',result);const writes=result.assetAudit.flatMap(a=>a.writes).filter(r=>r.kind==='farm');
  const report={status:result.complete?'SELECTED_THIRD_MIGRATION_VERIFIED':'POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,
   entryBindingHash:reviewed.entryBindingHash,complete:result.complete,farmCount:5,nonWeaponFieldsPreserved:writes.length?writes.every(r=>r.unchanged):null,
   committedAssetTransactions:result.assetAudit.length,productionWrites:true,migrationExecuted:result.assetAudit.length>0,featureActivation:false,
   automaticRetry:false,automaticRollback:false,runDirectory:run};save(run,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }catch(e){save(run,'failure.json',{operation:action,code:String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160),productionWritesUnknown:write,automaticRetry:false,automaticRollback:false});throw e;}
 finally{await session.close();}
}
if(require.main===module)main().catch(e=>{console.error('第三批入口停止；不自動移轉或重送：'+String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160));process.exitCode=2;});
module.exports={read,json,sha,save,output,verifySources,completedSecond,seed,load,controls,inspect,build,binding,reviewBinding,capture,main};
