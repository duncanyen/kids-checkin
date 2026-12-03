import test from 'node:test';
import assert from 'node:assert/strict';
import {WEAPONS_CONFIG as W,hitsToDefeat,equippedBow,weaponDamage} from '../js/farm/combat-rules.js';
import {rollHomeBossEncounter,rollVisitBossEncounter} from '../js/farm/gorilla-rules.js';
import {launchVelocity,arrowPoint,arrowHits,archeryControlLayout,boundedArenaPull} from '../js/farm/archery-core.js';
import {getUsedSpace} from '../js/farm/inventory-core.js';
test('flying enemies require owned equipped bows with exact hit counts',()=>{
 for(const key of ['club','mace','battleaxe'])for(const enemy of ['eagle','dragon'])assert.equal(weaponDamage(W[key],enemy),0);
 assert.equal(hitsToDefeat(W.shortbow,'dragon'),20);assert.equal(hitsToDefeat(W.huntingbow,'dragon'),10);
 assert.equal(hitsToDefeat(W.shortbow,'eagle'),10);assert.equal(hitsToDefeat(W.huntingbow,'eagle'),5);
 assert.equal(equippedBow({shortbow:1}),null);assert.equal(equippedBow({equippedBow:'shortbow',shortbow:0}),null);
 assert.equal(equippedBow({equippedBow:'shortbow',shortbow:1}),W.shortbow);
 for(const key of ['shortbow','huntingbow','paladinbow'])for(const enemy of ['wolf','tiger','gorilla'])assert.ok(weaponDamage(W[key],enemy)>0);
});
test('paladin bow takes exactly three eagle hits or five dragon hits and occupies inventory space',()=>{
 assert.equal(W.paladinbow.buyPrice,10000);assert.equal(W.paladinbow.sellPrice,5000);
 assert.equal(hitsToDefeat(W.paladinbow,'eagle'),3);assert.equal(hitsToDefeat(W.paladinbow,'dragon'),5);
 assert.equal(equippedBow({equippedBow:'paladinbow',paladinbow:0}),null);
 assert.equal(equippedBow({paladinbow:1}),null);
 assert.equal(equippedBow({equippedBow:'paladinbow',paladinbow:1}),W.paladinbow);
 assert.equal(getUsedSpace({inventoryEggs:2,paladinbow:3}),5);
});
test('exclusive exact odds on home and visited coops, eagle never below lv3',()=>{
 for(const roll of [rollHomeBossEncounter,rollVisitBossEncounter]){
  for(const level of [1,2,3,4]){
   const count={eagle:0,dragon:0,gorilla:0,none:0};let total;
   roll(level,(_,max)=>{total=max;return max;});
   if(!total){assert.equal(level,1);continue;}
   for(let i=1;i<=total;i++)count[roll(level,()=>i)||'none']++;
   assert.equal(count.eagle/total,level>=3?1/20:0);
   assert.equal(count.gorilla/total,level>=3?1/30:0);
   assert.equal(count.dragon/total,roll===rollHomeBossEncounter?1/20:1/30);
  }
 }
});
test('drag direction, capped power, gravity, swept collision and misses',()=>{
 assert.equal(launchVelocity({x:0,y:0},{x:0,y:5}),null);
 const v=launchVelocity({x:195,y:730},{x:195,y:830});assert.deepEqual(v,{x:0,y:-900});
 assert.equal(Math.hypot(...Object.values(launchVelocity({x:0,y:0},{x:0,y:500}))),1050);
 assert.deepEqual(arrowPoint({x:195,y:730},v,1),{x:195,y:10});
 const bounds={centerX:200,centerY:200,width:100,height:100};
 assert.equal(arrowHits({x:0,y:200},{x:400,y:200},bounds),true);
 assert.equal(arrowHits({x:0,y:140},{x:400,y:140},bounds),false);
});
test('archery controls leave a full-power pull area above the viewport bottom',()=>{
 for(const view of [{left:0,top:0,width:390,height:844,zoom:1},{left:0,top:-40,width:390,height:924,zoom:1},{left:-600,top:0,width:1590,height:844,zoom:.4},{left:0,top:0,width:390,height:844,zoom:.6}]){
  const layout=archeryControlLayout(view),bottom=view.top+view.height;
  assert.ok((layout.bow.y-view.top)/view.height<=.76+1e-10);
  assert.ok((bottom-layout.bow.y-1050/9)*view.zoom>=80-1e-10,'full-power downward pull still clears 80 screen pixels above the bottom controls');
  assert.ok(layout.button.x+58<layout.bow.x-44,'switch remains beside the bow');
  assert.ok(layout.help.y+25<bottom-100,'instructions remain above the bottom control area');
 }
});

test('out-of-arena pulls are constrained to valid coordinates and keep the existing power cap',()=>{
 const arena={width:390,height:844};
 assert.deepEqual(boundedArenaPull({x:195,y:950},arena),{x:195,y:844});
 assert.deepEqual(boundedArenaPull({x:-80,y:950},arena),{x:0,y:844});
 assert.deepEqual(boundedArenaPull({x:450,y:-10},arena),{x:390,y:0});
 assert.equal(boundedArenaPull({x:NaN,y:500},arena),null);
 const velocity=launchVelocity({x:195,y:641.44},boundedArenaPull({x:195,y:2000},arena));assert.equal(Math.hypot(velocity.x,velocity.y),1050);
});

test('a constrained over-pull passes unchanged authoritative coordinate checks; the original out-of-bounds input rejects',async()=>{
 const {inputSnapshot,evaluateInputs,ARENA}=await import('../js/farm/verified-combat.js'),{makeCombatSnapshot}=await import('../js/farm/combat-damage.js');
 const b=inputSnapshot({...makeCombatSnapshot({equippedWeapon:'club',equippedBow:'paladinbow',paladinbow:1},'eagle','bounded-test'),id:'bounded',kind:'eagle',health:800,attacks:{melee:0,ranged:0},startedAt:1000,approachEndsAt:2000,deadline:60000});
 const payload=pull=>({firstInputSeq:0,events:[{seq:0,type:'shoot',at:1100,origin:{...ARENA.bow},pull}],endAt:1200});
 assert.throws(()=>evaluateInputs(b,payload({x:195,y:950}),1200),/INPUT_SHOOT_ORIGIN/);
 const valid=evaluateInputs(b,payload(boundedArenaPull({x:195,y:950},ARENA)),1200);assert.equal(valid.battle.inputState.nextSeq,1);assert.equal(valid.battle.inputState.arrows.length,1);
});
