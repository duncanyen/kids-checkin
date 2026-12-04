import test from 'node:test';
import assert from 'node:assert/strict';
import {farmPresentationAssets} from '../js/farm/farm-presentation.js';
import {ALL_ASSETS,ASSET_MANIFEST} from '../js/farm/asset-manifest.js';
test('only owned selected background and necessary own poultry art are entry dependencies',()=>{
 const keys=farmPresentationAssets({ownedSceneIds:['fuji','hallstatt'],activeSceneId:'hallstatt',hensState:[{breed:'onagadori'}]});
 assert.ok(keys.includes('scene_hallstatt_portrait')&&keys.includes('scene_hallstatt_landscape')&&keys.includes('onagadori'));assert.ok(!keys.includes('scene_fuji_portrait'));assert.ok(!keys.includes('silkie'));
 for(const key of ['raven','dragon','eagle','gorilla','hornet','guard_mastiff','catalog_katana'])assert.ok(!keys.includes(key));assert.ok(keys.every(k=>ASSET_MANIFEST[k]));assert.ok(keys.length<ALL_ASSETS.length);
});
test('live visit poultry stays supported; an unowned/unknown selected theme never bypasses ownership',()=>{
 const keys=farmPresentationAssets({activeSceneId:'hallstatt'},{liveBreeds:true});assert.ok(keys.includes('farm_map'));assert.ok(!keys.includes('scene_hallstatt_portrait'));assert.ok(keys.includes('hen'));for(const id of ['silkie','bresse','onagadori'])assert.ok(!keys.includes(id),'unowned live breeds are loaded only when a snapshot needs them');
});
