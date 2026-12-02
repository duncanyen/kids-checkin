const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {MemoryDB}=require('./memory-db.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs'),E=require('../functions/encounters.cjs'),D=require('../functions/domain.cjs');
async function fixture({roll=.01,support=true,level=3}={}){
 const db=new MemoryDB(),actor={uid:'raven-test',groupId:'A',accountId:'alice'};let stamp=Date.now(),page=crypto.randomUUID();
 const farm={coins:5000,hens:1,hensState:[{id:'h',breed:'hen',laidAt:stamp}],poultryVersion:2,readyEggs:{hen:0,silkie:0,bresse:0,onagadori:0},eggsReady:0,lastLayTime:stamp,warehouseLimit:100,coopLevel:level,cleanliness:0,equippedWeapon:'club',equippedBow:'paladinbow',paladinbow:1};
 db.data.set('groups/A',{members:['alice']});db.data.set('groups/A/users/alice',{farm});
 const api=createFarmTransactions({db,player:async()=>actor,enabled:()=>true,now:()=>stamp,random:()=>roll});
 const req=(action,data={})=>({auth:{uid:actor.uid},data:{action,groupId:'A',battlePageId:page,requestId:crypto.randomUUID(),...data}});
 await api.handle(req('beginBattlePage',{combatProtocol:2,damageProtocol:4,refinementDamageProtocol:5,inputProtocol:1,...(support?{ravenProtocol:1}:{})}));
 return{db,api,req,farm:()=>db.data.get('groups/A/users/alice').farm,setTime:t=>stamp=t,session:()=>db.data.get('ops_farm_active/'+D.hash(actor.uid+':A')),newPage:async()=>{page=crypto.randomUUID();return api.handle(req('beginBattlePage',{combatProtocol:2,damageProtocol:4,inputProtocol:1,ravenProtocol:1}));}};
}
test('raven is a separate exact 5% priority draw, own lv3 only; old clients do not spawn unsupported bosses',async()=>{
 const s={monsters:E.DEFAULTS};assert.equal(E.rollRaven(s,'home',3,()=>.04999),'raven');assert.equal(E.rollRaven(s,'home',3,()=>.05),null);assert.equal(E.rollRaven(s,'home',2,()=>0),null);assert.equal(E.rollRaven(s,'visit',3,()=>0),null);
 for(const support of [true,false]){const f=await fixture({support}),r=(await f.api.handle(f.req('homeEncounter'))).result;assert.equal(r.kind,support?'raven':'gorilla');if(support){assert.equal(r.challenge.health,50000);assert.equal(r.challenge.deadline-r.challenge.startedAt,120000);assert.equal(r.challenge.baseDamage.melee,0);assert.equal(r.challenge.inputProtocol,1);}}
});
test('refresh cannot reroll raven during its 3-minute cooldown; same receipt returns original encounter',async()=>{
 const f=await fixture(),request=f.req('homeEncounter'),first=await f.api.handle(request),again=await f.api.handle(request);assert.equal(first.result.challenge.id,again.result.challenge.id);const until=f.farm().ravenNextRollAt;await f.newPage();const next=await f.api.handle(f.req('homeEncounter'));assert.notEqual(next.result.kind,'raven');assert.equal(f.farm().ravenNextRollAt,until);
});
async function shot(b,stamp,{offsetX=0,offsetY=0}={}){
 const M=await import('../../js/farm/verified-combat.js'),R=await import('../../js/farm/raven-core.js'),flight=.65,target=R.ravenCoreBody(b,stamp+flight*1000),origin={...M.ARENA.bow},v={x:(target.x+offsetX-origin.x)/flight,y:(target.y+offsetY-origin.y)/flight-360*flight/2};
 return{firstInputSeq:b.inputState.nextSeq,events:[{seq:b.inputState.nextSeq,type:'shoot',at:stamp,origin,pull:{x:origin.x-v.x/9,y:origin.y-v.y/9}}],endAt:stamp+1000};
}
test('authoritative physics hits only exposed moon core, never wings/clones/melee or forged hit-count downgrade',async()=>{
 const f=await fixture(),b=(await f.api.handle(f.req('homeEncounter'))).result.challenge,M=await import('../../js/farm/verified-combat.js');
 const at=b.startedAt+8000,p=await shot(b,at),hit=M.evaluateInputs(b,p,p.endAt);assert.equal(hit.hits.length,1);assert.ok(hit.battle.health<50000);
 const miss=await shot(b,at,{offsetX:80});const peripheral=M.evaluateInputs(b,miss,miss.endAt);assert.equal(peripheral.hits.length,1);assert.equal(peripheral.hits[0].hitZone,'body');assert.equal(peripheral.hits[0].damage,Math.floor(hit.hits[0].damage/3));assert.equal(hit.hits[0].hitZone,'core');const legacy={...b,ravenRulesVersion:2};assert.equal(M.evaluateInputs(legacy,miss,miss.endAt).hits.length,0);
 assert.throws(()=>M.evaluateInputs(b,{firstInputSeq:0,events:[{type:'tap',seq:0,at,x:195,y:300}],endAt:at},at),/INPUT_TAP_POINT/);
 assert.equal(M.arrowCollision({x:190,y:123},{x:210,y:123},{x:200,y:123,width:38,height:38,originY:.5,coreOpen:false},{x:200,y:123,width:38,height:38,originY:.5,coreOpen:false}),false);
 f.setTime(at);await assert.rejects(f.api.handle(f.req('battleAttack',{battleId:b.id,mode:'ranged',count:10000,combatVersion:2,damageVersion:4})),/只接受輸入/);
 await assert.rejects(f.api.handle(f.req('battleSettle',{battleId:b.id})),/戰鬥尚未結束/);
});
test('defeat creates one locked chest; opening and moonstone sale are idempotent, with no coin/egg loss on timeout',async()=>{
 const f=await fixture();f.db.data.set('ops_game_config/combat',{weapons:{paladinbow:{attack:110000,criticalRate:0,chainCriticalRate:0}}});
 const b=(await f.api.handle(f.req('homeEncounter'))).result.challenge,p=await shot(b,b.startedAt+8000);f.setTime(p.endAt);
 const attack=f.req('battleAttack',{battleId:b.id,combatVersion:2,damageVersion:4,inputProtocol:1,...p});const h=await f.api.handle(attack);assert.equal(h.result.health,0);assert.equal((await f.api.handle(attack)).result.health,0);
 const settle=f.req('battleSettle',{battleId:b.id}),r=(await f.api.handle(settle)).result;assert.equal(r.outcome,'win');assert.equal(f.farm().chestCount,1);assert.equal(f.farm().coins,5000);assert.deepEqual((await f.api.handle(settle)).result,r);assert.equal(f.farm().chestCount,1);
 const open=f.req('openChest',{chestId:r.chest.id}),opened=(await f.api.handle(open)).result;assert.ok(opened.coins>=1000&&opened.coins<=3000);assert.equal(f.farm().moonstones,1);const balance=f.farm().coins;await f.api.handle(open);assert.equal(f.farm().coins,balance);assert.equal(f.farm().moonstones,1);
 const sale=f.req('sellItem',{item:'moonstones',quantity:1});await f.api.handle(sale);await f.api.handle(sale);assert.equal(f.farm().moonstones,0);assert.equal(f.farm().coins,balance+1000);
 const loss=await fixture(),lb=(await loss.api.handle(loss.req('homeEncounter'))).result.challenge;loss.setTime(lb.deadline+1);await loss.api.handle(loss.req('battleSettle',{battleId:lb.id}));assert.equal(loss.farm().coins,5000);assert.equal(loss.farm().chestCount,undefined);
});

test('half-health transformation cannot teleport the authoritative core',async()=>{const R=await import('../../js/farm/raven-core.js'),b={startedAt:1000,health:100000,maxHealth:100000},first=R.ravenPose(b,9000),second=R.ravenPose({...b,health:50000},9000);assert.equal(first.phase2,false);assert.equal(second.phase2,true);assert.equal(first.x,second.x);assert.equal(first.y,second.y);});

test('new raven starts at 50k for 120 seconds with immediate authoritative core hits; old snapshots retain vulnerability windows',async()=>{
 const f=await fixture(),b=(await f.api.handle(f.req('homeEncounter'))).result.challenge,R=await import('../../js/farm/raven-core.js'),M=await import('../../js/farm/verified-combat.js');
 assert.equal(b.health,50000);assert.equal(b.maxHealth,50000);assert.equal(b.deadline-b.startedAt,120000);assert.equal(b.approachEndsAt,b.startedAt);assert.equal(b.ravenRulesVersion,3);
 for(const offset of [0,250,1000,2999,3000,4500,6000,15000,17000])assert.equal(R.ravenCoreBody(b,b.startedAt+offset).coreOpen,true);
 const p=await shot(b,b.startedAt+50),preview=M.evaluateInputs(b,p,p.endAt);assert.equal(preview.hits.length,1);assert.ok(preview.battle.health<50000);
 f.setTime(p.endAt);const request=f.req('battleAttack',{battleId:b.id,combatVersion:2,damageVersion:4,inputProtocol:1,...p});
 const first=await f.api.handle(request);assert.equal(first.result.health,preview.battle.health);assert.equal((await f.api.handle(request)).result.health,first.result.health);
 const legacy={...b,ravenRulesVersion:undefined,maxHealth:100000,health:100000,approachEndsAt:b.startedAt+3000,deadline:b.startedAt+180000};
 assert.equal(R.ravenCoreBody(legacy,legacy.startedAt+500).coreOpen,false);assert.equal(R.ravenCoreBody(legacy,legacy.startedAt+4500).coreOpen,false);assert.equal(R.ravenCoreBody(legacy,legacy.startedAt+8000).coreOpen,true);assert.equal(legacy.deadline-legacy.startedAt,180000);
 const expired=await fixture(),eb=(await expired.api.handle(expired.req('homeEncounter'))).result.challenge;expired.setTime(eb.deadline);const loss=(await expired.api.handle(expired.req('battleSettle',{battleId:eb.id}))).result;assert.equal(loss.outcome,'loss');assert.equal(expired.farm().coins,5000);
});

test('peripheral body damage is server verified once, core wins over body, and visual clones never add hit zones',async()=>{
 const f=await fixture(),b=(await f.api.handle(f.req('homeEncounter'))).result.challenge,M=await import('../../js/farm/verified-combat.js');
 const body=await shot(b,b.startedAt+8000,{offsetX:80}),expected=M.evaluateInputs(b,body,body.endAt);assert.equal(expected.hits.length,1);assert.equal(expected.hits[0].hitZone,'body');
 assert.equal(M.monsterBodies({...b,health:20000},body.endAt).length,2);
 f.setTime(body.endAt);const req=f.req('battleAttack',{battleId:b.id,combatVersion:2,damageVersion:4,inputProtocol:1,...body});const first=(await f.api.handle(req)).result;assert.equal(first.health,expected.battle.health);assert.equal(first.hits[0].damage,expected.hits[0].damage);assert.deepEqual((await f.api.handle(req)).result,first);
 const outside=await fixture(),ob=(await outside.api.handle(outside.req('homeEncounter'))).result.challenge,p=await shot(ob,ob.startedAt+8000,{offsetX:160});assert.equal(M.evaluateInputs(ob,p,p.endAt).hits.length,0);
 const core=await shot(ob,ob.startedAt+8000),hit=M.evaluateInputs(ob,core,core.endAt);assert.equal(hit.hits.length,1);assert.equal(hit.hits[0].hitZone,'core');assert.equal(hit.battle.attacks.ranged,1);
});
