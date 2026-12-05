const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),cp=require('node:child_process');
const Entry=require('../scripts/refresh-second-batch-entry.cjs'),Policy=require('../scripts/lib/refreshed-second-batch-policy.cjs'),
 D=require('../game-admin/functions/domain.cjs'),Live=require('../scripts/lib/first-batch-live-review.cjs');
function sample(){
 const now=Date.now(),design={planHash:'plan',batch:{batchPlanHash:D.hash('batch')},plan:{expiresAt:now+60000,runtimeHash:'runtime',operatorPrincipalSha256:'principal',
  previousBatchReceiptHash:'receipt',farms:Array.from({length:5},(_,i)=>({scopeHash:'scope-'+i,farmPlanHash:'farm-'+i,sourceFingerprint:'weapon-'+i}))}};
 return{now,loaded:{design,op:{mode:'REFRESHED_SECOND_WRITE_KIT',sourceSha256:{'scripts/entry.cjs':'source'}}},
  evidence:{live:{runtimeHash:'runtime',operatorPrincipalSha256:'principal'},ownClaim:null}};
}
test('entry cannot become write-ready merely by renewing the plan expiry',()=>{
 const f=sample(),review=Entry.reviewBinding(f.loaded,f.evidence,null,f.now);
 assert.deepEqual(review.blockers,['FRESH_FULL_SNAPSHOTS_AND_OFF_MACHINE_PROOF_REQUIRED']);
 assert.equal(review.binding.offMachineVerified,false);assert.equal(review.binding.snapshotGeneration,null);
 assert.throws(()=>Policy.approval({},review.entryBindingHash,'migrate'),/SEPARATE_EXACT_ENTRY_APPROVAL/);
});
test('the actual entry binding produces an ID accepted by the shared 80-character request validator',()=>{
 const f=sample(),id=Entry.binding(f.loaded).attemptId;
 assert.equal(id.length,74);assert.equal(D.requestId(id),id);
 assert.equal(id,Policy.attemptId(f.loaded.design.batch.batchPlanHash));
 const previous='refreshed-second-'+f.loaded.design.batch.batchPlanHash;
 assert.equal(previous.length,81);assert.throws(()=>D.requestId(previous),e=>e.code==='invalid-argument');
 assert.throws(()=>Policy.attemptId('not-a-hash'),/VALID_BATCH_HASH/);
});
test('runtime, operator, expired plan/snapshot and prior attempt independently block entry',()=>{
 for(const mutate of [f=>f.evidence.live.runtimeHash='new-runtime',f=>f.evidence.live.operatorPrincipalSha256='other',
  f=>f.loaded.design.plan.expiresAt=f.now,f=>f.evidence.ownClaim={status:'running'}]){
  const f=sample();mutate(f);assert.ok(Entry.reviewBinding(f.loaded,f.evidence,null,f.now).blockers.length>=2);
 }
 const f=sample(),proof={expiresAt:f.now,proposal:{},generation:'1',proofHash:'proof'};
 assert.ok(Entry.reviewBinding(f.loaded,f.evidence,proof,f.now).blockers.includes('SNAPSHOTS_EXPIRED'));
});
test('source, snapshot generation and operation paths are bound into distinct approval hashes',()=>{
 const f=sample(),proof={expiresAt:f.now+30000,proposal:{preflightHash:'pf',archiveSha256:'archive'},generation:'123',proofHash:'proof'};
 const original=D.fingerprint(Entry.binding(f.loaded,proof));
 for(const mutate of [p=>p.generation='124',p=>p.proofHash='other',p=>p.proposal.archiveSha256='changed']){
  const p=structuredClone(proof);mutate(p);assert.notEqual(D.fingerprint(Entry.binding(f.loaded,p)),original);
 }
 f.loaded.op.freshInputs={proofDir:'/new/path'};assert.notEqual(D.fingerprint(Entry.binding(f.loaded,proof)),original);
});
test('old approvals, resume approvals and forged permits cannot authorize a new migration',()=>{
 assert.throws(()=>Policy.approval({NEXUS_REBASED_BATCH_MIGRATION_APPROVAL:'APPROVE_REBASED_SECOND_BATCH_MIGRATION:hash'},'hash','migrate'));
 assert.throws(()=>Policy.approval({NEXUS_REFRESHED_SECOND_RESUME_APPROVAL:'APPROVE_REFRESHED_SECOND_RESUME:hash'},'hash','migrate'));
 assert.throws(()=>Policy.admit({binding:{},entryBindingHash:'hash',design:{},live:{},operation:'migrate',env:{}}));
 for(const env of [{FIRESTORE_EMULATOR_HOST:'127.0.0.1:8095'},{GCLOUD_PROJECT:'other'},{FIRESTORE_DATABASE_ID:'other'}])assert.throws(()=>Policy.environment(env));
});
test('the production scope set excludes new farms and remains exactly five',()=>{
 assert.equal(Policy.SCOPES.length,5);assert.equal(new Set(Policy.SCOPES).size,5);
 assert.throws(()=>Policy.validate({plan:{farms:[],parentRebasedPlanHash:Policy.PLAN},planHash:'invented',batch:{}}));
});
test('a fresh complete permit works only for its bound plan, attempt and snapshot lifetime (synthetic scope mapping)',()=>{
 const W=require('../game-admin/functions/weapon-repository.cjs'),M=require('../game-admin/functions/migrations/weapon-instances.cjs'),originalScope=W.scope;
 const now=Date.now(),sourceHashes={'scripts/entry.cjs':D.hash('source')},inspection=M.inspect({katana:1,equippedWeapon:'katana',equippedBow:null});
 W.scope=a=>Policy.SCOPES[Number(a.uid.replace('fixture-',''))]||originalScope(a);
 try{
  const farms=Policy.SCOPES.map((scopeHash,i)=>{
   const actor={uid:'fixture-'+i,groupId:'g',accountId:'a'+i},row={actor,scopeHash,farmPath:W.farmPath(actor),generation:'migrate-'+D.hash(scopeHash),
    sourceFingerprint:inspection.fingerprint,expectedCounts:inspection.counts,expectedPaidWeapons:inspection.total,
    expectedAllocationCount:inspection.allocationCount,equippedWeapon:'katana',equippedBow:null};return{...row,farmPlanHash:D.fingerprint(row)};});
  const plan={project:'homebasedb',database:'(default)',batchNumber:2,parentRebasedPlanHash:Policy.PLAN,parentRebasedBatchPlanHash:Policy.BATCH,
   createdAt:now,expiresAt:now+86400000,runtimeHash:D.hash('runtime'),operatorPrincipalSha256:D.hash('principal'),
   previousBatchReceiptHash:D.hash('receipt'),sourceHashes,farms};
  const planHash=D.fingerprint(plan),body={designPlanHash:planHash,batchNumber:2,farms:farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation})),authorized:false},
   design={plan,planHash,batch:{...body,batchPlanHash:D.fingerprint(body)}};
  Policy.validate(design);
  const binding={mode:'REFRESHED_SECOND_FINAL_ENTRY',planHash,batchPlanHash:design.batch.batchPlanHash,farmCount:5,
   attemptId:Policy.attemptId(design.batch.batchPlanHash),operatorPrincipalSha256:plan.operatorPrincipalSha256,runtimeHash:plan.runtimeHash,
   previousBatchReceiptHash:plan.previousBatchReceiptHash,sourceManifestHash:D.fingerprint(sourceHashes),operationSpecHash:D.hash('operation'),
   preflightHash:D.hash('preflight'),snapshotArchiveSha256:D.hash('archive'),snapshotProofHash:D.hash('proof'),snapshotGeneration:'123',
   offMachineVerified:true,snapshotExpiresAt:now+900000,scopes:farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,sourceFingerprint:r.sourceFingerprint}))};
  const entryBindingHash=D.fingerprint(binding),live={operatorPrincipalSha256:plan.operatorPrincipalSha256,runtimeHash:plan.runtimeHash,
   permissionsVerified:true,bucketPrivate:true,backupsVerified:true,firstAssetsVerified:true},env={NEXUS_REFRESHED_SECOND_MIGRATION_APPROVAL:'APPROVE_REFRESHED_SECOND_MIGRATION:'+entryBindingHash};
  const permit=Policy.admit({binding,entryBindingHash,design,live,operation:'migrate',env,now}),args={design,batchNumber:2,project:'homebasedb',
   db:{projectId:'homebasedb',databaseId:'(default)'},attemptId:binding.attemptId,env:{},now};
  assert.equal(Policy.check(permit,args).planHash,planHash);
  assert.throws(()=>Policy.check({},args),/TRUSTED_REFRESHED_PERMIT/);
  assert.throws(()=>Policy.check(permit,{...args,attemptId:'different'}),/TRUSTED_REFRESHED_PERMIT/);
  assert.throws(()=>Policy.check(permit,{...args,now:binding.snapshotExpiresAt}),/TRUSTED_REFRESHED_PERMIT/);
  assert.throws(()=>Policy.check(permit,{...args,operation:'rollback'}),/TRUSTED_REFRESHED_PERMIT/);
 }finally{W.scope=originalScope;}
});
test('private output cannot replace evidence or enter a Git repository',()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'refresh-entry-test-'));
 try{assert.throws(()=>Entry.output(root),/NEW_PRIVATE/);fs.mkdirSync(path.join(root,'.git'));
  assert.throws(()=>Entry.output(path.join(root,'private')),/OUTSIDE_GIT/);
 }finally{fs.rmSync(root,{recursive:true,force:true});}
});
test('archive reader rejects traversal and links without extracting them',()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'refresh-archive-test-')),file=path.join(root,'unsafe.tar.gz');
 try{
  cp.execFileSync('python3',['-c',"import tarfile,sys,io\nwith tarfile.open(sys.argv[1],'w:gz') as t:\n m=tarfile.TarInfo('../outside');m.size=1;t.addfile(m,io.BytesIO(b'x'))",file]);
  assert.throws(()=>Entry.unpack(file),/UNSAFE_OR_INCOMPLETE/);assert.equal(fs.existsSync(path.join(root,'outside')),false);
 }finally{fs.rmSync(root,{recursive:true,force:true});}
});
test('the fourteen-file published graph verifies and boots independently without SDK or credentials',()=>{
 const root=path.resolve(__dirname,'..'),manifest=Entry.json(path.join(root,'scripts/refreshed-second-sources.json')),
  dest=fs.mkdtempSync(path.join(os.tmpdir(),'refresh-source-graph-'));
 try{
  assert.equal(Object.keys(manifest.files).length,14);Entry.verifySources(root,manifest.files);
  for(const name of Object.keys(manifest.files)){const file=path.join(dest,name);fs.mkdirSync(path.dirname(file),{recursive:true});fs.copyFileSync(path.join(root,name),file);}
  fs.writeFileSync(path.join(dest,'scripts/refreshed-second-sources.json'),JSON.stringify(manifest));
  const run=cp.spawnSync(process.execPath,[path.join(dest,'scripts/refresh-second-batch-entry.cjs'),'not-an-operation'],{encoding:'utf8',timeout:10000});
  assert.equal(run.status,2);assert.match(run.stderr,/UNRECOGNIZED_OPERATION/);assert.doesNotMatch(run.stderr,/MODULE_NOT_FOUND|ADC|gcloud/);
 }finally{fs.rmSync(dest,{recursive:true,force:true});}
});
test('gcloud OAuth reaches the SDK through an object credential; no ADC provider or RPC is used',async()=>{
 const sdk=require('../scripts/firebase-admin-sdk.cjs'),{createRequire}=require('node:module'),auth=createRequire(sdk.resolve('firebase-admin/app'))('google-auth-library');
 const oldToken=Live.gcloudToken,oldInfo=auth.OAuth2Client.prototype.getTokenInfo;
 Live.gcloudToken=()=> 'synthetic-token-not-valid-on-gcp';
 auth.OAuth2Client.prototype.getTokenInfo=async()=>({expiry_date:Date.now()+3600000});
 let session;
 try{
  session=await Entry.connect({old:{spec:{sdkLoader:path.resolve(__dirname,'../scripts/firebase-admin-sdk.cjs')}}});
  const headers=await session.db._settings.auth.getRequestHeaders('https://firestore.googleapis.com');
  assert.equal(headers.authorization,'Bearer synthetic-token-not-valid-on-gcp');
  assert.equal(headers['x-goog-user-project'],'homebasedb');
  assert.equal(session.db.projectId,'homebasedb');assert.equal(session.db.databaseId,'(default)');
 }finally{if(session)await session.close();Live.gcloudToken=oldToken;auth.OAuth2Client.prototype.getTokenInfo=oldInfo;}
});
