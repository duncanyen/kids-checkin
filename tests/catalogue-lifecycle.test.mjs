import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {retainCatalogue,enterFarmScene,canLeaveCatalogue} from '../js/farm/catalogue-lifecycle.js';
let user={accountId:'alice',docId:'profile-a',groupId:'A'},group='A',reloads=0;
globalThis.sessionStorage={getItem:()=>JSON.stringify(user)};
globalThis.localStorage={getItem:key=>key==='lastGroupId'?group:null};
globalThis.window={location:{reload:()=>reloads++}};
function scene(key){const ops=[];return{sys:{settings:{key},isSleeping:()=>true},input:{enabled:true},game:{input:{enabled:true},scene:{getScene:()=>null}},events:new EventEmitter(),tweens:{killAll:()=>ops.push('killTweens')},scene:{start:key=>ops.push(['start',key]),run:key=>ops.push(['run',key]),sleep:()=>ops.push('sleep'),stop:()=>ops.push('stop')},ops};}
test('sleep drops transient views, wake refreshes once; shutdown removes all retained listeners',()=>{
 const s=scene('ShopScene');let refresh=0,suspend=0,closed=0;
 s.eggResultDialog={close:()=>closed++};s.dialogContainer={setVisible:v=>assert.equal(v,false)};
 retainCatalogue(s,{suspend:()=>suspend++,refresh:()=>refresh++});
 const old=s.catalogueVisitToken;
 for(let i=0;i<4;i++){s.events.emit('sleep');s.events.emit('wake');}
 assert.equal(refresh,4);assert.equal(suspend,4);assert.equal(closed,4);assert.notEqual(s.catalogueVisitToken,old);assert.equal(s.events.listenerCount('wake'),1);
 s.events.emit('shutdown');assert.equal(s.events.listenerCount('wake'),0);assert.equal(s.events.listenerCount('sleep'),0);assert.equal(s.events.listenerCount('destroy'),0);assert.equal(s.catalogueRetained,false);
});
test('a sleeping shop can wake from the farm, while the farm still stops normally',()=>{
 const from=scene('MyFarmScene'),to=scene('ShopScene');retainCatalogue(to,{suspend(){},refresh(){}});from.game.scene.getScene=()=>to;
 assert.equal(enterFarmScene(from,'ShopScene'),true);assert.deepEqual(from.ops,[['run','ShopScene'],'stop']);
 const warehouse=scene('WarehouseScene');retainCatalogue(warehouse,{suspend(){},refresh(){}});
 assert.equal(enterFarmScene(warehouse,'MyFarmScene'),true);assert.deepEqual(warehouse.ops,[['run','MyFarmScene'],'sleep']);
});
test('busy economic operations and modal input locks reject navigation without changing either scene',()=>{
 for(const field of ['isProcessing','isFeeding']){const s=scene('WarehouseScene');s[field]=true;assert.equal(canLeaveCatalogue(s),false);assert.equal(enterFarmScene(s,'ShopScene'),false);assert.deepEqual(s.ops,[]);}
 const s=scene('ShopScene');s.input.enabled=false;assert.equal(enterFarmScene(s,'MyFarmScene'),false);assert.deepEqual(s.ops,[]);
});
test('different group/account/profile cannot reuse a dormant view or wake old data',()=>{
 const s=scene('ShopScene');let refresh=0;retainCatalogue(s,{suspend(){},refresh:()=>refresh++});
 const from=scene('MyFarmScene');from.game.scene.getScene=()=>s;
 const original={...user};const originalGroup=group;
 for(const change of [{groupId:'B'},{accountId:'bob'},{docId:'profile-new'}]){
  user={...original,...change};group=change.groupId||originalGroup;const before=reloads;
  assert.equal(enterFarmScene(from,'ShopScene'),false);assert.equal(reloads,before+1);s.events.emit('wake');assert.equal(s.input.enabled,false);assert.equal(refresh,0);s.input.enabled=true;assert.equal(enterFarmScene(s,'MyFarmScene'),false);assert.equal(reloads,before+3);
 }
 user=original;group=originalGroup;
});
test('noncatalogue routes preserve the original start lifecycle',()=>{const s=scene('LobbyScene');assert.equal(enterFarmScene(s,'VisitScene'),true);assert.deepEqual(s.ops,[['start','VisitScene']]);});

test('rapid navigation cannot queue two destinations before Phaser completes the handoff',()=>{
 const s=scene('ShopScene');retainCatalogue(s,{suspend(){},refresh(){}});
 assert.equal(enterFarmScene(s,'MyFarmScene'),true);assert.equal(enterFarmScene(s,'WarehouseScene'),false);assert.deepEqual(s.ops,[['run','MyFarmScene'],'sleep']);
 s.events.emit('sleep');assert.equal(s.catalogueTransitionPending,false);
});
