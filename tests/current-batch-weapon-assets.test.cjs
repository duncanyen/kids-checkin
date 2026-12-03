const test=require('node:test'),assert=require('node:assert/strict');
const {validateCurrent,argumentsFor}=require('../scripts/review-current-batch-weapon-assets.cjs');
const W=require('../game-admin/functions/weapon-repository.cjs'),D=require('../game-admin/functions/domain.cjs');
function fixture(){
 const actor={uid:'offline-profile',groupId:'offline-group',accountId:'offline-account'},expectedCounts=Object.fromEntries(W.WEAPON_IDS.map(id=>[id,id==='ironhammer'?1:0])),scopeHash=W.scope(actor);
 const farm={...expectedCounts,equippedWeapon:'ironhammer',equippedBow:null,weaponSchemaVersion:2,weaponMigrationState:'complete',weaponGeneration:'offline-generation',weaponInstanceRevision:0};
 const row={actor,scopeHash,generation:'offline-generation',expectedCounts,sourceFingerprint:W.signature(farm)};
 const h={schemaVersion:2,instanceIdVersion:2,ownerId:scopeHash,profileId:actor.uid,groupId:actor.groupId,accountId:actor.accountId,generation:row.generation,status:'active',counts:{...expectedCounts},revision:0,equippedWeapon:'ironhammer',equippedBow:null,equippedBowInstanceId:null,createdAt:100};
 const allocations=W.allocations(actor,h,'migration','ironhammer',1,100).map(a=>({...a,documentId:a.id}));h.equippedMeleeInstanceId=allocations[0].id+'_0';
 const j={generation:row.generation,instanceIdVersion:2,status:'active',fingerprint:row.sourceFingerprint,counts:{...expectedCounts},completed:1,allocationCount:1,validatedCounts:{...expectedCounts}};
 return{row,farm,h,j,allocations,states:[],W,D};
}
test('unchanged migrated farm has coherent current structure',()=>assert.deepEqual(validateCurrent(fixture()).issues,[]));
test('legitimate new purchase and equip can change old fingerprint without corrupting current assets',()=>{
 const f=fixture(),source='a'.repeat(64),a=W.allocations(f.row.actor,f.h,source,'katana',1,200)[0];f.allocations.push({...a,documentId:a.id});
 f.farm.katana=f.h.counts.katana=1;f.farm.equippedWeapon=f.h.equippedWeapon='katana';f.h.equippedMeleeInstanceId=a.id+'_0';f.farm.weaponInstanceRevision=f.h.revision=2;
 const r=validateCurrent(f);assert.deepEqual(r.issues,[]);assert.equal(r.sourceChanged,true);assert.deepEqual(r.receiptSources,[source]);
});
test('removed instance is excluded from live count; equipping it is rejected',()=>{
 const f=fixture();f.allocations[0].removed=[0];f.farm.ironhammer=f.h.counts.ironhammer=0;f.farm.equippedWeapon=f.h.equippedWeapon='club';f.h.equippedMeleeInstanceId=W.clubId(f.row.actor);
 assert.deepEqual(validateCurrent(f).issues,[]);f.h.equippedMeleeInstanceId=f.allocations[0].id+'_0';assert.ok(validateCurrent(f).issues.includes('CURRENT_EQUIPPED_INSTANCE_INVALID'));
});
test('duplicate removals, projection mismatch, changed immutable allocation and wrong generation are blocked',()=>{
 for(const [mutate,code] of [
 [f=>f.allocations[0].removed=[0,0],'INVALID_ALLOCATION'],
 [f=>f.farm.ironhammer=2,'CURRENT_FARM_HEADER_PROJECTION_MISMATCH'],
 [f=>f.allocations[0].createdAt=999,'ORIGINAL_ALLOCATION_CHANGED'],
 [f=>f.h.generation='other','GENERATION_MISMATCH'],
 [f=>f.j.completed=0,'ORIGINAL_JOURNAL_PROGRESS_MISMATCH'],
 [f=>f.states=[{}],'REFINEMENT_STATE_REQUIRES_SEPARATE_REVIEW']
 ]){const f=fixture();mutate(f);assert.ok(validateCurrent(f).issues.includes(code),code);}
});
test('allocation query cap and unknown award sources require review',()=>{
 const f=fixture();f.allocations=Array.from({length:501},()=>f.allocations[0]);assert.ok(validateCurrent(f).issues.includes('ALLOCATION_QUERY_LIMIT_REACHED'));
 const g=fixture();g.allocations[0].source='unexpected';assert.ok(validateCurrent(g).issues.includes('UNKNOWN_ALLOCATION_SOURCE_REQUIRES_REVIEW'));
});
test('write/resume arguments are never supported',()=>{
 for(const action of ['migrate','resume','rollback'])assert.throws(()=>argumentsFor(['--operation',action]),/READ_ONLY_ARGUMENTS_REQUIRED/);
});
