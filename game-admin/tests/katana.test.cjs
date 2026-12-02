const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const D=require('../functions/domain.cjs'),{MemoryDB}=require('./memory-db.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs');
function setup(){
 const db=new MemoryDB(),stamp=Date.now(),actor={uid:'profile',groupId:'A',accountId:'alice'};
 const farm={coins:1000000,hens:1,hensState:[{id:'h',breed:'hen',laidAt:stamp}],poultryVersion:2,readyEggs:{hen:0,silkie:0,bresse:0,onagadori:0},eggsReady:0,coopLevel:3,warehouseLimit:100,cleanliness:0};
 db.data.set('groups/A',{members:['alice'],farmVillageVisibility:'public'});db.data.set('groups/A/users/alice',{farm});
 const api=createFarmTransactions({db,player:async()=>actor,now:()=>stamp,random:()=>.99,enabled:()=>true});
 const req=(action,data={})=>({auth:{uid:'profile'},data:{action,groupId:'A',requestId:crypto.randomUUID(),...data}});
 return{db,api,req,stamp,farm:()=>db.data.get('groups/A/users/alice').farm};
}
test('katana buys at server price 30000 and sells at 15000, with request replay charged only once',async()=>{
 const f=setup(),purchase=f.req('buyWeapon',{item:'katana',quantity:1,price:1,purchasable:false});
 await f.api.handle(purchase);await f.api.handle(purchase);assert.equal(f.farm().coins,970000);assert.equal(f.farm().katana,1);
 await f.api.handle(f.req('equipWeapon',{item:'katana',currentlyEquipped:false}));assert.equal(f.farm().equippedWeapon,'katana');
 await assert.rejects(f.api.handle(f.req('sellItem',{item:'katana',quantity:1})),/卸下/);
 await f.api.handle(f.req('equipWeapon',{item:'katana',currentlyEquipped:true}));assert.equal(f.farm().equippedWeapon,'club');
 const sell=f.req('sellItem',{item:'katana',quantity:1,price:999999});await f.api.handle(sell);await f.api.handle(sell);assert.equal(f.farm().coins,985000);assert.equal(f.farm().katana,0);
 await assert.rejects(f.api.handle(f.req('equipWeapon',{item:'katana',currentlyEquipped:false})),/倉庫/);
});
test('insufficient funds and full warehouse reject katana purchase without debit; other weapons stay unchanged',async()=>{
 for(const [coins,worms,reason]of [[29999,0,/金幣/],[1000000,100,/倉庫/]]){const f=setup();Object.assign(f.farm(),{coins,worms});await assert.rejects(f.api.handle(f.req('buyWeapon',{item:'katana',quantity:1,price:1})),reason);assert.equal(f.farm().coins,coins);assert.equal(f.farm().katana,undefined);}
 const f=setup();await f.api.handle(f.req('buyWeapon',{item:'katana',quantity:2}));assert.equal(f.farm().coins,940000);assert.equal(f.farm().katana,2);await f.api.handle(f.req('buyWeapon',{item:'mace',quantity:1}));assert.equal(f.farm().coins,938000);assert.equal(f.farm().mace,1);
});
test('V2 katana purchases create independent instances; selling one keeps the other and existing refinement state',async()=>{
 const {releaseFixture}=require('./helpers/release-fixture.cjs'),f=await releaseFixture();await f.publishRelease(f.releaseConfig());const quote=await f.callProduction('previewRefinement',{instanceId:f.item.instanceId});await f.callProduction('refineWeapon',{instanceId:f.item.instanceId,quoteId:quote.quoteId,configVersion:quote.configVersion,expectedLevel:0});const retained=await f.state(),before=await f.farm();const id=crypto.randomUUID(),payload={item:'katana',quantity:2,price:1};await f.callProduction('buyWeapon',payload,id);await f.callProduction('buyWeapon',payload,id);assert.equal((await f.farm()).coins,before.coins-60000);
 const list=await f.callProduction('listWeapons',{weaponId:'katana'});assert.equal(list.rows.length,2);assert.notEqual(list.rows[0].instanceId,list.rows[1].instanceId);const row=list.rows[0],sell={item:'katana',quantity:1,instanceIds:[row.instanceId],expectedWeaponRevision:row.ownerRevision,price:999999},saleId=crypto.randomUUID();await f.callProduction('sellItem',sell,saleId);await f.callProduction('sellItem',sell,saleId);assert.equal((await f.farm()).coins,before.coins-45000);assert.equal((await f.callProduction('listWeapons',{weaponId:'katana'})).rows[0].instanceId,list.rows[1].instanceId);assert.deepEqual(await f.state(),retained);
});
test('legacy in-flight katana battles retain their old health and damage until settlement',async()=>{
 const {CONFIG}=require('../functions/farm-combat.cjs'),{LEGACY_ENEMY_HEALTH}=await import('../../js/farm/combat-rules.js');
 for(const [kind,hits]of Object.entries({wolf:1,tiger:1,mole:50,cobra:40,gorilla:10,giant:50})){
  const f=setup(),id='katana-'+kind,challenge={id,kind,groupId:'A',targetGroupId:'A',targetAccountId:'alice',startedAt:f.stamp-4000,approachEndsAt:f.stamp-1,deadline:f.stamp+60000,health:LEGACY_ENEMY_HEALTH[kind],attacks:{melee:0,ranged:0},milestone:50};
  f.farm().katana=1;f.farm().equippedWeapon='katana';if(['mole','cobra','giant'].includes(kind))f.farm()[kind+'Challenge']=challenge;
  f.db.data.set('ops_farm_active/'+D.hash('profile:A'),challenge);
  if(hits>1){const partial=await f.api.handle(f.req('battleAttack',{battleId:id,mode:'melee',count:hits-1}));assert.ok(partial.result.health>0,kind+' must survive one hit short');}
  const hit=f.req('battleAttack',{battleId:id,mode:'melee',count:1}),done=await f.api.handle(hit);assert.equal(done.result.health,0,kind);await f.api.handle(hit);
  const settled=await f.api.handle(f.req('battleSettle',{battleId:id}));assert.equal(settled.result.outcome,'win',kind);const item=CONFIG[kind].item;assert.equal(f.farm()[item],1);
  await f.api.handle(f.req('battleSettle',{battleId:id}));assert.equal(f.farm()[item],1);
 }
 for(const kind of ['dragon','eagle']){const f=setup();f.farm().katana=1;f.farm().equippedWeapon='katana';f.db.data.set('ops_farm_active/'+D.hash('profile:A'),{id:'flying',kind,groupId:'A',targetGroupId:'A',targetAccountId:'alice',startedAt:f.stamp-4000,deadline:f.stamp+60000,health:LEGACY_ENEMY_HEALTH[kind],attacks:{melee:0,ranged:0}});await assert.rejects(f.api.handle(f.req('battleAttack',{battleId:'flying',mode:'melee',count:1})),/無法攻擊/);}
});
test('existing operations reward and chest catalogs recognize the new weapon using its actual item ID',async()=>{
 assert.equal(D.rewards([{kind:'item',itemKey:'katana',amount:1}])[0].itemKey,'katana');assert.equal(D.ITEM_NAMES.katana,'武士刀');
 const product=(await require('../functions/chests.cjs').catalog()).find(item=>item.id==='katana');assert.equal(product.name,'武士刀');assert.equal(product.enabled,true);
 const f=await require('./fixture.cjs').fixture(),balance=await f.admin('gameBalance');assert.equal(balance.weapons.katana.buyPrice,30000);assert.equal(balance.weapons.katana.sellPrice,15000);
 assert.equal(balance.weapons.katana.purchasable,true);
 assert.deepEqual(balance.weaponHitCounts.katana,{wolf:1,tiger:1,dragon:null,gorilla:10,eagle:null,cobra:16,mole:10,giant:30,hornet:null,raven:null});
});
