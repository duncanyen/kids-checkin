const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),crypto=require('node:crypto');
const D=require('../game-admin/functions/domain.cjs'),M=require('../game-admin/functions/migrations/weapon-instances.cjs');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const read=p=>{const s=fs.lstatSync(p);if(!s.isFile()||s.isSymbolicLink()||s.size>33554432)throw Error('BOUNDED_REGULAR_FILE_REQUIRED');return fs.readFileSync(p);};
const json=p=>JSON.parse(read(p)),save=(dir,name,value)=>fs.writeFileSync(path.join(dir,name),JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
function packageSnapshots({loaded, raw, rows, dir}) {
 const expiresAt=Math.min(raw.binding.expiresAt,loaded.design.plan.expiresAt);
 const bound={...raw.binding,expiresAt,operationSpecHash:D.fingerprint(loaded.op),sourceManifestHash:D.fingerprint(loaded.op.sourceSha256),
  runtimeHash:loaded.design.plan.runtimeHash,operatorPrincipalSha256:loaded.design.plan.operatorPrincipalSha256,
  previousBatchReceiptHash:loaded.design.plan.previousBatchReceiptHash};
 const preflightHash=D.fingerprint(bound),payload=path.join(dir,'payload');fs.mkdirSync(payload,{mode:0o700});
 const summary={...raw.summary,status:'SELECTED_THIRD_FINAL_PREFLIGHT_PASSED',preflightHash,expiresAt:new Date(expiresAt).toISOString(),
  writeExecutorPrepared:true,offMachineVerified:false};
 save(payload,'preflight-binding.private.json',bound);save(payload,'summary.json',summary);
 save(payload,'design.private.json',{plan:loaded.design.plan,planHash:loaded.design.planHash,batch:loaded.design.batch});
 save(payload,'operation-spec.private.json',loaded.op);save(payload,'source-manifest.private.json',loaded.op.sourceSha256);
 rows.forEach((row,i)=>save(payload,`farm-${String(i+1).padStart(3,'0')}.full.private.json`,row));
 const files=fs.readdirSync(payload).sort(),manifest={schema:1,planHash:loaded.design.planHash,batchPlanHash:loaded.design.batch.batchPlanHash,
  preflightHash,expiresAt:summary.expiresAt,entries:files.map(name=>{const b=read(path.join(payload,name));return{path:name,bytes:b.length,sha256:sha(b)};})};
 save(payload,'manifest.private.json',manifest);
 const archive=path.join(dir,'third-batch-final-snapshots.private.tar.gz');
 cp.execFileSync('tar',['--sort=name','--mtime=@0','--owner=0','--group=0','--numeric-owner','-czf',archive,'-C',payload,'.'],{stdio:['ignore','ignore','pipe'],timeout:45000});
 const bytes=read(archive),hash=sha(bytes),uri='gs://homebasedb-refinement-backup-476832900272/weapon-migration-snapshots/'+loaded.design.planHash+'/'+loaded.design.batch.batchPlanHash+'/'+preflightHash+'/'+hash+'.tar.gz';
 const proposal={schema:1,status:'SELECTED_THIRD_SNAPSHOT_UPLOAD_PROPOSAL_ONLY',planHash:loaded.design.planHash,batchPlanHash:loaded.design.batch.batchPlanHash,
  preflightHash,expiresAt:summary.expiresAt,fileCountIncludingManifest:11,archiveBytes:bytes.length,archiveSha256:hash,
  manifestSha256:sha(read(path.join(payload,'manifest.private.json'))),archivePath:archive,proposedUri:uri,
  uploadCommandArguments:['gcloud','storage','cp',archive,uri,'--if-generation-match=0','--billing-project=homebasedb'],
  cloudWrites:false,productionWrites:false,uploadExecuted:false,migrationAuthorized:false,migrationExecuted:false,featureActivation:false};
 proposal.uploadProposalHash=D.fingerprint(proposal);save(dir,'upload-proposal.json',proposal);return proposal;
}
function unpack(file) {
 const code=`import base64,json,sys,tarfile
allowed={'manifest.private.json','summary.json','preflight-binding.private.json','design.private.json','operation-spec.private.json','source-manifest.private.json'}|{f'farm-{i:03d}.full.private.json' for i in range(1,6)}
files={};total=0
with tarfile.open(sys.argv[1],'r:gz') as archive:
 for member in archive:
  if member.isdir() and member.name in ('.','./'):continue
  name=member.name.removeprefix('./')
  if not member.isfile() or name not in allowed or name in files or member.size<0 or member.size>8388608:raise ValueError('unsafe member')
  total+=member.size
  if total>33554432:raise ValueError('archive too large')
  files[name]=base64.b64encode(archive.extractfile(member).read()).decode()
if set(files)!=allowed:raise ValueError('exact eleven files required')
print(json.dumps(files))`;
 let entries;try{entries=JSON.parse(cp.execFileSync('python3',['-c',code,file],{stdio:['ignore','pipe','pipe'],timeout:45000,maxBuffer:48*1024*1024}));}
 catch{throw Error('UNSAFE_OR_INCOMPLETE_ELEVEN_FILE_ARCHIVE');}
 return Object.fromEntries(Object.entries(entries).map(([k,v])=>[k,Buffer.from(v,'base64')]));
}
function baseOperation(op){const {freshInputs,...base}=op;return base;}
function validatePackage(loaded,packageDir,archiveFile) {
 const proposal=json(path.join(packageDir,'upload-proposal.json')),{uploadProposalHash,...body}=proposal;
 const bytes=read(archiveFile);
 const expectedUri='gs://homebasedb-refinement-backup-476832900272/weapon-migration-snapshots/'+loaded.design.planHash+'/'+loaded.design.batch.batchPlanHash+'/'+proposal.preflightHash+'/'+proposal.archiveSha256+'.tar.gz';
 if(D.fingerprint(body)!==uploadProposalHash||proposal.planHash!==loaded.design.planHash||proposal.batchPlanHash!==loaded.design.batch.batchPlanHash||
  proposal.proposedUri!==expectedUri||proposal.fileCountIncludingManifest!==11||sha(bytes)!==proposal.archiveSha256||bytes.length!==proposal.archiveBytes)throw Error('PACKAGE_PROPOSAL_OR_ARCHIVE_CHANGED');
 const files=unpack(archiveFile),parse=name=>JSON.parse(files[name]),manifest=parse('manifest.private.json');
 if(sha(files['manifest.private.json'])!==proposal.manifestSha256||manifest.entries.length!==10||new Set(manifest.entries.map(r=>r.path)).size!==10||
  manifest.preflightHash!==proposal.preflightHash||manifest.planHash!==proposal.planHash||manifest.batchPlanHash!==proposal.batchPlanHash||manifest.expiresAt!==proposal.expiresAt)throw Error('MANIFEST_BINDING_CHANGED');
 for(const e of manifest.entries)if(e.path==='manifest.private.json'||!files[e.path]||sha(files[e.path])!==e.sha256||files[e.path].length!==e.bytes)throw Error('PACKAGE_FILE_HASH_MISMATCH');
 const binding=parse('preflight-binding.private.json'),spec=parse('operation-spec.private.json'),design=parse('design.private.json'),summary=parse('summary.json');
 if(D.fingerprint(binding)!==proposal.preflightHash||D.fingerprint(spec)!==D.fingerprint(baseOperation(loaded.op))||
  D.fingerprint(design.plan)!==loaded.design.planHash||design.batch.batchPlanHash!==loaded.design.batch.batchPlanHash||
  D.fingerprint(design)!==D.fingerprint({plan:loaded.design.plan,planHash:loaded.design.planHash,batch:loaded.design.batch})||
  D.fingerprint(parse('source-manifest.private.json'))!==D.fingerprint(loaded.op.sourceSha256)||binding.operationSpecHash!==D.fingerprint(spec)||
  binding.sourceManifestHash!==D.fingerprint(loaded.op.sourceSha256)||binding.runtimeHash!==loaded.design.plan.runtimeHash||
  binding.operatorPrincipalSha256!==loaded.design.plan.operatorPrincipalSha256||binding.previousBatchReceiptHash!==loaded.design.plan.previousBatchReceiptHash||
  summary.status!=='SELECTED_THIRD_FINAL_PREFLIGHT_PASSED'||summary.preflightHash!==proposal.preflightHash||summary.localFullFarmSnapshots!==5||
  summary.productionWrites!==false||summary.migrationExecuted!==false||summary.migrationAuthorized!==false||binding.scopes?.length!==5)throw Error('OFF_MACHINE_PLAN_SOURCE_OR_REVIEW_CHANGED');
 const times=[];
 for(let i=0;i<5;i++){
  const row=loaded.design.plan.farms[i],b=binding.scopes[i],saved=parse(`farm-${String(i+1).padStart(3,'0')}.full.private.json`),s=saved.snapshot;
  if(b.scopeHash!==row.scopeHash||b.farmPlanHash!==row.farmPlanHash||b.sourceFingerprint!==row.sourceFingerprint||
   saved.scopeHash!==row.scopeHash||sha(JSON.stringify(s))!==saved.sha256||b.snapshotSha256!==saved.sha256||
   s.project!=='homebasedb'||s.database!=='(default)'||s.planHash!==loaded.design.planHash||s.batchPlanHash!==loaded.design.batch.batchPlanHash||
   s.farmPlanHash!==row.farmPlanHash||s.sourceFingerprint!==row.sourceFingerprint||D.fingerprint(s.actor)!==D.fingerprint(row.actor)||
   s.readTime!==b.readTime||s.updateTime!==b.updateTime||!Number.isFinite(Date.parse(s.updateTime))||Date.parse(s.updateTime)>Date.parse(s.readTime)||
   !M.inspect(s.fullFarm).valid||M.inspect(s.fullFarm).fingerprint!==row.sourceFingerprint||
   (s.fullFarm.weaponSchemaVersion??1)!==1||s.fullFarm.weaponGeneration||s.fullFarm.weaponMigrationState==='staging')throw Error('FULL_FARM_SNAPSHOT_BINDING_CHANGED');
  D.integer(s.fullFarm.coins,0,Number.MAX_SAFE_INTEGER);D.integer(s.fullFarm.refinementStones??0,0,Number.MAX_SAFE_INTEGER);
  times.push(Date.parse(s.readTime));
 }
 const expiresAt=Math.min(...times.map(t=>t+900000),loaded.design.plan.expiresAt);
 if(times.some(t=>!Number.isFinite(t)||t>Date.now()+300000)||binding.expiresAt!==expiresAt||proposal.expiresAt!==new Date(expiresAt).toISOString()||summary.expiresAt!==proposal.expiresAt)throw Error('SNAPSHOT_EXPIRY_CHANGED');
 return{proposal,expiresAt};
}
async function remoteDownload(loaded,packageDir,proofDir,token) {
 const local=validatePackage(loaded,packageDir,path.join(packageDir,'third-batch-final-snapshots.private.tar.gz'));
 const {proposal}=local,tail=proposal.proposedUri.slice('gs://'.length),split=tail.indexOf('/'),bucket=tail.slice(0,split),name=tail.slice(split+1);
 const url='https://storage.googleapis.com/storage/v1/b/'+bucket+'/o/'+encodeURIComponent(name);
 const headers={Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'};
 const response=await fetch(url,{headers,redirect:'error',signal:AbortSignal.timeout(45000)});
 if(!response.ok)throw Error('UPLOADED_OBJECT_NOT_AVAILABLE');const object=await response.json();
 if(object.bucket!==bucket||object.name!==name||!/^\d+$/.test(String(object.generation))||String(object.size)!==String(proposal.archiveBytes))throw Error('REMOTE_OBJECT_METADATA_MISMATCH');
 const media=await fetch(url+'?alt=media&generation='+object.generation,{headers,redirect:'error',signal:AbortSignal.timeout(45000)});
 if(!media.ok||Number(media.headers.get('content-length'))>32*1024*1024)throw Error('REMOTE_GENERATION_READBACK_FAILED');
 const reader=media.body.getReader(),chunks=[];let total=0;
 for(;;){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;if(total>proposal.archiveBytes||total>32*1024*1024){await reader.cancel();throw Error('REMOTE_ARCHIVE_TOO_LARGE');}chunks.push(Buffer.from(value));}
 const bytes=Buffer.concat(chunks);
 if(sha(bytes)!==proposal.archiveSha256||crypto.createHash('md5').update(bytes).digest('base64')!==object.md5Hash)throw Error('REMOTE_READBACK_HASH_MISMATCH');
 fs.writeFileSync(path.join(proofDir,'readback.private.tar.gz'),bytes,{flag:'wx',mode:0o600});
 validatePackage(loaded,packageDir,path.join(proofDir,'readback.private.tar.gz'));save(proofDir,'object.json',object);
 const verification={status:'SELECTED_THIRD_SNAPSHOT_OFF_MACHINE_VERIFIED',generation:String(object.generation),
  archiveSha256:proposal.archiveSha256,uploadProposalHash:proposal.uploadProposalHash,verifiedFilesIncludingManifest:11,
  preflightHash:proposal.preflightHash,expiresAt:proposal.expiresAt,expiredAtVerification:Date.now()>=local.expiresAt,
  cloudWrites:false,productionWrites:false,migrationExecuted:false,featureActivation:false};
 save(proofDir,'verification.json',verification);return verification;
}
function localProof(loaded) {
 const f=loaded.op.freshInputs;if(!f)return null;
 const saved=validatePackage(loaded,f.packageDir,path.join(f.proofDir,'readback.private.tar.gz')),object=json(path.join(f.proofDir,'object.json')),
  verification=json(path.join(f.proofDir,'verification.json'));
 if(verification.status!=='SELECTED_THIRD_SNAPSHOT_OFF_MACHINE_VERIFIED'||verification.verifiedFilesIncludingManifest!==11||
  verification.archiveSha256!==saved.proposal.archiveSha256||verification.uploadProposalHash!==saved.proposal.uploadProposalHash||
  verification.preflightHash!==saved.proposal.preflightHash||!/^\d+$/.test(String(object.generation))||String(object.generation)!==String(verification.generation)||
  'gs://'+object.bucket+'/'+object.name!==saved.proposal.proposedUri||String(object.size)!==String(saved.proposal.archiveBytes)||
  object.md5Hash!==crypto.createHash('md5').update(read(path.join(f.proofDir,'readback.private.tar.gz'))).digest('base64'))throw Error('GENERATION_PROOF_CHANGED');
 return{...saved,generation:String(object.generation),proofHash:D.fingerprint({object,verification}),object};
}
async function recheckRemote(proof,token) {
 const url='https://storage.googleapis.com/storage/v1/b/'+proof.object.bucket+'/o/'+encodeURIComponent(proof.object.name)+'?generation='+proof.generation;
 const response=await fetch(url,{headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'},redirect:'error',signal:AbortSignal.timeout(45000)});
 if(!response.ok)throw Error('BOUND_REMOTE_GENERATION_UNAVAILABLE');const object=await response.json();
 if(String(object.generation)!==proof.generation||object.md5Hash!==proof.object.md5Hash||String(object.size)!==String(proof.proposal.archiveBytes))throw Error('BOUND_REMOTE_GENERATION_CHANGED');
}

module.exports={packageSnapshots,unpack,baseOperation,validatePackage,remoteDownload,localProof,recheckRemote};
