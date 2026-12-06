const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const Cards=require('../functions/cards.cjs'),Chests=require('../functions/chests.cjs'),D=require('../functions/domain.cjs');
const {MemoryDB}=require('./memory-db.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs'),{createFarmRecovery}=require('../functions/farm-recovery.cjs'),{fixture:adminFixture}=require('./fixture.cjs');
function fixture(db=new MemoryDB()){
 let stamp=1700000000000;
 const actor={uid:'alice-profile',groupId:'A',accountId:'alice'},farmRef=db.doc('groups/A/users/alice');
 const farm={coins:1000,hens:1,hensState:[{id:'hen-1',breed:'hen',laidAt:stamp-7200000,isSick:false}],poultryVersion:2,readyEggs:{hen:0,silkie:0,bresse:0,onagadori:0},eggsReady:0,warehouseLimit:100,coopLevel:3,cleanliness:0,chestCount:0};
 db.data?.set(farmRef.path,{farm,keep:'preserve'});db.data?.set('groups/A',{members:['alice']});
 const player=async request=>{if(!request.auth)D.fail('unauthenticated','login');return{...actor,groupId:request.data.groupId||'A'};};
 const transactions=createFarmTransactions({db,player,now:()=>stamp,random:()=>0,cardRandomInt:()=>0,enabled:()=>true});
 const req=(action,payload={},id=crypto.randomUUID())=>({auth:{uid:'auth'},data:{action,groupId:'A',requestId:id,...payload}});
 const seed=async(counts,extra={})=>db.doc(Cards.ownerPath(actor)).set({schema:1,...actor,cards:{harvest_hen:counts},unlocked:{harvest_hen:counts.map(n=>n>0)},revision:0,...extra});
 const getFarm=async()=>(await farmRef.get()).data().farm;
 const getCards=async()=>(await db.doc(Cards.ownerPath(actor)).get()).data();
 const chest=async(id,snapshot)=>{await db.doc(Chests.ownerPath(actor)+'/'+id).set({id,...actor,status:'unopened',monster:'eagle',battleId:'battle-'+id,configRevision:1,snapshot:{dropRate:100,coins:{enabled:true,min:17,max:17},items:[]},...(snapshot?{cardDropSnapshot:snapshot}:{})});const f=await getFarm();await farmRef.update({farm:{...f,chestCount:f.chestCount+1}});};
 return{db,actor,player,transactions,req,seed,getFarm,getCards,farmRef,chest,now:()=>stamp,time:value=>stamp=value};
}
const snapshot=(chanceBp=500)=>({schema:1,catalogVersion:1,configRevision:1,drops:{harvest_hen:{chanceBp,tierWeights:[9000,900,100,0,0]}}});
test('default rollout is closed, exact 5% and 90/9/1 rules with no pity or high-tier direct drops',async()=>{
 const f=fixture(),m=await import('../functions/game/card-catalog.js');
 assert.deepEqual(m.CARD_RARITIES.map(r=>r.mergeCost),[3,3,3,2,null]);assert.deepEqual(m.CARD_TYPES.harvest_hen.values,[100,200,300,500,1000]);
 const r=await f.transactions.handle(f.req('listCards'));assert.equal(r.result.dropConfig.enabled,false);assert.deepEqual(r.result.cards.harvest_hen,[0,0,0,0,0]);
 for(const [ticket,tier]of [[0,0],[8999,0],[9000,1],[9899,1],[9900,2],[9999,2]])assert.equal((await Cards.draw(snapshot(),[[499,ticket]]))[0].tier,tier);
 assert.deepEqual(await Cards.draw(snapshot(),[[500,0]]),[]);assert.deepEqual(await Cards.draw(null,[]),[]);
 for(const patch of [{chanceBp:10001,tierWeights:[9000,900,100,0,0]},{chanceBp:500,tierWeights:[9000,900,99,1,0]},{chanceBp:500,tierWeights:[9000,900,99,0,0]}])await assert.rejects(Cards.validateConfig({enabled:true,drops:{harvest_hen:patch}}));
});
test('all four recipes consume exact quantities, keep collection unlocks and do not charge currency',async()=>{
 for(const [tier,cost,rate]of [[0,3,200],[1,3,300],[2,3,500],[3,2,1000]]){
  const f=fixture(),counts=[0,0,0,0,0];counts[tier]=cost;await f.seed(counts);const before=await f.getFarm();
  const r=await f.transactions.handle(f.req('mergeCards',{cardId:'harvest_hen',tier,expectedRevision:0,coins:999999,effect:999999}));
  const owner=await f.getCards();assert.equal(owner.cards.harvest_hen[tier],0);assert.equal(owner.cards.harvest_hen[tier+1],1);assert.equal(owner.unlocked.harvest_hen[tier],true);assert.equal(r.result.effects.productionSpeedBp,rate);assert.equal((await f.getFarm()).coins,before.coins);assert.equal(owner.revision,1);
 }
});
test('same request, concurrent calls and lost reply recovery cannot consume twice',async()=>{
 const f=fixture();await f.seed([6,0,0,0,0]);const request=f.req('mergeCards',{cardId:'harvest_hen',tier:0,expectedRevision:0});
 const out=await Promise.all([f.transactions.handle(request),f.transactions.handle(request),f.transactions.handle(request)]);
 assert.equal(out.filter(r=>r.replayed).length,2);assert.deepEqual((await f.getCards()).cards.harvest_hen,[3,1,0,0,0]);
 const again=await f.transactions.handle(request);assert.equal(again.replayed,true);
 const recovery=createFarmRecovery({db:f.db,player:f.player,now:f.now});const payload={cardId:'harvest_hen',tier:0,expectedRevision:0};
 const status=await recovery.handle(f.req('getFarmTransactionResult',{transactionId:request.data.requestId,originalAction:'mergeCards',originalPayload:payload}));assert.equal(status.result.status,'completed');
 await assert.rejects(f.transactions.handle(f.req('mergeCards',payload)),{code:'failed-precondition'});
 assert.deepEqual((await f.getCards()).cards.harvest_hen,[3,1,0,0,0]);
});
test('not enough cards, unknown kinds, max tier and active combat never consume',async()=>{
 const f=fixture();await f.seed([2,0,0,0,0]);
 for(const p of [{cardId:'harvest_hen',tier:0,expectedRevision:0},{cardId:'unknown',tier:0,expectedRevision:0},{cardId:'harvest_hen',tier:4,expectedRevision:0}])await assert.rejects(f.transactions.handle(f.req('mergeCards',p)));
 assert.deepEqual((await f.getCards()).cards.harvest_hen,[2,0,0,0,0]);await f.seed([3,0,0,0,0]);
 f.db.data.set('ops_farm_active/'+D.hash(f.actor.uid+':A'),{id:'active-battle',targetGroupId:'A',targetAccountId:'alice'});
 await assert.rejects(f.transactions.handle(f.req('mergeCards',{cardId:'harvest_hen',tier:0,expectedRevision:0})),{code:'failed-precondition'});assert.equal((await f.getCards()).cards.harvest_hen[0],3);
});
test('only highest owned tier applies; forged farm projection never increases server production',async()=>{
 const f=fixture();await f.seed([3,2,1,0,0]);const result=await f.transactions.handle(f.req('listCards'));assert.equal(result.result.effects.productionSpeedBp,300);
 await f.seed([3,2,1,0,1]);assert.equal((await f.transactions.handle(f.req('listCards'))).result.effects.productionSpeedBp,1000);
 await f.seed([0,0,0,0,0]);const raw=await f.getFarm();await f.farmRef.update({farm:{...raw,hensState:raw.hensState.map(h=>({...h,laidAt:f.now()-3.8*3600000})),cardProductionSpeedBp:1000}});
 const response=await f.transactions.handle(f.req('settlePoultry',{cardProductionSpeedBp:999999}));assert.equal((await f.getFarm()).eggsReady,0);
 assert.equal(response.action,'settlePoultry');
});
test('first acquisition settles old time without bonus; upgrade preserves fractional progress and full/sick clocks',async()=>{
 const P=await import('../functions/game/poultry.js'),f=fixture(),before=await f.getFarm(),stamp=f.now();
 const patch=P.changeProductionSpeed(before,1000,stamp),next={...before,...Object.fromEntries(Object.entries(patch).map(([k,v])=>[k.slice(5),v]))};
 assert.equal(next.eggsReady,0);const due=P.nextEggStatus(next,stamp).next.dueAt;assert.ok(Math.abs(due-stamp-7200000/1.1)<1);
 assert.equal(P.settlePoultry(next,due-1).ready.hen,0);assert.equal(P.settlePoultry(next,due+1).ready.hen,1);
 const almostDue={...before,hensState:[{...before.hensState[0],laidAt:stamp-3.8*3600000}]};assert.equal(P.changeProductionSpeed(almostDue,1000,stamp)['farm.eggsReady'],0);
 const offline={...before,hensState:[{...before.hensState[0],laidAt:stamp-8*3600000}]};assert.equal(P.changeProductionSpeed(offline,1000,stamp)['farm.eggsReady'],2);
 const sick={...before,hensState:[{...before.hensState[0],isSick:true,sickTimestamp:stamp}]};assert.equal(P.changeProductionSpeed(sick,1000,stamp)['farm.hensState'][0].laidAt,sick.hensState[0].laidAt);
 const full={...before,readyEggs:{...before.readyEggs,hen:6},hensState:[{...before.hensState[0],pausedFull:true}]};assert.equal(P.changeProductionSpeed(full,1000,stamp)['farm.eggsReady'],6);
});
test('old boxes give no cards; new boxes retain drop snapshot and replay under new IDs never re-awards',async()=>{
 const f=fixture();await f.chest('old-box');await f.chest('new-box',snapshot(10000));
 await f.db.doc('ops_game_config/cards').set({enabled:false,drops:snapshot().drops,revision:2});
 const old=await f.transactions.handle(f.req('openChest',{chestId:'old-box'}));assert.deepEqual(old.result.cards,[]);assert.equal(await f.getCards(),undefined);
 const next=await f.transactions.handle(f.req('openChest',{chestId:'new-box'}));assert.deepEqual(next.result.cards,[{cardId:'harvest_hen',tier:0,quantity:1}]);assert.equal((await f.getCards()).cards.harvest_hen[0],1);assert.equal(next.result.farm.cardProductionSpeedBp,100);
 await f.transactions.handle(f.req('openChest',{chestId:'new-box'}));assert.equal((await f.getCards()).cards.harvest_hen[0],1);assert.equal((await f.getFarm()).coins,1034);
});
test('overlapping batch openings only award newly opened boxes while reporting original outcomes',async()=>{
 const f=fixture();for(const id of ['box-one','box-two','box-three'])await f.chest(id,snapshot(10000));
 const request=f.req('openChests',{chestIds:['box-one','box-two']});await Promise.all([f.transactions.handle(request),f.transactions.handle(request)]);
 await f.transactions.handle(f.req('openChests',{chestIds:['box-two','box-three']}));
 assert.deepEqual((await f.getCards()).cards.harvest_hen,[3,0,0,0,0]);assert.equal((await f.getFarm()).coins,1051);assert.equal((await f.getFarm()).chestCount,0);
});
test('group-scoped collection never shares counts, effects or merge material',async()=>{
 const f=fixture();await f.seed([3,0,0,0,0]);await f.db.doc('groups/B/users/alice').set({farm:structuredClone(await f.getFarm())});
 const r=await f.transactions.handle(f.req('listCards',{groupId:'B'}));assert.deepEqual(r.result.cards.harvest_hen,[0,0,0,0,0]);
 await assert.rejects(f.transactions.handle(f.req('mergeCards',{groupId:'B',cardId:'harvest_hen',tier:0,expectedRevision:0})),{code:'failed-precondition'});assert.equal((await f.getCards()).cards.harvest_hen[0],3);
});
test('admin config uses current role, revision, idempotency and audit; no feature or reward side effects',async()=>{
 const f=await adminFixture();const payload={expectedRevision:0,reason:'開放測試',config:{enabled:true,drops:snapshot().drops}},id=crypto.randomUUID();
 await assert.rejects(f.admin('saveCardConfig',payload,{auth:{uid:'alice',token:{}}}),{code:'permission-denied'});
 const save=()=>f.service.adminAPI({auth:f.adminAuth,data:{action:'saveCardConfig',payload,requestId:id}});
 const result=await save();assert.equal(result.revision,1);
 assert.equal((await save()).replayed,true);
 await assert.rejects(f.admin('saveCardConfig',payload),{code:'failed-precondition'});
 const read=await f.admin('cardConfig');assert.equal(read.enabled,true);assert.equal(read.drops.harvest_hen.chanceBp,500);assert.equal((await f.db.collection('ops_farm_cards').get()).size,0);
 assert.equal((await f.db.collection('ops_audit').get()).docs.filter(d=>d.data().action==='saveCardConfig'&&d.data().result==='success').length,1);
});
module.exports={fixture,snapshot};

test('different simultaneous merge IDs with the same revision have one winner and one exact debit',async()=>{
 const f=fixture();await f.seed([3,0,0,0,0]);const p={cardId:'harvest_hen',tier:0,expectedRevision:0};
 const out=await Promise.allSettled([f.transactions.handle(f.req('mergeCards',p)),f.transactions.handle(f.req('mergeCards',p))]);
 assert.equal(out.filter(r=>r.status==='fulfilled').length,1);assert.deepEqual((await f.getCards()).cards.harvest_hen,[0,1,0,0,0]);
});
test('cards do not consume warehouse space; ordinary item capacity failure consumes neither cards nor box',async()=>{
 const f=fixture();await f.farmRef.update({farm:{...await f.getFarm(),warehouseLimit:1,inventoryEggs:1}});await f.chest('full-warehouse-card',snapshot(10000));
 await f.transactions.handle(f.req('openChest',{chestId:'full-warehouse-card'}));assert.equal((await f.getCards()).cards.harvest_hen[0],1);
 await f.chest('full-warehouse-item',snapshot(10000));const ref=f.db.doc(Chests.ownerPath(f.actor)+'/full-warehouse-item'),box=(await ref.get()).data();await ref.update({snapshot:{...box.snapshot,items:[{itemId:'worms',quantity:1}]}});
 await assert.rejects(f.transactions.handle(f.req('openChest',{chestId:'full-warehouse-item'})),{code:'resource-exhausted'});assert.equal((await ref.get()).data().status,'unopened');assert.equal((await f.getCards()).cards.harvest_hen[0],1);
});
test('unsupported owner schema, corrupt counters and wrong ownership fail closed',async()=>{
 for(const extra of [{schema:2},{catalogVersion:2},{uid:'someone-else'},{cards:null},{cards:{harvest_hen:[0,0,-1,0,0]}},{cards:{harvest_hen:null}}]){
  const f=fixture();await f.seed([3,0,0,0,0],extra);await assert.rejects(f.transactions.handle(f.req('listCards')));
 }
});

test('visiting an unresolved profile cannot reset an existing positive production effect',async()=>{
 const f=fixture();f.db.data.set('groups/A',{members:['alice','bob']});
 const target={...await f.getFarm(),cardProductionSpeedBp:1000};await f.db.doc('groups/A/users/bob').set({farm:target});
 await assert.rejects(f.transactions.handle(f.req('settleTarget',{targetGroupId:'A',targetAccountId:'bob'})),{code:'failed-precondition'});
 assert.deepEqual((await f.db.doc('groups/A/users/bob').get()).data().farm,target);
});
