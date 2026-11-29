// Review-only harness: execute the real export wiring with isolated MemoryDB.
// A passing risk test reproduces the limitation; it does not certify Eventarc.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const {MemoryDB}=require('../../game-admin/tests/memory-db.cjs');
const root=path.resolve(__dirname,'../../game-admin/functions');
function fixture(statisticsEnabled=true){
 const db=new MemoryDB(),module={exports:{}};
 const stubs={
  'firebase-admin/app':{initializeApp(){}},'firebase-admin/firestore':{getFirestore:()=>db},'firebase-admin/auth':{getAuth:()=>({})},
  'firebase-functions/params':{defineBoolean:(name,options)=>{if(name==='NEXUS_REFINEMENT_STATISTICS_ENABLED')assert.equal(options.default,false);return{value:()=>name==='NEXUS_REFINEMENT_STATISTICS_ENABLED'&&statisticsEnabled};}},
  'firebase-functions/logger':{error(){}},
  'firebase-functions/v2/firestore':{onDocumentWritten:(options,handler)=>({options,handler})},
  './service.cjs':{createService:()=>({})},'./callables.cjs':{createCallables:()=>({})},
 };
 vm.runInNewContext(fs.readFileSync(path.join(root,'index.cjs'),'utf8'),{module,require:id=>stubs[id]||require(path.join(root,id))},{filename:'review-index.cjs'});
 return{db,exports:module.exports};
}
function event(raw,before,params={id:'one',groupId:'G',accountId:'A'}){return{id:'event-one',params,data:{before:{exists:!!before,data:()=>before},after:{exists:true,data:()=>raw,ref:{path:'ops_weapon_owners/owner/states/one'},updateTime:{toMillis:()=>Date.parse('2026-11-29T01:00:00Z')}}}};}
test('eight observers use Taiwan, retry and maxInstances=3; flags are not a statistics stop switch',()=>{
 const f=fixture(),entries=Object.entries(f.exports).filter(([n])=>n.startsWith('gameOpsRefinement'));
 assert.equal(entries.length,8);for(const [,x]of entries){assert.equal(x.options.region,'asia-east1');assert.equal(x.options.retry,true);assert.equal(x.options.maxInstances,3);}
 assert.ok(Object.values(require(path.join(root,'weapon-instance-config.cjs'))).every(v=>v===false));
});
test('closed-feature ordinary farm coin change still records snapshot, replay does not alter player assets',async()=>{
 const f=fixture(),farm={coins:100,mace:1};f.db.data.set('groups/G/users/A',{farm:structuredClone(farm)});
 const e=event({farm},{farm:{...farm,coins:90}}),handler=f.exports.gameOpsRefinementFarmSnapshot.handler;
 await handler(e);await handler(e);assert.equal((await f.db.collection('ops_refinement_farm_snapshots').get()).size,1);
 assert.deepEqual(f.db.data.get('groups/G/users/A'),{farm});assert.equal(f.db.data.size,2);
});
test('closed-feature opened chest with zero stones is projected once; unopened chest ignored',async()=>{
 const f=fixture(),handler=f.exports.gameOpsRefinementChestStone.handler,raw={uid:'p',groupId:'G',accountId:'A',status:'unopened'};
 await handler(event(raw));assert.equal(f.db.data.size,0);
 const e=event({...raw,status:'opened',openedAt:Date.parse('2026-11-29T01:00:00Z'),result:{coins:100}});
 await handler(e);await handler(e);const rows=await f.db.collection('ops_refinement_records').get();assert.equal(rows.size,1);assert.equal(rows.docs[0].data().quantity,0);
});
test('delete event now tombstones captured state without modifying player assets',async()=>{
 const f=fixture(),handler=f.exports.gameOpsRefinementState.handler,e=event({instanceId:'one',ownerId:'owner',weaponId:'mace',refineLevel:0,refineFailCount:0,revision:1,updatedAt:1});
 await handler(e);e.data.before=e.data.after;e.data.after={exists:false};e.time='2026-11-29T01:00:01.000000001Z';await handler(e);
 const rows=await f.db.collection('ops_refinement_state_views').get();assert.equal(rows.size,1);assert.equal(rows.docs[0].data().deleted,true);
});
test('changed projected receipt is quarantined once rather than retried or rewriting totals',async()=>{
 const f=fixture(),handler=f.exports.gameOpsRefinementReceipt.handler,raw={ownerId:'owner',createdAt:Date.parse('2026-11-29T01:00:00Z'),analytics:{weaponId:'mace',successRateBp:10000},response:{transactionId:'tx-00000001',instanceId:'one',configVersion:'v1',refineBonus:{attack:300},previousLevel:0,refineLevel:1,success:true,actualCost:{coins:1000,stones:1}}};
 await handler(event(raw));raw.response.actualCost.coins=2000;assert.equal((await handler(event(raw))).quarantined,true);await handler(event(raw));
 assert.equal((await f.db.collection('ops_refinement_records').get()).size,1);
 assert.equal((await f.db.collection('ops_refinement_quarantine').get()).size,1);
});
test('independent statistics switch pauses all eight handlers with zero database operations',async()=>{
 const f=fixture(false);f.db.runTransaction=()=>{throw Error('must not read database');};
 for(const [name,fn]of Object.entries(f.exports))if(name.startsWith('gameOpsRefinement'))assert.equal((await fn.handler(event({}))).paused,true);
 assert.equal(f.db.data.size,0);
});
