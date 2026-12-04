import test from 'node:test';import assert from 'node:assert/strict';import {createVerifiedInputClient}from'../js/farm/verified-input-client.js';import{inputSnapshot,tapPoint,evaluateInputs,ARENA,monsterBodies}from'../js/farm/verified-combat.js';import{makeCombatSnapshot}from'../js/farm/combat-damage.js';
const battle=(kind='gorilla')=>inputSnapshot({...makeCombatSnapshot({equippedWeapon:'ironhammer',ironhammer:1,paladinbow:1,equippedBow:'paladinbow'},kind,'local-seed'),id:'local',kind,health:50000,attacks:{melee:0,ranged:0},startedAt:100000,approachEndsAt:110000,deadline:170000});
const response=o=>({health:o.battle.health,attacks:o.battle.attacks,chainState:o.battle.chainState,actionCount:o.battle.actionCount,inputState:o.battle.inputState,hits:o.hits});
test('immediate local feedback, 4-click burst limit and one batched request; rejects pre-start but permits visible entry',async()=>{let now=99999,calls=0,server=battle(),hits=0;const c=createVerifiedInputClient(server,{now:()=>now,onHit:()=>hits++,request:async p=>{calls++;const o=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=o.battle;return response(o);}});try{assert.equal(c.tap(tapPoint(server,now)),false);assert.equal(hits,0);now=109999;for(let n=0;n<4;n++)assert.equal(c.tap(tapPoint(c.current,now)),true);assert.equal(c.tap(tapPoint(c.current,now)),false);assert.equal(calls,0);assert.equal(hits,4);await c.flush();assert.equal(calls,1);assert.equal(c.current.health,server.health);assert.equal(hits,4);}finally{c.destroy();}});
test('timeout after server commit retries exact batch ID, no duplicate local numbers or damage',async()=>{let now=110000,server=battle(),first=true,hits=0;const receipts=new Map(),ids=[];const c=createVerifiedInputClient(server,{now:()=>now,onHit:()=>hits++,request:async(p,id)=>{ids.push(id);if(receipts.has(id))return receipts.get(id);const o=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=o.battle;const r=response(o);receipts.set(id,r);if(first){first=false;throw Object.assign(Error('lost reply'),{code:'ops/timeout'});}return r;}});try{c.tap(tapPoint(server,now));await assert.rejects(c.flush());await c.flush();assert.equal(ids.length,2);assert.equal(ids[0],ids[1]);assert.equal(receipts.size,1);assert.equal(server.attacks.melee,1);assert.equal(hits,1);}finally{c.destroy();}});
test('arrow prediction produces one number across many frames, no per-frame request, ack follows same model',async()=>{let now=110000,server=battle('eagle'),calls=0,hits=0;const body=monsterBodies(server,now+1000)[0],vx=body.x-ARENA.bow.x,vy=body.y+body.height*(.5-body.originY)-ARENA.bow.y-180,pull={x:ARENA.bow.x-vx/9,y:ARENA.bow.y-vy/9},c=createVerifiedInputClient(server,{now:()=>now,onHit:()=>hits++,request:async p=>{calls++;const o=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=o.battle;return response(o);}});try{assert.equal(c.shoot({...ARENA.bow},pull),true);await c.flush();for(let i=0;i<90;i++){now+=16;c.advance();}assert.equal(hits,1);assert.equal(calls,1);await c.flush();assert.equal(calls,2);assert.equal(c.current.health,server.health);assert.equal(hits,1);}finally{c.destroy();}});

test('long lost reply retries the same sent batch and resumes firing without permanently blocking prediction',async()=>{
 let now=110000,server=battle(),first=true;const receipts=new Map(),ids=[],errors=[];
 const c=createVerifiedInputClient(server,{now:()=>now,onError:e=>errors.push(e),request:async(p,id)=>{ids.push(id);if(receipts.has(id))return receipts.get(id);const out=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=out.battle;receipts.set(id,response(out));if(first){first=false;throw Object.assign(Error('lost response'),{code:'ops/timeout'});}return response(out);}});
 try{assert.equal(c.tap(tapPoint(server,now)),true);await assert.rejects(c.flush());now+=6000;c.advance();await c.flush();assert.equal(ids[0],ids[1]);assert.equal(server.attacks.melee,1);assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);await c.flush();assert.equal(c.current.inputState.nextSeq,2);assert.ok(!errors.some(e=>e.message==='INPUT_CLIENT_BLOCKED'));}finally{c.destroy();}
});
test('after an in-flight acknowledgement, expired unsent input is removed without replaying it or consuming future sequence numbers',async()=>{
 let now=110000,server=battle(),release;const calls=[];
 const c=createVerifiedInputClient(server,{now:()=>now,request:async(p,id)=>{calls.push({p,id});const out=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=out.battle;if(calls.length===1)await new Promise(r=>release=r);return response(out);}});
 try{c.tap(tapPoint(server,now));const work=c.flush();await new Promise(r=>setImmediate(r));now+=300;assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);now+=6000;c.advance();release();await work;assert.equal(c.pendingCount,0);assert.equal(server.inputState.nextSeq,1);assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);await c.flush();assert.equal(calls[1].p.firstInputSeq,1);assert.equal(calls[1].p.events.length,1);assert.equal(calls[1].p.events[0].at,now);assert.equal(c.current.inputState.nextSeq,2);}finally{c.destroy();}
});

test('Firebase deadline-exceeded is recoverable with the same sent batch after a long delay',async()=>{
 let now=110000,server=battle(),first=true;const receipts=new Map(),ids=[],errors=[];
 const c=createVerifiedInputClient(server,{now:()=>now,onError:e=>errors.push(e),request:async(p,id)=>{ids.push(id);if(receipts.has(id))return receipts.get(id);const out=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=out.battle;receipts.set(id,response(out));if(first){first=false;throw Object.assign(Error('lost response'),{code:'functions/deadline-exceeded'});}return response(out);}});
 try{assert.equal(c.tap(tapPoint(server,now)),true);await assert.rejects(c.flush());now+=6000;c.advance();await c.flush();assert.equal(ids[0],ids[1]);assert.equal(server.attacks.melee,1);assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);await c.flush();assert.equal(c.current.inputState.nextSeq,2);assert.ok(!errors.some(e=>e.message==='INPUT_CLIENT_BLOCKED'));}finally{c.destroy();}
});

test('raven draw recovers after pending receipt synchronization without replacing the original batch ID',async()=>{
 let now=110000,server=battle('raven'),attempt=0;const ids=[],receipts=new Map();
 const c=createVerifiedInputClient(server,{now:()=>now,request:async(p,id)=>{
  ids.push(id);attempt++;
  if(attempt===2)throw Object.assign(Error('receipt pending'),{code:'ops/recovery-pending'});
  if(receipts.has(id))return receipts.get(id);
  const out=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=out.battle;receipts.set(id,response(out));
  if(attempt===1)throw Object.assign(Error('lost reply'),{code:'ops/timeout'});
  return response(out);
 }});
 try{
  assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);
  await assert.rejects(c.flush());await assert.rejects(c.flush());now+=4000;
  await c.flush();assert.equal(new Set(ids).size,1);assert.equal(server.inputState.nextSeq,1);
  assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true,'new arrows resume after receipt confirmation');
  await c.flush();assert.equal(server.inputState.nextSeq,2);
 }finally{c.destroy();}
});

test('definitively rejected stale raven input does not permanently lock later fresh arrows',async()=>{
 let now=110000,server=battle('raven'),attempt=0;const ids=[];
 const c=createVerifiedInputClient(server,{now:()=>now,request:async(p,id)=>{
  ids.push(id);if(++attempt===1){now+=4000;try{evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);}catch(e){throw Object.assign(Error(e.reason),{code:'functions/invalid-argument'});}}
  const out=evaluateInputs(server,{firstInputSeq:p.firstInputSeq,events:p.events,endAt:p.endAt},now);server=out.battle;return response(out);
 }});
 try{
  assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);await assert.rejects(c.flush());
  assert.equal(server.inputState.nextSeq,0,'rejected input never committed');
  assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true,'fresh gesture allowed after explicit rejection');
  await c.flush();assert.notEqual(ids[0],ids[1]);assert.equal(server.inputState.nextSeq,1);
 }finally{c.destroy();}
});

test('permission failures remain blocked and an uncertain stale batch is never discarded or assigned a fresh ID',async()=>{
 for(const code of ['functions/permission-denied','ops/timeout']){
  let now=110000;const ids=[];const c=createVerifiedInputClient(battle('raven'),{now:()=>now,request:async(p,id)=>{ids.push(id);throw Object.assign(Error('not a definitive time rejection'),{code});}});
  try{
   assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);await assert.rejects(c.flush());now+=4000;
   await assert.rejects(c.flush());assert.equal(new Set(ids).size,1);assert.equal(c.pendingCount,1);
   if(code==='functions/permission-denied')assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),false);
  }finally{c.destroy();}
 }
});
