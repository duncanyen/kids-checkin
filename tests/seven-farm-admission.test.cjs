const{test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os'),cp=require('node:child_process');
const E=require('../scripts/review-seven-farm-admission.cjs'),D=require('../game-admin/functions/domain.cjs');
const actors=Array.from({length:7},(_,i)=>({uid:'profile-'+i,groupId:'group-'+i,accountId:'account-'+i}));
const before={release:{revision:4,version:'old',config:{schemaVersion:1,flags:E.FLAGS,allowlist:[{uid:'original',groupId:'original',accountId:'original'}]}}};
test('proposal preserves original admission and flags, adds exactly seven, and pause preserves combat/instances',()=>{
 const p=E.proposal(before,actors);assert.equal(p.expectedRevision,4);assert.deepEqual(p.config.flags,E.FLAGS);assert.equal(p.config.allowlist.length,8);
 assert.ok(p.config.allowlist.some(a=>a.uid==='original'));assert.throws(()=>E.proposal(before,[...actors.slice(1),before.release.config.allowlist[0]]),/ALREADY_ADMITTED/);
 assert.throws(()=>E.proposal(before,actors.slice(1)),/EXACT_EIGHT/);
 const pause=E.pausePlan({config:p.config,nextRevision:5});assert.equal(pause.expectedRevision,5);assert.deepEqual(pause.resultingConfig.flags,{...E.FLAGS,refinement:false,reset:false});
 assert.equal(pause.affectedFarmCount,8);assert.equal(pause.requiresSeparateApproval,true);assert.equal(pause.automaticPause,false);
});
test('selection takes Nick from completed first batch, cindy from rebased second, and the five third farms without old-design duplicates',()=>{
 const W=require('../game-admin/functions/weapon-repository.cjs'),requested=[...['cindy','duncan','ethan','nelson'].map(accountId=>({groupId:'wJOpq0uAnXvO4ezZ1IK9',accountId})),...['Nick','mama','papa'].map(accountId=>({groupId:'SJxQm2XqOt7pl366Igcg',accountId}))].map((a,i)=>({...a,uid:'profile-'+i}));
 const rows=requested.map(actor=>({actor,scopeHash:W.scope(actor)})),first={plan:{farms:rows},batches:[{farms:[rows[4]]}]};
 const loaded={candidate:{requestedOpeningScopes:requested},design:{plan:{farms:[rows[1],rows[2],rows[3],rows[5],rows[6]]}},completed:{loaded:{design:{plan:{farms:[rows[0]]}},old:{old:{local:{design:first}}}}}};
 assert.deepEqual(E.selection(loaded).map(r=>r.actor.accountId),['cindy','duncan','ethan','nelson','Nick','mama','papa']);
 const bad=structuredClone(loaded);bad.candidate.requestedOpeningScopes[0].uid='wrong';assert.throws(()=>E.selection(bad),/UNIQUE_MIGRATION/);
});
test('wrapper forces SDK read-only transactions and blocks create/set/update/delete before invoking them',async()=>{
 let writes=0,options;const db=E.readOnly({doc:p=>({path:p}),collection:p=>({path:p}),runTransaction:async(fn,o)=>{options=o;return fn({get:async()=>42,create:()=>writes++,set:()=>writes++,update:()=>writes++,delete:()=>writes++});}});
 assert.equal(await db.runTransaction(t=>t.get(db.doc('x/y'))),42);assert.deepEqual(options,{readOnly:true});
 for(const method of ['create','set','update','delete'])await assert.rejects(db.runTransaction(t=>t[method]()),/FORBIDDEN/);
 assert.equal(writes,0);assert.equal(db.batch,undefined);
});
test('twelve-file pinned download graph boots independently; no accidental migration route or missing dependency',()=>{
 const manifest=require('../scripts/seven-farm-admission-sources.json'),root=path.resolve(__dirname,'..'),dir=fs.mkdtempSync(path.join(os.tmpdir(),'seven-review-'));
 try{
  for(const[n,h]of Object.entries(manifest.files)){const file=path.join(root,n),data=fs.readFileSync(file);assert.equal(require('node:crypto').createHash('sha256').update(data).digest('hex'),h);const dest=path.join(dir,n);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.copyFileSync(file,dest);}
  fs.writeFileSync(path.join(dir,'scripts/seven-farm-admission-sources.json'),JSON.stringify(manifest));
  const result=cp.spawnSync(process.execPath,[path.join(dir,'scripts/review-seven-farm-admission.cjs'),'migrate'],{encoding:'utf8'});
  assert.equal(result.status,2);assert.match(result.stderr,/READ_ONLY_ARGUMENTS_REQUIRED/);assert.doesNotMatch(result.stderr,/MODULE_NOT_FOUND/);
  fs.appendFileSync(path.join(dir,'game-admin/functions/domain.cjs'),'\n// tamper');
  const altered=cp.spawnSync(process.execPath,[path.join(dir,'scripts/review-seven-farm-admission.cjs')],{encoding:'utf8'});assert.match(altered.stderr,/SOURCE_PINS_CHANGED/);
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
test('operator lookup rejects disabled/missing risk accounts and never writes claims',async()=>{
 const saved=global.fetch;try{
  global.fetch=async(url,opts)=>{assert.match(url,/accounts:lookup$/);assert.equal(opts.method,'POST');return{ok:true,json:async()=>({users:[{localId:'ZyfeaiSdpwQn3bHZkcZHtaXfJsm2',customAttributes:JSON.stringify({role:'admin',refinementPermissions:['read','edit','publish','risk']})}]})};};
  assert.equal((await E.operator('fake-isolated-token')).allFourVerified,true);
  global.fetch=async()=>({ok:true,json:async()=>({users:[{localId:'ZyfeaiSdpwQn3bHZkcZHtaXfJsm2',disabled:true,customAttributes:'{}'}]})});await assert.rejects(E.operator('fake'),/CAPABILITIES/);
 }finally{global.fetch=saved;}
});
