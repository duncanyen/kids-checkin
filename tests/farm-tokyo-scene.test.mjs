import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {FARM_SCENES,sceneDayPhase,nextScenePhaseDelay,sceneVisualTheme,scenePurchasePatch,sceneSelectionPatch,sceneArtKeys} from '../js/farm/farm-scenes-core.js';
import {farmPresentationAssets} from '../js/farm/farm-presentation.js';
import {addFarmBackground,getFarmMapLayout} from '../js/farm/scenery.js';
const stamp=text=>Date.parse(text+'+08:00');
const farm={coins:600000,ownedSceneIds:['tokyo'],activeSceneId:'tokyo'};
test('Tokyo costs 500000 once; selection is owned, free, and grouped farm data stays intact',()=>{
 assert.equal(FARM_SCENES.tokyo.price,500000);
 const original={coins:500000,ownedSceneIds:['fuji'],hens:12};
 assert.deepEqual(scenePurchasePatch(original,'tokyo'),{'farm.coins':0,'farm.ownedSceneIds':['fuji','tokyo']});
 assert.equal(original.coins,500000);assert.throws(()=>scenePurchasePatch({coins:499999},'tokyo'),/金幣不足/);
 assert.throws(()=>scenePurchasePatch(farm,'tokyo'),/已擁有/);
 assert.deepEqual(sceneSelectionPatch(farm,'tokyo'),{'farm.activeSceneId':'tokyo'});assert.throws(()=>sceneSelectionPatch({coins:900000},'tokyo'),/尚未擁有/);
});
test('06:00 and 18:00 boundaries use Taipei even with another process timezone',()=>{
 for(const [at,phase,delay]of [['2026-12-07T05:59:59.999','night',1],['2026-12-07T06:00:00','day',43200000],['2026-12-07T17:59:59.999','day',1],['2026-12-07T18:00:00','night',43200000],['2026-12-07T23:59:59','night',21601000]]){
  assert.equal(sceneDayPhase(stamp(at)),phase);assert.equal(nextScenePhaseDelay(stamp(at)),delay);
  assert.equal(sceneVisualTheme(farm,stamp(at)).portrait,`scene_tokyo_${phase}_portrait`);
 }
 assert.equal(sceneVisualTheme({activeSceneId:'tokyo'},stamp('2026-12-07T20:00:00')).id,'default');
});
test('both phases and orientations warm only for an equipped Tokyo scene',()=>{
 assert.equal(sceneArtKeys(FARM_SCENES.tokyo).length,4);
 const keys=farmPresentationAssets(farm);for(const k of sceneArtKeys(FARM_SCENES.tokyo))assert.ok(keys.includes(k));
 assert.equal(farmPresentationAssets({}).some(k=>k.includes('tokyo')),false);
});
test('live boundary swaps only texture, focus repairs suspended timing, cleanup removes timer/listeners',t=>{
 t.mock.timers.enable({apis:['Date','setTimeout'],now:stamp('2026-12-07T17:59:59')});
 const oldWindow=globalThis.window,oldDocument=globalThis.document;globalThis.window=new EventTarget();globalThis.document=new EventTarget();
 const events=new EventEmitter(),registryEvents=new EventEmitter();let images=0,texture;
 const image={setOrigin(){return this;},setDepth(){return this;},setData(){return this;},setTexture(k){texture=k;return this;},setPosition(){return this;},setDisplaySize(){return this;}};
 const s={sys:{settings:{key:'MyFarmScene'}},scale:{width:390,height:844},add:{image(){images++;return image;}},textures:{exists:()=>true},events,registry:{events:registryEvents,get:()=>farm}};
 try{
  addFarmBackground(s,true);assert.equal(texture,'scene_tokyo_day_portrait');
  t.mock.timers.tick(1000);assert.equal(texture,'scene_tokyo_night_portrait');assert.equal(images,1);assert.equal(s.displayedFarmSceneId,'tokyo');
  t.mock.timers.setTime(stamp('2026-12-08T07:00:00'));window.dispatchEvent(new Event('focus'));assert.equal(texture,'scene_tokyo_day_portrait');
  events.emit('shutdown');t.mock.timers.tick(43200000);assert.equal(texture,'scene_tokyo_day_portrait');assert.equal(registryEvents.listenerCount('changedata-myFarmData'),0);
 }finally{globalThis.window=oldWindow;globalThis.document=oldDocument;t.mock.timers.reset();}
});
test('Tokyo visit uses the target farm and preserves map reference round trips',t=>{
 t.mock.timers.enable({apis:['Date','setTimeout'],now:stamp('2026-12-07T20:00:00')});
 const oldWindow=globalThis.window,oldDocument=globalThis.document;globalThis.window=new EventTarget();globalThis.document=new EventTarget();let texture;
 const image={setOrigin(){return this;},setDepth(){return this;},setData(){return this;},setTexture(k){texture=k;return this;},setPosition(){return this;},setDisplaySize(){return this;}};
 const s={sys:{settings:{key:'VisitScene'}},targetFarmData:farm,scale:{width:1280,height:720},add:{image:()=>image},textures:{exists:()=>true},events:new EventEmitter(),registry:{events:new EventEmitter(),get:()=>({})}};
 try{addFarmBackground(s,true);assert.equal(texture,'scene_tokyo_night_landscape');const map=getFarmMapLayout(s);for(const [x,y]of [[370,322],[250,961],[500,1137]]){const p=map.point(x,y),r=map.reference(p.x,p.y);assert.ok(Math.abs(r.x-x)<1e-6);assert.ok(Math.abs(r.y-y)<1e-6);}s.events.emit('shutdown');}finally{globalThis.window=oldWindow;globalThis.document=oldDocument;t.mock.timers.reset();}
});
