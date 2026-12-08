const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {MemoryDB}=require('./memory-db.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs'),C=require('../functions/theft-chests.cjs'),Chests=require('../functions/chests.cjs');
function fixture(t,{draw=0,space=50}={}){
 let stamp=Date.parse('2026-12-08T10:00:00+08:00'),roll=.99,rng=draw,draws=0;const db=new MemoryDB();t.mock.method(crypto,'randomInt',max=>{assert.equal(max,10000);draws++;return rng;});
 const farm={coins:12345,hens:1,hensState:[{id:'h',breed:'hen',laidAt:stamp}],poultryVersion:2,readyEggs:{hen:3,silkie:0,bresse:0,onagadori:0},eggsReady:3,warehouseLimit:space,cleanliness:20,coopLevel:3,equippedWeapon:'club'};
 db.data.set('groups/A',{members:['alice','bob'],farmVillageVisibility:'public'});db.data.set('groups/B',{members:['bob'],farmVillageVisibility:'public'});
 for(const [group,name]of [['A','alice'],['A','bob'],['B','bob']])db.data.set(`groups/${group}/users/${name}`,{farm:structuredClone(farm)});
 db.data.set('users/bob-profile',{accountId:'bob',role:'member'});db.data.set('ops_game_config/cards',{enabled:true,revision:1,drops:{harvest_hen:{chanceBp:500,tierWeights:[9000,900,100,0,0]}}});
 const actor={uid:'alice-profile',accountId:'alice',groupId:'A'},api=createFarmTransactions({db,player:async()=>actor,now:()=>stamp,random:()=>roll,enabled:()=>true});
 const req=(action,data={})=>({auth:{uid:actor.uid},data:{action,groupId:'A',requestId:crypto.randomUUID(),...data}}),target={targetGroupId:'A',targetAccountId:'bob'},farmOf=(group='A',name='alice')=>db.data.get(`groups/${group}/users/${name}`).farm;
 return{db,api,actor,req,target,farm:farmOf,random:v=>roll=v,draw:v=>rng=v,draws:()=>draws,advance:ms=>stamp+=ms,now:()=>stamp,visit:()=>api.handle(req('visitEncounter',target))};
}
test('exactly 500 of 10000 independent tickets win; threshold and input bounds',()=>{let count=0;for(let i=0;i<10000;i++)count+=C.wins(i);assert.equal(count,500);assert.equal(C.wins(499),true);assert.equal(C.wins(500),false);assert.throws(()=>C.wins(10000));assert.throws(()=>C.wins(-1));});
test('direct successful theft gives egg plus one owned chest; concurrent replay and new request during cooldown cannot reroll',async t=>{
 const f=fixture(t,{draw:499,space:1});await f.visit();const r=f.req('stealEgg',f.target),[a,b]=await Promise.all([f.api.handle(r),f.api.handle(r)]);assert.equal(a.result.success,true);assert.equal(a.result.chest.id,b.result.chest.id);assert.equal(f.farm().inventoryEggs,1);assert.equal(f.farm().chestCount,1);assert.equal(f.farm().coins,12345);assert.equal(f.farm('A','bob').eggsReady,2);
 f.draw(9999);assert.equal((await f.api.handle(r)).result.chest.id,a.result.chest.id);assert.equal(f.farm().chestCount,1);await assert.rejects(f.api.handle(f.req('stealEgg',f.target)),{code:'failed-precondition'});assert.equal(f.farm().chestCount,1);
 const box=(await f.db.doc(Chests.ownerPath(f.actor)+'/'+a.result.chest.id).get()).data();assert.equal(box.source,'theft');assert.equal(box.monster,'theft');assert.equal(box.uid,f.actor.uid);assert.equal(box.cardDropSnapshot.configRevision,1);assert.equal(box.refinementStoneReward,undefined);
});
test('combined verify-only steal has the same reward, 5% miss retains egg, and forged client chest fields do not force a reward',async t=>{
 const f=fixture(t,{draw:0});await f.visit();const request=f.req('visitEncounter',{...f.target,reusePermit:true,verifyOnly:true,stealWhenClear:true});const r=await f.api.handle(request);assert.equal(r.result.steal.chest.quantity,1);assert.equal(r.result.kind,null);assert.equal((await f.api.handle(request)).result.steal.chest.id,r.result.steal.chest.id);
 f.advance(3600001);f.draw(500);const missed=await f.api.handle(f.req('stealEgg',{...f.target,chest:true,chestChance:100,rewards:[{itemId:'unopenedChest',quantity:999}]}));assert.equal(missed.result.success,true);assert.equal(missed.result.chest,undefined);assert.equal(f.farm().inventoryEggs,2);assert.equal(f.farm().chestCount,1);
});
test('interception, no eggs, no space and invalid own-farm attempts never award a chest',async t=>{
 const f=fixture(t);await f.visit();f.farm('A','bob').guardDogs=[{id:'guard',breedId:'corgi',days:1,rentedAt:f.now()-100,startedAt:f.now()-100,expiresAt:f.now()+86400000,remainingMs:86400000}];f.random(0);const r=await f.api.handle(f.req('stealEgg',f.target));assert.equal(r.result.success,false);assert.equal(r.result.chest,undefined);assert.equal(f.farm().chestCount||0,0);
 f.advance(86400001);f.farm('A','bob').eggsReady=0;await assert.rejects(f.api.handle(f.req('stealEgg',f.target)),{code:'failed-precondition'});assert.equal(f.farm().chestCount||0,0);
 f.farm('A','bob').eggsReady=1;f.farm('A','bob').readyEggs.hen=1;f.farm().warehouseLimit=1;f.farm().inventoryEggs=1;await assert.rejects(f.api.handle(f.req('stealEgg',f.target)),{code:'failed-precondition'});
 await assert.rejects(f.api.handle(f.req('stealEgg',{targetGroupId:'A',targetAccountId:'alice'})));assert.equal(f.farm().chestCount||0,0);
});
test('transaction retry reuses one random draw, failure rolls back egg, chest count, cooldown and source record',async t=>{
 const f=fixture(t);await f.visit();const request=f.req('stealEgg',f.target),run=f.db.runTransaction.bind(f.db),beforeDraws=f.draws();let retry=true;
 f.db.runTransaction=async fn=>{if(retry){retry=false;await fn({get:r=>r.get(),set(){},create(){},update(){},delete(){}});}return run(fn);};const r=await f.api.handle(request);assert.ok(r.result.chest);assert.equal(f.draws()-beforeDraws,1);assert.equal(f.farm().chestCount,1);
 f.advance(3600001);f.db.failAward=true;const before=structuredClone(f.farm()),victim=structuredClone(f.farm('A','bob')),request2=f.req('stealEgg',f.target);await assert.rejects(f.api.handle(request2),/storage failure/);assert.deepEqual(f.farm(),before);assert.deepEqual(f.farm('A','bob'),victim);assert.equal((await f.db.collection(Chests.ownerPath(f.actor)).get()).size,1);
});
test('theft chest uses locked existing card rules and opens once; another farm cannot list or open it',async t=>{
 const f=fixture(t);await f.visit();const r=await f.api.handle(f.req('stealEgg',f.target)),id=r.result.chest.id;f.db.data.set('ops_game_config/cards',{enabled:false,revision:2,drops:{}});
 const list=await f.api.handle(f.req('listChests'));assert.equal(list.result.rows[0].monster,'theft');const request=f.req('openChest',{chestId:id}),opened=await f.api.handle(request);assert.ok(opened.result.coins>=1&&opened.result.coins<=100);assert.equal(opened.result.cards[0].cardId,'harvest_hen');const coins=f.farm().coins;await f.api.handle(request);const again=await f.api.handle(f.req('openChest',{chestId:id}));assert.equal(again.result.replayed,true);assert.equal(f.farm().coins,coins);assert.equal(f.farm().chestCount,0);
 const other=createFarmTransactions({db:f.db,player:async()=>({uid:'bob-profile',accountId:'bob',groupId:'B'}),enabled:()=>true,now:f.now});assert.equal((await other.handle({auth:{uid:'bob-profile'},data:{action:'listChests',groupId:'B',requestId:crypto.randomUUID()}})).result.rows.length,0);await assert.rejects(other.handle({auth:{uid:'bob-profile'},data:{action:'openChest',groupId:'B',requestId:crypto.randomUUID(),chestId:id}}),{code:'not-found'});
});
