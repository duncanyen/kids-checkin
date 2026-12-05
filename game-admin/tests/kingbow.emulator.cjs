const{test,after}=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8095'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('EXACT_DEMO_EMULATOR_REQUIRED');
const sdk=require('../../scripts/firebase-admin-sdk.cjs'),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
const{fixture}=require('./helpers/refinement-fixture.cjs'),W=require('../functions/weapon-repository.cjs');
const app=initializeApp({projectId:'demo-nexus-private-farm'},'kingbow-feature'),db=getFirestore(app);after(()=>deleteApp(app));
async function setup(){const tag=crypto.randomBytes(6).toString('hex');return fixture({db,actor:{uid:'king-'+tag,groupId:'king-group-'+tag,accountId:'demo'}});}
const call=(f,a,p={},id)=>f.transactions.handle(f.request(a,p,id));
test('real Firestore: concurrent same purchase and sale requests commit once, retain price and old allocation counts after sold out',async()=>{
 const f=await setup(),id=crypto.randomUUID();await Promise.all([call(f,'buyWeapon',{item:'kingbow',quantity:1},id),call(f,'buyWeapon',{item:'kingbow',quantity:1},id)]);
 assert.equal((await f.farm()).coins,950000);const row=(await call(f,'listWeapons',{weaponId:'kingbow'})).result.rows[0];assert.equal(row.refineLevel,0);
 const sale=crypto.randomUUID(),payload={item:'kingbow',quantity:1,instanceIds:[row.instanceId],expectedWeaponRevision:row.ownerRevision};
 await Promise.all([call(f,'sellItem',payload,sale),call(f,'sellItem',payload,sale)]);assert.equal((await f.farm()).coins,975000);assert.equal((await f.farm()).kingbow,0);
 assert.equal((await f.migration.verify(f.actor)).valid,true);assert.equal(Object.hasOwn((await f.owner()).counts,'kingbow'),false);
});
test('real Firestore: new bow +1 preview/commit uses 500/5/10 base and cannot be fetched through another farm',async()=>{
 const f=await setup();await call(f,'buyWeapon',{item:'kingbow',quantity:1});const row=(await call(f,'listWeapons',{weaponId:'kingbow'})).result.rows[0],q=await f.quote(row.instanceId);
 assert.equal(q.currentStats.attack,500);assert.equal(q.currentStats.chainCriticalRateBp,1000);assert.equal(q.nextStats.attack,515);await f.execute(q);
 const item=(await call(f,'getWeapon',{instanceId:row.instanceId})).result;assert.equal(item.refineLevel,1);
 const repo=W.createWeaponRepository({db}),other={...f.actor,groupId:'another-isolated-group'};
 const farm=await f.farm();await assert.rejects(db.runTransaction(t=>repo.get(t,other,farm,row.instanceId)),{code:'permission-denied'});
});
