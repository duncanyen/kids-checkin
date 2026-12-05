const{test}=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const{fixture}=require('./helpers/refinement-fixture.cjs'),W=require('../functions/weapon-repository.cjs'),D=require('../functions/domain.cjs');
const call=(f,a,p={},id)=>f.transactions.handle(f.request(a,p,id));
const list=async f=>(await call(f,'listWeapons',{weaponId:'kingbow'})).result.rows;
test('500 attack, 5 percent crit, 10 percent chain, all ranged targets, 50000/25000 prices and real asset bundles agree',async()=>{
 const C=await import('../../js/farm/combat-rules.js'),B=require('../functions/combat-balance.cjs'),Damage=await import('../../js/farm/combat-damage.js'),I=await import('../../js/farm/inventory-core.js'),A=await import('../../js/farm/asset-manifest.js');
 assert.equal(C.WEAPONS_CONFIG.kingbow.buyPrice,50000);assert.equal(C.WEAPONS_CONFIG.kingbow.sellPrice,25000);assert.equal(C.WEAPONS_CONFIG.kingbow.ranged,true);
 const balance=await B.merge({revision:22,weapons:{ironhammer:{attack:333,criticalRate:7,chainCriticalRate:8}}});
 assert.deepEqual(balance.weapons.kingbow,{attack:500,criticalRate:5,chainCriticalRate:10});assert.equal(balance.weapons.ironhammer.attack,333);
 for(const kind of Object.keys(C.ENEMY_HEALTH)){const b=Damage.makeCombatSnapshot({kingbow:1,equippedBow:'kingbow'},kind,'king-seed',balance);assert.equal(b.baseDamage.ranged,500);assert.equal(b.criticalRate.ranged,5);assert.equal(b.chainCriticalRate.ranged,10);}
 const f=await fixture({farmPatch:{kingbow:1,equippedBow:'kingbow'}}),h=await f.owner(),quote=await f.quote(h.equippedBowInstanceId);
 assert.equal(quote.currentStats.attack,500);assert.equal(quote.currentStats.chainCriticalRateBp,1000);assert.equal(quote.nextStats.attack,515);assert.equal(quote.nextStats.chainCriticalRateBp,1100);
 assert.equal(I.getUsedSpace({kingbow:2,refinementStones:100}),2);assert.ok(A.ASSET_MANIFEST.kingbow);assert.ok(A.CATALOG_ASSETS.includes('catalog_kingbow'));
});
test('V2 purchase replays once, preserves siblings, equipped sale rejects, two exact sales return 25000 each and zero stock keeps old counts valid',async()=>{
 const f=await fixture(),before=await f.farm(),requestId=crypto.randomUUID();
 await call(f,'buyWeapon',{item:'kingbow',quantity:2,unitPrice:1},requestId);await call(f,'buyWeapon',{item:'kingbow',quantity:2,unitPrice:1},requestId);
 assert.equal((await f.farm()).coins,before.coins-100000);let rows=await list(f);assert.equal(rows.length,2);assert.notEqual(rows[0].instanceId,rows[1].instanceId);
 const id=rows[0].instanceId;await call(f,'equipWeapon',{item:'kingbow',instanceId:id,currentlyEquipped:false,expectedWeaponRevision:rows[0].ownerRevision});rows=await list(f);assert.equal((await f.farm()).equippedBow,'kingbow');
 await assert.rejects(call(f,'sellItem',{item:'kingbow',quantity:1,instanceIds:[id],expectedWeaponRevision:rows[0].ownerRevision}));
 await call(f,'equipWeapon',{item:'kingbow',instanceId:id,currentlyEquipped:true,expectedWeaponRevision:rows[0].ownerRevision});
 for(let n=0;n<2;n++){const r=(await list(f))[0];await call(f,'sellItem',{item:'kingbow',quantity:1,instanceIds:[r.instanceId],expectedWeaponRevision:r.ownerRevision,unitPrice:999999});}
 assert.equal((await f.farm()).coins,before.coins-50000);assert.equal((await f.farm()).kingbow,0);assert.equal((await list(f)).length,0);assert.equal((await f.migration.verify(f.actor)).valid,true);
 assert.equal(Object.hasOwn((await f.owner()).counts,'kingbow'),false);
});
test('legacy fingerprints stay byte-identical, malformed headers still fail, insufficient money/capacity never creates kingbow',async()=>{
 const farm={mace:2,ironhammer:1,equippedWeapon:'ironhammer'},legacy=['mace','battleaxe','ironhammer','katana','shortbow','huntingbow','paladinbow'];
 const hash=D.fingerprint({counts:Object.fromEntries(legacy.map(k=>[k,farm[k]||0])),melee:'ironhammer',bow:null});assert.equal(W.signature(farm),hash);assert.equal(W.signature({...farm,kingbow:0}),hash);assert.notEqual(W.signature({...farm,kingbow:1}),hash);
 assert.throws(()=>W.assertProjection(farm,{counts:{...W.counts(farm),forged:1},equippedWeapon:'ironhammer',equippedBow:null}));
 const f=await fixture();await f.farmRef.update({'farm.coins':49999});await assert.rejects(call(f,'buyWeapon',{item:'kingbow',quantity:1}));assert.equal((await f.farm()).coins,49999);assert.equal((await list(f)).length,0);
 await f.farmRef.update({'farm.coins':100000,'farm.warehouseLimit':5});await assert.rejects(call(f,'buyWeapon',{item:'kingbow',quantity:1}));assert.equal((await f.farm()).coins,100000);assert.equal((await f.owner()).revision,0);
});
test('legacy stack purchase and a later explicit catalog-aware migration retain the new bow',async()=>{
 const f=await fixture();const raw=await f.farm();for(const k of ['weaponSchemaVersion','weaponGeneration','weaponInstanceRevision','weaponMigrationState'])delete raw[k];
 await f.farmRef.set({farm:raw});f.db.data.delete(W.ownerPath(f.actor));f.db.data.delete('ops_refining_migrations/'+W.scope(f.actor));
 // Remove old fixture allocations so this is a clean isolated legacy farm.
 for(const k of [...f.db.data.keys()])if(k.startsWith(W.ownerPath(f.actor)+'/'))f.db.data.delete(k);
 await call(f,'buyWeapon',{item:'kingbow',quantity:1});assert.equal((await f.farm()).kingbow,1);assert.equal(f.db.data.has(W.ownerPath(f.actor)),false);
 const review=await f.migration.review(f.actor);assert.equal(review.counts.kingbow,1);await f.migration.stage(f.actor,{generation:'kingbow-legacy-stage',expectedFingerprint:review.fingerprint});await f.migration.resume(f.actor);assert.equal((await list(f)).length,1);assert.equal((await f.migration.verify(f.actor)).valid,true);
});
