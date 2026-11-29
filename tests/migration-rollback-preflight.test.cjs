const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {MemoryDB}=require('../game-admin/tests/memory-db.cjs'),J=require('../scripts/lib/weapon-migration-job.cjs'),W=require('../game-admin/functions/weapon-repository.cjs'),D=require('../game-admin/functions/domain.cjs');
async function fixture(){
 const db=new MemoryDB(),a={uid:'synthetic-profile',groupId:'synthetic-group',accountId:'synthetic-account'};
 await db.doc('users/'+a.uid).set({accountId:a.accountId});await db.doc('groups/'+a.groupId).set({members:[a.accountId]});
 await db.doc(W.farmPath(a)).set({farm:{battleaxe:1,huntingbow:1,equippedWeapon:'battleaxe',equippedBow:'huntingbow',coins:1000,eggs:3}});
 const project='demo-nexus-private-farm',plan=await J.buildPlan({db,project,actors:[a],runId:crypto.randomUUID()}),job=J.createJob({db,plan,project});
 assert.equal((await job.run({maxBatches:5})).complete,true);return{db,a,job};
}
test('synthetic two-weapon scope activates exact axe/bow and retains both equipped +0 instances',async()=>{
 const{db,a,job}=await fixture(),h=(await db.doc(W.ownerPath(a)).get()).data();assert.equal(h.counts.battleaxe,1);assert.equal(h.counts.huntingbow,1);
 assert.notEqual(h.equippedMeleeInstanceId,h.equippedBowInstanceId);assert.equal(h.revision,0);assert.equal((await job.run({operation:'verify'})).complete,true);
});
test('revision0 rollback preserves post-migration coins and egg progress, not old whole-farm snapshot',async()=>{
 const{db,a,job}=await fixture(),ref=db.doc(W.farmPath(a));await ref.update({farm:{...(await ref.get()).data().farm,coins:1777,eggs:8}});
 assert.equal((await job.run({operation:'rollback'})).complete,true);const farm=(await ref.get()).data().farm;
 assert.equal(farm.coins,1777);assert.equal(farm.eggs,8);assert.equal(farm.battleaxe,1);assert.equal(farm.huntingbow,1);assert.equal(farm.weaponSchemaVersion,undefined);
});
test('real V2 equip works with admission false but makes revision0 rollback ineligible',async()=>{
 const{db,a,job}=await fixture(),repo=W.createWeaponRepository({db,enabled:()=>false});
 await db.runTransaction(async t=>{const ref=db.doc(W.farmPath(a)),before=(await t.get(ref)).data().farm,next={...before};
  const commit=await repo.prepareChange({t,actor:a,before,next,source:'synthetic-equip-transaction',stamp:Date.now(),action:'equipWeapon',p:{item:'club',instanceId:W.clubId(a),currentlyEquipped:false,expectedWeaponRevision:0}});
  t.update(ref,{farm:next});commit();});
 assert.equal((await db.doc(W.ownerPath(a)).get()).data().revision,1);
 const before=JSON.stringify([...db.data]);const result=await job.run({operation:'rollback'});assert.equal(result.complete,false);assert.equal(JSON.stringify([...db.data]),before);
});
for(const mode of ['active-battle','input-protocol'])test(mode+' blocks rollback without changing assets',async()=>{
 const{db,a,job}=await fixture();
 if(mode==='active-battle')await db.doc('ops_farm_active/'+D.hash(a.uid+':'+a.groupId)).set({id:'synthetic-battle'});
 else{const ref=db.doc(W.ownerPath(a));await ref.update({combatInputProtocol:1});}
 const before=JSON.stringify([...db.data]);assert.equal((await job.run({operation:'rollback'})).complete,false);assert.equal(JSON.stringify([...db.data]),before);
});
