const{test,after}=require('node:test'),assert=require('node:assert/strict');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8095'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('EXACT_DEMO_EMULATOR_REQUIRED');
const sdk=require('../scripts/firebase-admin-sdk.cjs'),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore,Timestamp}=sdk('firebase-admin/firestore'),{setup,W,D}=require('./helpers/rebased-batch-fixture.cjs'),Core=require('../scripts/lib/refreshed-second-batch-executor.cjs');
const app=initializeApp({projectId:'demo-nexus-private-farm'},'rebased-write-tests'),db=getFirestore(app);after(()=>deleteApp(app));
const executor=f=>Core.createExecutor(f);
test('actual Firestore: run uses the attempt ID produced by the reviewed entry binding, not a short fixture ID',async()=>{
 const Entry=require('../scripts/refresh-second-batch-entry.cjs'),f=await setup(db);
 const bound=Entry.binding({design:f.design,op:{sourceSha256:{}}});
 assert.equal(bound.attemptId.length,74);assert.equal(D.requestId(bound.attemptId),bound.attemptId);
 const result=await executor(f).run({attemptId:bound.attemptId});assert.equal(result.complete,true);
 const receipt=(await db.doc('ops_weapon_migration_batch_runs/'+f.design.batch.batchPlanHash).get()).data();
 assert.equal(receipt.attemptId,bound.attemptId);assert.equal(receipt.status,'complete');
 const check=await executor(f).postcheck();assert.equal(check.complete,true);
});
test('actual Firestore: exact new five migrate once under concurrent workers; new katana and newest nonweapon assets survive; old first receipt/assets untouched',async()=>{
 const f=await setup(db),firstBefore=await Promise.all(f.firstRows.map(r=>db.doc(r.farmPath).get())),receiptRef=db.doc('ops_weapon_migration_batch_runs/'+f.design.batches[0].batchPlanHash),beforeReceipt=(await receiptRef.get()).data(),row=f.rows[0];await db.doc(row.farmPath).update({'farm.coins':654321,'farm.refinementStones':17,'farm.eggs':99,'farm.timestamp':Timestamp.fromMillis(1700000000000)});
 const results=await Promise.allSettled([executor(f).run({attemptId:'concurrent-a'}),executor(f).run({attemptId:'concurrent-b'})]);assert.equal(results.filter(r=>r.status==='fulfilled').length,1);const result=results.find(r=>r.status==='fulfilled').value;assert.equal(result.complete,true);assert.equal(result.assetAudit.filter(a=>a.writes.some(w=>w.kind==='farm')).length,10);assert.equal(result.assetAudit.flatMap(a=>a.writes).filter(w=>w.kind==='farm').every(w=>w.unchanged),true);
 const farm=(await db.doc(row.farmPath).get()).data().farm;assert.equal(farm.katana,1);assert.equal(farm.equippedWeapon,'katana');assert.equal(farm.coins,654321);assert.equal(farm.refinementStones,17);assert.equal(farm.eggs,99);assert.deepEqual(farm.timestamp,Timestamp.fromMillis(1700000000000));
 assert.deepEqual((await Promise.all(f.firstRows.map(r=>db.doc(r.farmPath).get()))).map(s=>s.data()),firstBefore.map(s=>s.data()));assert.deepEqual((await receiptRef.get()).data(),beforeReceipt);assert.notEqual(f.design.planHash,f.oldDesign.planHash);assert.equal((await db.doc('ops_weapon_migration_batch_runs/'+f.design.batch.batchPlanHash).get()).data().planHash,f.design.planHash);
 for(const r of f.rows)assert.equal((await db.collection(W.ownerPath(r.actor)+'/allocations').get()).size,r.expectedAllocationCount);
});
test('actual Firestore: lost response requires same attempt and explicit resume; no duplicate allocations',async()=>{
 const f=await setup(db);let once=true;const e=Core.createExecutor({...f,hook:async({phase})=>{if(once&&phase==='after-resume'){once=false;throw Error('RESPONSE_LOST');}}});
 const lost=await e.run({attemptId:'lost-response'});assert.equal(lost.complete,false);assert.equal(lost.results[0].status,'active');await assert.rejects(e.run({attemptId:'lost-response'}),/POSTCHECK_BEFORE/);await assert.rejects(e.run({attemptId:'new-attempt',resumeConfirmation:'CONFIRM_REVIEWED_SAME_BATCH_STAGING'}),/ALREADY_CLAIMED/);
 assert.equal((await e.run({attemptId:'lost-response',resumeConfirmation:'CONFIRM_REVIEWED_SAME_BATCH_STAGING'})).complete,true);for(const r of f.rows)assert.equal((await db.collection(W.ownerPath(r.actor)+'/allocations').get()).size,r.expectedAllocationCount);
});
test('actual Firestore: stale plan, changed source, changed original receipt and mid-stage battle block further writes',async()=>{
 const f=await setup(db);await assert.rejects(Core.createExecutor({...f,now:()=>f.design.plan.expiresAt}).run({attemptId:'expired-plan'}),/PLAN_EXPIRED/);assert.equal((await db.doc(W.ownerPath(f.rows[0].actor)).get()).exists,false);
 for(const kind of ['source','receipt','battle']){
  const g=await setup(db),row=g.rows[0];let hook=async()=>{};
  if(kind==='source')await db.doc(row.farmPath).update({'farm.katana':2});
  if(kind==='receipt')await db.doc('ops_weapon_migration_batch_runs/'+g.design.batches[0].batchPlanHash).update({updatedAt:1});
  if(kind==='battle')hook=async({phase})=>{if(phase==='after-stage')await db.doc('ops_farm_active/'+D.hash(row.actor.uid+':'+row.actor.groupId)).set({result:null});};
  if(kind==='receipt')await assert.rejects(Core.createExecutor({...g,hook}).run({attemptId:'blocked-'+kind}),/PREVIOUS_BATCH/);
  else{const result=await Core.createExecutor({...g,hook}).run({attemptId:'blocked-'+kind});assert.equal(result.complete,false);assert.equal(result.status,'POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY');}
  assert.equal((await db.doc(W.ownerPath(g.rows[1].actor)).get()).exists,false);
 }
});
test('actual Firestore: conditional rollback in demo preserves balances; later revision and state changes require review',async()=>{
 const f=await setup(db),e=executor(f);assert.equal((await e.run({attemptId:'rollback-demo'})).complete,true);const row=f.rows[0];await db.doc(row.farmPath).update({'farm.coins':88888});const rolled=await e.rollback({scopeHash:row.scopeHash,attemptId:'rollback-one',confirmation:'APPROVE_SINGLE_FARM_CONDITIONAL_ROLLBACK'});assert.equal(rolled.status,'rolled-back');assert.equal((await db.doc(row.farmPath).get()).data().farm.coins,88888);
 const g=await setup(db),eg=executor(g);await eg.run({attemptId:'rollback-blocked-demo'});await db.doc(W.ownerPath(g.rows[0].actor)).update({revision:1});await assert.rejects(eg.rollback({scopeHash:g.rows[0].scopeHash,attemptId:'rollback-denied',confirmation:'APPROVE_SINGLE_FARM_CONDITIONAL_ROLLBACK'}),/HEADER_OR_JOURNAL_MISMATCH|FORWARD_REPAIR/);
});
test('actual Firestore: production transport transaction backstop rechecks old first receipt (permit mocked; all writes remain demo SDK)',async()=>{
 const f=await setup(db),Admission=require('../scripts/lib/refreshed-second-batch-policy.cjs'),check=Admission.check,ref=db.doc('ops_weapon_migration_batch_runs/'+f.design.batches[0].batchPlanHash);await db.doc('ops_identity_state/global').set({ready:true,farmReady:true});await db.doc('ops_weapon_migration_rollout_slots/second-undefined').delete();
 Admission.check=()=>({previousBatchReceiptHash:D.fingerprint(f.receipt)});try{const alias={projectId:'homebasedb',databaseId:'(default)',doc:p=>db.doc(p),collection:p=>db.collection(p),runTransaction:(fn,o)=>db.runTransaction(fn,o)},e=Core.createExecutor({...f,db:alias,project:'homebasedb',env:{},productionPermit:{mock:true},hook:async({phase})=>{if(phase==='after-stage')await ref.update({updatedAt:2});}});const result=await e.run({attemptId:'receipt-race'});assert.equal(result.complete,false);assert.equal(result.stopCode,'BOUND_FIRST_BATCH_RECEIPT_CHANGED');assert.equal(result.results[0].status,'staging');assert.equal((await db.doc(W.ownerPath(f.rows[1].actor)).get()).exists,false);}finally{Admission.check=check;await db.doc('ops_weapon_migration_rollout_slots/second-undefined').delete();}
});

test('actual Firestore: one farm with three weapons and four empty farms all finish; gameplay nonweapon changes between stage/resume survive',async()=>{
 const f=await setup(db,{emptyOtherFarms:true}),before=new Map();for(const r of f.rows)before.set(r.scopeHash,(await db.doc(r.farmPath).get()).data().farm.coins);
 const result=await Core.createExecutor({...f,hook:async({phase,row})=>{if(phase==='after-stage')await db.doc(row.farmPath).update({'farm.coins':before.get(row.scopeHash)+7,'farm.eggs':77});}}).run({attemptId:'three-and-empty'});
 assert.equal(result.complete,true);assert.equal(result.assetAudit.length,10);for(let i=0;i<5;i++){const r=f.rows[i],farm=(await db.doc(r.farmPath).get()).data().farm,h=(await db.doc(W.ownerPath(r.actor)).get()).data();assert.equal(farm.coins,before.get(r.scopeHash)+7);assert.equal(farm.eggs,77);assert.equal(h.status,'active');assert.equal((await db.collection(W.ownerPath(r.actor)+'/allocations').get()).size,i===0?3:0);if(i>0){assert.equal(h.equippedMeleeInstanceId,W.clubId(r.actor));assert.equal(h.equippedBowInstanceId,null);}}
});
test('actual Firestore: expiry after stage stops before resume and leaves remaining farms untouched',async()=>{
 const f=await setup(db);let clock=Date.now();const result=await Core.createExecutor({...f,now:()=>clock,hook:async({phase})=>{if(phase==='after-stage')clock=f.design.plan.expiresAt;}}).run({attemptId:'expiry-after-stage'});assert.equal(result.complete,false);assert.equal(result.stopCode,'PLAN_EXPIRED');assert.equal(result.results[0].status,'staging');assert.equal((await db.collection(W.ownerPath(f.rows[0].actor)+'/allocations').get()).size,0);assert.equal((await db.doc(W.ownerPath(f.rows[1].actor)).get()).exists,false);
});

test('actual Firestore: entry first-batch review accepts a later receipted purchase and detects a missing purchase receipt',async()=>{
 const Entry=require('../scripts/refresh-second-batch-entry.cjs'),f=await setup(db),row=f.firstRows[0];
 let result=await Entry.inspectFirst(db,f.oldDesign);assert.equal(result.length,5);
 const ownerRef=db.doc(W.ownerPath(row.actor)),h=(await ownerRef.get()).data(),source=D.hash('purchase-'+row.scopeHash),stamp=Date.now();
 for(const a of W.allocations(row.actor,h,source,'katana',1,stamp))await db.doc(W.ownerPath(row.actor)+'/allocations/'+a.id).create(a);
 await ownerRef.update({'counts.katana':1,revision:1});await db.doc(row.farmPath).update({'farm.katana':1,'farm.weaponInstanceRevision':1,'farm.coins':123456});
 const receipt=db.doc('ops_farm_transactions/'+source);await receipt.create({...row.actor,response:{transactionId:source,action:'buyWeapon'}});
 result=await Entry.inspectFirst(db,f.oldDesign);assert.ok(result.every(r=>r.issues.length===0));assert.equal(result[0].sourceChanged,true);
 await receipt.delete();await assert.rejects(Entry.inspectFirst(db,f.oldDesign),/FIRST_BATCH_CURRENT_ASSETS_REQUIRE_REVIEW/);
});

test('actual Firestore: new read-only review blocks unfinished battle and profile ambiguity without writes',async()=>{
 const Entry=require('../scripts/refresh-second-batch-entry.cjs'),f=await setup(db),row=f.rows[0];
 assert.equal((await Entry.inspectLegacy(db,f.design)).length,5);
 const battle=db.doc('ops_farm_active/'+D.hash(row.actor.uid+':'+row.actor.groupId));await battle.set({result:null});
 await assert.rejects(Entry.inspectLegacy(db,f.design),/UNSETTLED_BATTLE/);assert.equal((await db.doc(W.ownerPath(row.actor)).get()).exists,false);
 await battle.delete();await db.doc('users/duplicate-'+row.scopeHash).set({accountId:row.actor.accountId});
 await assert.rejects(Entry.inspectLegacy(db,f.design),/MEMBERSHIP_CHANGED/);
});

test('actual Firestore: fresh full snapshots and eleven-file package bind newest nonweapon fields and detect tampering',async()=>{
 const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),Entry=require('../scripts/refresh-second-batch-entry.cjs'),
  S=require('../scripts/snapshot-rebased-second-batch.cjs'),G=require('../scripts/lib/single-farm-migration-guard.cjs'),M=require('../game-admin/functions/migrations/weapon-instances.cjs'),
  Release=require('../game-admin/functions/refinement-release.cjs'),f=await setup(db),root=fs.mkdtempSync(path.join(os.tmpdir(),'refresh-full-snapshot-'));
 try{
  await db.doc(f.rows[0].farmPath).update({'farm.coins':77777,'farm.refinementStones':17,'farm.eggs':888,'farm.typedTimestamp':Timestamp.fromMillis(1700000000000)});
  const rows=[],raw=await S.collect({db,design:f.design,M:{D,W,Inspector:M,Release},nativeValue:G.nativeValue,onRow:r=>rows.push(r)});
  const loaded={design:f.design,op:{sourceSha256:{},mode:'test-only'}};
  const proposal=Entry.packageSnapshots({loaded,raw,rows,dir:root}),verified=Entry.validatePackage(loaded,root,proposal.archivePath);
  assert.equal(proposal.fileCountIncludingManifest,11);assert.equal(verified.proposal.archiveSha256,proposal.archiveSha256);
  assert.equal(rows[0].snapshot.fullFarm.coins,77777);assert.equal(rows[0].snapshot.fullFarm.refinementStones,17);
  const tampered=Buffer.from(fs.readFileSync(proposal.archivePath));tampered[tampered.length-1]^=1;fs.writeFileSync(proposal.archivePath,tampered);
  assert.throws(()=>Entry.validatePackage(loaded,root,proposal.archivePath),/PROPOSAL_OR_ARCHIVE_CHANGED/);
 }finally{fs.rmSync(root,{recursive:true,force:true});}
});

test('actual Firestore: distributed second-batch slot rejects another renewed plan before its asset writes (permit mocked; demo SDK only)',async()=>{
 const f=await setup(db),Policy=require('../scripts/lib/refreshed-second-batch-policy.cjs'),check=Policy.check;
 const parent='slot-test-'+Date.now(),slot=db.doc('ops_weapon_migration_rollout_slots/second-'+parent);
 f.design.plan.parentRebasedBatchPlanHash=parent;f.design.planHash=D.fingerprint(f.design.plan);
 const {batchPlanHash,...body}=f.design.batch;body.designPlanHash=f.design.planHash;f.design.batch={...body,batchPlanHash:D.fingerprint(body)};f.design.batches[1]=f.design.batch;
 const alias={projectId:'homebasedb',databaseId:'(default)',doc:p=>db.doc(p),collection:p=>db.collection(p),runTransaction:(fn,o)=>db.runTransaction(fn,o)};
 await db.doc('ops_identity_state/global').set({ready:true,farmReady:true});Policy.check=()=>({previousBatchReceiptHash:D.fingerprint(f.receipt)});
 try{
  await slot.create({planHash:'different-plan',batchPlanHash:'other-batch',attemptId:'other-attempt'});
  await assert.rejects(Core.createExecutor({...f,db:alias,project:'homebasedb',env:{},productionPermit:{mock:true}}).run({attemptId:'new-entry'}),/SLOT_BOUND_TO_OTHER_ENTRY/);
  assert.equal((await db.doc(W.ownerPath(f.rows[0].actor)).get()).exists,false);
 }finally{Policy.check=check;await slot.delete();}
});
