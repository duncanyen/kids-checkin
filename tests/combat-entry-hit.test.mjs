import test from 'node:test';import assert from 'node:assert/strict';
import {makeCombatSnapshot,battleAttackAvailable} from '../js/farm/combat-damage.js';
import {inputSnapshot,evaluateInputs,tapPoint,monsterBodies,bodyOnScreen,ARENA} from '../js/farm/verified-combat.js';
import {GRAVITY} from '../js/farm/archery-core.js';
const flights={wolf:0,tiger:0,dragon:10000,eagle:10000,hornet:10000,gorilla:10000,cobra:8000,giant:7000,mole:0};
function battle(kind){return inputSnapshot({...makeCombatSnapshot({ironhammer:1,equippedWeapon:'ironhammer',paladinbow:1,equippedBow:'paladinbow'},kind,'entry-test'),id:kind,kind,startedAt:100000,approachEndsAt:100000+flights[kind],deadline:170000,health:50000,attacks:{melee:0,ranged:0}},true);}
const run=(b,events,endAt)=>evaluateInputs(b,{firstInputSeq:0,events,endAt},endAt);
function aim(b,at){for(let seconds=.3;seconds<=1.8;seconds+=.025){const body=monsterBodies(b,at+seconds*1000)[0],velocity={x:(body.x-ARENA.bow.x)/seconds,y:(body.y+body.height*(.5-body.originY)-ARENA.bow.y-GRAVITY*seconds**2/2)/seconds},pull={x:ARENA.bow.x-velocity.x/9,y:ARENA.bow.y-velocity.y/9};if(pull.x>=0&&pull.x<=390&&pull.y>=0&&pull.y<=844)return{origin:{...ARENA.bow},pull};}throw Error('No legal interception');}
test('visible moving ground monsters are hittable during entry, with original path and deadlines intact',()=>{
 for(const kind of ['gorilla','cobra','giant','wolf','tiger','mole']){const b=battle(kind),at=b.startedAt+(kind==='wolf'||kind==='tiger'?3000:kind==='mole'?100:flights[kind]*.6),point=tapPoint(b,at),before=structuredClone(b);assert.ok(bodyOnScreen(monsterBodies(b,at)[0]));const r=run(b,[{type:'tap',seq:0,at,...point}],at);assert.equal(r.hits.length,1,kind);assert.ok(r.damage>0,kind);if(flights[kind])assert.ok(at<b.approachEndsAt);assert.equal(r.battle.approachEndsAt,b.approachEndsAt);assert.equal(r.battle.deadline,b.deadline);assert.deepEqual(b,before);}
});
test('arrows hit all flying monsters before arrival; empty space and incompatible melee still do no damage',()=>{
 for(const kind of ['dragon','eagle','hornet']){const b=battle(kind),at=b.startedAt+300,shot={type:'shoot',seq:0,at,...aim(b,at)},r=run(b,[shot],at+1800);assert.equal(r.hits.length,1,kind);assert.ok(r.hits[0].at<b.approachEndsAt,kind);assert.throws(()=>run(b,[{type:'tap',seq:0,at,...tapPoint(b,at)}],at),/INPUT_TAP_POINT/);const miss=run(b,[{...shot,pull:{x:195,y:ARENA.bow.y-50}}],at+2500);assert.equal(miss.damage,0,kind);}
});
test('offscreen bodies and pre-start/expired attacks cannot count as visible-entry hits',()=>{
 for(const kind of ['wolf','tiger','cobra','giant']){const b=battle(kind);assert.equal(bodyOnScreen(monsterBodies(b,b.startedAt)[0]),false,kind);const r=run(b,[{type:'tap',seq:0,at:b.startedAt,x:195,y:400}],b.startedAt);assert.equal(r.damage,0);assert.equal(battleAttackAvailable(b,b.startedAt-1),false);assert.equal(battleAttackAvailable(b,b.deadline),false);}
});
