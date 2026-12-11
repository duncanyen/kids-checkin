const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {MemoryDB}=require('./memory-db.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs'),E=require('../functions/encounters.cjs'),D=require('../functions/domain.cjs');
async function fixture({roll=.01,support=true,level=3,completion=false}={}){
 const db=new MemoryDB(),actor={uid:'raven-test',groupId:'A',accountId:'alice'};let stamp=Date.now(),page=crypto.randomUUID();
 const farm={coins:5000,hens:1,hensState:[{id:'h',breed:'hen',laidAt:stamp}],poultryVersion:2,readyEggs:{hen:0,silkie:0,bresse:0,onagadori:0},eggsReady:0,lastLayTime:stamp,warehouseLimit:100,coopLevel:level,cleanliness:0,equippedWeapon:'club',equippedBow:'paladinbow',paladinbow:1};
 db.data.set('groups/A',{members:['alice']});db.data.set('groups/A/users/alice',{farm});
 const api=createFarmTransactions({db,player:async()=>actor,enabled:()=>true,now:()=>stamp,random:()=>roll});
 const req=(action,data={})=>({auth:{uid:actor.uid},data:{action,groupId:'A',battlePageId:page,requestId:crypto.randomUUID(),...data}});
 await api.handle(req('beginBattlePage',{combatProtocol:2,damageProtocol:4,refinementDamageProtocol:5,inputProtocol:1,...(completion?{completionProtocol:1}:{}),...(support?{ravenProtocol:1}:{})}));
 return{db,api,req,farm:()=>db.data.get('groups/A/users/alice').farm,setTime:t=>stamp=t,session:()=>db.data.get('ops_farm_active/'+D.hash(actor.uid+':A')),newPage:async()=>{page=crypto.randomUUID();return api.handle(req('beginBattlePage',{combatProtocol:2,damageProtocol:4,inputProtocol:1,ravenProtocol:1}));}};
}
async function shot(b,stamp,{offsetX=0,offsetY=0}={}){
 const M=await import('../../js/farm/verified-combat.js'),R=await import('../../js/farm/raven-core.js'),flight=.65,target=R.ravenCoreBody(b,stamp+flight*1000),origin={...M.ARENA.bow},v={x:(target.x+offsetX-origin.x)/flight,y:(target.y+offsetY-origin.y)/flight-360*flight/2};
 return{firstInputSeq:b.inputState.nextSeq,events:[{seq:b.inputState.nextSeq,type:'shoot',at:stamp,origin,pull:{x:origin.x-v.x/9,y:origin.y-v.y/9}}],endAt:stamp+1000};
}
const C=require('../functions/chests.cjs'),Policy=require('../functions/raven-loot-policy.cjs');
const rule=items=>({dropRate:100,coins:{enabled:true,min:1000,max:3000},items});
async function defeat(f,{completion=false}={}){
 f.db.data.set('ops_game_config/combat',{weapons:{paladinbow:{attack:110000,criticalRate:0,chainCriticalRate:0}}});
 const b=(await f.api.handle(f.req('homeEncounter'))).result.challenge,p=await shot(b,b.startedAt+8000);f.setTime(p.endAt);
 if(!completion)await f.api.handle(f.req('battleAttack',{battleId:b.id,combatVersion:2,damageVersion:4,inputProtocol:1,...p}));
 const request=f.req('battleSettle',{battleId:b.id,...(completion?{combatVersion:2,damageVersion:4,inputProtocol:1,completionProtocol:1,...p}:{})});
 const result=(await f.api.handle(request)).result;return{b,request,result};
}
test('victory immediately grants one moonstone and shows committed loot; settlement/open replay never duplicates it',async()=>{
 const f=await fixture(),{request,result}=await defeat(f);
 assert.equal(f.farm().moonstones,1);assert.equal(result.inventoryUpdated,true);assert.deepEqual(result.rewards.filter(r=>r.itemId==='moonstones'),[{itemId:'moonstones',quantity:1}]);assert.ok(result.rewards.some(r=>r.itemId==='unopenedChest'));
 const view=await import('../../js/farm/battle-reward.js');assert.ok(view.battleRewardView(result,'raven').loot.some(r=>r.name==='月光石'&&r.quantity===1));
 await f.api.handle(request);assert.equal(f.farm().moonstones,1);
 const open=f.req('openChest',{chestId:result.chest.id}),opened=(await f.api.handle(open)).result;assert.equal(f.farm().moonstones,1);assert.ok(opened.coins>=1000&&opened.coins<=3000);assert.ok(!opened.items.some(r=>r.itemId==='moonstones'));
 await f.api.handle(open);assert.equal(f.farm().moonstones,1);
});
test('one-shot completed battle awards the same direct moonstone once without incremental attack upload',async()=>{
 const f=await fixture({completion:true}),{b,request,result}=await defeat(f,{completion:true});assert.equal(b.completionProtocol,1);assert.equal(result.outcome,'win');assert.equal(f.farm().moonstones,1);await f.api.handle(request);assert.equal(f.farm().moonstones,1);
});
test('persisted old raven chest config is normalized for new boxes without writes or changing other rewards',async()=>{
 const f=await fixture(),raw={revision:7,monsters:{raven:rule([{itemId:'moonstones',quantity:1},{itemId:'worms',quantity:2}]),wolf:rule([{itemId:'moonstones',quantity:3}])}};f.db.data.set('ops_game_config/chests',structuredClone(raw));
 const settings=await C.config(f.db);assert.deepEqual(settings.monsters.raven.items,[{itemId:'worms',quantity:2}]);assert.deepEqual(settings.monsters.wolf.items,[{itemId:'moonstones',quantity:3}]);assert.deepEqual(f.db.data.get('ops_game_config/chests'),raw);
 const {result}=await defeat(f);assert.equal(f.farm().moonstones,1);const box=f.db.data.get(C.ownerPath({uid:'raven-test',groupId:'A',accountId:'alice'})+'/'+result.chest.id);assert.ok(!box.snapshot.items.some(r=>r.itemId==='moonstones'));
 await f.api.handle(f.req('openChest',{chestId:result.chest.id}));assert.equal(f.farm().worms,2);assert.equal(f.farm().moonstones,1);assert.deepEqual(f.db.data.get('ops_game_config/chests'),raw);
});
test('legacy moonstone-only configured box stops dropping empty boxes while fixed victory loot still arrives',async()=>{
 const f=await fixture();f.db.data.set('ops_game_config/chests',{revision:2,monsters:{raven:{dropRate:80,coins:{enabled:false,min:0,max:0},items:[{itemId:'moonstones',quantity:1}]}}});
 assert.equal((await C.config(f.db)).monsters.raven.dropRate,0);const{result}=await defeat(f);assert.equal(f.farm().moonstones,1);assert.equal(result.chest,undefined);assert.equal(f.farm().chestCount||0,0);
});
test('old unopened box keeps its original moonstone snapshot; old and new entitlements remain separate and idempotent',async()=>{
 const f=await fixture(),{result}=await defeat(f),actor={uid:'raven-test',groupId:'A',accountId:'alice'},id='legacy-raven-box';
 f.db.data.set(C.ownerPath(actor)+'/'+id,{...actor,id,monster:'raven',battleId:'previous-old-battle',status:'unopened',droppedAt:1,configRevision:1,snapshot:rule([{itemId:'moonstones',quantity:1}])});f.farm().chestCount++;
 const open=f.req('openChest',{chestId:id});await f.api.handle(open);assert.equal(f.farm().moonstones,2);await f.api.handle(open);assert.equal(f.farm().moonstones,2);await f.api.handle(f.req('openChest',{chestId:result.chest.id}));assert.equal(f.farm().moonstones,2);
});
test('loss gives no moonstone; full inventory preserves the existing boss fixed-loot policy and victory receipt',async()=>{
 const loss=await fixture(),b=(await loss.api.handle(loss.req('homeEncounter'))).result.challenge;loss.setTime(b.deadline+1);await loss.api.handle(loss.req('battleSettle',{battleId:b.id}));assert.equal(loss.farm().moonstones||0,0);
 const f=await fixture();f.farm().warehouseLimit=1;const{result}=await defeat(f);assert.equal(f.farm().moonstones,1);assert.equal(result.inventoryUpdated,true);assert.equal(result.overflow,true);
});
test('new admin raven chest config cannot re-add moonstones; legacy snapshot validation and other monsters remain supported',async()=>{
 await assert.rejects(C.validate(rule([{itemId:'moonstones',quantity:1}]),{monster:'raven'}),/直接取得/);
 assert.ok((await C.validate(rule([{itemId:'moonstones',quantity:1}]))).items.length);assert.ok((await C.validate(rule([{itemId:'moonstones',quantity:1}]),{monster:'wolf'})).items.length);
 const{fixture:adminFixture}=require('./fixture.cjs'),f=await adminFixture();await assert.rejects(f.admin('saveChestConfig',{monster:'raven',expectedRevision:0,reason:'測試',config:rule([{itemId:'moonstones',quantity:1}])}),/直接取得/);
 await f.admin('saveChestConfig',{monster:'raven',expectedRevision:0,reason:'測試',config:rule([])});assert.deepEqual(f.db.data.get('ops_game_config/chests').monsters.raven.items,[]);
});
