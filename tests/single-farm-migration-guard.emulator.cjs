const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),crypto=require('node:crypto');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8094'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('Exact localhost demo environment required; production is forbidden');
const sdk=require('../scripts/firebase-admin-sdk.cjs'),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore,Timestamp,GeoPoint}=sdk('firebase-admin/firestore');
const G=require('../scripts/lib/single-farm-migration-guard.cjs'),J=require('../scripts/lib/weapon-migration-job.cjs'),W=require('../game-admin/functions/weapon-repository.cjs');
const app=initializeApp({projectId:'demo-nexus-private-farm'}),db=getFirestore(app),core=path.resolve(__dirname,'..');
test.after(()=>deleteApp(app));
async function fixture(){
 const actor={uid:'synthetic-'+crypto.randomBytes(4).toString('hex'),groupId:'synthetic-'+crypto.randomBytes(4).toString('hex'),accountId:'player'};
 await db.doc('users/'+actor.uid).set({accountId:actor.accountId});await db.doc('groups/'+actor.groupId).set({members:[actor.accountId]});
 await db.doc(W.farmPath(actor)).set({farm:{coins:1777,eggs:9,battleaxe:1,huntingbow:1,equippedWeapon:'battleaxe',equippedBow:'huntingbow',timestamp:Timestamp.fromMillis(1700000000000),geo:new GeoPoint(25,121),bytes:Buffer.from([1,2,3]),ref:db.doc('synthetic/reference')},outsideFarm:'keep'});
 const project='demo-nexus-private-farm',plan=await J.buildPlan({db,project,actors:[actor],runId:crypto.randomUUID()}),audit=[];
 const safe=G.protectDatabase(db,{core,plan,writeAllowed:true,audit}),job=J.createJob({db:safe,plan,project});return{actor,plan,audit,safe,job};
}
test('real SDK transactions retain native Firestore types and create exactly two allocations; replay does not duplicate',async()=>{
 const f=await fixture();assert.equal((await f.job.run({batchSize:2,maxBatches:1})).complete,true);assert.equal((await f.job.run({batchSize:2})).complete,true);
 const snap=await db.doc(W.farmPath(f.actor)).get(),farm=snap.data().farm;
 assert.equal(farm.coins,1777);assert.equal(farm.timestamp.toMillis(),1700000000000);assert.equal(farm.geo.latitude,25);assert.deepEqual(farm.bytes,Buffer.from([1,2,3]));assert.equal(farm.ref.path,'synthetic/reference');assert.equal(snap.data().outsideFarm,'keep');
 assert.equal((await db.collection(W.ownerPath(f.actor)+'/allocations').get()).size,2);assert.equal(f.audit.length,2);assert.ok(f.audit.flatMap(a=>a.writes).filter(w=>w.kind==='farm').every(w=>w.unchanged));
});
test('real rollback keeps newer coin/egg progress and retained allocation history',async()=>{
 const f=await fixture();await f.job.run({batchSize:2});const ref=db.doc(W.farmPath(f.actor));await ref.update({'farm.coins':2444,'farm.eggs':21});
 assert.equal((await f.job.run({operation:'rollback'})).complete,true);const farm=(await ref.get()).data().farm;assert.equal(farm.coins,2444);assert.equal(farm.eggs,21);assert.equal(farm.weaponSchemaVersion,undefined);assert.equal(farm.ref.path,'synthetic/reference');
 assert.equal((await db.collection(W.ownerPath(f.actor)+'/allocations').get()).size,2);
});
test('real transaction rejects coin corruption atomically and readonly wrapper rejects any writes',async()=>{
 const f=await fixture(),ref=db.doc(W.farmPath(f.actor));
 await assert.rejects(f.safe.runTransaction(async t=>{const farm=(await t.get(ref)).data().farm;t.update(ref,{farm:{...farm,coins:1}});}),/CHANGE_BLOCKED/);
 assert.equal((await ref.get()).data().farm.coins,1777);assert.equal(f.audit.length,0);
 const readonly=G.protectDatabase(db,{core,plan:f.plan,writeAllowed:false});await assert.rejects(readonly.runTransaction(async t=>{await t.get(ref);t.update(ref,{farm:{coins:0}});}),/READ_ONLY/);
});
