import test from 'node:test';
import assert from 'node:assert/strict';
import {BREEDS,HOUR,settlePoultry,poultryPatch,collectPoultry,tradePoultry,feedPoultry,takePoultryEgg,clearPoultryEggs,productionInterval} from '../js/farm/poultry.js';
import {getUsedSpace} from '../js/farm/inventory-core.js';
import {initialFarm,isFarmSave} from '../js/farm/save-core.js';
import {farmPresentationAssets} from '../js/farm/farm-presentation.js';
import {ASSET_MANIFEST,CATALOG_ASSETS,CORE_ASSETS} from '../js/farm/asset-manifest.js';
import {outdoorCounts} from '../js/farm/poultry-housing.js';
const apply=(farm,patch)=>({...farm,...Object.fromEntries(Object.entries(patch).map(([k,v])=>[k.slice(5),v]))});
const seed=()=>({...initialFarm(0),coins:20000,warehouseLimit:100,coopLevel:3,hens:1,hensState:[{id:'a',breed:'araucana',laidAt:0,isSick:false}]});
test('Araucana purchase/sale uses 8000/4000; insufficient money, capacity and quantity cannot mutate save',()=>{
 const f=seed(),before=structuredClone(f);assert.equal(BREEDS.araucana.eggPrice,160);
 const bought=apply(f,tradePoultry(f,'araucana',1,'buy',0,['new']));assert.equal(bought.coins,12000);assert.equal(bought.hensState[1].breed,'araucana');
 assert.equal(tradePoultry(f,'araucana',1,'sell',0)['farm.coins'],24000);
 assert.throws(()=>tradePoultry({...f,coins:7999},'araucana',1,'buy',0),/金幣不足/);
 assert.throws(()=>tradePoultry(f,'araucana',20,'buy',0),/雞舍空間不足/);
 assert.throws(()=>tradePoultry(f,'araucana',0,'buy',0));assert.deepEqual(f,before);
});
test('six-hour laying, four-egg cap, collection and old saves remain valid',()=>{
 const f=seed();assert.equal(settlePoultry(f,6*HOUR-1).ready.araucana,0);assert.equal(settlePoultry(f,6*HOUR).ready.araucana,1);
 const full=apply(f,poultryPatch(settlePoultry(f,48*HOUR)));assert.equal(full.readyEggs.araucana,4);assert.equal(full.cleanliness,8);assert.ok(isFarmSave(full));
 const collected=collectPoultry(full,48*HOUR);assert.equal(collected.patch['farm.araucanaEggs'],4);assert.equal(collected.total,4);
 assert.equal(getUsedSpace({araucanaEggs:4,worms:1}),5);
 const old=initialFarm(0);delete old.araucanaEggs;delete old.readyEggs.araucana;assert.ok(isFarmSave(old));
 assert.equal(isFarmSave({...full,readyEggs:{...full.readyEggs,araucana:-1}}),false);
 assert.equal(isFarmSave({...full,araucanaEggs:-1}),false);
});
test('sickness, feeding, theft, last bird sale and card effects apply to Araucana',()=>{
 const f=seed();assert.equal(feedPoultry({...f,worms:1},'worms','araucana',5.5*HOUR)['farm.readyEggs'].araucana,1);
 assert.equal(settlePoultry({...f,hensState:[{...f.hensState[0],isSick:true,sickTimestamp:1}]},24*HOUR).ready.araucana,0);
 assert.ok(Math.abs(productionInterval({...f,cardProductionSpeedBp:1000},'araucana')-6*HOUR/1.1)<0.001);
 assert.equal(settlePoultry({...f,cardDirtReductionBp:3000},6*HOUR).cleanliness,1.4);
 const full=apply(f,poultryPatch(settlePoultry(f,24*HOUR)));assert.equal(takePoultryEgg(full,0,24*HOUR).breed,'araucana');
 assert.equal(clearPoultryEggs(full,24*HOUR)['farm.readyEggs'].araucana,0);
 const sold=apply(full,tradePoultry(full,'araucana',1,'sell',24*HOUR));assert.equal(sold.hens,0);assert.equal(collectPoultry(sold,24*HOUR).patch['farm.araucanaEggs'],4);
});
test('new breed and egg load on demand; catalogues load lightweight icons and housing includes the breed',()=>{
 const f=seed(),assets=farmPresentationAssets(f);assert.ok(assets.includes('araucana'));assert.ok(assets.includes('araucana_egg'));assert.equal(outdoorCounts(f).araucana,1);
 for(const key of ['araucana','araucana_egg','catalog_araucana','catalog_araucana_egg'])assert.ok(ASSET_MANIFEST[key]);
 assert.ok(CATALOG_ASSETS.includes('catalog_araucana'));assert.ok(!CATALOG_ASSETS.includes('araucana'));assert.ok(!CORE_ASSETS.includes('araucana'));
 assert.ok(!farmPresentationAssets(initialFarm(0)).includes('araucana'));
});
