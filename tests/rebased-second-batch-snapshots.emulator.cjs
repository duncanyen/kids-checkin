const {test,after}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8095'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('EXACT_DEMO_EMULATOR_REQUIRED');
const sdk=require('../scripts/firebase-admin-sdk.cjs'),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore,Timestamp}=sdk('firebase-admin/firestore'),{fixture,W,D}=require('./helpers/batch-executor-fixture.cjs'),First=require('../scripts/lib/batch-migration-executor.cjs'),R=require('../scripts/prepare-rebased-second-batch.cjs'),S=require('../scripts/snapshot-rebased-second-batch.cjs'),Inspector=require('../game-admin/functions/migrations/weapon-instances.cjs'),Release=require('../game-admin/functions/refinement-release.cjs'),{nativeValue}=require('../scripts/lib/single-farm-migration-guard.cjs');
const app=initializeApp({projectId:'demo-nexus-private-farm'},'rebased-snapshot-tests'),db=getFirestore(app);after(()=>deleteApp(app));
async function setup(){
 const f=await fixture(db,{count:10}),batches=[1,2].map(n=>{const body={designPlanHash:f.design.planHash,batchNumber:n,farms:f.rows.slice((n-1)*5,n*5).map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation})),authorized:false};return{...body,batchPlanHash:D.fingerprint(body)};});f.design.batches=batches;
 assert.equal((await First.createExecutor(f).run({attemptId:'first-verified'})).complete,true);
 const cindy=f.rows[5];await db.doc(cindy.farmPath).update({'farm.katana':1,'farm.equippedWeapon':'katana','farm.coins':12345,'farm.timestamp':Timestamp.fromMillis(1700000000000)});
 const current=[];
 for(const row of f.rows.slice(5)){
  const snap=await db.doc(row.farmPath).get(),raw=snap.data().farm,farm=Object.fromEntries([...W.WEAPON_IDS,'equippedWeapon','equippedBow'].filter(k=>raw[k]!==undefined).map(k=>[k,raw[k]])),inspection=Inspector.inspect(farm),projectedSnapshot={actor:row.actor,farm,groupMember:true,profileActive:true,ownerPresent:false,journalPresent:false,activeBattle:false,childFlags:{allocations:false,states:false}};
  current.push({path:row.farmPath,actor:row.actor,scopeHash:row.scopeHash,readTime:snap.readTime.toDate().toISOString(),inspection,sourceChanged:inspection.fingerprint!==row.sourceFingerprint,projectedSnapshot,snapshotSha256:R.sha(JSON.stringify(projectedSnapshot)),issues:[]});
 }
 const receipt=(await db.doc('ops_weapon_migration_batch_runs/'+batches[0].batchPlanHash).get()).data(),proof={assets:{secondBatch:current,nick:{issues:[]},previousReceiptHash:D.fingerprint(receipt)},summary:{readOnlyBindingHash:'fixture-audit'},binding:{runtimeHash:'fixture-runtime',adcPrincipalSha256:'fixture-principal'},evidenceFileHashes:{}},design=R.build({local:{design:f.design},proof,M:{W,D,Inspector},sourceHashes:{},now:Date.now()});
 const compatible={...design,batches:[batches[0],design.batch]},M={W,D,Inspector,Release};return{f,design,compatible,M,cindy};
}
test('real Firestore: new-plan full snapshots preserve new katana, balances and Timestamp, use original first receipt, package all eight files',async()=>{
 const c=await setup(),dir=fs.mkdtempSync(path.join(os.tmpdir(),'rebased-full-snapshot-')),before=(await db.doc(c.cindy.farmPath).get()).data();try{
 const save=(n,v)=>fs.writeFileSync(path.join(dir,n),JSON.stringify(v,null,2)+'\n');const result=await S.collect({db,design:c.compatible,M:c.M,nativeValue,onRow:(r,n)=>save(`farm-${String(n).padStart(3,'0')}.full.private.json`,r)});
 save('preflight-binding.private.json',result.binding);save('summary.json',result.summary);assert.equal(result.binding.scopes.length,5);assert.equal(result.summary.previousBatchReceiptVerified,true);assert.equal(result.summary.productionWrites,false);
 const wrapper=JSON.parse(fs.readFileSync(path.join(dir,'farm-001.full.private.json')));assert.equal(wrapper.snapshot.fullFarm.katana,1);assert.equal(wrapper.snapshot.fullFarm.coins,12345);assert.equal(wrapper.snapshot.fullFarm.equippedWeapon,'katana');assert.deepEqual(wrapper.snapshot.fullFarm.timestamp,nativeValue(before.farm.timestamp));
 const pack=S.preparePackage({design:c.design,preflightDir:dir,out:path.join(dir,'package'),helper:path.resolve('scripts/prepare-second-batch-snapshot-package.cjs'),validateDesign:R.validateDesign});assert.equal(pack.proposal.fileCountIncludingManifest,8);assert.equal(pack.proposal.planHash,c.design.planHash);assert.equal(pack.proposal.preflightHash,D.fingerprint(result.binding));assert.equal(pack.proposal.uploadExecuted,false);
 assert.deepEqual((await db.doc(c.cindy.farmPath).get()).data(),before);for(const row of c.f.rows.slice(5))assert.equal((await db.doc(W.ownerPath(row.actor)).get()).exists,false);
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
test('real Firestore: changed weapon, unresolved battle, changed first receipt, or prior second claim blocks snapshot',async()=>{
 for(const which of ['weapon','battle','receipt','claim']){
  const c=await setup();if(which==='weapon')await db.doc(c.cindy.farmPath).update({'farm.katana':2});
  if(which==='battle')await db.doc('ops_farm_active/'+D.hash(c.cindy.actor.uid+':'+c.cindy.actor.groupId)).set({result:null});
  if(which==='receipt')await db.doc('ops_weapon_migration_batch_runs/'+c.f.design.batches[0].batchPlanHash).update({updatedAt:99});
  if(which==='claim')await db.doc('ops_weapon_migration_batch_runs/'+c.compatible.plan.historicalBatchPlanHash).set({status:'running'});
  try{await assert.rejects(S.collect({db,design:c.compatible,M:c.M,nativeValue}),/CURRENT_SOURCE_CHANGED|EXISTING_STATE_OR_ACTIVE_BATTLE|BOUND_FIRST_BATCH_RECEIPT_CHANGED|SECOND_BATCH_ALREADY_ATTEMPTED/);}finally{if(which==='claim')await db.doc('ops_weapon_migration_batch_runs/'+c.compatible.plan.historicalBatchPlanHash).delete();}
 }
});
test('snapshot CLI rejects write/upload/resume operations before touching SDK',async()=>{for(const action of ['migrate','upload','resume'])await assert.rejects(S.main(['--operation',action]),/READ_ONLY_SNAPSHOT_ARGUMENTS_ONLY/);});

test('real Firestore: a batch claim appearing during snapshot reads invalidates the result',async()=>{
 const c=await setup(),claim=db.doc('ops_weapon_migration_batch_runs/'+c.design.batch.batchPlanHash);try{
 await assert.rejects(S.collect({db,design:c.compatible,M:c.M,nativeValue,onRow:async(_,n)=>{if(n===5)await claim.set({status:'running'});}}),/SECOND_BATCH_STARTED_DURING_SNAPSHOTS/);
 }finally{await claim.delete();}
});
