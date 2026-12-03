#!/usr/bin/env node
/** Fresh full-farm snapshot reads and local package only; never upload or migrate. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const PLAN='526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e',BATCH='9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a',REVIEW='8b295ab1c54026ce370f8b93a51279e5b187fc76d077ade500eb547d76f55a41';
const REBASE_SHA='fa6f96accd49cd2a36a25d29040eebb0ed2e94283a78129e8dfa82783a1bfdca',PACK_SHA='0821ca70b1ba29e6005f75b454b9afbecfdc2aafd21e7451c38beb231ca91dc0';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
function read(file){const s=fs.lstatSync(file);if(!s.isFile()||s.isSymbolicLink()||s.size>16*1024*1024)throw Error('REGULAR_BOUNDED_INPUT_REQUIRED');return fs.readFileSync(file);}
const json=p=>JSON.parse(read(p));
function assertReview(r,design){const{entryReviewBindingHash,...body}=r;if(entryReviewBindingHash!==REVIEW||r.status!=='REBASED_SECOND_BATCH_ENTRY_READ_ONLY_CHECKS_PASSED'||r.planHash!==PLAN||r.batchPlanHash!==BATCH||design.planHash!==PLAN||design.batch.batchPlanHash!==BATCH||r.productionWrites!==false||r.migrationExecuted!==false||r.usableForMigrationApproval!==false)throw Error('EXACT_REVIEWED_REBASED_ENTRY_REQUIRED');return body;}
async function verifyPreviousBatch(db,design){
 const previous=design.batches.find(b=>b.batchNumber===1);
 if(!previous||previous.farms.length!==5)throw Error('FIRST_BATCH_BINDING_REQUIRED');
 const proof=await db.runTransaction(async t=>(await t.get(db.doc('ops_weapon_migration_batch_runs/'+previous.batchPlanHash))).data(),{readOnly:true});
 if(proof?.status!=='complete'||proof.planHash!==design.plan.historicalPlanHash||proof.batchPlanHash!==previous.batchPlanHash||proof.mode!=='migrate')throw Error('FIRST_BATCH_COMPLETION_REQUIRED');
 if(require('node:crypto').createHash('sha256').update(JSON.stringify(canonical(proof))).digest('hex')!==design.plan.previousBatchReceiptHash)throw Error('BOUND_FIRST_BATCH_RECEIPT_CHANGED');
}
async function collect({db,design,M,nativeValue,now=Date.now,onRow=()=>{}}){
 const batch=design.batches.find(b=>b.batchNumber===2);if(!batch||batch.farms.length!==5)throw Error('EXACT_SECOND_FIVE_REQUIRED');const snapshots=[];
 await verifyPreviousBatch(db,design);
 const target=await db.runTransaction(async t=>{const docs=await t.getAll(db.doc('ops_weapon_migration_batch_runs/'+batch.batchPlanHash),db.doc('ops_weapon_migration_batch_runs/'+design.plan.historicalBatchPlanHash));return docs.some(s=>s.exists);},{readOnly:true});
 if(target)throw Error('SECOND_BATCH_ALREADY_ATTEMPTED_POSTCHECK_REQUIRED');
 for(const b of batch.farms){const row=design.plan.farms.find(r=>r.scopeHash===b.scopeHash);if(!row||row.farmPlanHash!==b.farmPlanHash)throw Error('FARM_BINDING_CHANGED');
  const result=await db.runTransaction(async t=>{
   const control=M.Release.createReleaseControl({db}),release=await control.current({get:async ref=>(await t.getAll(ref,{fieldMask:['schemaVersion','flags','allowlist','revision','version','contentHash']}))[0]});
   if(release.version!==design.plan.requiredRelease.version||release.revision!==design.plan.requiredRelease.revision||M.D.fingerprint(release.config.flags)!==M.D.fingerprint(design.plan.requiredRelease.flags)||release.config.allowlist.length!==1||M.W.scope(release.config.allowlist[0])!==design.plan.originalFarmExcluded)throw Error('LIVE_RELEASE_CHANGED');
   const profiles=(await t.get(db.collection('users').where('accountId','==',row.actor.accountId).select('accountId','role').limit(2))).docs;if(profiles.length!==1||profiles[0].id!==row.actor.uid||profiles[0].data().role==='removed')throw Error('CURRENT_PROFILE_CHANGED');
   const group=(await t.getAll(db.doc('groups/'+row.actor.groupId),{fieldMask:['members']}))[0].data();if(!group?.members?.includes(row.actor.accountId))throw Error('CURRENT_MEMBERSHIP_CHANGED');
   const farmSnap=(await t.getAll(db.doc(row.farmPath),{fieldMask:['farm']}))[0],farm=farmSnap.data()?.farm,inspection=M.Inspector.inspect(farm);
   if(!inspection.valid||(farm.weaponSchemaVersion??1)!==1||farm.weaponMigrationState==='staging'||farm.weaponGeneration||inspection.fingerprint!==row.sourceFingerprint)throw Error('CURRENT_SOURCE_CHANGED');
   M.D.integer(farm.coins,0,Number.MAX_SAFE_INTEGER);M.D.integer(farm.refinementStones??0,0,Number.MAX_SAFE_INTEGER);
   const [owner,journal,battle]=await t.getAll(db.doc(M.W.ownerPath(row.actor)),db.doc('ops_refining_migrations/'+row.scopeHash),db.doc('ops_farm_active/'+M.D.hash(row.actor.uid+':'+row.actor.groupId)),{fieldMask:['ownerId','generation','status','result.outcome']});
   if(owner.exists||journal.exists||battle.exists&&!battle.data().result?.outcome)throw Error('EXISTING_STATE_OR_ACTIVE_BATTLE');
   for(const name of ['allocations','states'])if((await t.get(db.collection(M.W.ownerPath(row.actor)+'/'+name).select('ownerId').limit(1))).docs.length)throw Error('ORPHAN_INSTANCE_STATE');
   const snapshot={schema:1,project:'homebasedb',database:'(default)',planHash:design.planHash,batchPlanHash:batch.batchPlanHash,farmPlanHash:row.farmPlanHash,actor:row.actor,sourceFingerprint:inspection.fingerprint,readTime:farmSnap.readTime.toDate().toISOString(),updateTime:farmSnap.updateTime.toDate().toISOString(),fullFarm:nativeValue(farm)};
   return{snapshot,sha256:sha(JSON.stringify(snapshot)),scopeHash:row.scopeHash};
  },{readOnly:true});snapshots.push(result);await onRow(result,snapshots.length);
 }
 await verifyPreviousBatch(db,design);
 const claimAfter=await db.runTransaction(async t=>{const docs=await t.getAll(db.doc('ops_weapon_migration_batch_runs/'+batch.batchPlanHash),db.doc('ops_weapon_migration_batch_runs/'+design.plan.historicalBatchPlanHash));return docs.some(s=>s.exists);},{readOnly:true});
 if(claimAfter)throw Error('SECOND_BATCH_STARTED_DURING_SNAPSHOTS');
 const nowMs=now(),oldest=Math.min(...snapshots.map(r=>Date.parse(r.snapshot.readTime)));if(nowMs-oldest>900000)throw Error('SNAPSHOTS_EXCEED_15_MINUTES');
 if(nowMs>=design.plan.expiresAt)throw Error('PLAN_EXPIRED_DURING_PREFLIGHT');
 const binding={planHash:design.planHash,batchPlanHash:batch.batchPlanHash,expiresAt:Math.min(oldest+900000,design.plan.expiresAt),scopes:snapshots.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.snapshot.farmPlanHash,sourceFingerprint:r.snapshot.sourceFingerprint,snapshotSha256:r.sha256,readTime:r.snapshot.readTime,updateTime:r.snapshot.updateTime}))};
 return{binding,summary:{status:'SECOND_BATCH_READ_ONLY_PREFLIGHT_PASSED',planHash:design.planHash,batchPlanHash:batch.batchPlanHash,farmCount:5,preflightHash:M.D.fingerprint(binding),expiresAt:new Date(binding.expiresAt).toISOString(),localFullFarmSnapshots:5,previousBatchReceiptVerified:true,batchNumber:2,writeExecutorPrepared:false,offMachineFreshSnapshotVerified:false,migrationAuthorized:false,productionWrites:false,migrationExecuted:false,featureActivation:false}};
}
function preparePackage({design,preflightDir,out,helper,validateDesign,now=Date.now()}){
 if(sha(read(helper))!==PACK_SHA)throw Error('PINNED_PACKAGE_SOURCE_CHANGED');
 // Compatibility view is an additional local file; original plan bytes/hashes are untouched.
 const view={...design,batches:[design.batch]};validateDesign(design);
 const dir=path.join(preflightDir,'package-design');fs.mkdirSync(dir,{mode:0o700});fs.writeFileSync(path.join(dir,'design.private.json'),JSON.stringify(view,null,2)+'\n',{flag:'wx',mode:0o600});
 return require(helper).prepare({designDir:dir,preflightDir,out,expectedPlan:design.planHash,expectedBatch:design.batch.batchPlanHash,now,verifyDesign:d=>{validateDesign(d);if(JSON.stringify(d.batches)!==JSON.stringify([d.batch]))throw Error('PACKAGE_DESIGN_VIEW_CHANGED');}});
}
async function main(args=process.argv.slice(2)){
 if(args.length!==6||args[0]!=='--prepared-dir'||args[2]!=='--entry-review-dir'||args[4]!=='--output')throw Error('READ_ONLY_SNAPSHOT_ARGUMENTS_ONLY');
 process.umask(0o077);const dir=fs.realpathSync(args[1]),reviewDir=fs.realpathSync(args[3]),out=path.resolve(args[5]);
 if(fs.existsSync(out))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 const entryFile=path.join(dir,'prepare-rebased-second-batch.cjs');if(sha(read(entryFile))!==REBASE_SHA)throw Error('PINNED_REBASE_ENTRY_CHANGED');
 const R=require(entryFile),design=json(path.join(dir,'design.private.json')),review=json(path.join(reviewDir,'summary.json'));R.validateDesign(design);assertReview(review,design);
 const originalReviewBinding=json(path.join(reviewDir,'live-review/read-only-binding.private.json'));
 const{entryReviewBindingHash,...originalBody}=review;
 if(R.fingerprint({planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,sourceHashes:design.plan.sourceHashes,currentReadOnlyBindingHash:R.fingerprint(originalReviewBinding),report:originalBody})!==entryReviewBindingHash)throw Error('ENTRY_REVIEW_BINDING_CHANGED');
 if(Date.now()>=design.plan.expiresAt)throw Error('REBASED_PLAN_EXPIRED');
 fs.mkdirSync(out,{recursive:true,mode:0o700});const save=(name,r)=>fs.writeFileSync(path.join(out,name),JSON.stringify(r,null,2)+'\n',{flag:'wx',mode:0o600});
 // Re-run all original source/SDK/evidence guards and current admission/asset/identity checks.
 const fresh=await R.main(['--review-prepared',dir,'--output',path.join(out,'entry-review')]);
 if(fresh.status!=='REBASED_SECOND_BATCH_ENTRY_READ_ONLY_CHECKS_PASSED')throw Error('CURRENT_ENTRY_REVIEW_BLOCKED');
 const inputs=json(path.join(dir,'inputs.private.json')),old=inputs.previousPrepared,Entry=require(path.join(old,'source/scripts/run-second-batch-entry.cjs'));
 Entry.assertCloudEnvironment();const loaded=Entry.load(old),spec=loaded.spec,source=path.join(old,'source'),root=path.join(source,'game-admin/functions');
 const M={W:require(path.join(root,'weapon-repository.cjs')),D:require(path.join(root,'domain.cjs')),Inspector:require(path.join(root,'migrations/weapon-instances.cjs')),Release:require(path.join(root,'refinement-release.cjs'))};
 const sdk=require(spec.sdkLoader),{initializeApp,applicationDefault,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore'),authRequire=require('node:module').createRequire(sdk.resolve('firebase-admin/app')),{GoogleAuth,OAuth2Client}=authRequire('google-auth-library');
 const A=require(path.join(dir,'review-current-batch-weapon-assets.cjs')),Live=require(path.join(source,'scripts/lib/first-batch-live-review.cjs')),nativeValue=require(path.join(source,'scripts/lib/single-farm-migration-guard.cjs')).nativeValue;
 const credential=applicationDefault(),app=initializeApp({projectId:'homebasedb',credential});
 try{
  const bridge=await A.createADCBridge({credential,GoogleAuth,OAuth2Client}),live=await Live.inspect({adcToken:bridge.initialToken.access_token,gcloudToken:Live.gcloudToken(),local:loaded.local});
  if(live.runtimeHash!==design.plan.runtimeHash||live.adcPrincipalSha256!==design.plan.operatorPrincipalSha256)throw Error('RUNTIME_OR_OPERATOR_CHANGED');
  const db=getFirestore(app);db.settings({auth:bridge.auth});if(db.projectId!=='homebasedb'||db.databaseId!=='(default)')throw Error('EXACT_DATABASE_REQUIRED');
  const compatible={...design,batches:[loaded.local.design.batches[0],{...design.batch,batchNumber:2}]};
  const result=await collect({db,design:compatible,M,nativeValue,onRow:(r,n)=>save(`farm-${String(n).padStart(3,'0')}.full.private.json`,r)});
  result.binding.entryReviewBindingHash=fresh.entryReviewBindingHash;result.binding.originalEntryReviewBindingHash=REVIEW;result.binding.runtimeHash=live.runtimeHash;result.binding.adcPrincipalSha256=live.adcPrincipalSha256;result.binding.previousBatchReceiptHash=design.plan.previousBatchReceiptHash;result.binding.snapshotCollectorSha256=sha(read(__filename));
  result.summary.preflightHash=M.D.fingerprint(result.binding);result.summary.rebasedPlan=true;
  save('preflight-binding.private.json',result.binding);save('summary.json',result.summary);
  const helper=path.join(__dirname,'prepare-second-batch-snapshot-package.cjs');
  const packaged=preparePackage({design,preflightDir:out,out:path.join(out,'package'),helper,validateDesign:R.validateDesign});
  console.log(JSON.stringify({...result.summary,output:out,uploadProposal:path.join(out,'package/upload-proposal.json')},null,2));return{...result,proposal:packaged.proposal};
 }finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('第二批最新快照停止：'+String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160)+'；保留私人證據，未上傳或移轉。');process.exitCode=1;});
module.exports={assertReview,collect,verifyPreviousBatch,preparePackage,main};
