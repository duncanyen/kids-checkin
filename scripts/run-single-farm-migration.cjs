#!/usr/bin/env node
/** Explicit single-scope operational entry; no automatic migration/rollback, SDK loaded last. */
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),cp=require('node:child_process'),G=require('./lib/single-farm-migration-guard.cjs');
const read=p=>{if(fs.statSync(p).size>8*1024*1024)throw Error('LOCAL_EVIDENCE_TOO_LARGE');return JSON.parse(fs.readFileSync(p,'utf8'));};
const save=(p,data)=>fs.writeFileSync(p,JSON.stringify(data,null,2)+'\n',{flag:'wx',mode:0o600});
function bindings(dir,operation){
 const op=read(path.join(dir,'operation.private.json')),core=path.join(dir,'core'),plan=read(path.join(dir,'plan.private.json'));
 for(const [p,h]of Object.entries(op.sourceSha256)){if(G.sha(fs.readFileSync(path.join(dir,p)))!==h)throw Error('PREPARED_SOURCE_CHANGED:'+p);}
 const v=G.validateEvidence({core,plan,snapshotBytes:fs.readFileSync(path.join(dir,'scope-backup.private.json')),manifest:read(path.join(dir,'scope-backup-manifest.json')),historicalRead:operation==='postcheck'});
 if(op.planHash!==G.EXPECTED.planHash||op.scopeHash!==G.EXPECTED.scopeHash||op.fingerprint!==G.EXPECTED.fingerprint||op.snapshotSha256!==G.EXPECTED.snapshotSha256||op.publicationCommit!==G.EXPECTED.publicationCommit)throw Error('OPERATION_BINDINGS_CHANGED');
 if(op.oldPitrBackupUri!==G.EXPECTED.backupUri||op.oldExportOperation!==G.EXPECTED.exportOperation||op.oldPitrSnapshotTime!==G.EXPECTED.backupTime||op.latestSnapshotIndependentlyRestored!==false||op.latestOffMachineBackupCreated!==false)throw Error('HISTORICAL_BACKUP_OR_LATEST_SNAPSHOT_FACTS_CHANGED');
 if(operation==='postcheck'&&plan.expiresAt<=Date.now())v.readOnlyHistoricalPlan=true;
 for(const k of ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST'])if(process.env[k])throw Error('PRODUCTION_ENTRY_REJECTS_EMULATOR_ENV');
 for(const k of ['GOOGLE_CLOUD_PROJECT','GCLOUD_PROJECT','FIRESTORE_DATABASE_ID'])if(process.env[k]&&process.env[k]!== (k==='FIRESTORE_DATABASE_ID'?'(default)':'homebasedb'))throw Error('ENV_DESTINATION_MISMATCH');
 for(const [p,h]of Object.entries(op.sdkEntrySha256))if(G.sha(fs.readFileSync(p))!==h)throw Error('EXISTING_ADMIN_SDK_CHANGED');
 return{op,core,plan,...v};
}
function localChecks(dir,v){
 const remote=cp.spawnSync('git',['ls-remote','https://github.com/duncanyen/kids-checkin.git','refs/heads/main'],{encoding:'utf8'});
 if(remote.status||remote.stdout.trim().split(/\s+/)[0]!==G.EXPECTED.publicationCommit)throw Error('PLAYER_PUBLICATION_DRIFT');
 const baseline=path.join(v.op.publicationDir,'backend-before.private.json');if(G.sha(fs.readFileSync(baseline))!==v.op.backendBaselineSha256)throw Error('BACKEND_BASELINE_CHANGED');
 const helper=path.join(v.op.publicationDir,'check-backend.py');if(G.sha(fs.readFileSync(helper))!==v.op.backendHelperSha256)throw Error('BACKEND_CHECK_HELPER_CHANGED');
 const checked=cp.spawnSync('python3',[helper,'after'],{encoding:'utf8'});if(checked.status)throw Error('CLOSED_BACKEND_METADATA_NOT_VERIFIED');
 const metadata=cp.spawnSync('gcloud',['storage','objects','describe',v.op.oldPitrBackupUri+'/firestore.overall_export_metadata','--billing-project=homebasedb','--format=json'],{encoding:'utf8'});
 if(metadata.status)throw Error('VERIFIED_HISTORICAL_BACKUP_METADATA_UNAVAILABLE');
 const object=JSON.parse(metadata.stdout);if(!Number.isFinite(Number(object.size))||Number(object.size)<=0)throw Error('HISTORICAL_BACKUP_METADATA_EMPTY');
}
function approval(v,operation){
 const expected=operation==='rollback'?'APPROVE_CONDITIONAL_SINGLE_FARM_ROLLBACK':'APPROVE_REVIEWED_SINGLE_FARM_MIGRATION';
 if(process.env[operation==='rollback'?'NEXUS_SCOPE_ROLLBACK_APPROVAL':'NEXUS_SCOPE_MIGRATION_APPROVAL']!==expected)throw Error('SEPARATE_EXPLICIT_'+operation.toUpperCase()+'_APPROVAL_REQUIRED');
 const auth=cp.spawnSync('gcloud',['auth','list','--filter=status:ACTIVE','--format=json'],{encoding:'utf8'});if(auth.status)throw Error('GCLOUD_OPERATOR_NOT_IDENTIFIED');
 const users=JSON.parse(auth.stdout);if(users.length!==1||!users[0].account)throw Error('SINGLE_ACTIVE_OPERATOR_REQUIRED');
 return{schemaVersion:1,project:'homebasedb',database:'(default)',planHash:G.EXPECTED.planHash,operations:operation==='rollback'?['rollback','review','verify']:['migrate','review','verify'],operator:'gcloud-active-sha256:'+G.sha(users[0].account),
  expiresAt:Math.min(v.plan.expiresAt,Date.now()+3600000),backup:{uri:v.op.oldPitrBackupUri,operation:v.op.oldExportOperation,restoredVerified:true,snapshotTime:v.op.oldPitrSnapshotTime,coverage:'historical managed PITR already restored; not latest local scope snapshot',latestLocalScopeSnapshotRestoredVerified:false},
  snapshotSha256:G.EXPECTED.snapshotSha256,fingerprint:G.EXPECTED.fingerprint,explicitApproval:'APPROVE_REVIEWED_WEAPON_MIGRATION',actualAdcPrincipalIndependentlyVerified:false};
}
async function main(args=process.argv.slice(2)){
 if(args.length!==2||!['preflight','migrate','postcheck','rollback','resume'].includes(args[1]))throw Error('USE_EXACT_PREPARED_DIR_AND_OPERATION');
 const dir=path.resolve(args[0]),operation=args[1],write=['migrate','rollback','resume'].includes(operation),v=bindings(dir,operation);
 let auth=null;
 if(write){
  if(operation==='resume'){
   if(process.env.NEXUS_SCOPE_RESUME_APPROVAL!=='CONFIRM_REVIEWED_SAME_PLAN_STAGING')throw Error('REVIEW_POSTCHECK_BEFORE_EXPLICIT_RESUME');
   auth=read(path.join(dir,'migration-approval.private.json'));
  }else auth=approval(v,operation);
  v.P.connection({project:'homebasedb',mode:'production',approval:auth,planHash:G.EXPECTED.planHash,operation:operation==='rollback'?'rollback':'migrate'});
 }
 // This is read-only metadata verification, not another Functions/Hosting deployment.
 localChecks(dir,v);
 const logDir=path.join(dir,'runs',operation+'-'+Date.now()+'-'+process.pid);fs.mkdirSync(logDir,{recursive:true,mode:0o700});
 // Load SDK only after file/scope/code/expiry/explicit write-approval checks.
 const sdk=require(path.join(v.core,'scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
 process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:'homebasedb'});
 const audit=[];let result,writeExecutionEntered=false,attemptMarkerReserved=false;
 try{
  const db=G.protectDatabase(getFirestore(app),{core:v.core,plan:v.plan,writeAllowed:write,audit});
  const now=operation==='postcheck'?()=>v.plan.createdAt:Date.now;
  const guard=()=>{bindings(dir,operation);if(write)v.P.connection({project:'homebasedb',mode:'production',approval:auth,planHash:G.EXPECTED.planHash,operation:operation==='rollback'?'rollback':'migrate'});};
  const job=require(path.join(v.core,'scripts/lib/weapon-migration-job.cjs')).createJob({db,plan:v.plan,project:'homebasedb',now,beforeOperation:guard});
  async function state(){return db.runTransaction(async t=>{const profile=(await t.get(db.doc('users/'+v.actor.uid))).data(),group=(await t.get(db.doc('groups/'+v.actor.groupId))).data();if(profile?.accountId!==v.actor.accountId||profile?.role==='removed'||!group?.members?.includes(v.actor.accountId))throw Error('CURRENT_SCOPE_MEMBERSHIP_REVOKED');const farm=(await t.get(db.doc(v.W.farmPath(v.actor)))).data()?.farm,h=(await t.get(db.doc(v.W.ownerPath(v.actor)))).data(),j=(await t.get(db.doc('ops_refining_migrations/'+G.EXPECTED.scopeHash))).data(),battle=(await t.get(db.doc('ops_farm_active/'+G.modules(v.core).D.hash(v.actor.uid+':'+v.actor.groupId)))).data();return{schema:farm?.weaponSchemaVersion||1,counts:farm?v.W.counts(farm):null,equippedWeapon:farm?.equippedWeapon||'club',equippedBow:farm?.equippedBow||null,fingerprint:farm?v.W.signature(farm):null,header:h,journal:j,battleInProgress:!!battle&&!battle.result};},{readOnly:true});}
  const before=await state();
  if(operation==='preflight'){
   result=await job.review();if(result.results.length!==1||!result.results[0].valid||before.schema!==1||before.fingerprint!==G.EXPECTED.fingerprint||before.battleInProgress||before.header&&before.header.status!=='rolled-back'||before.journal&&before.journal.status!=='rolled-back')throw Error('SOURCE_NOT_READY_FOR_FIRST_MIGRATION');
  }else if(write){
   if(before.battleInProgress)throw Error('BATTLE_IN_PROGRESS');
   if(operation==='migrate'&&(before.schema!==1||before.header&&before.header.status!=='rolled-back'||before.journal&&before.journal.status!=='rolled-back'))throw Error('EXISTING_STATE_USE_READ_ONLY_POSTCHECK_NOT_NEW_MIGRATION');
   if(operation==='resume'){
    const old=read(path.join(os.homedir(),'.nexus-single-farm-migration-'+G.EXPECTED.scopeHash+'.json'));
    if(old.planHash!==G.EXPECTED.planHash||old.generation!==v.row.generation||old.snapshotSha256!==G.EXPECTED.snapshotSha256||before.header?.generation!==v.row.generation||before.journal?.generation!==v.row.generation||before.header.status!=='staging'||before.fingerprint!==G.EXPECTED.fingerprint)throw Error('ONLY_ORIGINAL_REVIEWED_STAGING_MAY_RESUME');
   }
   if(operation==='rollback'&&(!['active','staging'].includes(before.header?.status)||before.header?.generation!==v.row.generation||before.journal?.generation!==v.row.generation||before.header?.revision!==0||before.header?.combatInputProtocol===1||before.fingerprint!==G.EXPECTED.fingerprint))throw Error('ROLLBACK_NOT_ELIGIBLE_USE_FORWARD_REPAIR');
   if(before.fingerprint!==G.EXPECTED.fingerprint)throw Error('SOURCE_FINGERPRINT_CHANGED');
   const kind=operation==='migrate'?'migration':operation;
   G.reserveAttempt(path.join(os.homedir(),'.nexus-single-farm-'+kind+'-'+G.EXPECTED.scopeHash+'.json'),{operation,planHash:G.EXPECTED.planHash,generation:v.row.generation,snapshotSha256:G.EXPECTED.snapshotSha256,preparedDir:dir,runDir:logDir,automaticRetry:false});
   attemptMarkerReserved=true;
   if(operation!=='resume')save(path.join(dir,operation==='rollback'?'rollback-approval.private.json':'migration-approval.private.json'),auth);
   writeExecutionEntered=true;
   result=await job.run({operation:operation==='rollback'?'rollback':'migrate',batchSize:2,maxBatches:1});
  }else{
   if(before.header?.generation!==v.row.generation)throw Error('NO_MATCHING_MIGRATION_STATE_OBSERVED');
   if(before.header.status==='staging'){
    // A staged prefix is not a completed allocation set; validate that prefix without mislabelling it lost.
    const partial=await db.runTransaction(async t=>{
     const h=(await t.get(db.doc(v.W.ownerPath(v.actor)))).data(),j=(await t.get(db.doc('ops_refining_migrations/'+G.EXPECTED.scopeHash))).data();
     if(!h||!j||h.revision!==0||v.P.hash(h.counts)!==v.P.hash(v.row.counts)||v.P.hash(j.counts)!==v.P.hash(v.row.counts)||j.allocationCount!==2||h.generation!==v.row.generation||j.generation!==v.row.generation||j.fingerprint!==G.EXPECTED.fingerprint||h.status!=='staging'||!Number.isInteger(j.completed)||j.completed<0||j.completed>2)throw Error('STAGING_JOURNAL_MISMATCH');
     const rows=[];for(const id of v.W.WEAPON_IDS)rows.push(...v.W.allocations(v.actor,h,'migration',id,v.row.counts[id],h.createdAt));
     const page=(await t.get(db.collection(v.W.ownerPath(v.actor)+'/allocations').orderBy('__name__').limit(100))).docs;if(page.length===100)throw Error('STAGING_HISTORY_LIMIT_REQUIRES_SEPARATE_REVIEW');const stored=page.filter(d=>d.data().generation===h.generation);
     if(stored.length!==j.completed)throw Error('STAGING_PREFIX_COUNT_MISMATCH');
     const expected=new Map(rows.slice(0,j.completed).map(r=>[r.id,r])),counts=Object.fromEntries(v.W.WEAPON_IDS.map(id=>[id,0]));for(const d of stored){if(!expected.has(d.id)||v.P.hash(d.data())!==v.P.hash(expected.get(d.id)))throw Error('STAGING_PREFIX_CONTENT_MISMATCH');counts[d.data().weaponId]+=d.data().quantity;}if(!j.validatedCounts||v.P.hash(counts)!==v.P.hash(j.validatedCounts))throw Error('STAGING_VALIDATED_COUNTS_MISMATCH');
     return{status:'staging',validPartial:true,completed:j.completed,totalAllocations:j.allocationCount};
    },{readOnly:true});result={complete:false,results:[partial]};
   }else result=await job.run({operation:'verify',batchSize:2,maxBatches:1});
  }
  save(path.join(logDir,'result.private.json'),result);save(path.join(logDir,'committed-write-audit.private.json'),audit);
  const after=await state(),h=after.header;
  if(operation==='preflight'&&(after.schema!==1||after.fingerprint!==G.EXPECTED.fingerprint||after.battleInProgress||after.header&&after.header.status!=='rolled-back'||after.journal&&after.journal.status!=='rolled-back'))throw Error('SOURCE_CHANGED_DURING_READ_ONLY_PREFLIGHT');
  const report={operation,planHash:G.EXPECTED.planHash,scopeHash:G.EXPECTED.scopeHash,snapshotSha256:G.EXPECTED.snapshotSha256,generation:v.row.generation,
   status:operation==='preflight'?'SINGLE_FARM_PREFLIGHT_READY_FOR_APPROVAL':result.complete?'SINGLE_FARM_OPERATION_VERIFIED':'POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY',complete:result.complete??result.results.every(r=>r.valid),
   schema:after.schema,ownerStatus:h?.status||null,ownerRevision:h?.revision??null,counts:after.counts,expectedCounts:v.row.counts,expectedPaidWeapons:2,
   equippedWeapon:after.equippedWeapon,equippedBow:after.equippedBow,
   rollbackEligible:!!h&&['active','staging'].includes(h.status)&&h.generation===v.row.generation&&h.revision===0&&h.combatInputProtocol!==1&&!after.battleInProgress&&after.fingerprint===G.EXPECTED.fingerprint,
   committedWriteTransactions:audit.length,nonWeaponFarmWritesVerified:audit.some(a=>a.writes.some(w=>w.kind==='farm'))?audit.flatMap(a=>a.writes).filter(w=>w.kind==='farm').every(w=>w.unchanged):null,
   originalPlanCountsMatch:!!after.counts&&v.P.hash(after.counts)===v.P.hash(v.row.counts),ownerCountsMatchFarm:h?.counts&&after.counts?v.P.hash(h.counts)===v.P.hash(after.counts):null,postActivationRevisionChanged:!!h&&h.revision!==0,readOnly:!write,productionWritesAttempted:writeExecutionEntered,approvalFileCreated:operation==='migrate'||operation==='rollback',attemptMarkerReserved,featureActivation:false,independentlyRestoredLatestSnapshot:false,offMachineLatestSnapshotBackup:false,
   readOnlyHistoricalPlan:!!v.readOnlyHistoricalPlan,actualAdcPrincipalIndependentlyVerified:false,runDir:logDir};
  if(operation==='postcheck'&&h?.status==='staging'&&result.results?.[0]?.validPartial)report.status='STAGING_VALID_REQUIRES_REVIEWED_EXPLICIT_RESUME';
  if(report.complete&&h?.status==='active'&&(report.postActivationRevisionChanged||!report.originalPlanCountsMatch))report.status='VALID_V2_WITH_POST_ACTIVATION_CHANGES_REVIEW_REQUIRED';
  save(path.join(logDir,'summary.json'),report);console.log(JSON.stringify(report,null,2));if(report.complete!==true)process.exitCode=2;return report;
 }catch(e){save(path.join(logDir,'failure.json'),{operation,code:e.code||'stopped',message:e.message,partialStatePossible:writeExecutionEntered,attemptMarkerReserved,automaticRetry:false});if(!fs.existsSync(path.join(logDir,'committed-write-audit.private.json')))save(path.join(logDir,'committed-write-audit.private.json'),audit);throw e;}
 finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('Stopped; inspect original prepared evidence, postcheck only:',e.code||'',e.message);process.exitCode=1;});
module.exports={main,bindings,localChecks,approval};
