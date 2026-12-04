import test from 'node:test';import assert from 'node:assert/strict';
import {createCompletedCombatClient} from '../js/farm/completed-combat-client.js';
import {makeCombatSnapshot} from '../js/farm/combat-damage.js';
import {inputSnapshot,evaluateCompletedInputs,tapPoint,ARENA} from '../js/farm/verified-combat.js';
const make=(kind='giant')=>inputSnapshot({...makeCombatSnapshot({equippedWeapon:'club',paladinbow:1,equippedBow:'paladinbow'},kind,'completion-seed'),id:'battle',kind,completionProtocol:1,ravenRulesVersion:3,startedAt:100000,approachEndsAt:107000,deadline:220000,attacks:{melee:0,ranged:0},health:kind==='raven'?50000:12000,maxHealth:kind==='raven'?50000:12000});
test('50 local attacks and more than 64 inputs do not send requests; final history reproduces exact HP and hit sequence',()=>{
 let now=110000;const battle=make(),hits=[];const c=createCompletedCombatClient(battle,{now:()=>now,onHit:h=>hits.push(h)});
 try{for(let i=0;i<100;i++){now=110000+i*55;assert.equal(c.tap(tapPoint(c.current,now)),true);c.advance();}
  assert.equal(c.current.inputState.nextSeq,100);const p=c.completionPacket(),r=evaluateCompletedInputs(battle,{firstInputSeq:0,events:p.events,endAt:p.endAt},now+15000);
  assert.equal(r.battle.health,c.current.health);assert.deepEqual(r.hits,hits);assert.equal(p.events.length,100);assert.deepEqual(c.completionPacket(),p);assert.equal(c.tap({x:195,y:400}),false);
 }finally{c.destroy();}
});
test('incremental arrows and mode switches produce the exact one-pass replay, including raven core/body damage',()=>{
 let now=110000;const b=make('raven'),hits=[];const c=createCompletedCombatClient(b,{now:()=>now,onHit:h=>hits.push(h)});
 try{for(let i=0;i<50;i++){now=110000+i*270;c.advance();assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);for(let n=0;n<16;n++){now+=16;c.advance();}}
  now+=2500;c.advance();const p=c.completionPacket(),r=evaluateCompletedInputs(b,{firstInputSeq:0,events:p.events,endAt:p.endAt},now+3500);
  assert.deepEqual(r.battle.inputState,c.current.inputState);assert.equal(r.battle.health,c.current.health);assert.deepEqual(r.hits,hits);
 }finally{c.destroy();}
});
test('per-frame advance never replays past gestures and rejected rate/short-pull inputs do not corrupt history',()=>{
 let now=110000;const b=make();const c=createCompletedCombatClient(b,{now:()=>now});
 try{assert.equal(c.shoot({...ARENA.bow},{...ARENA.bow}),false);assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),true);assert.equal(c.shoot({...ARENA.bow},{x:195,y:740}),false);
  for(let n=0;n<600;n++){now+=16;c.advance();}assert.equal(c.current.inputState.nextSeq,1);assert.equal(c.completionPacket().events.length,1);
 }finally{c.destroy();}
});
test('completion enforces server time, deadline, maximum event count and grace rather than the old 3s input window',()=>{
 const b=make();const at=110000,event={type:'tap',seq:0,at,...tapPoint(b,at)},p={firstInputSeq:0,events:[event],endAt:at};
 assert.doesNotThrow(()=>evaluateCompletedInputs(b,p,at+20000));
 for(const [body,stamp]of [[{...p,endAt:at+101},at],[{...p,endAt:b.deadline},b.deadline],[{...p,events:Array(4097).fill(event)},at],[p,b.deadline+1800001],[{...p,events:[{...event,damage:99999}]},at]])assert.throws(()=>evaluateCompletedInputs(b,body,stamp));
 assert.throws(()=>evaluateCompletedInputs({...b,completionProtocol:undefined},p,at));
});
