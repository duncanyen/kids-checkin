const{test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),cp=require('node:child_process');
const Entry=require('../scripts/run-selected-third-entry.cjs'),Policy=require('../scripts/lib/selected-third-policy.cjs'),
 D=require('../game-admin/functions/domain.cjs'),W=require('../game-admin/functions/weapon-repository.cjs'),M=require('../game-admin/functions/migrations/weapon-instances.cjs');
function fixture(){
 const requested=Policy.REQUESTED.map((r,i)=>({...r,uid:'fixture-'+i})),indexes=[1,2,3,5,6],gear=[['ironhammer','katana','paladinbow'],['katana','paladinbow'],['battleaxe','huntingbow'],['battleaxe','paladinbow'],['ironhammer','paladinbow']];
 const candidate={requestedOpeningScopes:requested,previousBatchReceiptHashes:{[Policy.FIRST_BATCH]:D.hash('first'),[Policy.SECOND_BATCH]:D.hash('second')},migrationFarms:indexes.map((n,i)=>{
  const actor=requested[n],farm={...Object.fromEntries(W.WEAPON_IDS.map(id=>[id,gear[i].includes(id)?1:0])),equippedWeapon:i<2?'katana':i===4?'ironhammer':'battleaxe',equippedBow:i===2?'huntingbow':'paladinbow'},inspection=M.inspect(farm);
  return{actor,scopeHash:Policy.TARGETS[i],farmPath:W.farmPath(actor),expectedCounts:inspection.counts,sourceFingerprint:inspection.fingerprint,expectedPaidWeapons:inspection.total,
   expectedAllocationCount:inspection.allocationCount,equippedWeapon:farm.equippedWeapon,equippedBow:farm.equippedBow};})};
 const now=Date.now(),pins={'scripts/source.cjs':D.hash('source')},evidence={live:{runtimeHash:D.hash('runtime'),operatorPrincipalSha256:D.hash('operator'),priorAssetsVerified:true,permissionsVerified:true,bucketPrivate:true,backupsVerified:true},
  current:candidate.migrationFarms.map(r=>({scopeHash:r.scopeHash,readTime:new Date(now).toISOString()})),ownClaim:null},completed={loaded:{design:{plan:{originalFarmExcluded:D.hash('original'),requiredRelease:{version:'release',revision:4,flags:{}},parentRebasedBatchPlanHash:'9'.repeat(64)},batch:{batchNumber:2,batchPlanHash:Policy.SECOND_BATCH}}}};
 const originalScope=W.scope;W.scope=actor=>/^fixture-[0-6]$/.test(actor.uid)?Policy.OPENING_SCOPES[Number(actor.uid.slice(-1))]:originalScope(actor);
 return{candidate,completed,evidence,pins,now,restore:()=>W.scope=originalScope};
}
test('exact five migration actors and two excluded actors produce a real 73-character request ID',()=>{
 const f=fixture();try{
  const design=Entry.build(f.candidate,f.completed,f.evidence,f.pins,f.now);assert.equal(design.plan.farms.length,5);assert.equal(design.plan.farms.reduce((n,r)=>n+r.expectedPaidWeapons,0),11);
  const b=Entry.binding({design,op:{sourceSha256:f.pins}});assert.equal(b.attemptId.length,73);assert.equal(D.requestId(b.attemptId),b.attemptId);
  assert.deepEqual(design.plan.skippedMigratedScopes,Policy.SKIPPED);assert.ok(design.plan.farms.every(r=>!Policy.SKIPPED.includes(r.scopeHash)));
 }finally{f.restore();}
});
test('complete evidence creates a plan-bound permit; old approvals, forged permits, expired proof and rollback are rejected',()=>{
 const f=fixture();try{
  const design=Entry.build(f.candidate,f.completed,f.evidence,f.pins,f.now),loaded={design,op:{sourceSha256:f.pins}},proof={proposal:{preflightHash:D.hash('pf'),archiveSha256:D.hash('archive')},proofHash:D.hash('proof'),generation:'123',expiresAt:f.now+900000},
   binding=Entry.binding(loaded,proof),entryBindingHash=D.fingerprint(binding),env={NEXUS_SELECTED_THIRD_MIGRATION_APPROVAL:'APPROVE_SELECTED_THIRD_MIGRATION:'+entryBindingHash};
  const permit=Policy.admit({binding,entryBindingHash,design,live:f.evidence.live,operation:'migrate',env,now:f.now}),args={design,batchNumber:3,project:'homebasedb',db:{projectId:'homebasedb',databaseId:'(default)'},env:{},now:f.now,attemptId:binding.attemptId};
  assert.equal(Policy.check(permit,args).planHash,design.planHash);assert.throws(()=>Policy.check({},args));
  assert.throws(()=>Policy.check(permit,{...args,now:proof.expiresAt}));assert.throws(()=>Policy.check(permit,{...args,operation:'rollback'}));
  assert.throws(()=>Policy.approval({NEXUS_REFRESHED_SECOND_MIGRATION_APPROVAL:'APPROVE_REFRESHED_SECOND_MIGRATION:'+entryBindingHash},entryBindingHash,'migrate'));
  assert.throws(()=>Policy.check(permit,{...args,batchNumber:2}));
 }finally{f.restore();}
});
test('missing backup, runtime/operator changes, expired plan and old attempts prevent a ready entry',()=>{
 const f=fixture();try{
  const design=Entry.build(f.candidate,f.completed,f.evidence,f.pins,f.now),loaded={design,op:{sourceSha256:f.pins}};
  assert.deepEqual(Entry.reviewBinding(loaded,f.evidence,null,f.now).blockers,['FRESH_FULL_SNAPSHOTS_AND_OFF_MACHINE_PROOF_REQUIRED']);
  for(const mutate of [x=>x.live.runtimeHash='other',x=>x.live.operatorPrincipalSha256='other',x=>x.ownClaim={}]){
   const evidence=structuredClone(f.evidence);mutate(evidence);assert.ok(Entry.reviewBinding(loaded,evidence,null,f.now).blockers.length>=2);}
  assert.ok(Entry.reviewBinding(loaded,f.evidence,null,design.plan.expiresAt).blockers.includes('PLAN_EXPIRED'));
 }finally{f.restore();}
});
test('opening actors and migration actors cannot be mixed, reordered or replaced with cindy/Nick',()=>{
 const f=fixture();try{
  for(const mutate of [c=>c.migrationFarms.reverse(),c=>c.migrationFarms[0].actor=c.requestedOpeningScopes[0],c=>c.requestedOpeningScopes[0].uid='other']){
   const c=structuredClone(f.candidate);mutate(c);assert.throws(()=>Entry.build(c,f.completed,f.evidence,f.pins,f.now));}
  assert.throws(()=>Policy.candidate({planHash:'old',plan:f.candidate}));
 }finally{f.restore();}
});
test('all twelve pinned primary sources boot without SDK/credentials and cannot select a write by accident',()=>{
 const root=path.resolve(__dirname,'..'),manifest=Entry.json(path.join(root,'scripts/selected-third-sources.json')),dir=fs.mkdtempSync(path.join(os.tmpdir(),'third-primary-'));
 try{
  assert.equal(Object.keys(manifest.files).length,12);Entry.verifySources(root,manifest.files);
  for(const name of Object.keys(manifest.files)){const out=path.join(dir,name);fs.mkdirSync(path.dirname(out),{recursive:true});fs.copyFileSync(path.join(root,name),out);}
  fs.writeFileSync(path.join(dir,'scripts/selected-third-sources.json'),JSON.stringify(manifest));
  const result=cp.spawnSync(process.execPath,[path.join(dir,'scripts/run-selected-third-entry.cjs'),'not-an-action'],{encoding:'utf8',timeout:10000});
  assert.equal(result.status,2);assert.match(result.stderr,/EXACT_THIRD_OPERATION_REQUIRED/);assert.doesNotMatch(result.stderr,/MODULE_NOT_FOUND/);
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
