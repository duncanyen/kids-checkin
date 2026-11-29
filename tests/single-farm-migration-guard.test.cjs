const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),crypto=require('node:crypto');
const {MemoryDB}=require('../game-admin/tests/memory-db.cjs'),G=require('../scripts/lib/single-farm-migration-guard.cjs'),J=require('../scripts/lib/weapon-migration-job.cjs'),P=require('../scripts/lib/weapon-migration-plan.cjs'),W=require('../game-admin/functions/weapon-repository.cjs'),D=require('../game-admin/functions/domain.cjs');
const core=path.resolve(__dirname,'..');
async function fixture(){
 const db=new MemoryDB(),actor={uid:'synthetic-profile',groupId:'synthetic-group',accountId:'synthetic-account'};
 await db.doc('users/'+actor.uid).set({accountId:actor.accountId});await db.doc('groups/'+actor.groupId).set({members:[actor.accountId]});
 const farm={battleaxe:1,huntingbow:1,equippedWeapon:'battleaxe',equippedBow:'huntingbow',coins:1777,eggs:9,refinementStones:0,custom:{keep:'latest'}};
 await db.doc(W.farmPath(actor)).set({farm,rootProperty:'keep'});const project='demo-nexus-private-farm',plan=await J.buildPlan({db,project,actors:[actor],runId:crypto.randomUUID()});return{db,actor,plan,project};
}
function guarded(f,writeAllowed=true){const audit=[],db=G.protectDatabase(f.db,{core,plan:f.plan,writeAllowed,audit}),job=J.createJob({db,plan:f.plan,project:f.project});return{db,job,audit};}
test('exact scope activates two +0 weapon allocations and commits only invariant-preserving farm changes',async()=>{
 const f=await fixture(),g=guarded(f),r=await g.job.run({batchSize:2,maxBatches:1});assert.equal(r.complete,true);
 const h=(await f.db.doc(W.ownerPath(f.actor)).get()).data();assert.deepEqual(h.counts,f.plan.scopes[0].counts);assert.equal(h.revision,0);
 const a=[...f.db.data].filter(([p])=>p.startsWith(W.ownerPath(f.actor)+'/allocations/'));assert.equal(a.length,2);assert.equal(new Set(a.map(([p])=>p)).size,2);
 const row=(await f.db.doc(W.farmPath(f.actor)).get()).data();assert.equal(row.farm.coins,1777);assert.equal(row.farm.eggs,9);assert.equal(row.rootProperty,'keep');
 assert.equal(g.audit.length,2);assert.ok(g.audit.flatMap(t=>t.writes).filter(w=>w.kind==='farm').every(w=>w.nonWeaponBeforeSha256===w.nonWeaponAfterSha256));
});
test('replay or simultaneous same-plan invocation never creates four assets',async()=>{
 const f=await fixture(),g=guarded(f);await Promise.all([g.job.run({batchSize:2}),g.job.run({batchSize:2})]);const before=f.db.data.size;const r=await g.job.run({batchSize:2});assert.equal(r.complete,true);assert.equal(f.db.data.size,before);
 assert.equal([...f.db.data].filter(([p])=>p.startsWith(W.ownerPath(f.actor)+'/allocations/')).length,2);
});
test('non-weapon and weapon quantity mutation, other owner writes and deletes fail atomically',async()=>{
 const f=await fixture(),g=guarded(f),ref=g.db.doc(W.farmPath(f.actor));
 for(const patch of [{coins:1},{eggs:0},{battleaxe:2},{refinementStones:20},{custom:{keep:'changed'}}]){
  await assert.rejects(g.db.runTransaction(async t=>{const farm=(await t.get(ref)).data().farm;t.update(ref,{farm:{...farm,...patch}});}),/CHANGE_BLOCKED/);
 }
 await assert.rejects(g.db.runTransaction(async t=>t.set(g.db.doc('groups/foreign/users/foreign'),{farm:{coins:99}})),/OUTSIDE/);
 await assert.rejects(g.db.runTransaction(async t=>t.delete(ref)),/NEVER_DELETES/);
 assert.equal((await ref.get()).data().farm.coins,1777);assert.equal(g.audit.length,0);
});
test('mutation of a returned farm object cannot alter the captured read-time invariant',async()=>{
 const f=await fixture(),g=guarded(f),ref=g.db.doc(W.farmPath(f.actor));
 await assert.rejects(g.db.runTransaction(async t=>{const farm=(await t.get(ref)).data().farm;farm.coins=1;t.update(ref,{farm});}),/CHANGE_BLOCKED/);assert.equal(g.audit.length,0);
});
test('read-only wrapper blocks all writes even when a caller tries migration',async()=>{
 const f=await fixture(),g=guarded(f,false);assert.equal((await g.job.review()).results[0].valid,true);
 const r=await g.job.run({batchSize:2});assert.equal(r.complete,false);assert.equal((await f.db.doc(W.ownerPath(f.actor)).get()).exists,false);assert.equal(g.audit.length,0);
});
test('rollback preserves newer unrelated progress, retains allocations, and is idempotent',async()=>{
 const f=await fixture(),g=guarded(f);await g.job.run({batchSize:2});const ref=f.db.doc(W.farmPath(f.actor)),farm=(await ref.get()).data().farm;
 await ref.update({farm:{...farm,coins:2444,eggs:20}});assert.equal((await g.job.run({operation:'rollback'})).complete,true);
 assert.equal((await ref.get()).data().farm.coins,2444);assert.equal((await ref.get()).data().farm.weaponSchemaVersion,undefined);
 assert.equal([...f.db.data].filter(([p])=>p.startsWith(W.ownerPath(f.actor)+'/allocations/')).length,2);
 const n=f.db.data.size;assert.equal((await g.job.run({operation:'rollback'})).complete,true);assert.equal(f.db.data.size,n);
});
test('post-activation revision, active battle and upgraded input protocol block conditional rollback',async()=>{
 for(const kind of ['revision','battle','protocol']){const f=await fixture(),g=guarded(f);await g.job.run({batchSize:2});const ref=f.db.doc(W.ownerPath(f.actor));
  if(kind==='revision')await ref.update({revision:1});if(kind==='protocol')await ref.update({combatInputProtocol:1});if(kind==='battle')await f.db.doc('ops_farm_active/'+D.hash(f.actor.uid+':'+f.actor.groupId)).set({id:'active'});
  const before=JSON.stringify([...f.db.data]);assert.equal((await g.job.run({operation:'rollback'})).complete,false);assert.equal(JSON.stringify([...f.db.data]),before);
 }
});
test('transaction callback retry only retains the committed attempt in its audit',async()=>{
 const f=await fixture(),original=f.db.runTransaction.bind(f.db);let retry=true;
 const db={doc:p=>f.db.doc(p),collection:p=>f.db.collection(p),runTransaction:async(fn,options)=>{
  try{return await original(async t=>{let wrote=false;const proxy={...t,set:(...a)=>{wrote=true;return t.set(...a);},create:(...a)=>{wrote=true;return t.create(...a);},update:(...a)=>{wrote=true;return t.update(...a);}};const r=await fn(proxy);if(retry&&wrote){retry=false;throw Error('retry fixture');}return r;},options);}catch(e){if(e.message!=='retry fixture')throw e;return original(fn,options);}
 }};
 const audit=[],safe=G.protectDatabase(db,{core,plan:f.plan,writeAllowed:true,audit}),job=J.createJob({db:safe,plan:f.plan,project:f.project});
 assert.equal((await job.run({batchSize:2})).complete,true);assert.equal(audit.length,2);assert.equal(audit.flatMap(t=>t.writes).filter(w=>w.kind==='allocation').length,2);
});
test('plan, snapshot, actor, source and expiry bindings fail closed before SDK',async()=>{
 const f=await fixture(),row=f.plan.scopes[0],snap={scopeHash:W.scope(f.actor),readTime:'2026-11-29T15:37:32Z',project:f.project,actor:f.actor,document:{name:`projects/${f.project}/databases/(default)/documents/${W.farmPath(f.actor)}`}},bytes=Buffer.from(JSON.stringify(snap)),expected={project:f.project,scopeHash:W.scope(f.actor),planHash:P.hash(f.plan),fingerprint:row.fingerprint,snapshotSha256:G.sha(bytes)},manifest={sha256:G.sha(bytes),boundPlanHash:P.hash(f.plan),sourceFingerprint:row.fingerprint,scopeHash:W.scope(f.actor),sameReadTimeAsPlan:true,readTime:snap.readTime};
 const args={core,plan:f.plan,snapshotBytes:bytes,manifest,expected};assert.equal(G.validateEvidence(args).row.generation,row.generation);
 assert.throws(()=>G.validateEvidence({...args,snapshotBytes:Buffer.from('{}')}));assert.throws(()=>G.validateEvidence({...args,expected:{...expected,planHash:'bad'}}));assert.throws(()=>G.validateEvidence({...args,manifest:{...manifest,scopeHash:'foreign'}}));assert.throws(()=>G.validateEvidence({...args,now:f.plan.expiresAt+1}));
 assert.ok(G.validateEvidence({...args,now:f.plan.expiresAt+1,historicalRead:true}));
});
test('durable attempt cannot be overwritten; operational CLI has no synthetic scope override',async()=>{
 const d=fs.mkdtempSync(path.join(os.tmpdir(),'single-migration-')),file=path.join(d,'attempt');G.reserveAttempt(file,{plan:'original'});assert.throws(()=>G.reserveAttempt(file,{plan:'changed'}));assert.equal(JSON.parse(fs.readFileSync(file)).plan,'original');
 const r=require('../scripts/run-single-farm-migration.cjs');await assert.rejects(r.main(['missing','force-migrate']),/EXACT/);
});
