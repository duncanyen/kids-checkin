const {test,after}=require('node:test');
const assert=require('node:assert/strict');
const {fixture}=require('./helpers/legacy-review-fixture.cjs');
const {collect}=require('../scripts/review-legacy-farms-readonly.cjs');
const sdk=require('../scripts/firebase-admin-sdk.cjs');
const {initializeApp,deleteApp}=sdk('firebase-admin/app');
const {getFirestore}=sdk('firebase-admin/firestore');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:8092'||process.env.GOOGLE_CLOUD_PROJECT!=='demo-nexus-private-farm')throw Error('ISOLATED_DEMO_EMULATOR_REQUIRED');
const app=initializeApp({projectId:'demo-nexus-private-farm'},'legacy-readonly-review');
const db=getFirestore(app);
after(()=>deleteApp(app));
async function seed(f){const batch=db.batch();for(const [p,d]of f.data)batch.set(db.doc(p),d);await batch.commit();}
function readonlyDB(){return{doc:p=>db.doc(p),collection:p=>db.collection(p),runTransaction:(fn,options)=>{assert.deepEqual(options,{readOnly:true});return db.runTransaction(fn,options);}};}
test('official emulator supports projected read-only transactions and leaves farm assets unchanged',async()=>{
 const f=fixture();await seed(f);
 const paths=f.rows.map(r=>db.doc(r.path));
 const before=(await db.getAll(...paths)).map(s=>s.data());
 const result=await collect({...f,db:readonlyDB()});
 assert.equal(result.summary.status,'DRY_RUN_CHECKS_PASSED_NOT_AUTHORIZED');
 assert.equal(result.summary.cleanFarms,2);
 assert.equal(result.summary.finalReleaseVerified,true);
 assert.ok(result.results.every(r=>r.readTime&&r.actor.uid==='actual-profile'));
 const text=JSON.stringify(result);
 for(const secret of ['DO_NOT_READ','12345','refinementStones','passwordHash','email'])assert.equal(text.includes(secret),false,secret);
 assert.deepEqual((await db.getAll(...paths)).map(s=>s.data()),before);
 assert.equal((await db.collection('ops_weapon_owners').get()).empty,true);
});
test('real duplicate profiles block resolution instead of using an Auth UID or arbitrary first result',async()=>{
 const f=fixture();await seed(f);await db.doc('users/duplicate-profile').set({accountId:'same-account',role:'removed'});
 try{const result=await collect({...f,db:readonlyDB()});assert.equal(result.summary.cleanFarms,0);assert.equal(result.summary.issueCounts.PROFILE_NOT_UNIQUE_OR_QUERY_LIMIT_REACHED,2);}finally{await db.doc('users/duplicate-profile').delete();}
});
test('orphan state and an unsettled battle are detected without reading reward fields',async()=>{
 const f=fixture();await seed(f);
 const orphan=f.M.W.ownerPath(f.actors[0])+'/states/orphan';
 const battle='ops_farm_active/'+f.M.D.hash(f.actors[1].uid+':'+f.actors[1].groupId);
 await db.doc(orphan).set({ownerId:f.actors[0].uid});await db.doc(battle).set({result:{coins:999999},privateValue:'DO_NOT_READ'});
 try{const result=await collect({...f,db:readonlyDB()});assert.equal(result.summary.blockedFarms,2);assert.equal(result.summary.issueCounts.EXISTING_STATES_REQUIRES_RECONCILIATION,1);assert.equal(result.summary.issueCounts.BATTLE_IN_PROGRESS_OR_UNPROVEN_SETTLEMENT,1);assert.equal(JSON.stringify(result).includes('999999'),false);}finally{await db.doc(orphan).delete();await db.doc(battle).delete();}
});
