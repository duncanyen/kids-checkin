const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),R=require('../scripts/review-single-farm-paid-opening.cjs'),A=require('../scripts/audit-single-farm-refinement.cjs'),{releaseFixture}=require('../game-admin/tests/helpers/release-fixture.cjs');
async function fixture(){
 const f=await releaseFixture(),M=R.modules(path.resolve('.'));await f.publishRelease({schemaVersion:1,flags:R.OPEN_FLAGS,allowlist:[f.actor]});
 for(let i=0;i<9;i++){const q=await f.quote();await f.execute(q);}
 await f.pause(false);const ref=f.db.doc('ops_refinement_release/current'),p=(await ref.get()).data();await ref.set({...p,version:A.PAUSED,revision:3});return{f,M};
}
test('actual isolated nine successful refinements reconcile 35000 coins and 16 stones without modifying data',async()=>{
 const {f,M}=await fixture(),before=JSON.stringify([...f.db.data]),{result:r}=await A.snapshot(f.db,f.actor,M,null);assert.equal(JSON.stringify([...f.db.data]),before);assert.deepEqual(r.errors,[]);assert.equal(r.pausedVerified,true);assert.equal(r.ironhammers[0].refineLevel,9);assert.deepEqual(r.totals.success,{coins:35000,stones:16});assert.deepEqual(r.totals.failure,{coins:0,stones:0});assert.equal(r.ironhammers[0].stats.attack,300);assert.equal(r.transactions.length,9);assert.ok(r.gaps.includes('FULL_COIN_AND_STONE_HISTORY_NOT_PROVEN_BY_PARTIAL_SOURCE_RECORDS'));
});
test('missing wallet and tampered wallet are detected, never inferred from a high current balance',async()=>{
 for(const mutate of [async(f,M)=>{const [id]=[...f.db.data].find(([p])=>p.startsWith('ops_refinement_wallet/'));f.db.data.delete(id);},async(f,M)=>{const [id,w]=[...f.db.data].find(([p])=>p.startsWith('ops_refinement_wallet/'));f.db.data.set(id,{...w,after:{...w.after,coins:w.after.coins+1}});}]){const {f,M}=await fixture();await mutate(f,M);const {result:r}=await A.snapshot(f.db,f.actor,M,null);assert.equal(r.status,'ASSET_RECONCILIATION_REVIEW_REQUIRED');assert.ok(r.errors.some(e=>/WALLET/.test(e)));}
});
test('foreign membership stops before history queries; wrong pause state is an explicit error',async()=>{
 const {f,M}=await fixture();const ref=f.db.doc('ops_refinement_release/current'),old=(await ref.get()).data(),config={schemaVersion:old.schemaVersion,allowlist:old.allowlist,flags:{...old.flags,refinement:true}};await ref.set({...old,...config,contentHash:M.D.fingerprint(config)});assert.equal((await A.snapshot(f.db,f.actor,M,null)).result.pausedVerified,false);
 await f.db.doc('groups/'+f.actor.groupId).set({members:[]});await assert.rejects(A.snapshot(f.db,f.actor,M,null),/MEMBERSHIP_MISMATCH/);
});
test('source queries exclude another group and do not fabricate a full balance proof; apply CLI is rejected',async()=>{
 const {f,M}=await fixture();await f.db.doc('ops_daily_grants/other').set({uid:f.actor.uid,groupId:'foreign',accountId:f.actor.accountId,response:{refinementStoneReward:{quantity:999}}});await f.db.doc('ops_redemptions/own').set({uid:f.actor.uid,groupId:f.actor.groupId,accountId:f.actor.accountId,rewards:[{kind:'coins',amount:500000}],refinementStoneReward:{quantity:30},createdAt:f.clock.stamp});const {result:r}=await A.snapshot(f.db,f.actor,M,null);assert.equal(r.stoneSourceQuantity,30);assert.equal(r.recordedGiftCoins,500000);assert.equal(r.sourceRecordCounts.daily,0);await assert.rejects(A.main(['--apply']),/READ_ONLY_ARGUMENTS_ONLY/);
});
test('resumed farm observation accepts revision >=4 with exact single-farm flags, retains earned stats and skips old battle history',async()=>{
 const {f,M}=await fixture();await f.publishRelease({schemaVersion:1,flags:R.OPEN_FLAGS,allowlist:[f.actor]});const before=JSON.stringify([...f.db.data]),{result:r}=await A.snapshot(f.db,f.actor,M,null,{observeOpen:true});assert.equal(r.status,'SINGLE_FARM_OBSERVATION_CHECKS_PASSED_WITH_LIMITATIONS');assert.equal(r.admissionVerified,true);assert.equal(r.pausedVerified,false);assert.equal(r.currentRelease.revision,4);assert.equal(r.battleHistoryRescanned,false);assert.equal(r.sourceRecordCounts.farmTransactions,0);assert.equal(r.ironhammers[0].stats.attack,300);assert.equal(JSON.stringify([...f.db.data]),before);assert.equal(r.featureActivation,false);
});
test('observation cannot accept a paused release, added farm, or reset enablement',async()=>{
 for(const change of [async()=>{},async(f,M)=>{const ref=f.db.doc('ops_refinement_release/current'),p=(await ref.get()).data(),c={schemaVersion:1,flags:R.OPEN_FLAGS,allowlist:[f.actor,{...f.actor,groupId:'other'}]};await ref.set({...p,...c,revision:4,contentHash:M.D.fingerprint(c)});},async(f,M)=>{await f.publishRelease({...f.releaseConfig(),flags:{...R.OPEN_FLAGS,reset:true}});}]){const {f,M}=await fixture();await change(f,M);const {result:r}=await A.snapshot(f.db,f.actor,M,null,{observeOpen:true});assert.equal(r.admissionVerified,false);assert.ok(r.errors.includes('SINGLE_FARM_OPEN_RELEASE_NOT_VERIFIED'));}
});
