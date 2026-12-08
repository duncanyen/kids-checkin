const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {MemoryDB}=require('./memory-db.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs'),E=require('../functions/encounters.cjs');
async function fixture({ownLevel=1,targetLevel=3,protocol=3,roll=.025,disabled=false,crossGroup=false}={}){
 const db=new MemoryDB(),actor={uid:'visit-capy',groupId:'A',accountId:'alice'};let stamp=1700000000000,rng=roll;
 const page=crypto.randomUUID(),targetGroupId=crossGroup?'B':'A';
 const farm={coins:5000,hens:1,hensState:[{id:'h',breed:'hen',laidAt:stamp}],poultryVersion:2,readyEggs:{hen:2,silkie:0,bresse:0,onagadori:0},eggsReady:2,warehouseLimit:100,coopLevel:ownLevel,cleanliness:0,equippedWeapon:'katana',katana:1,equippedBow:'kingbow',kingbow:1};
 db.data.set('groups/A',{members:['alice',...(crossGroup?[]:['bob'])],farmVillageVisibility:'public'});
 if(crossGroup)db.data.set('groups/B',{members:['bob'],farmVillageVisibility:'public'});
 db.data.set('groups/A/users/alice',{farm:structuredClone(farm)});
 db.data.set(`groups/${targetGroupId}/users/bob`,{farm:{...structuredClone(farm),coopLevel:targetLevel}});
 if(disabled){const monsters=structuredClone(E.DEFAULTS);monsters.capybara.visit.enabled=false;db.data.set('ops_game_config/encounters',{revision:1,monsters});}
 const api=createFarmTransactions({db,player:async()=>actor,enabled:()=>true,now:()=>stamp,random:()=>rng});
 const req=(action,p={},id=crypto.randomUUID())=>({auth:{uid:actor.uid},data:{action,groupId:'A',battlePageId:page,requestId:id,...p}});
 await api.handle(req('beginBattlePage',{combatProtocol:2,damageProtocol:4,refinementDamageProtocol:5,inputProtocol:1,completionProtocol:1,ravenProtocol:1,capybaraProtocol:protocol}));
 return{db,api,req,target:{targetGroupId,targetAccountId:'bob'},farm:()=>db.data.get('groups/A/users/alice').farm,targetFarm:()=>db.data.get(`groups/${targetGroupId}/users/bob`).farm,time:t=>stamp=t,roll:r=>rng=r};
}

test('visit settings accept capybara; enabled visits require target coop3; legacy disabled settings stay disabled',()=>{
 assert.equal(E.DEFAULTS.capybara.visit.rate,5);
 assert.doesNotThrow(()=>E.validate('capybara',E.DEFAULTS.capybara));
 assert.throws(()=>E.validate('capybara',{...E.DEFAULTS.capybara,visit:{enabled:true,minLevel:2,rate:5}}));
 const old={...E.DEFAULTS.capybara,visit:{enabled:false,minLevel:3,rate:0}};
 assert.deepEqual(E.mergeSaved({capybara:old}).monsters.capybara,old);
});

test('visit special tickets give exactly5% capybara, no raven, and respect level/off switches',()=>{
 let capy=0;const settings={monsters:E.DEFAULTS};
 for(let n=0;n<10000;n++){const k=E.rollHomeSpecial(settings,'visit',3,()=>n/10000,{ravenEligible:true,capybaraEligible:true});assert.notEqual(k,'raven');if(k==='capybara')capy++;}
 assert.equal(capy,500);
 assert.equal(E.rollHomeSpecial(settings,'visit',2,()=>0,{capybaraEligible:true}),null);
});

test('own coop1 can meet capybara at target coop3 in same or other group; snapshot retains40s and motion2',async()=>{
 for(const crossGroup of [false,true]){
  const f=await fixture({crossGroup}),request=f.req('visitEncounter',f.target),result=(await f.api.handle(request)).result,b=result.challenge;
  assert.equal(result.kind,'capybara');assert.equal(b.targetGroupId,f.target.targetGroupId);assert.equal(b.targetAccountId,'bob');
  assert.equal(b.maxHealth,70000);assert.equal(b.deadline-b.startedAt,40000);assert.equal(b.capybaraMotionVersion,2);
  assert.equal((await f.api.handle(request)).result.challenge.id,b.id);
 }
});

test('target level2, stored disabled visits and older frontend do not receive visit capybara',async()=>{
 for(const args of [{ownLevel:5,targetLevel:2},{disabled:true},{protocol:2},{protocol:1}]){
  const f=await fixture(args),r=await f.api.handle(f.req('visitEncounter',f.target));assert.notEqual(r.result.kind,'capybara');
 }
});

test('timeout does not remove target eggs, award loot, or reroll during verify-only reuse',async()=>{
 const f=await fixture(),b=(await f.api.handle(f.req('visitEncounter',f.target))).result.challenge;
 const before=structuredClone(f.targetFarm());
 await assert.rejects(f.api.handle(f.req('stealEgg',f.target)),{code:'failed-precondition'});
 f.time(b.deadline+1);
 const p={battleId:b.id,combatVersion:2,damageVersion:b.damageVersion,inputProtocol:1,completionProtocol:1,firstInputSeq:0,events:[],endAt:b.deadline-1};
 const r=await f.api.handle(f.req('battleSettle',p));assert.equal(r.result.outcome,'loss');
 assert.deepEqual(f.targetFarm(),before);assert.equal(f.farm().capybaraOranges||0,0);assert.equal(f.farm().coins,5000);
 f.roll(0);const verify=await f.api.handle(f.req('visitEncounter',{...f.target,reusePermit:true,verifyOnly:true}));assert.equal(verify.result?.challenge,undefined);
});
async function winningPacket(b,mode){
 const M=await import('../../js/farm/verified-combat.js');let state=b,events=[];
 if(mode==='ranged'){
  const at=b.startedAt+100;state=M.evaluateCompletedInputs(state,{firstInputSeq:0,events:[{type:'switch',seq:0,at,mode:'ranged'}],endAt:at},at).battle;events.push({type:'switch',seq:0,at,mode:'ranged'});
 }
 for(let at=(mode==='melee'?b.approachEndsAt+100:b.startedAt+350);at<b.deadline-100&&state.health>0;at+=mode==='melee'?100:250){
  state=M.evaluateCompletedInputs(state,{firstInputSeq:state.inputState.nextSeq,events:[],endAt:at},at).battle;if(state.health===0)break;
  const body=M.monsterBodies(state,at+550)[0],origin={...M.ARENA.bow},flight=.55,v={x:(body.x-origin.x)/flight,y:(body.y-body.height*.45-origin.y)/flight-360*flight/2};
  const event=mode==='melee'?{type:'tap',seq:events.length,at,...M.tapPoint(state,at)}:{type:'shoot',seq:events.length,at,origin,pull:{x:origin.x-v.x/9,y:origin.y-v.y/9}};
  const out=M.evaluateCompletedInputs(state,{firstInputSeq:state.inputState.nextSeq,events:[event],endAt:at},at);state=out.battle;events.push(event);
 }
 const endAt=Math.min(b.deadline-1,state.inputState.upToAt+900);state=M.evaluateCompletedInputs(state,{firstInputSeq:state.inputState.nextSeq,events:[],endAt},endAt).battle;
 assert.equal(state.health,0);return{events,endAt};
}

test('visit win grants one orange and one eligible chest to visitor only; request replay never duplicates either',async()=>{
 const f=await fixture({crossGroup:true}),b=(await f.api.handle(f.req('visitEncounter',f.target))).result.challenge;
 const targetBefore=structuredClone(f.targetFarm()),p=await winningPacket(b,'melee');f.time(p.endAt+1000);f.roll(0);
 const request=f.req('battleSettle',{battleId:b.id,combatVersion:2,damageVersion:b.damageVersion,inputProtocol:1,completionProtocol:1,firstInputSeq:0,...p});
 const r=await f.api.handle(request);assert.equal(r.result.outcome,'win');assert.equal(f.farm().capybaraOranges,1);assert.ok(r.result.chest);assert.equal(f.farm().chestCount,1);
 await f.api.handle(request);await f.api.handle(f.req('battleSettle',request.data));assert.equal(f.farm().capybaraOranges,1);assert.equal(f.farm().chestCount,1);assert.deepEqual(f.targetFarm(),targetBefore);
});
test('admin can save visit enabled5% with revision and audit; invalid coop level is rejected',async()=>{
 const {fixture}=require('./fixture.cjs'),f=await fixture(),config=structuredClone(E.DEFAULTS.capybara);
 await f.admin('saveEncounterConfig',{monster:'capybara',config,expectedRevision:0,reason:'開放拜訪水豚'});
 const saved=f.db.data.get('ops_game_config/encounters');assert.equal(saved.revision,1);assert.deepEqual(saved.monsters.capybara.visit,{enabled:true,minLevel:3,rate:5});
 await assert.rejects(f.admin('saveEncounterConfig',{monster:'capybara',config:{...config,visit:{...config.visit,minLevel:2}},expectedRevision:1,reason:'invalid'}),{code:'invalid-argument'});
});
