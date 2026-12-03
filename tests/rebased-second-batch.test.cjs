const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const R=require('../scripts/prepare-rebased-second-batch.cjs'),W=require('../game-admin/functions/weapon-repository.cjs'),D=require('../game-admin/functions/domain.cjs'),Inspector=require('../game-admin/functions/migrations/weapon-instances.cjs');
function fixture(){
 const now=1800000000000,oldRows=[],rows=[];
 for(let i=0;i<5;i++){
  const actor={uid:'profile-'+i,groupId:'group-'+i,accountId:i===0?'cindy':'player-'+i},farm=i===0?{ironhammer:1,paladinbow:1,equippedWeapon:'ironhammer',equippedBow:'paladinbow'}:{equippedWeapon:'club'},old=Inspector.inspect(farm),scopeHash=W.scope(actor);
  oldRows.push({actor,scopeHash,farmPath:W.farmPath(actor),sourceFingerprint:old.fingerprint,farmPlanHash:D.hash('old-'+i)});
  if(i===0){farm.katana=1;farm.equippedWeapon='katana';}
  const projectedSnapshot={actor,farm,groupMember:true,profileActive:true,ownerPresent:false,journalPresent:false,activeBattle:false,childFlags:{allocations:false,states:false}};
  rows.push({actor,scopeHash,path:W.farmPath(actor),readTime:new Date(now-1000).toISOString(),inspection:Inspector.inspect(farm),sourceChanged:i===0,projectedSnapshot,snapshotSha256:R.sha(JSON.stringify(projectedSnapshot)),issues:[]});
 }
 const design={planHash:'old-plan',plan:{farms:oldRows,requiredRelease:{revision:4},originalFarmExcluded:'original'},batches:[{batchPlanHash:'first-done'},{farms:oldRows.map(r=>({scopeHash:r.scopeHash}))}]};
 const proof={binding:{runtimeHash:'runtime',adcPrincipalSha256:'principal'},assets:{secondBatch:rows,nick:{issues:[],revision:3},previousReceiptHash:'receipt-hash'},summary:{readOnlyBindingHash:'audit-binding'},evidenceFileHashes:{'summary.json':'summary-hash'}};
 return{local:{design},proof,M:{W,D,Inspector},sourceHashes:{'prepare-rebased-second-batch.cjs':'offline-source','review-current-batch-weapon-assets.cjs':'offline-helper'},now};
}
test('new design preserves new katana and current equipment, binds exact five, creates distinct generations without mutating old plan',()=>{
 const f=fixture(),before=JSON.stringify(f.local.design),d=R.build(f);R.validateDesign(d);assert.equal(JSON.stringify(f.local.design),before);
 assert.equal(d.plan.farms[0].expectedPaidWeapons,3);assert.equal(d.plan.farms[0].expectedCounts.katana,1);assert.equal(d.plan.farms[0].equippedWeapon,'katana');assert.equal(d.plan.farms[0].equippedBow,'paladinbow');
 assert.equal(d.plan.farms.reduce((n,r)=>n+r.expectedPaidWeapons,0),3);assert.equal(new Set(d.plan.farms.map(r=>r.generation)).size,5);assert.equal(d.batch.authorized,false);assert.equal(d.plan.policy.writeExecutorPrepared,false);assert.equal(d.plan.policy.migrationAuthorized,false);
});
test('different evidence or source changes plan, batch and generation hashes',()=>{
 const f=fixture(),a=R.build(f);f.proof.summary.readOnlyBindingHash='next-audit';const b=R.build(f);assert.notEqual(a.planHash,b.planHash);assert.notEqual(a.batch.batchPlanHash,b.batch.batchPlanHash);assert.notEqual(a.plan.farms[0].generation,b.plan.farms[0].generation);
 f.sourceHashes['prepare-rebased-second-batch.cjs']='changed';assert.notEqual(R.build(f).planHash,b.planHash);
});
test('cannot substitute, reorder, duplicate scopes or silently reset new weapon to old baseline',()=>{
 for(const mutate of [f=>f.proof.assets.secondBatch.reverse(),f=>f.proof.assets.secondBatch[1]=f.proof.assets.secondBatch[0],f=>f.proof.assets.secondBatch[0].actor.uid='another',f=>f.proof.assets.secondBatch[0].sourceChanged=false,f=>f.proof.assets.secondBatch[0].inspection.counts.katana=0]){
  const f=fixture();mutate(f);assert.throws(()=>R.build(f));
 }
});
test('invalid legacy state, combat, orphan child and projected snapshot tamper fail closed',()=>{
 for(const mutate of [s=>s.activeBattle=true,s=>s.ownerPresent=true,s=>s.childFlags.states=true,s=>s.farm.weaponSchemaVersion=2,s=>s.farm.coins=999]){
  const f=fixture(),r=f.proof.assets.secondBatch[0];mutate(r.projectedSnapshot);r.snapshotSha256=R.sha(JSON.stringify(r.projectedSnapshot));assert.throws(()=>R.build(f));
 }
});
test('source freshness and design hash protection do not revive old expired plans',()=>{
 const f=fixture();f.now+=86400001;assert.throws(()=>R.build(f),/TOO_OLD/);
 const d=R.build(fixture());d.plan.farms[0].expectedCounts.katana=0;assert.throws(()=>R.validateDesign(d),/HASH_MISMATCH/);
});
test('read-only entry accepts fresh coherent assets but still blocks migration pending fresh backup and final entry',()=>{
 const f=fixture(),d=R.build(f),assets={...f.proof.assets,issues:[]};const r=R.reviewPlan(d,assets,{now:f.now});assert.equal(r.status,'REBASED_SECOND_BATCH_ENTRY_READ_ONLY_CHECKS_PASSED');assert.equal(r.usableForMigrationApproval,false);assert.equal(r.blockers.length,3);
 assets.secondBatch[0].inspection.fingerprint='changed';assert.equal(R.reviewPlan(d,assets,{now:f.now}).status,'REBASED_SECOND_BATCH_ENTRY_REVIEW_BLOCKED');
});
test('changed first receipt, source, expiry or new issue blocks entry review',()=>{
 const f=fixture(),d=R.build(f);for(const change of [a=>a.previousReceiptHash='different',a=>a.issues=['ACTIVE_BATTLE'],a=>a.secondBatch=[]]){const a=structuredClone({...f.proof.assets,issues:[]});change(a);assert.equal(R.reviewPlan(d,a,{now:f.now}).status,'REBASED_SECOND_BATCH_ENTRY_REVIEW_BLOCKED');}
 assert.ok(R.reviewPlan(d,{...f.proof.assets,issues:[]},{now:d.plan.expiresAt}).blockers.includes('REBASED_PLAN_EXPIRED'));
});
test('CLI cannot request migrate/resume/rollback or write approvals',async()=>{
 for(const action of ['migrate','resume','rollback'])await assert.rejects(R.main(['--operation',action]),/ARGUMENTS_ONLY/);
});
test('saved audit evidence verifies bound files and rejects changed assets, receipt state, stale reads and another first-farm failure',()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'rebased-evidence-test-'));try{
 const f=fixture(),spec={localBindingHash:'local-binding'},nick={scopeHash:'first-0',issues:[],readTime:new Date(f.now-1000).toISOString()},assets={...f.proof.assets,nick,issues:[]};
 const facts={previousBatchReceiptVerified:true,receiptStable:true,secondBatchAlreadyAttempted:false,identity:{ready:true,farmReady:true},firstPostcheck:{results:Array.from({length:5},(_,i)=>({scopeHash:'first-'+i,status:i?'active':'review-required',valid:i!==0}))}};
 const live={runtimeHash:'runtime',adcPrincipalSha256:'same-principal',gcloudPrincipalSha256:'same-principal'};
 const binding={currentAssetsHash:R.fingerprint(assets),originalOperationHash:R.fingerprint(spec),originalLocalBindingHash:spec.localBindingHash,bridgeSourceSha256:'c230e9fbe4c89d6609ab8dd2b04b0c9266c9c064d2138e390558f1f122837797',runtimeHash:live.runtimeHash,adcPrincipalSha256:live.adcPrincipalSha256,gcloudPrincipalSha256:live.gcloudPrincipalSha256};
 const summary={status:'CURRENT_WEAPON_STRUCTURE_CHECKS_PASSED_NOT_AUTHORIZED',readOnlyBindingHash:R.fingerprint(binding),productionWrites:false,migrationExecuted:false,featureActivation:false,usableForMigrationApproval:false,issues:[]};
 const write=()=>{for(const[n,v]of Object.entries({'read-only-binding.private.json':binding,'summary.json':summary,'current-weapon-assets.private.json':assets,'current-data-review.private.json':facts,'live-metadata.private.json':live}))fs.writeFileSync(path.join(dir,n),JSON.stringify(v));};
 const loaded={spec,local:{design:{batches:[{farms:facts.firstPostcheck.results.map(r=>({scopeHash:r.scopeHash}))}]}}};write();assert.equal(R.evidence(dir,loaded,f.now).assets.nick.scopeHash,'first-0');
 assets.secondBatch[0].inspection.counts.katana=99;write();assert.throws(()=>R.evidence(dir,loaded,f.now),/BINDING/);assets.secondBatch[0].inspection.counts.katana=1;
 facts.receiptStable=false;write();assert.throws(()=>R.evidence(dir,loaded,f.now),/CLEAN_READ_ONLY/);facts.receiptStable=true;
 facts.firstPostcheck.results[1].valid=false;write();assert.throws(()=>R.evidence(dir,loaded,f.now),/OTHER_FIRST_BATCH/);facts.firstPostcheck.results[1].valid=true;write();assert.throws(()=>R.evidence(dir,loaded,f.now+86400001),/24_HOURS/);
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
