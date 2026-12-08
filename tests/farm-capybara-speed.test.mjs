import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {monsterBodies} from '../js/farm/verified-combat.js';

const old={kind:'capybara',startedAt:100000,approachEndsAt:105000,deadline:160000,inputRules:{}};
const current={...old,capybaraMotionVersion:2,approachEndsAt:101667,deadline:140000};

test('threefold patrol speed follows exactly the same spatial path and poses',()=>{
 for(let ms=0;ms<38000;ms+=41){
  const fast=monsterBodies(current,current.approachEndsAt+ms)[0];
  const slow=monsterBodies(old,old.approachEndsAt+ms*3)[0];
  assert.ok(Math.abs(fast.x-slow.x)<1e-9);assert.ok(Math.abs(fast.y-slow.y)<1e-9);
  assert.equal(fast.flip,slow.flip);assert.equal(fast.pose,slow.pose);
 }
});

test('entry retains endpoints and completes in 1667ms rather than 5000ms',()=>{
 for(const fraction of [0,.1,.25,.5,.75,.999,1]){
  const a=monsterBodies(current,current.startedAt+1667*fraction)[0];
  const b=monsterBodies(old,old.startedAt+5000*fraction)[0];
  assert.ok(Math.abs(a.x-b.x)<1e-9);assert.equal(a.y,b.y);
 }
});

test('existing battle snapshots keep original trajectory',()=>{
 for(const ms of [0,1000,4999,5000,11000,39000,59000]){
  const legacy=monsterBodies(old,old.startedAt+ms)[0];
  const explicit=monsterBodies({...old,capybaraMotionVersion:1},old.startedAt+ms)[0];
  assert.deepEqual(legacy,explicit);
 }
});

test('only capybara responds to the capybara motion version',()=>{
 for(const kind of ['cobra','gorilla','dragon','eagle','giant']){
  const b={...old,kind};
  assert.deepEqual(monsterBodies(b,113000),monsterBodies({...b,capybaraMotionVersion:2},113000));
 }
});

test('run animation cycles all four atlas leg poses at 24fps; other actions keep their timing',()=>{
 const source=readFileSync(new URL('../js/farm/capybara.js',import.meta.url),'utf8');
 const registration=source.slice(source.indexOf('export function registerCapybaraAnimations'),source.indexOf('export class'));
 const created=[];
 const scene={textures:{exists:()=>true},anims:{exists:()=>false,generateFrameNumbers:(_key,{start,end})=>Array.from({length:end-start+1},(_,i)=>start+i),create:config=>created.push(config)}};
 vm.runInNewContext(registration.replace('export ','' )+';registerCapybaraAnimations(scene)',{scene});
 const run=created.find(a=>a.key==='capybara_run');
 assert.equal(run.frameRate,24);assert.equal(run.repeat,-1);
 assert.equal(JSON.stringify(run.frames),'[0,1,2,3]');
 assert.equal(created.find(a=>a.key==='capybara_attack').frameRate,8);
 const atlas=JSON.parse(readFileSync(new URL('../assets/farm/capybara/v1/sheet.json',import.meta.url)));
 assert.equal(new Set(run.frames.map(i=>JSON.stringify(atlas.frames[i].frame))).size,4);
});
