const test=require('node:test'),assert=require('node:assert/strict'),R=require('../scripts/review-legacy-farms-readonly.cjs'),{fixture,fakeDB,M}=require('./helpers/legacy-review-fixture.cjs');
const go=(f,extra={})=>R.collect({...f,db:fakeDB(f.data),...extra});
test('two groups sharing an account resolve the real profile separately without writing or reading balances',async()=>{
 const f=fixture(),before=JSON.stringify([...f.data]),db=fakeDB(f.data),r=await go(f,{db});
 assert.equal(r.summary.status,'DRY_RUN_CHECKS_PASSED_NOT_AUTHORIZED');assert.equal(r.summary.cleanFarms,2);assert.equal(r.summary.cleanFarmWeaponTotals.mace,3);assert.equal(new Set(r.results.map(x=>x.scopeHash)).size,2);assert.ok(r.results.every(x=>x.actor.uid==='actual-profile'&&x.readTime));
 assert.equal(JSON.stringify([...f.data]),before);assert.equal(db.writes(),0);assert.doesNotMatch(JSON.stringify(r),/DO_NOT_READ|12345/);assert.ok(r.results.every(x=>!Object.hasOwn(x.projectedSnapshot.farm,'coins')&&!Object.hasOwn(x.projectedSnapshot.farm,'refinementStones')));assert.equal(r.summary.releaseApproval,false);
});
test('missing or duplicate profile IDs cannot be guessed from the account or admin UID',async()=>{
 for(const duplicate of [false,true]){const f=fixture();if(duplicate)f.data.set('users/duplicate',{accountId:'same-account',role:'removed'});else f.data.delete('users/actual-profile');const r=await go(f);assert.equal(r.summary.cleanFarms,0);assert.equal(r.summary.blockedFarms,2);assert.ok(Object.keys(r.summary.issueCounts).some(k=>k.startsWith('PROFILE_')));}
});
test('membership removal, active battles, orphan instance state and migration remnants block their farms',async()=>{
 const f=fixture(),[a,b]=f.actors;f.data.set('groups/A',{members:[]});f.data.set(M.W.ownerPath(a)+'/states/old',{ownerId:M.W.scope(a),successfulRefineCost:{coins:999}});f.data.set('ops_farm_active/'+M.D.hash(b.uid+':'+b.groupId),{result:null,coins:111});f.data.set('ops_refining_migrations/'+M.W.scope(b),{status:'rolled-back'});const r=await go(f);
 for(const issue of ['NOT_A_CURRENT_GROUP_MEMBER','EXISTING_STATES_REQUIRES_RECONCILIATION','BATTLE_IN_PROGRESS_OR_UNPROVEN_SETTLEMENT','EXISTING_MIGRATION_JOURNAL_REQUIRES_REVIEW'])assert.equal(r.summary.issueCounts[issue],1);
 assert.equal(r.summary.status,'REVIEW_REQUIRED');assert.equal(r.summary.complete,true);assert.doesNotMatch(JSON.stringify(r),/successfulRefineCost|999|111/);
});
test('changed quantities/equipment or a newly migrated farm require another review',async()=>{
 const f=fixture();f.data.get(f.rows[0].path).farm.mace=3;Object.assign(f.data.get(f.rows[1].path).farm,{weaponSchemaVersion:2,weaponGeneration:'new-generation'});const r=await go(f);assert.equal(r.summary.issueCounts.WEAPONS_OR_EQUIPMENT_CHANGED_SINCE_INVENTORY,1);assert.equal(r.summary.issueCounts.FARM_NO_LONGER_CLEAN_LEGACY,1);assert.ok(r.results[0].inspection.fingerprint);
});
test('invalid weapon equipment is isolated, while a settled battle does not expose its reward values',async()=>{
 const f=fixture();f.data.get(f.rows[0].path).farm.mace=-1;const a=f.actors[1];f.data.set('ops_farm_active/'+M.D.hash(a.uid+':'+a.groupId),{result:{outcome:'win',coins:12345}});const r=await go(f);assert.equal(r.summary.cleanFarms,1);assert.equal(r.summary.issueCounts.INVALID_WEAPON_COUNTS_OR_EQUIPMENT,1);assert.doesNotMatch(JSON.stringify(r),/12345/);
});
test('a release change before or during the batch stops further reading and never grants admission',async()=>{
 const f=fixture();await assert.rejects(go(f,{expectedRelease:{...f.expectedRelease,revision:5}}),/CURRENT_SINGLE_FARM_RELEASE_CHANGED/);
 const r=await go(f,{onRow:()=>{f.data.get('ops_refinement_release/current').version='release-changed';}});assert.equal(r.summary.complete,false);assert.equal(r.summary.checkedFarms,1);assert.equal(r.summary.unreadFarms,1);assert.equal(r.summary.finalReleaseVerified,false);assert.equal(r.summary.featureActivation,false);
});
test('inventory selection requires fresh, complete, unique, internally matching projected data',()=>{
 const f=fixture(),inventory={project:'homebasedb',farms:f.rows},summary={project:'homebasedb',status:'ROLLOUT_INVENTORY_REVIEW_ONLY',complete:true,currentAdmissionVerified:true,issues:[],checkedAt:new Date().toISOString(),farmDocuments:2,bySchema:{legacy:2,v2:0,staging:0,invalid:0,uninitialized:0},paidWeaponTotals:{...f.rows[0].counts,mace:3}};
 assert.equal(R.validateInventory(summary,inventory,M).length,2);
 assert.throws(()=>R.validateInventory({...summary,complete:false},inventory,M),/COMPLETE/);
 assert.throws(()=>R.validateInventory({...summary,checkedAt:'2020-01-01'},inventory,M),/24_HOURS/);
 assert.throws(()=>R.validateInventory(summary,{...inventory,farms:[f.rows[0],f.rows[0]]},M),/DUPLICATE/);
 assert.throws(()=>R.validateInventory({...summary,paidWeaponTotals:{...summary.paidWeaponTotals,mace:4}},inventory,M),/AGGREGATES/);
});
test('CLI refuses apply/migrate flags before loading any credentials or SDK',async()=>{await assert.rejects(R.main(['--apply']),/READ_ONLY_ARGUMENTS_ONLY/);assert.ok(R.FIELD_MASK.every(f=>!f.includes('coins')&&!f.includes('refinementStones')));});
