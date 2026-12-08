const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {MemoryDB}=require('./memory-db.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs'),E=require('../functions/encounters.cjs'),D=require('../functions/domain.cjs');
async function fixture({roll=.075,support=true,level=3,protocol=2}={}){
 const db=new MemoryDB(),actor={uid:'capybara-test',groupId:'A',accountId:'alice'};let stamp=1700000000000,currentRoll=roll;const page=crypto.randomUUID();
 const farm={coins:5000,hens:1,hensState:[{id:'h',breed:'hen',laidAt:stamp}],poultryVersion:2,readyEggs:{hen:2,silkie:0,bresse:0,onagadori:0},eggsReady:2,lastLayTime:stamp,warehouseLimit:1,coopLevel:level,cleanliness:0,equippedWeapon:'katana',katana:1,equippedBow:'kingbow',kingbow:1};
 db.data.set('groups/A',{members:['alice'],farmVillageVisibility:'public'});db.data.set('groups/A/users/alice',{farm});
 const api=createFarmTransactions({db,player:async()=>actor,enabled:()=>true,now:()=>stamp,random:()=>currentRoll});
 const req=(action,data={},id=crypto.randomUUID())=>({auth:{uid:actor.uid},data:{action,groupId:'A',battlePageId:page,requestId:id,...data}});
 await api.handle(req('beginBattlePage',{combatProtocol:2,damageProtocol:4,refinementDamageProtocol:5,inputProtocol:1,completionProtocol:1,ravenProtocol:1,...(support?{capybaraProtocol:protocol}:{})}));
 return{db,api,req,page,setRoll:r=>currentRoll=r,farm:()=>db.data.get('groups/A/users/alice').farm,time:t=>stamp=t,session:()=>db.data.get('ops_farm_active/'+D.hash(actor.uid+':A'))};
}
test('exclusive own-home specials each have exact 5%; visit, level and client gates apply',()=>{
 const settings={monsters:E.DEFAULTS};let raven=0,capy=0;
 for(let i=0;i<10000;i++){const kind=E.rollHomeSpecial(settings,'home',3,()=>i/10000,{ravenEligible:true,capybaraEligible:true});if(kind==='raven')raven++;if(kind==='capybara')capy++;}
 assert.equal(raven,500);assert.equal(capy,500);
 for(const level of [1,2])assert.equal(E.rollHomeSpecial(settings,'home',level,()=>.075,{capybaraEligible:true}),null);
 assert.equal(E.rollHomeSpecial(settings,'visit',3,()=>.075,{capybaraEligible:true}),null);
 assert.equal(E.rollHomeSpecial(settings,'home',3,()=>.075,{capybaraEligible:false,ravenEligible:true}),null);
 assert.throws(()=>E.validate('capybara',{...E.DEFAULTS.capybara,visit:{enabled:true,minLevel:3,rate:5}}));
});
test('new client gets 70k / 40s server snapshot; old clients and level2 do not spawn it; replay does not reroll',async()=>{
 for(const args of [{},{support:false},{level:2},{protocol:1}]){
  const f=await fixture(args),request=f.req('homeEncounter'),r=await f.api.handle(request);
  if(args.support===false||args.level===2||args.protocol===1){assert.notEqual(r.result.kind,'capybara');continue;}
  const b=r.result.challenge;assert.equal(b.kind,'capybara');assert.equal(b.health,70000);assert.equal(b.deadline-b.startedAt,40000);assert.ok(b.baseDamage.melee>0&&b.baseDamage.ranged>0);assert.equal(b.completionProtocol,1);
  const replay=await f.api.handle(request);assert.equal(replay.result.challenge.id,b.id);
 }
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
test('melee completion awards exactly one orange even at full inventory; settlement and 1000-coin sale are idempotent',async()=>{
 const f=await fixture(),b=(await f.api.handle(f.req('homeEncounter'))).result.challenge,p=await winningPacket(b,'melee');f.time(p.endAt+1000);
 const request=f.req('battleSettle',{battleId:b.id,combatVersion:2,damageVersion:b.damageVersion,inputProtocol:1,completionProtocol:1,firstInputSeq:0,...p});
 const results=await Promise.all([f.api.handle(request),f.api.handle(request)]);assert.equal(results[0].result.outcome,'win');assert.equal(f.farm().capybaraOranges,1);assert.equal(f.farm().coins,5000);assert.equal(f.farm().eggsReady,2);
 const again=await f.api.handle(f.req('battleSettle',{battleId:b.id,combatVersion:2,damageVersion:b.damageVersion,inputProtocol:1,completionProtocol:1,firstInputSeq:0,...p}));assert.equal(again.result.outcome,'win');assert.equal(f.farm().capybaraOranges,1);
 const sale=f.req('sellItem',{item:'capybaraOranges',quantity:1});await f.api.handle(sale);await f.api.handle(sale);assert.equal(f.farm().coins,6000);assert.equal(f.farm().capybaraOranges,0);
});
test('bows can win through authoritative physics, and timeout grants no orange or additional penalty',async()=>{
 const f=await fixture(),b=(await f.api.handle(f.req('homeEncounter'))).result.challenge;await winningPacket(b,'ranged');
 const g=await fixture(),c=(await g.api.handle(g.req('homeEncounter'))).result.challenge;g.time(c.deadline+1);const r=await g.api.handle(g.req('battleSettle',{battleId:c.id,combatVersion:2,damageVersion:c.damageVersion,inputProtocol:1,completionProtocol:1,firstInputSeq:0,events:[],endAt:c.deadline-1}));assert.equal(r.result.outcome,'loss');assert.equal(g.farm().capybaraOranges||0,0);assert.equal(g.farm().coins,5000);assert.equal(g.farm().eggsReady,2);
});

test('5% chest is additional to guaranteed orange; replay never duplicates chest or opening coins',async()=>{
 const C=require('../functions/chests.cjs');assert.equal(C.DEFAULTS.capybara.dropRate,5);
 for(const [roll,expected]of [[0,true],[.049999,true],[.05,false],[.99,false]]){
  const f=await fixture(),b=(await f.api.handle(f.req('homeEncounter'))).result.challenge,p=await winningPacket(b,'melee');f.time(p.endAt+1000);f.setRoll(roll);
  const request=f.req('battleSettle',{battleId:b.id,combatVersion:2,damageVersion:b.damageVersion,inputProtocol:1,completionProtocol:1,firstInputSeq:0,...p});
  const r=(await f.api.handle(request)).result;assert.equal(r.outcome,'win');assert.equal(f.farm().capybaraOranges,1);assert.equal(!!r.chest,expected);
  await f.api.handle(request);await f.api.handle(f.req('battleSettle',request.data));assert.equal(f.farm().capybaraOranges,1);assert.equal(f.farm().chestCount||0,expected?1:0);
  if(expected){const open=f.req('openChest',{chestId:r.chest.id}),opened=(await f.api.handle(open)).result;assert.ok(opened.coins>=1&&opened.coins<=100);const coins=f.farm().coins;await f.api.handle(open);assert.equal(f.farm().coins,coins);assert.equal(f.farm().capybaraOranges,1);}
 }
});

test('capybara follows cobra entry and patrol coordinates with its own walking and attack frames',async()=>{
 const M=await import('../../js/farm/verified-combat.js');const f=await fixture(),b=(await f.api.handle(f.req('homeEncounter'))).result.challenge;
 for(const ms of [0,1000,2500,4999,5000,6500,9000,9500,14000,28000,59000]){
  const at=b.startedAt+ms,body=M.monsterBodies({...b,capybaraMotionVersion:1},at)[0],cobra=M.monsterBodies({...b,kind:'cobra'},at)[0];assert.equal(body.x,cobra.x);assert.equal(body.y,cobra.y);assert.equal(body.width,208);assert.ok(['run','attack'].includes(body.pose));
 }
 assert.equal(M.monsterBodies(b,b.startedAt)[0].flip,true);
 assert.notEqual(M.monsterBodies(b,b.approachEndsAt+1000)[0].x,M.monsterBodies(b,b.approachEndsAt+3000)[0].x);
});
