#!/usr/bin/env node
/** Authorized read-only second-batch data check and fresh LOCAL full-farm snapshots. Never upload or migrate. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex'),PLAN='32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd';
async function verifyPreviousBatch(db,design){
 const previous=design.batches.find(b=>b.batchNumber===1);
 if(!previous||previous.farms.length!==5)throw Error('FIRST_BATCH_BINDING_REQUIRED');
 const proof=await db.runTransaction(async t=>(await t.get(db.doc('ops_weapon_migration_batch_runs/'+previous.batchPlanHash))).data(),{readOnly:true});
 if(proof?.status!=='complete'||proof.planHash!==design.planHash||proof.batchPlanHash!==previous.batchPlanHash||proof.mode!=='migrate')throw Error('FIRST_BATCH_COMPLETION_REQUIRED');
}
async function collect({db,design,M,nativeValue,now=Date.now,onRow=()=>{}}){
 const batch=design.batches.find(b=>b.batchNumber===2);if(!batch||batch.farms.length!==5)throw Error('EXACT_SECOND_FIVE_REQUIRED');const snapshots=[];
 await verifyPreviousBatch(db,design);
 const target=await db.runTransaction(async t=>(await t.get(db.doc('ops_weapon_migration_batch_runs/'+batch.batchPlanHash))).exists,{readOnly:true});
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
 const nowMs=now(),oldest=Math.min(...snapshots.map(r=>Date.parse(r.snapshot.readTime)));if(nowMs-oldest>900000)throw Error('SNAPSHOTS_EXCEED_15_MINUTES');
 if(nowMs>=design.plan.expiresAt)throw Error('PLAN_EXPIRED_DURING_PREFLIGHT');
 const binding={planHash:design.planHash,batchPlanHash:batch.batchPlanHash,expiresAt:Math.min(oldest+900000,design.plan.expiresAt),scopes:snapshots.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.snapshot.farmPlanHash,sourceFingerprint:r.snapshot.sourceFingerprint,snapshotSha256:r.sha256,readTime:r.snapshot.readTime,updateTime:r.snapshot.updateTime}))};
 return{binding,summary:{status:'SECOND_BATCH_READ_ONLY_PREFLIGHT_PASSED',planHash:design.planHash,batchPlanHash:batch.batchPlanHash,farmCount:5,preflightHash:M.D.fingerprint(binding),expiresAt:new Date(binding.expiresAt).toISOString(),localFullFarmSnapshots:5,previousBatchReceiptVerified:true,batchNumber:2,writeExecutorPrepared:false,offMachineFreshSnapshotVerified:false,migrationAuthorized:false,productionWrites:false,migrationExecuted:false,featureActivation:false}};
}
async function main(args=process.argv.slice(2)){
 const flags=['--design-dir','--prepared-dir','--review-dir','--output'];if(args.length!==8||flags.some((f,i)=>args[i*2]!==f||!args[i*2+1]||args[i*2+1].startsWith('--')))throw Error('SECOND_BATCH_READ_ONLY_ARGUMENTS_REQUIRED');
 if(process.env.FIRESTORE_EMULATOR_HOST||process.env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('CLOUD_PREFLIGHT_REJECTS_EMULATOR_ENV');process.umask(0o077);
 const designDir=fs.realpathSync(args[1]),prepared=fs.realpathSync(args[3]),review=fs.realpathSync(args[5]),requested=path.resolve(args[7]),out=path.join(fs.realpathSync(path.dirname(requested)),path.basename(requested));if(fs.existsSync(out))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 const P=require('./prepare-farm-batch-design.cjs'),G=require('./lib/farm-batch-design.cjs'),M=P.loadModels(prepared,review),design=JSON.parse(fs.readFileSync(path.join(designDir,'design.private.json')));G.verifyDesign(design,M);if(design.planHash!==PLAN||Date.now()>=design.plan.expiresAt)throw Error('CURRENT_REVIEWED_PLAN_REQUIRED');
 const sdk=require(path.join(prepared,'core/scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore'),nativeValue=require(path.join(prepared,'lib/single-farm-migration-guard.cjs')).nativeValue;
 process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:'homebasedb'});fs.mkdirSync(out,{mode:0o700});const save=(name,r)=>fs.writeFileSync(path.join(out,name),JSON.stringify(r,null,2)+'\n',{flag:'wx',mode:0o600});
 try{const result=await collect({db:getFirestore(app),design,M,nativeValue,onRow:(r,n)=>save(`farm-${String(n).padStart(3,'0')}.full.private.json`,r)});save('preflight-binding.private.json',result.binding);save('summary.json',result.summary);console.log(JSON.stringify({...result.summary,output:out},null,2));return result;}finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('第二批唯讀前檢停止：',String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160));process.exitCode=1;});
module.exports={collect,main,verifyPreviousBatch};
