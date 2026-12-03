#!/usr/bin/env node
/** Review/postcheck are read-only; migrate/resume require separately approved exact new entry. */
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),crypto=require('node:crypto');
function bootstrap(args){
 if(args.length!==4||args[0]!=='--prepared-dir'||args[2]!=='--operation'||!['review','postcheck','migrate','resume'].includes(args[3]))throw Error('EXACT_REBASED_PREPARED_OPERATION_REQUIRED');
 const dir=fs.realpathSync(args[1]),spec=JSON.parse(fs.readFileSync(path.join(dir,'operation.private.json'))),required=["game-admin/functions/domain.cjs","game-admin/functions/migrations/weapon-instances.cjs","game-admin/functions/refinement-core.cjs","game-admin/functions/refinement-release.cjs","game-admin/functions/weapon-repository.cjs","scripts/lib/first-batch-live-review.cjs","scripts/lib/rebased-second-batch-admission.cjs","scripts/lib/rebased-second-batch-evidence.cjs","scripts/lib/rebased-second-batch-executor.cjs","scripts/lib/single-farm-migration-guard.cjs","scripts/lib/weapon-migration-plan.cjs","scripts/prepare-rebased-second-batch-write-kit.cjs","scripts/prepare-rebased-second-batch.cjs","scripts/prepare-second-batch-snapshot-package.cjs","scripts/review-current-batch-weapon-assets.cjs","scripts/run-rebased-second-batch-entry.cjs","scripts/snapshot-final-rebased-second-batch.cjs","scripts/snapshot-rebased-second-batch.cjs"];
 if(spec.mode!=='REBASED_SECOND_BATCH_WRITE_KIT'||spec.project!=='homebasedb'||spec.database!=='(default)'||Object.keys(spec.sourceSha256||{}).sort().join(',')!==required.join(','))throw Error('EXACT_PINNED_RUNTIME_SOURCE_GRAPH_REQUIRED');
 for(const name of required){const file=path.join(dir,'source',name),stat=fs.lstatSync(file);if(!stat.isFile()||stat.isSymbolicLink()||stat.size>4194304||crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')!==spec.sourceSha256[name])throw Error('WRITE_KIT_SOURCE_CHANGED_BEFORE_REQUIRE');}
 if(crypto.createHash('sha256').update(fs.readFileSync(__filename)).digest('hex')!==spec.sourceSha256['scripts/run-rebased-second-batch-entry.cjs'])throw Error('RUNNER_SOURCE_CHANGED');
}
if(require.main===module){try{bootstrap(process.argv.slice(2));}catch(e){console.error('新第二批來源核對停止；未載入SDK或執行移轉：'+String(e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,150));process.exit(1);}}
const D=require('../game-admin/functions/domain.cjs'),E=require('./lib/rebased-second-batch-evidence.cjs'),A=require('./lib/rebased-second-batch-admission.cjs'),Core=require('./lib/rebased-second-batch-executor.cjs');
function verifyFirst({facts,assets,design}){
 const first=facts.firstPostcheck?.results||[],expected=design.batches[0].farms,nick=assets.nick;
 if(!facts.previousBatchReceiptVerified||!facts.receiptStable||assets.previousReceiptHash!==design.plan.previousBatchReceiptHash||first.length!==5||new Set(first.map(r=>r.scopeHash)).size!==5||expected.some(r=>!first.some(s=>s.scopeHash===r.scopeHash))||!expected.some(r=>r.scopeHash===nick?.scopeHash)||nick?.issues?.length!==0||first.some(r=>r.scopeHash!==nick.scopeHash&&(r.status!=='active'||r.valid!==true)))throw Error('CURRENT_FIRST_BATCH_ASSETS_NOT_VERIFIED');
 if(facts.identity?.ready!==true||facts.identity?.farmReady!==true)throw Error('TRUSTED_BACKEND_NOT_READY');return true;
}
function buildReview({loaded,live,firstVerified,current,assets,claim,oldClaim,now=Date.now()}){
 const {spec,design,fresh,baseBinding}=loaded,blockers=[];
 if(now>=design.plan.expiresAt)blockers.push('REBASED_PLAN_EXPIRED');
 if(!fresh)blockers.push('FRESH_SNAPSHOT_OFF_MACHINE_NEW_PLAN_AND_SOURCE_BINDINGS_REQUIRED');
 else if(now>=fresh.expiresAt)blockers.push('FRESH_SNAPSHOTS_EXPIRED');
 if(!firstVerified)blockers.push('FIRST_BATCH_CURRENT_ASSET_REVIEW_REQUIRED');
 if(live.runtimeHash!==design.plan.runtimeHash||live.adcPrincipalSha256!==design.plan.operatorPrincipalSha256||live.adcPrincipalSha256!==live.gcloudPrincipalSha256)blockers.push('RUNTIME_OR_OPERATOR_CHANGED');
 if(oldClaim)blockers.push('HISTORICAL_SECOND_BATCH_ALREADY_ATTEMPTED');
 if(claim)blockers.push('SECOND_BATCH_ALREADY_ATTEMPTED_POSTCHECK_REQUIRED');
 if(current.results.length!==5||current.results.some(r=>r.status!=='legacy'||r.valid!==true)||!assets||assets.secondBatch.length!==5||assets.secondBatch.some((r,i)=>r.scopeHash!==design.plan.farms[i].scopeHash||r.inspection?.fingerprint!==design.plan.farms[i].sourceFingerprint||r.issues.some(k=>k!=='WEAPONS_OR_EQUIPMENT_CHANGED_SINCE_INVENTORY')))blockers.push('CURRENT_SECOND_BATCH_NOT_CLEAN_LEGACY');
 const binding={mode:'REBASED_SECOND_BATCH_FINAL_WRITE_ENTRY',project:'homebasedb',database:'(default)',batchNumber:2,farmCount:5,planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,attemptId:'rebased-second-'+design.batch.batchPlanHash,sourceManifestHash:D.fingerprint(spec.sourceSha256),operationSpecHash:D.fingerprint(spec),baseOperationHash:baseBinding.baseOperationHash,preflightHash:fresh?.proposal.preflightHash??null,snapshotProofHash:fresh?.proofHash??null,snapshotArchiveSha256:fresh?.proposal.archiveSha256??null,snapshotGeneration:fresh?String(fresh.object.generation):null,snapshotHashes:fresh?.snapshotHashes??[],snapshotExpiresAt:fresh?.expiresAt??null,planExpiresAt:design.plan.expiresAt,previousBatchReceiptHash:design.plan.previousBatchReceiptHash,runtimeHash:live.runtimeHash,operator:{adcPrincipalSha256:live.adcPrincipalSha256,gcloudPrincipalSha256:live.gcloudPrincipalSha256},offMachineNewPlanVerified:!!fresh};
 return{binding,entryBindingHash:D.fingerprint(binding),blockers};
}
function validateRequest({review,loaded,operation,env=process.env,now=Date.now()}){
 if(!['migrate','resume'].includes(operation)||!Array.isArray(review.blockers)||review.blockers.length||D.fingerprint(review.binding)!==review.entryBindingHash||review.binding.operationSpecHash!==D.fingerprint(loaded.spec)||review.binding.sourceManifestHash!==D.fingerprint(loaded.spec.sourceSha256)||review.binding.baseOperationHash!==loaded.baseBinding.baseOperationHash||!loaded.fresh||now>=loaded.fresh.expiresAt||now>=loaded.design.plan.expiresAt)throw Error('FRESH_REVIEWED_WRITE_ENTRY_REQUIRED');
 const key=operation==='resume'?'NEXUS_REBASED_BATCH_RESUME_APPROVAL':'NEXUS_REBASED_BATCH_MIGRATION_APPROVAL',prefix=operation==='resume'?'APPROVE_REBASED_SECOND_BATCH_RESUME:':'APPROVE_REBASED_SECOND_BATCH_MIGRATION:';
 if(env[key]!==prefix+review.entryBindingHash)throw Error('EXPLICIT_SEPARATE_ENTRY_APPROVAL_REQUIRED');
}
function reserveAttempt({dir,runDir,review,operation,home=os.homedir()}){
 const marker=path.join(home,'.nexus-rebased-second-batch-attempt-'+A.BATCH+'.json');
 if(operation==='migrate'){const fd=fs.openSync(marker,'wx',0o600);try{fs.writeFileSync(fd,JSON.stringify({entryBindingHash:review.entryBindingHash,attemptId:review.binding.attemptId,batchPlanHash:A.BATCH,preparedDirectory:dir,runDirectory:runDir}));fs.fsyncSync(fd);}finally{fs.closeSync(fd);}}
 else{const old=E.json(marker);if(old.entryBindingHash!==review.entryBindingHash||old.attemptId!==review.binding.attemptId||old.batchPlanHash!==A.BATCH)throw Error('SAME_ORIGINAL_APPROVED_ATTEMPT_REQUIRED');}
 return marker;
}
async function remoteArchive(proof,token){
 const url='https://storage.googleapis.com/storage/v1/b/'+encodeURIComponent(proof.object.bucket)+'/o/'+encodeURIComponent(proof.object.name)+'?generation='+proof.object.generation;
 const r=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(45000),headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'}});if(!r.ok)throw Error('SNAPSHOT_REMOTE_METADATA_HTTP_'+r.status);const o=await r.json();
 if(String(o.generation)!==String(proof.object.generation)||o.bucket!==proof.object.bucket||o.name!==proof.object.name||String(o.size)!==String(proof.proposal.archiveBytes)||o.md5Hash!==proof.md5Hash)throw Error('SAVED_SNAPSHOT_GENERATION_UNAVAILABLE');return true;
}
async function claims(db,design){return db.runTransaction(async t=>{const docs=await t.getAll(db.doc('ops_weapon_migration_batch_runs/'+design.batch.batchPlanHash),db.doc('ops_weapon_migration_batch_runs/'+design.plan.historicalBatchPlanHash));return{claim:docs[0].data()||null,oldClaim:docs[1].data()||null};},{readOnly:true});}
async function main(args=process.argv.slice(2)){
 if(args.length!==4||args[0]!=='--prepared-dir'||args[2]!=='--operation'||!['review','postcheck','migrate','resume'].includes(args[3]))throw Error('EXACT_REBASED_PREPARED_OPERATION_REQUIRED');
 process.umask(0o077);A.environment(process.env);const dir=fs.realpathSync(args[1]),operation=args[3],write=['migrate','resume'].includes(operation),loaded=E.load(dir),{spec,old,compatible:design}=loaded;
 if(E.sha(E.read(__filename))!==spec.sourceSha256['scripts/run-rebased-second-batch-entry.cjs'])throw Error('RUNNER_SOURCE_CHANGED');
 let reviewed;if(write){reviewed=E.json(path.join(dir,'entry-review.private.json'));validateRequest({review:reviewed,loaded,operation});}
 const sdk=require(old.spec.sdkLoader),{initializeApp,deleteApp,applicationDefault}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore'),authRequire=require('node:module').createRequire(sdk.resolve('firebase-admin/app')),{GoogleAuth,OAuth2Client}=authRequire('google-auth-library'),Audit=require('./review-current-batch-weapon-assets.cjs'),Live=require('./lib/first-batch-live-review.cjs');
 process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const credential=applicationDefault(),app=initializeApp({projectId:'homebasedb',credential}),runDir=path.join(dir,'runs',operation+'-'+Date.now()+'-'+process.pid);fs.mkdirSync(runDir,{recursive:true,mode:0o700});const save=(name,value)=>E.save(path.join(runDir,name),value);
 try{
  const bridge=await Audit.createADCBridge({credential,GoogleAuth,OAuth2Client}),db=getFirestore(app);db.settings({auth:bridge.auth});if(db.projectId!=='homebasedb'||db.databaseId!=='(default)')throw Error('EXACT_PRODUCTION_DATABASE_REQUIRED');
  const reader=()=>Core.createExecutor({db,design,batchNumber:2,project:'homebasedb',productionReadOnly:true}).postcheck();
  if(operation==='postcheck'){const result=await reader(),state=await claims(db,design);save('postcheck.private.json',{...result,...state});const report={status:result.complete?'REBASED_SECOND_BATCH_POSTCHECK_PASSED':'REBASED_SECOND_BATCH_POSTCHECK_REVIEW_REQUIRED',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,checkedFarms:result.results.length,byState:result.results.reduce((a,r)=>(a[r.status]=(a[r.status]||0)+1,a),{}),claimStatus:state.claim?.status??null,productionWrites:false,migrationExecuted:false,featureActivation:false,runDirectory:runDir};save('summary.json',report);console.log(JSON.stringify(report,null,2));return report;}
  const live=await Live.inspect({adcToken:bridge.initialToken.access_token,gcloudToken:Live.gcloudToken(),local:old.local});await remoteArchive(loaded.historical,bridge.initialToken.access_token);if(loaded.fresh)await remoteArchive(loaded.fresh,bridge.initialToken.access_token);save('live-metadata.private.json',live);
  const facts=await old.Entry.inspectData({db,local:old.local}),assets=await Audit.inspectCurrentAssets({db,local:old.local,D,sourceDir:path.join(E.json(path.join(spec.inputs.rebasePrepared,'inputs.private.json')).previousPrepared,'source')});save('current-assets.private.json',{facts,assets});
  const firstVerified=verifyFirst({facts,assets,design}),current=await reader(),state=await claims(db,design);save('second-current.private.json',{...current,...state});
  if(operation==='review'){
   const review=buildReview({loaded,live,firstVerified,current,assets,...state});save('entry-review.private.json',review);E.load(dir);
   const target=path.join(dir,'entry-review.private.json');if(!fs.existsSync(target))E.save(target,review);else{const prior=E.json(target);if(prior.entryBindingHash!==review.entryBindingHash||D.fingerprint(prior.blockers)!==D.fingerprint(review.blockers))throw Error('REVIEW_CHANGED_CREATE_NEW_FINAL_BINDING');}
   const report={status:review.blockers.length?'REBASED_WRITE_ENTRY_REVIEW_NOT_READY':'REBASED_WRITE_ENTRY_READY_FOR_SEPARATE_APPROVAL',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,entryBindingHash:review.entryBindingHash,writeExecutorPrepared:true,farmCount:5,expectedPaidWeapons:design.plan.farms.reduce((n,r)=>n+r.expectedPaidWeapons,0),blockers:review.blockers,snapshotExpiresAt:loaded.fresh?new Date(loaded.fresh.expiresAt).toISOString():null,offMachineNewPlanVerified:!!loaded.fresh,actualAdcPrincipalIndependentlyVerified:true,previousBatchAssetsVerified:firstVerified,productionWrites:false,migrationExecuted:false,approvalFileCreated:false,featureActivation:false,runDirectory:runDir};save('summary.json',report);console.log(JSON.stringify(report,null,2));return report;
  }
  validateRequest({review:reviewed,loaded:E.load(dir),operation});
  if(state.oldClaim)throw Error('HISTORICAL_SECOND_BATCH_ALREADY_ATTEMPTED');
  if(operation==='migrate'&&(state.claim||current.results.some(r=>r.status!=='legacy'||!r.valid)||assets.secondBatch.some(r=>r.issues.some(k=>k!=='WEAPONS_OR_EQUIPMENT_CHANGED_SINCE_INVENTORY'))))throw Error('POSTCHECK_OR_SOURCE_REVIEW_REQUIRED');
  if(operation==='resume'&&(!state.claim||state.claim.attemptId!==reviewed.binding.attemptId||current.results.some(r=>!r.valid||!['legacy','staging','active'].includes(r.status))))throw Error('ORIGINAL_STAGING_OR_LEGACY_REVIEW_REQUIRED');
  const permit=A.admit({binding:reviewed.binding,entryBindingHash:reviewed.entryBindingHash,operation,live:{...live,freshSnapshotVerified:true,previousBatchReceiptHash:assets.previousReceiptHash,previousBatchAssetsVerified:firstVerified}});
  reserveAttempt({dir,runDir,review:reviewed,operation});save('approval.private.json',{operation,entryBindingHash:reviewed.entryBindingHash,attemptId:reviewed.binding.attemptId});
  const result=await Core.createExecutor({db,design,batchNumber:2,project:'homebasedb',productionPermit:permit,hook:async()=>{E.load(dir);}}).run({attemptId:reviewed.binding.attemptId,resumeConfirmation:operation==='resume'?'CONFIRM_REVIEWED_SAME_BATCH_STAGING':null});save('result.private.json',result);E.load(dir);
  const farmWrites=result.assetAudit.flatMap(r=>r.writes).filter(r=>r.kind==='farm'),report={status:result.complete?'REBASED_SECOND_BATCH_MIGRATION_VERIFIED':'REBASED_SECOND_BATCH_POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY',entryBindingHash:reviewed.entryBindingHash,planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,complete:result.complete,farmCount:5,byState:result.results.reduce((a,r)=>(a[r.status]=(a[r.status]||0)+1,a),{}),committedAssetTransactions:result.assetAudit.length,nonWeaponFieldsPreserved:farmWrites.length?farmWrites.every(r=>r.unchanged):null,productionWrites:true,migrationAttempted:true,migrationExecuted:result.assetAudit.length>0,featureActivation:false,automaticRetry:false,automaticRollback:false,runDirectory:runDir};save('summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }catch(e){save('failure.json',{operation,code:String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,150),productionWritesUnknown:write,postcheckRequired:write,automaticRetry:false,automaticRollback:false});throw e;}finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('新第二批入口停止；如曾嘗試寫入只查postcheck：'+String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,150));process.exitCode=1;});
module.exports={bootstrap,verifyFirst,buildReview,validateRequest,reserveAttempt,remoteArchive,claims,main};
