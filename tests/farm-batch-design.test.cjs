const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const G=require('../scripts/lib/farm-batch-design.cjs'),{main}=require('../scripts/prepare-farm-batch-design.cjs');
const {fixture,fakeDB}=require('./helpers/legacy-review-fixture.cjs');
const {collect}=require('../scripts/review-legacy-farms-readonly.cjs');
const VERSION='release-f00f74aa6f407c7caa2cbcf4209889531553b5834170fb1097f10d5f3677b7fe';
async function input(){
 const f=fixture(),{W,Inspector}=f.M;f.expectedRelease.version=VERSION;f.data.get('ops_refinement_release/current').version=VERSION;
 const rows=[];for(let i=0;i<26;i++){const a={uid:'profile-'+i,accountId:'account-'+i,groupId:'group-'+i},farm={mace:i<13?2:1,equippedWeapon:'mace'};f.data.set('users/'+a.uid,{accountId:a.accountId,role:'member'});f.data.set('groups/'+a.groupId,{members:[a.accountId]});f.data.set(W.farmPath(a),{farm});const x=Inspector.inspect(farm);rows.push({path:W.farmPath(a),state:'legacy',counts:x.counts,equippedWeapon:x.equippedWeapon,equippedBow:x.equippedBow});}
 const result=await collect({...f,rows,db:fakeDB(f.data)});result.summary.checkedAt=new Date().toISOString();
 // Use a recent per-farm read time while preserving the real collector's projected snapshot/hash format.
 for(const row of result.results)row.readTime=result.summary.checkedAt;
 return{summary:result.summary,summarySha256:G.sha(JSON.stringify(result.summary)),files:result.results.map((r,i)=>({name:`farm-${String(i+1).padStart(3,'0')}.private.json`,bytes:Buffer.from(JSON.stringify(r))})),M:f.M};
}
function mutate(i,fn){const row=JSON.parse(i.files[0].bytes);fn(row);i.files[0].bytes=Buffer.from(JSON.stringify(row));}
test('26 scopes produce six deterministic bounded batches and source/snapshot/plan bindings',async()=>{
 const i=await input(),r=G.build(i);assert.deepEqual(r.summary.batchSizes,[5,5,5,5,5,1]);assert.equal(r.summary.paidWeaponCount,39);assert.equal(r.summary.productionDataReads,0);assert.equal(r.summary.estimatedMigrationDocumentWrites,182);assert.equal(r.summary.backupVerified,false);assert.equal(r.plan.executionPolicy.writeExecutorPrepared,false);assert.ok(G.verifyDesign(r,i.M));
 const again=G.build({...i,files:[...i.files].reverse()});assert.equal(r.planHash,again.planHash);assert.deepEqual(r.batches,again.batches);for(const farm of r.plan.farms){assert.equal(farm.targetRefineLevel,0);assert.match(farm.generation,/^migrate-[a-f0-9]{64}$/);assert.match(farm.farmPlanHash,/^[a-f0-9]{64}$/);}
});
test('one blocked or missing farm and stale evidence never produce a partial approved plan',async()=>{
 const i=await input();assert.throws(()=>G.build({...i,files:i.files.slice(1)}),/BINDINGS/);assert.throws(()=>G.build({...i,now:Date.parse(i.summary.checkedAt)+86400001}),/24_HOURS/);i.summary.blockedFarms=1;assert.throws(()=>G.build(i),/ALL_26/);
});
test('snapshot hash, source fingerprint and illegal sensitive fields are independently checked',async()=>{
 const i=await input();mutate(i,r=>r.projectedSnapshot.farm.mace++);assert.throws(()=>G.build(i),/SNAPSHOT_HASH/);
 const j=await input();mutate(j,r=>{r.projectedSnapshot.farm.mace++;r.snapshotSha256=G.sha(JSON.stringify(r.projectedSnapshot));});assert.throws(()=>G.build(j),/INSPECTION_CHANGED/);
 const k=await input();mutate(k,r=>{r.projectedSnapshot.farm.coins=100;r.snapshotSha256=G.sha(JSON.stringify(r.projectedSnapshot));});assert.throws(()=>G.build(k),/PROJECTION/);
});
test('duplicate scope, removed ownership and unsettled battle cannot be carried into a batch',async()=>{
 const i=await input();i.files[1]={...i.files[0],name:i.files[1].name};assert.throws(()=>G.build(i),/DUPLICATE/);
 for(const key of ['groupMember','profileActive']){const j=await input();mutate(j,r=>r.projectedSnapshot[key]=false);assert.throws(()=>G.build(j),/NOT_CLEAN/);}
 const k=await input();mutate(k,r=>r.projectedSnapshot.activeBattle=true);assert.throws(()=>G.build(k),/NOT_CLEAN/);
});
test('release drift and aggregate drift require a fresh review instead of enabling new farms',async()=>{
 const i=await input();i.summary.currentRelease.revision++;assert.throws(()=>G.build(i),/RELEASE/);
 const j=await input();j.summary.cleanFarmWeaponTotals.mace++;assert.throws(()=>G.build(j),/COUNTS_MISMATCH/);
});
test('batch and farm binding edits are detected, including dropping or reordering scopes',async()=>{
 const i=await input(),r=G.build(i);r.batches[0].farms.pop();assert.throws(()=>G.verifyDesign(r,i.M),/BATCH_HASH/);
 const s=G.build(i);s.plan.farms[0].generation+='x';assert.throws(()=>G.verifyDesign(s,i.M),/PLAN_HASH/);
});
test('offline CLI writes private plans, verifies readback, refuses overwrite and detects disk edits',async()=>{
 const i=await input(),root=fs.mkdtempSync(path.join(os.tmpdir(),'farm-batch-design-')),source=path.join(root,'review'),out=path.join(root,'result');fs.mkdirSync(source);fs.writeFileSync(path.join(source,'summary.json'),JSON.stringify(i.summary));for(const f of i.files)fs.writeFileSync(path.join(source,f.name),f.bytes);
 const args=['--source-review',source,'--prepared-dir',source,'--review-dir',source,'--output',out];
 try{main(args,{models:()=>i.M});assert.equal(fs.statSync(out).mode&0o777,0o700);assert.equal(fs.statSync(path.join(out,'design.private.json')).mode&0o777,0o600);main([...args,'--verify-only'],{models:()=>i.M});assert.throws(()=>main(args,{models:()=>i.M}),/NEW_PRIVATE_OUTPUT/);fs.writeFileSync(path.join(out,'batch-01.private.json'),'{}');assert.throws(()=>main([...args,'--verify-only'],{models:()=>i.M}),/BATCH_CHANGED/);}finally{fs.rmSync(root,{recursive:true,force:true});}
});
test('no apply, migrate, import or export mode is accepted',()=>{
 for(const operation of ['--apply','--migrate','--import','--export'])assert.throws(()=>main([operation],{models:()=>assert.fail('no models loaded')}),/OFFLINE_PREPARATION/);
});
function backupFor(i){const time=Date.parse(i.summary.checkedAt),snapshot=new Date(Math.ceil(time/60000)*60000).toISOString(),uri='gs://homebasedb-refinement-backup-476832900272/refinement-release-20261201T130000Z-test/firestore';return{mode:'READ_ONLY_PLAN',productionWrites:false,playerDocumentReads:0,exportExecuted:false,importExecuted:false,deploymentExecuted:false,sourceDatabase:'projects/homebasedb/databases/(default)',sourceLocation:'asia-east1',sourcePitrEnabled:true,snapshotTimeUtc:snapshot,backupUri:uri,exportCommandArguments:['gcloud','firestore','export',uri,'--project=homebasedb','--billing-project=homebasedb','--database=(default)','--snapshot-time='+snapshot,'--async','--format=json']};}
test('a future approved export proposal binds its exact destination, timestamp, arguments and input hash without claiming backup success',async()=>{
 const i=await input(),b=backupFor(i),r=G.build({...i,backupPlan:b,backupPlanSha256:G.sha(JSON.stringify(b)),now:Date.parse(i.summary.checkedAt)+120000});assert.equal(r.summary.backupProposalBound,true);assert.equal(r.summary.backupVerified,false);assert.equal(r.plan.backupRequirements.proposedExport.executed,false);assert.equal(r.plan.backupRequirements.proposedExport.uri,b.backupUri);assert.notEqual(r.planHash,G.build(i).planHash);
});
test('old, executed, wrong-bucket or expanded-scope export proposals cannot be attached',async()=>{
 for(const mutate of [b=>b.exportExecuted=true,b=>b.backupUri='gs://another-bucket/firestore',b=>b.exportCommandArguments.push('--collection-ids=users'),b=>b.snapshotTimeUtc='2026-11-28T22:41:00Z']){const i=await input(),b=backupFor(i);mutate(b);assert.throws(()=>G.build({...i,backupPlan:b,backupPlanSha256:G.sha(JSON.stringify(b)),now:Date.parse(i.summary.checkedAt)+120000}),/BACKUP_PLAN_REQUIRED/);}
});
