const{test,after}=require('node:test'),assert=require('node:assert/strict');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8095'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('EXACT_DEMO_EMULATOR_REQUIRED');
const sdk=require('../scripts/firebase-admin-sdk.cjs'),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
const E=require('../scripts/review-seven-farm-admission.cjs'),{fixture,D,W}=require('./helpers/selected-third-fixture.cjs'),Core=require('../scripts/lib/selected-third-executor.cjs');
const app=initializeApp({projectId:'demo-nexus-private-farm'},'seven-admission-review'),db=getFirestore(app);after(()=>deleteApp(app));
async function setup(){const f=await fixture(db);assert.equal((await Core.createExecutor(f).run({attemptId:'third-seven-review'})).complete,true);return f;}
test('actual Firestore: audit accepts completed assets and legal later purchase; blocks missing receipt, unfinished battle and projection drift',async()=>{
 const f=await setup(),row=f.rows[0],ro=E.readOnly(db);assert.deepEqual((await E.farm(ro,row)).issues,[]);
 const ownerRef=db.doc(W.ownerPath(row.actor)),farmRef=db.doc(row.farmPath),h=(await ownerRef.get()).data(),source=D.hash('later-buy');
 const a=W.allocations(row.actor,h,source,'katana',1,Date.now())[0],counts={...h.counts,katana:h.counts.katana+1};
 await db.doc(W.ownerPath(row.actor)+'/allocations/'+a.id).set(a);await ownerRef.update({counts,revision:1});await farmRef.update({'farm.katana':counts.katana,'farm.weaponInstanceRevision':1});
 assert.ok((await E.farm(ro,row)).issues.includes('PURCHASE_RECEIPT_NOT_VERIFIED'));
 await db.doc('ops_farm_transactions/'+source).set({uid:row.actor.uid,groupId:row.actor.groupId,accountId:row.actor.accountId,response:{transactionId:source,action:'buyWeapon'}});
 assert.deepEqual((await E.farm(ro,row)).issues,[]);assert.equal((await E.farm(ro,row)).counts.katana,2);
 const active=db.doc('ops_farm_active/'+D.hash(row.actor.uid+':'+row.actor.groupId));await active.set({result:null});assert.ok((await E.farm(ro,row)).issues.includes('BATTLE_IN_PROGRESS_OR_UNPROVEN_SETTLEMENT'));await active.delete();
 await farmRef.update({'farm.katana':99});assert.ok((await E.farm(ro,row)).issues.includes('CURRENT_FARM_HEADER_PROJECTION_MISMATCH'));
});
test('actual Firestore: eight-scope server preview validates configs and members, writes no release/requests/audits; bad config and stale revision reject',async()=>{
 const f=await setup(),rows=[...f.rows,f.priorRows[0],f.priorRows[5]],actors=rows.map(r=>r.actor);
 const version='demo-seven-config';for(const[pointer,collection,config]of [
  ['refining','ops_refinement_versions',require('../game-admin/functions/refinement-core.cjs').defaults(version)],
  ['refinement-stones','ops_refinement_stone_versions',require('../game-admin/functions/refinement-stone-rewards.cjs').defaults(version)],
  ['refinement-reset','ops_refinement_reset_versions',require('../game-admin/functions/refinement-reset-config.cjs').defaults(version)]]){
  if(pointer==='refinement-stones')delete config.chests.raven; // Existing immutable pre-raven version must still validate without republishing.
  await db.doc('ops_game_config/'+pointer).set({schemaVersion:1,revision:1,activeVersion:version});await db.doc(collection+'/'+version).set({...config,contentHash:D.fingerprint(config)});
 }
 const release=(await db.doc('ops_refinement_release/current').get()).data(),before={release:{config:{schemaVersion:1,flags:release.flags,allowlist:release.allowlist},revision:release.revision,version:release.version}},original=release.allowlist[0];
 // Reuse a valid demo V2 owner for original scope solely to exercise preview projection checks.
 const source=rows[0],farm=(await db.doc(source.farmPath).get()).data().farm,h=(await db.doc(W.ownerPath(source.actor)).get()).data();
 await db.doc('users/'+original.uid).set({accountId:original.accountId});await db.doc('groups/'+original.groupId).set({members:[original.accountId]});await db.doc(W.farmPath(original)).set({farm});
 await db.doc(W.ownerPath(original)).set({...h,ownerId:W.scope(original),profileId:original.uid,accountId:original.accountId,groupId:original.groupId});
 const collections=['ops_refinement_release_requests','ops_refinement_release_versions','ops_audit'];const snapshots=await Promise.all(collections.map(p=>db.collection(p).get()));
 const assetBefore=await Promise.all(rows.map(r=>db.doc(r.farmPath).get()));
 const payload=E.proposal(before,actors),preview=await E.preview(E.readOnly(db),payload);assert.equal(preview.config.allowlist.length,8);assert.equal(preview.nextRevision,5);assert.equal(preview.confirmationHash,D.fingerprint({config:preview.config,reason:payload.reason,expectedRevision:4,previousVersion:release.version}));
 assert.deepEqual((await db.doc('ops_refinement_release/current').get()).data(),release);
 assert.deepEqual((await Promise.all(rows.map(r=>db.doc(r.farmPath).get()))).map(s=>s.data()),assetBefore.map(s=>s.data()));
 for(let i=0;i<collections.length;i++)assert.deepEqual((await db.collection(collections[i]).get()).docs.map(s=>s.data()),snapshots[i].docs.map(s=>s.data()));
 await assert.rejects(E.preview(E.readOnly(db),{...payload,expectedRevision:3}),/重新預覽/);
 await db.doc('ops_refinement_stone_versions/'+version).update({contentHash:'changed'});await assert.rejects(E.preview(E.readOnly(db),payload),/材料版本/);
});
test('actual Firestore: controls bind all three receipts, live release immutable version and three config hashes; changed receipt rejects',async()=>{
 const version='demo-seven-controls';
 for(const[pointer,collection,config]of [
  ['refining','ops_refinement_versions',require('../game-admin/functions/refinement-core.cjs').defaults(version)],
  ['refinement-stones','ops_refinement_stone_versions',require('../game-admin/functions/refinement-stone-rewards.cjs').defaults(version)],
  ['refinement-reset','ops_refinement_reset_versions',require('../game-admin/functions/refinement-reset-config.cjs').defaults(version)]]){
  await db.doc('ops_game_config/'+pointer).set({schemaVersion:1,revision:1,activeVersion:version});await db.doc(collection+'/'+version).set({...config,contentHash:D.fingerprint(config)});
 }
 const original={uid:'control-original',groupId:'control-group',accountId:'control-account'},config={schemaVersion:1,flags:E.FLAGS,allowlist:[original]},release={...config,revision:4,version:'controls-release',contentHash:D.fingerprint(config)};
 await db.doc('ops_refinement_release/current').set(release);await db.doc('ops_refinement_release_versions/'+release.version).set({...release,before:{}});
 await db.doc('ops_game_config/combat').set({revision:1,weapons:{katana:{attack:100,criticalRate:5,chainCriticalRate:5}},monsters:{raven:{hp:50000}}});
 await db.doc('ops_identity_state/global').set({ready:true,farmReady:true});
 const prior=[{planHash:'first-plan',batchPlanHash:'first-batch'},{planHash:'second-plan',batchPlanHash:'second-batch'}];
 for(const p of prior){const receipt={...p,status:'complete',mode:'migrate'};await db.doc('ops_weapon_migration_batch_runs/'+p.batchPlanHash).set(receipt);p.receiptHash=D.fingerprint(receipt);}
 const claim={planHash:E.THIRD.plan,batchPlanHash:E.THIRD.batch,status:'complete',mode:'migrate',attemptId:'completed-third'};
 await db.doc('ops_weapon_migration_batch_runs/'+E.THIRD.batch).set(claim);
 await db.doc('ops_weapon_migration_rollout_slots/second-fixture-family').set({planHash:'second-plan',batchPlanHash:'second-batch'});
 await db.doc('ops_weapon_migration_rollout_slots/third-after-second-batch').set({...claim});
 const context={claim,loaded:{design:{plan:{requiredRelease:{version:release.version,revision:4},originalFarmExcluded:W.scope(original),priorReceipts:prior,secondFamilyHash:'fixture-family',previousPlanHash:'second-plan',previousBatchPlanHash:'second-batch'}}}};
 const result=await E.controls(E.readOnly(db),context);assert.equal(result.receipts.length,3);assert.equal(result.config.stones.config.version,version);
 await db.doc('ops_weapon_migration_batch_runs/first-batch').update({unexpected:true});await assert.rejects(E.controls(E.readOnly(db),context),/RECEIPT_CHANGED/);
 await db.doc('ops_weapon_migration_batch_runs/first-batch').update({unexpected:require('../scripts/firebase-admin-sdk.cjs')('firebase-admin/firestore').FieldValue.delete()});
 await db.doc('ops_refinement_release_versions/'+release.version).update({reason:'tampered'});await assert.rejects(E.controls(E.readOnly(db),context),/IMMUTABLE_RELEASE_MISMATCH/);
});
