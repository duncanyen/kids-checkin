const assert=require('node:assert/strict'),crypto=require('node:crypto');
const {fixture}=require('./helpers/verified-input-fixture.cjs'),{aim}=require('./verified-input.cases.cjs');
async function winningLog(b){
 const M=await import('../../js/farm/verified-combat.js');let state=b,events=[],last=-Infinity;const mode=b.baseDamage.melee?'melee':'ranged';
 for(let at=Math.max(b.approachEndsAt+100,b.startedAt+(['wolf','tiger'].includes(b.kind)?6000:0));at<b.deadline-1&&state.health>0;at+=50){
  state=M.evaluateCompletedInputs(state,{firstInputSeq:state.inputState.nextSeq,events:[],endAt:at},at).battle;if(!state.health)break;
  if(at-last<(mode==='melee'?100:300))continue;
  const event=mode==='melee'?{type:'tap',seq:events.length,at,...M.tapPoint(state,at)}:{type:'shoot',seq:events.length,at,...await aim(state,at)};
  state=M.evaluateCompletedInputs(state,{firstInputSeq:state.inputState.nextSeq,events:[event],endAt:at},at).battle;events.push(event);last=at;
 }
 assert.equal(state.health,0,'test log must actually defeat '+b.kind);
 return{events,endAt:state.inputState.upToAt,expected:state};
}
function register(test,db){
 test('all ten monsters +0/+1 negotiate completion, reproduce exact local damage and award once after delayed one-shot settlement',async()=>{
  for(const refined of [false,true])for(const kind of ['wolf','tiger','dragon','eagle','hornet','gorilla','cobra','giant','mole','raven']){
   const f=await fixture({db,refined,completion:true}),b=await f.begin(kind);assert.equal(b.completionProtocol,1,kind);assert.equal(b.inputProtocol,1);
   const log=await winningLog(b),packet={...f.packet(b,log.events,log.endAt),completionProtocol:1};f.clock.stamp=log.endAt+15000;
   assert.equal((await f.session()).inputState.nextSeq,0,'no intermediate attack calls');
   const id=crypto.randomUUID(),a=await f.callProduction('battleSettle',packet,id),again=await f.callProduction('battleSettle',packet,id);
   assert.equal(a.outcome,'win',kind);assert.deepEqual(a,again);const server=await f.session();assert.equal(server.health,log.expected.health);assert.deepEqual(server.attacks,log.expected.attacks);assert.deepEqual(server.chainState,log.expected.chainState);
   const events=await f.db.collection('ops_verified_farm_events').where('uid','==',f.actor.uid).get();assert.equal(events.docs.filter(x=>x.data().type==='DEFEAT_MONSTER').length,1);
  }
 });
 test('completed battle rejects incremental uploads, forged results, excess speed and early empty victory without writing assets',async()=>{
  const f=await fixture({db,completion:true}),b=await f.begin('gorilla'),M=await import('../../js/farm/verified-combat.js');const at=b.approachEndsAt+100;f.clock.stamp=at;
  const event={type:'tap',seq:0,at,...M.tapPoint(b,at)},p={...f.packet(b,[event],at),completionProtocol:1},before=await f.farm();
  await assert.rejects(f.send(f.packet(b,[event],at)),{code:'failed-precondition'});
  for(const forged of [{...p,damage:999999},{...p,outcome:'win'},{...p,events:Array.from({length:5},(_,seq)=>({...event,seq}))},{...p,events:[]},{...p,endAt:at+101},{...p,firstInputSeq:1}])await assert.rejects(f.callProduction('battleSettle',forged));
  assert.deepEqual(await f.farm(),before);assert.equal((await f.session()).inputState.nextSeq,0);
 });
 test('parallel completion and a lost committed reply grant one loot; receipt remains readable after a new page without reviving its old session',async()=>{
  const f=await fixture({db,completion:true}),b=await f.begin('gorilla'),log=await winningLog(b),p={...f.packet(b,log.events,log.endAt),completionProtocol:1},id=crypto.randomUUID();f.clock.stamp=log.endAt+3500;
  const result=await Promise.all([f.callProduction('battleSettle',p,id),f.callProduction('battleSettle',p,id)]);assert.deepEqual(result[0],result[1]);assert.equal((await f.farm()).gorillaFangs,1);
  await f.callProduction('beginBattlePage',{battlePageId:crypto.randomUUID(),combatProtocol:2,damageProtocol:4,inputProtocol:1,completionProtocol:1});const newer=await f.session();
  assert.deepEqual(await f.callProduction('battleSettle',p,id),result[0]);assert.deepEqual(await f.session(),newer);
  await assert.rejects(f.callProduction('battleSettle',{...p,events:[]},id),{code:'already-exists'});
 });
 test('missing victory becomes the original loss once; deadline and bounded offline grace apply',async()=>{
  const f=await fixture({db,completion:true}),b=await f.begin('gorilla');f.clock.stamp=b.deadline+5000;
  const p={...f.packet(b,[],b.deadline-1),completionProtocol:1},before=await f.farm(),id=crypto.randomUUID();const r=await f.callProduction('battleSettle',p,id);assert.equal(r.outcome,'loss');assert.equal((await f.farm()).coins,before.coins-r.coinsLost);await f.callProduction('battleSettle',p,id);assert.equal((await f.farm()).coins,before.coins-r.coinsLost);
  const g=await fixture({db,completion:true}),c=await g.begin('gorilla');g.clock.stamp=c.deadline+1800001;await assert.rejects(g.callProduction('battleSettle',{...g.packet(c,[],c.deadline-1),completionProtocol:1}),{code:'failed-precondition'});
 });
}
module.exports={register,winningLog};
