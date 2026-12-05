const{test,after}=require('node:test'),assert=require('node:assert/strict');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8095'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('EXACT_DEMO_EMULATOR_REQUIRED');
const sdk=require('../scripts/firebase-admin-sdk.cjs'),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore,Timestamp}=sdk('firebase-admin/firestore'),
 {fixture,D,W}=require('./helpers/selected-third-fixture.cjs'),Core=require('../scripts/lib/selected-third-executor.cjs'),Entry=require('../scripts/run-selected-third-entry.cjs'),Packets=require('../scripts/selected-third-packets.cjs'),Policy=require('../scripts/lib/selected-third-policy.cjs');
const app=initializeApp({projectId:'demo-nexus-private-farm'},'selected-third-tests'),db=getFirestore(app);after(()=>deleteApp(app));
test('actual Firestore: real entry-produced attempt ID migrates five farms/eleven weapons; two prior batches and release stay untouched',async()=>{
 const f=await fixture(db),before=await Promise.all(f.priorRows.map(r=>db.doc(r.farmPath).get())),release=(await db.doc('ops_refinement_release/current').get()).data(),
  receipts=await Promise.all(f.priorReceipts.map(p=>db.doc('ops_weapon_migration_batch_runs/'+p.batchPlanHash).get()));
 const bound=Entry.binding({design:f.design,op:{sourceSha256:{}}});assert.equal(bound.attemptId.length,73);assert.equal(D.requestId(bound.attemptId),bound.attemptId);
 const result=await Core.createExecutor(f).run({attemptId:bound.attemptId});assert.equal(result.complete,true);assert.equal(result.assetAudit.length,10);
 assert.equal(result.assetAudit.flatMap(a=>a.writes).filter(w=>w.kind==='farm').every(w=>w.unchanged),true);
 let allocations=0;for(const row of f.rows){const docs=await db.collection(W.ownerPath(row.actor)+'/allocations').get();allocations+=docs.size;assert.equal(docs.size,row.expectedAllocationCount);}
 assert.equal(allocations,11);assert.deepEqual((await Promise.all(f.priorRows.map(r=>db.doc(r.farmPath).get()))).map(s=>s.data()),before.map(s=>s.data()));
 assert.deepEqual((await db.doc('ops_refinement_release/current').get()).data(),release);
 assert.deepEqual((await Promise.all(f.priorReceipts.map(p=>db.doc('ops_weapon_migration_batch_runs/'+p.batchPlanHash).get()))).map(s=>s.data()),receipts.map(s=>s.data()));
 assert.equal((await Core.createExecutor(f).postcheck()).complete,true);
});
test('actual Firestore: competing workers do not duplicate eleven allocations',async()=>{
 const f=await fixture(db),results=await Promise.allSettled(['a','b'].map(s=>Core.createExecutor(f).run({attemptId:'third-worker-'+s})));
 assert.equal(results.filter(r=>r.status==='fulfilled').length,1);assert.equal(results.find(r=>r.status==='fulfilled').value.complete,true);
 for(const row of f.rows)assert.equal((await db.collection(W.ownerPath(row.actor)+'/allocations').get()).size,row.expectedAllocationCount);
});
test('actual Firestore: lost response requires same attempt and explicit resume without duplicate assets',async()=>{
 const f=await fixture(db);let lost=true;const e=Core.createExecutor({...f,hook:async({phase})=>{if(lost&&phase==='after-resume'){lost=false;throw Error('RESPONSE_LOST');}}});
 const first=await e.run({attemptId:'third-lost-response'});assert.equal(first.complete,false);assert.equal(first.results[0].status,'active');
 await assert.rejects(e.run({attemptId:'third-lost-response'}),/POSTCHECK_BEFORE/);await assert.rejects(e.run({attemptId:'another-attempt',resumeConfirmation:'CONFIRM_REVIEWED_SAME_BATCH_STAGING'}),/ALREADY_CLAIMED/);
 const resumed=await e.run({attemptId:'third-lost-response',resumeConfirmation:'CONFIRM_REVIEWED_SAME_BATCH_STAGING'});assert.equal(resumed.complete,true);
});
test('actual Firestore: current nonweapon changes between stage and resume survive; expiry stops before later farms',async()=>{
 const f=await fixture(db),row=f.rows[0];let clock=Date.now();
 const result=await Core.createExecutor({...f,now:()=>clock,hook:async({phase,row:r})=>{
  if(phase==='after-stage')await db.doc(r.farmPath).update({'farm.coins':888888,'farm.eggs':77,'farm.typed':Timestamp.fromMillis(1700000000000)});
  if(phase==='after-resume')clock=f.design.plan.expiresAt;
 }}).run({attemptId:'third-expiry-case'});
 assert.equal(result.complete,false);assert.equal(result.results[0].status,'active');assert.equal((await db.doc(W.ownerPath(f.rows[1].actor)).get()).exists,false);
 const farm=(await db.doc(row.farmPath).get()).data().farm;assert.equal(farm.coins,888888);assert.equal(farm.eggs,77);assert.deepEqual(farm.typed,Timestamp.fromMillis(1700000000000));
});
test('actual Firestore: full five snapshots and eleven-file packet bind typed fields and reject tampering',async()=>{
 const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),f=await fixture(db),root=fs.mkdtempSync(path.join(os.tmpdir(),'third-full-packet-'));
 try{
  await db.doc(f.rows[0].farmPath).update({'farm.coins':999999,'farm.refinementStones':17,'farm.typed':Timestamp.fromMillis(1700000000000)});
  const snapshots=await Entry.capture(db,f.design),loaded={design:f.design,op:{sourceSha256:{}}},proposal=Packets.packageSnapshots({loaded,...snapshots,dir:root});
  assert.equal(proposal.fileCountIncludingManifest,11);assert.equal(snapshots.rows[0].snapshot.fullFarm.coins,999999);
  assert.equal(Packets.validatePackage(loaded,root,proposal.archivePath).proposal.archiveSha256,proposal.archiveSha256);
  const bytes=fs.readFileSync(proposal.archivePath);bytes[0]^=1;fs.writeFileSync(proposal.archivePath,bytes);assert.throws(()=>Packets.validatePackage(loaded,root,proposal.archivePath),/PROPOSAL_OR_ARCHIVE_CHANGED/);
 }finally{fs.rmSync(root,{recursive:true,force:true});}
});
test('actual Firestore: unfinished battle, orphan state and changed weapon stop snapshot/migration before assets',async()=>{
 for(const kind of ['battle','state','weapon']){
  const f=await fixture(db),row=f.rows[0];
  if(kind==='battle')await db.doc('ops_farm_active/'+D.hash(row.actor.uid+':'+row.actor.groupId)).set({result:null});
  if(kind==='state')await db.doc(W.ownerPath(row.actor)+'/states/orphan').set({instanceId:'orphan'});
  if(kind==='weapon')await db.doc(row.farmPath).update({'farm.katana':2});
  await assert.rejects(Entry.capture(db,f.design));assert.equal((await db.doc(W.ownerPath(row.actor)).get()).exists,false);
  const result=await Core.createExecutor(f).run({attemptId:'third-blocked-'+kind});assert.equal(result.complete,false);
  assert.equal((await db.doc(W.ownerPath(f.rows[1].actor)).get()).exists,false);
 }
});
test('actual Firestore: conditional rollback is isolated and preserves balances; later revision requires forward repair',async()=>{
 const f=await fixture(db),e=Core.createExecutor(f);assert.equal((await e.run({attemptId:'third-rollback-demo'})).complete,true);
 const row=f.rows[0];await db.doc(row.farmPath).update({'farm.coins':1234567});const rolled=await e.rollback({scopeHash:row.scopeHash,attemptId:'third-rollback-one',confirmation:'APPROVE_SINGLE_FARM_CONDITIONAL_ROLLBACK'});
 assert.equal(rolled.status,'rolled-back');assert.equal((await db.doc(row.farmPath).get()).data().farm.coins,1234567);
 await db.doc(W.ownerPath(f.rows[1].actor)).update({revision:1});await assert.rejects(e.rollback({scopeHash:f.rows[1].scopeHash,attemptId:'third-no-rollback',confirmation:'APPROVE_SINGLE_FARM_CONDITIONAL_ROLLBACK'}));
});
test('actual Firestore: production transaction backstop checks BOTH prior receipts (permit mocked; demo SDK only)',async()=>{
 const f=await fixture(db),check=Policy.check;Policy.check=()=>({previousBatchReceiptHash:f.design.plan.previousBatchReceiptHash});
 try{const alias={projectId:'homebasedb',databaseId:'(default)',doc:p=>db.doc(p),collection:p=>db.collection(p),runTransaction:(fn,o)=>db.runTransaction(fn,o)};
  const result=await Core.createExecutor({...f,db:alias,project:'homebasedb',env:{},productionPermit:{mock:true},hook:async({phase})=>{
   if(phase==='after-stage')await db.doc('ops_weapon_migration_batch_runs/'+f.priorReceipts[0].batchPlanHash).update({changed:true});
  }}).run({attemptId:'third-prior-receipt-race'});
  assert.equal(result.complete,false);assert.equal(result.stopCode,'BOUND_PRIOR_BATCH_RECEIPT_CHANGED');assert.equal(result.results[0].status,'staging');
 }finally{Policy.check=check;}
});
