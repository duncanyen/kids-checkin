#!/usr/bin/env node
/** Offline rebaseline and read-only entry review. No migration, approval or cloud-write action. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const OLD_PLAN='32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd',OLD_BATCH='b4e2b6d3ae632eedef8370ce6841790036515d2b64fe90d6109168056079b0b4';
const AUDIT_SHA='c230e9fbe4c89d6609ab8dd2b04b0c9266c9c064d2138e390558f1f122837797',MANIFEST_SHA='a77eecce7698e9158da580243cf011b0406e80482a9997d7e2bcc47e6702b4da';
const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
const sha=v=>crypto.createHash('sha256').update(v).digest('hex'),fingerprint=v=>sha(JSON.stringify(canonical(v))),fail=code=>{throw Error(code);};
function read(file){const s=fs.lstatSync(file);if(!s.isFile()||s.isSymbolicLink()||s.size>16*1024*1024)fail('REGULAR_BOUNDED_FILE_REQUIRED');return fs.readFileSync(file);}
const json=file=>JSON.parse(read(file));
function output(dir){const dest=path.resolve(dir);if(fs.existsSync(dest))fail('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=dest;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))fail('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}fs.mkdirSync(dest,{recursive:true,mode:0o700});return dest;}
const save=(dir,name,value)=>fs.writeFileSync(path.join(dir,name),JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
function auditFile(root){const p=path.join(root,'review-current-batch-weapon-assets.cjs');if(sha(read(p))!==AUDIT_SHA)fail('PINNED_READ_ONLY_AUDIT_CHANGED');return p;}
function original(dir){
 const spec=json(path.join(dir,'operation.private.json'));
 if(spec.mode!=='SECOND_BATCH_WRITE_READY'||spec.project!=='homebasedb'||spec.database!=='(default)'||fingerprint(spec.sourceSha256)!==MANIFEST_SHA)fail('EXACT_HISTORICAL_PREPARED_REQUIRED');
 for(const[p,h]of Object.entries(spec.sourceSha256)){if(!/^(scripts|game-admin)\//.test(p)||p.split('/').includes('..')||sha(read(path.join(dir,'source',p)))!==h)fail('ORIGINAL_SOURCE_CHANGED');}
 const E=require(path.join(dir,'source/scripts/run-second-batch-entry.cjs'));const result=E.load(dir);
 if(result.local.design.planHash!==OLD_PLAN||result.local.design.batches[1]?.batchPlanHash!==OLD_BATCH)fail('EXACT_HISTORICAL_DESIGN_REQUIRED');
 return {...result,Entry:E};
}
function evidence(dir,{spec,local},now=Date.now()){
 const binding=json(path.join(dir,'read-only-binding.private.json')),summary=json(path.join(dir,'summary.json')),assets=json(path.join(dir,'current-weapon-assets.private.json')),facts=json(path.join(dir,'current-data-review.private.json')),live=json(path.join(dir,'live-metadata.private.json'));
 if(summary.status!=='CURRENT_WEAPON_STRUCTURE_CHECKS_PASSED_NOT_AUTHORIZED'||summary.readOnlyBindingHash!==fingerprint(binding)||binding.currentAssetsHash!==fingerprint(assets)||binding.originalOperationHash!==fingerprint(spec)||binding.originalLocalBindingHash!==spec.localBindingHash||binding.bridgeSourceSha256!==AUDIT_SHA||binding.runtimeHash!==live.runtimeHash||binding.adcPrincipalSha256!==live.adcPrincipalSha256||binding.gcloudPrincipalSha256!==live.gcloudPrincipalSha256||live.adcPrincipalSha256!==live.gcloudPrincipalSha256)fail('CURRENT_AUDIT_BINDING_MISMATCH');
 if(summary.productionWrites!==false||summary.migrationExecuted!==false||summary.featureActivation!==false||summary.usableForMigrationApproval!==false||summary.issues?.length!==0||assets.issues?.length!==0||!facts.previousBatchReceiptVerified||!facts.receiptStable||facts.secondBatchAlreadyAttempted||facts.identity?.ready!==true||facts.identity?.farmReady!==true)fail('CLEAN_READ_ONLY_EVIDENCE_REQUIRED');
 const first=local.design.batches[0].farms,checks=facts.firstPostcheck?.results||[],nick=assets.nick;
 if(checks.length!==5||new Set(checks.map(r=>r.scopeHash)).size!==5||first.some(r=>!checks.some(c=>c.scopeHash===r.scopeHash))||!first.some(r=>r.scopeHash===nick.scopeHash)||nick.issues?.length!==0)fail('FIRST_BATCH_CURRENT_ASSET_PROOF_REQUIRED');
 if(checks.some(r=>r.scopeHash!==nick.scopeHash&&(r.status!=='active'||r.valid!==true)))fail('OTHER_FIRST_BATCH_ASSET_REVIEW_REQUIRED');
 const timestamps=[nick.readTime,...assets.secondBatch.map(r=>r.readTime)].map(Date.parse);
 if(timestamps.some(t=>!Number.isFinite(t)||now-t>86400000||t>now+300000))fail('CURRENT_AUDIT_OLDER_THAN_24_HOURS_OR_FUTURE');
 return{binding,assets,live,facts,summary,evidenceFileHashes:Object.fromEntries(['read-only-binding.private.json','summary.json','current-weapon-assets.private.json','current-data-review.private.json','live-metadata.private.json'].map(n=>[n,sha(read(path.join(dir,n)))]))};
}
function build({local,proof,M,sourceHashes,now=Date.now()}){
 const {W,D,Inspector}=M,design=local.design,expected=design.batches[1].farms,rows=proof.assets.secondBatch;
 if(rows.length!==5||new Set(rows.map(r=>r.scopeHash)).size!==5||rows.some((r,i)=>r.scopeHash!==expected[i].scopeHash))fail('EXACT_ORDERED_SECOND_FIVE_REQUIRED');
 const farms=rows.map((r,i)=>{
  const old=design.plan.farms.find(f=>f.scopeHash===expected[i].scopeHash),s=r.projectedSnapshot,a=r.actor;
  if(!old||fingerprint(a)!==fingerprint(old.actor)||W.scope(a)!==r.scopeHash||W.farmPath(a)!==r.path||r.issues?.length!==0||!s||fingerprint(s.actor)!==fingerprint(a)||s.groupMember!==true||s.profileActive!==true||s.ownerPresent!==false||s.journalPresent!==false||s.activeBattle!==false||s.childFlags?.allocations!==false||s.childFlags?.states!==false||sha(JSON.stringify(s))!==r.snapshotSha256)fail('CLEAN_SAME_SCOPE_LEGACY_PROJECTION_REQUIRED');
  const allowed=[...W.WEAPON_IDS,'equippedWeapon','equippedBow','weaponSchemaVersion','weaponMigrationState','weaponGeneration','weaponInstanceRevision'];
  if(!s.farm||Object.keys(s.farm).some(k=>!allowed.includes(k))||(s.farm.weaponSchemaVersion??1)!==1||s.farm.weaponGeneration||s.farm.weaponMigrationState==='staging')fail('LEGACY_WEAPON_FIELDS_ONLY');
  const inspection=Inspector.inspect(s.farm);if(!inspection.valid||fingerprint(inspection)!==fingerprint(r.inspection)||inspection.allocationCount>10000)fail('CURRENT_INSPECTION_MISMATCH');
  const changed=inspection.fingerprint!==old.sourceFingerprint;if(changed!==r.sourceChanged)fail('SOURCE_DIFFERENCE_MARKER_MISMATCH');
  return{actor:a,scopeHash:r.scopeHash,farmPath:r.path,readTime:r.readTime,sourceFingerprint:inspection.fingerprint,projectedSnapshotSha256:r.snapshotSha256,expectedCounts:inspection.counts,expectedPaidWeapons:inspection.total,expectedAllocationCount:inspection.allocationCount,equippedWeapon:inspection.equippedWeapon,equippedBow:inspection.equippedBow,targetSchema:2,targetRefineLevel:0,oldFarmPlanHash:old.farmPlanHash,oldSourceFingerprint:old.sourceFingerprint,sourceChanged:changed};
 });
 const seed=fingerprint({oldPlan:design.planHash,oldBatch:OLD_BATCH,currentAudit:proof.summary.readOnlyBindingHash,sourceHashes});
 const bound=farms.map(r=>{const body={...r,generation:'migrate-'+D.hash(JSON.stringify(['second-rebaseline',seed,r.scopeHash]))};return{...body,farmPlanHash:fingerprint(body)};});
 const oldest=Math.min(...farms.map(r=>Date.parse(r.readTime)));
 if(!Number.isFinite(oldest)||now-oldest>86400000||oldest>now+300000)fail('PLAN_SOURCE_TOO_OLD_OR_FUTURE');
 const plan={schema:1,kind:'second-batch-rebaseline-review-only',project:'homebasedb',database:'(default)',batchNumber:2,createdAt:now,expiresAt:oldest+86400000,historicalPlanHash:design.planHash,historicalBatchPlanHash:OLD_BATCH,firstBatchPlanHash:design.batches[0].batchPlanHash,previousBatchReceiptHash:proof.assets.previousReceiptHash,currentAuditBindingHash:proof.summary.readOnlyBindingHash,runtimeHash:proof.binding.runtimeHash,operatorPrincipalSha256:proof.binding.adcPrincipalSha256,nickCurrentAssetsHash:fingerprint(proof.assets.nick),evidenceFileHashes:proof.evidenceFileHashes,sourceHashes,requiredRelease:design.plan.requiredRelease,originalFarmExcluded:design.plan.originalFarmExcluded,farms:bound,policy:{migrationAuthorized:false,admissionAuthorized:false,automaticRetry:false,automaticRollback:false,preserveCurrentNonWeaponFields:true,noWholeFarmRestore:true,separateMigrationApproval:true,fullSnapshotsRequired:true,offMachineFreshSnapshotsRequired:true,writeExecutorPrepared:false,oldSnapshotsHistoricalOnly:true},historicalBackup:{planHash:design.planHash,reusedAsHistoricalEvidenceOnly:true,newExportExecuted:false,fullDatabaseEqualityVerified:false}};
 const planHash=fingerprint(plan),batch={designPlanHash:planHash,batchNumber:2,farms:bound.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation})),authorized:false};
 return{plan,planHash,batch:{...batch,batchPlanHash:fingerprint(batch)}};
}
function reviewPlan(design,assets,{now=Date.now()}={}){
 const blockers=['FRESH_FULL_FARM_SNAPSHOTS_REQUIRED','OFF_MACHINE_FRESH_SNAPSHOTS_REQUIRED','FINAL_WRITE_ENTRY_AND_SEPARATE_APPROVAL_REQUIRED'];
 if(now>=design.plan.expiresAt)blockers.push('REBASED_PLAN_EXPIRED');
 if(assets.issues?.length)blockers.push('CURRENT_ASSETS_REQUIRE_REVIEW');
 if(assets.previousReceiptHash!==design.plan.previousBatchReceiptHash)blockers.push('FIRST_BATCH_RECEIPT_CHANGED');
 if(assets.secondBatch?.length!==5||design.plan.farms.some((r,i)=>{const c=assets.secondBatch[i];return !c||c.scopeHash!==r.scopeHash||fingerprint(c.actor)!==fingerprint(r.actor)||c.path!==r.farmPath||c.inspection?.fingerprint!==r.sourceFingerprint||c.issues?.length;}))blockers.push('CURRENT_SECOND_BATCH_SOURCE_CHANGED');
 return{status:blockers.some(b=>!['FRESH_FULL_FARM_SNAPSHOTS_REQUIRED','OFF_MACHINE_FRESH_SNAPSHOTS_REQUIRED','FINAL_WRITE_ENTRY_AND_SEPARATE_APPROVAL_REQUIRED'].includes(b))?'REBASED_SECOND_BATCH_ENTRY_REVIEW_BLOCKED':'REBASED_SECOND_BATCH_ENTRY_READ_ONLY_CHECKS_PASSED',blockers,planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,farmCount:5,writeExecutorPrepared:false,productionWrites:false,migrationExecuted:false,featureActivation:false,usableForMigrationApproval:false};
}
function validateDesign(d){if(fingerprint(d.plan)!==d.planHash||fingerprint(Object.fromEntries(Object.entries(d.batch).filter(([k])=>k!=='batchPlanHash')))!==d.batch.batchPlanHash||d.batch.designPlanHash!==d.planHash||d.batch.authorized!==false||d.plan.farms.length!==5)fail('REBASED_PLAN_HASH_MISMATCH');for(const r of d.plan.farms)if(fingerprint(Object.fromEntries(Object.entries(r).filter(([k])=>k!=='farmPlanHash')))!==r.farmPlanHash)fail('REBASED_FARM_HASH_MISMATCH');}
async function main(args=process.argv.slice(2)){
 process.umask(0o077);
 if(args.length===6&&args[0]==='--previous-prepared'&&args[2]==='--current-review'&&args[4]==='--output'){
  const previous=fs.realpathSync(args[1]),current=fs.realpathSync(args[3]),helper=auditFile(__dirname),loaded=original(previous),proof=evidence(current,loaded),root=path.join(previous,'source/game-admin/functions');
  const M={W:require(path.join(root,'weapon-repository.cjs')),D:require(path.join(root,'domain.cjs')),Inspector:require(path.join(root,'migrations/weapon-instances.cjs'))};
  const sources={'prepare-rebased-second-batch.cjs':sha(read(__filename)),'review-current-batch-weapon-assets.cjs':sha(read(helper))},design=build({local:loaded.local,proof,M,sourceHashes:sources});validateDesign(design);
  const out=output(args[5]);save(out,'design.private.json',design);
  save(out,'inputs.private.json',{previousPrepared:previous,currentReview:current,originalOperationHash:fingerprint(loaded.spec),evidenceFileHashes:proof.evidenceFileHashes});
  for(const name of Object.keys(sources))fs.writeFileSync(path.join(out,name),read(path.join(__dirname,name)),{flag:'wx',mode:0o600});
  const report={status:'SECOND_BATCH_REBASELINE_PREPARED_NOT_AUTHORIZED',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,previousPlanHash:OLD_PLAN,farmCount:5,changedFarms:design.plan.farms.filter(r=>r.sourceChanged).map(r=>({accountId:r.actor.accountId,counts:r.expectedCounts,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow})),paidWeapons:design.plan.farms.reduce((n,r)=>n+r.expectedPaidWeapons,0),allocationDocuments:design.plan.farms.reduce((n,r)=>n+r.expectedAllocationCount,0),expiresAt:new Date(design.plan.expiresAt).toISOString(),writeExecutorPrepared:false,productionDataReads:0,productionWrites:false,fullSnapshotsCreated:false,cloudUploadExecuted:false,migrationExecuted:false,featureActivation:false,output:out};save(out,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }
 if(args.length===4&&args[0]==='--review-prepared'&&args[2]==='--output'){
  const dir=fs.realpathSync(args[1]),design=json(path.join(dir,'design.private.json'));validateDesign(design);
  for(const [name,h]of Object.entries(design.plan.sourceHashes))if(!['prepare-rebased-second-batch.cjs','review-current-batch-weapon-assets.cjs'].includes(name)||sha(read(path.join(dir,name)))!==h)fail('REVIEW_SOURCE_CHANGED');
  if(sha(read(__filename))!==design.plan.sourceHashes['prepare-rebased-second-batch.cjs'])fail('ENTRY_SOURCE_CHANGED');
  const inputs=json(path.join(dir,'inputs.private.json')),loaded=original(inputs.previousPrepared);if(inputs.originalOperationHash!==fingerprint(loaded.spec))fail('ORIGINAL_OPERATION_CHANGED');
  const proof=evidence(inputs.currentReview,loaded);if(fingerprint(proof.evidenceFileHashes)!==fingerprint(design.plan.evidenceFileHashes))fail('SOURCE_EVIDENCE_CHANGED');
  const out=output(args[3]);const A=require(auditFile(dir));await A.main(['--prepared-dir',inputs.previousPrepared,'--output',path.join(out,'live-review')]);
  const freshProof=evidence(path.join(out,'live-review'),loaded),fresh=freshProof.assets,binding=freshProof.binding,report=reviewPlan(design,fresh);
  if(binding.runtimeHash!==design.plan.runtimeHash||binding.adcPrincipalSha256!==design.plan.operatorPrincipalSha256){report.blockers.push('RUNTIME_OR_OPERATOR_CHANGED_REVIEW_REQUIRED');report.status='REBASED_SECOND_BATCH_ENTRY_REVIEW_BLOCKED';}
  report.entryReviewBindingHash=fingerprint({planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,sourceHashes:design.plan.sourceHashes,currentReadOnlyBindingHash:fingerprint(binding),report});save(out,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }
 fail('OFFLINE_PREPARE_OR_READ_ONLY_REVIEW_ARGUMENTS_ONLY');
}
if(require.main===module)main().catch(e=>{console.error('第二批重建停止：'+String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,150)+'；未執行移轉。');process.exitCode=1;});
module.exports={build,evidence,reviewPlan,validateDesign,main,fingerprint,sha};
