#!/usr/bin/env node
/** Fixed named isolated database audit. No import, mutation or production player reads. */
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),crypto=require('node:crypto');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const PROJECT='gugu-rf-restore-476832900272',DATABASE='rf-batch-20261201-32ad5a05',RESOURCE=`projects/${PROJECT}/databases/${DATABASE}`;
const PLAN_HASH='32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd';
const URI='gs://homebasedb-refinement-backup-476832900272/refinement-release-20261201T125123Z-c7fb8c18/firestore';
const EXPORT='projects/homebasedb/databases/(default)/operations/ASBhNmM0OTI5ZWRlNTQtMTgxOC03YzA0LWViMjgtODM4YTgyMTckGnNlbmlsZXBpcAkKMxI';
const IMPORT=RESOURCE+'/operations/AiBmN2FkY2QxN2I1NzEtZGU0Yi00MDI0LTU2ZDMtZmJiMmQ2MDIkGnNlbmlsZXBpcAkKMxI';
const OBJECT='refinement-release-20261201T125123Z-c7fb8c18/firestore/firestore.overall_export_metadata';
const ENDPOINTS={database:'https://firestore.googleapis.com/v1/'+RESOURCE,import:'https://firestore.googleapis.com/v1/'+IMPORT,export:'https://firestore.googleapis.com/v1/'+EXPORT,object:'https://storage.googleapis.com/storage/v1/b/homebasedb-refinement-backup-476832900272/o/'+encodeURIComponent(OBJECT)};
const PINS={'prepare-farm-batch-design.cjs':'d032c3dc83de1f5b772f78e3f9a4157cf09051625f1c62ac9673e614f1da983b','lib/farm-batch-design.cjs':'7be8b7d49b036af9df5b73ba8e114174c8de37246f5d601a990ab3134b51ce83','review-legacy-farms-readonly.cjs':'0ef3f3eba1b06a92861d9abfa1722145ae8f38414b98d306575f554dc61f8fb2'};
function read(file){if(fs.statSync(file).size>8*1024*1024)throw Error('LOCAL_INPUT_TOO_LARGE');return fs.readFileSync(file);}
function validateMetadata(m){
 if(m.database.name!==RESOURCE||m.database.uid!=='2a63d5d8-c1bd-4863-9d74-7e3f75e44fc9'||m.database.locationId!=='asia-east1'||m.database.type!=='FIRESTORE_NATIVE')throw Error('ISOLATED_DATABASE_IDENTITY_MISMATCH');
 const e=m.export,i=m.import;if(e.name!==EXPORT||i.name!==IMPORT||e.done!==true||i.done!==true||e.error||i.error||e.metadata?.operationState!=='SUCCESSFUL'||i.metadata?.operationState!=='SUCCESSFUL'||e.metadata?.outputUriPrefix!==URI||e.response?.outputUriPrefix!==URI||i.metadata?.inputUriPrefix!==URI||e.metadata?.snapshotTime!=='2026-12-01T12:46:00Z'||e.metadata?.progressDocuments?.completedWork!=='173281'||i.metadata?.progressDocuments?.completedWork!=='173281')throw Error('EXPORT_IMPORT_EVIDENCE_MISMATCH');
 const o=m.object;if(o.bucket!=='homebasedb-refinement-backup-476832900272'||o.name!==OBJECT||o.generation!=='1796129687453624'||String(o.size)!=='99'||o.crc32c!=='qXOhQA=='||o.md5Hash!=='u5C/eYwvTrUAYQimAS1m0w==')throw Error('BACKUP_OBJECT_GENERATION_OR_CHECKSUM_MISMATCH');
 return true;
}
async function metadata(fetcher=fetch){
 const auth=cp.spawnSync('gcloud',['auth','print-access-token','--quiet'],{encoding:'utf8',timeout:45000});if(auth.status||!auth.stdout?.trim())throw Error('EXISTING_GCLOUD_LOGIN_REQUIRED');
 const token=auth.stdout.trim(),result={};
 for(const[key,url]of Object.entries(ENDPOINTS)){
  const response=await fetcher(url,{method:'GET',redirect:'error',headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'},signal:AbortSignal.timeout(45000)});if(!response.ok)throw Error('METADATA_'+key.toUpperCase()+'_HTTP_'+response.status);
  const bytes=Buffer.from(await response.arrayBuffer());if(bytes.length>1024*1024)throw Error('METADATA_RESPONSE_TOO_LARGE');result[key]=JSON.parse(bytes);
 }
 validateMetadata(result);return result;
}
async function audit({db,design,M,collect,onRow=()=>{}}){
 const byScope=new Map(design.plan.farms.map(r=>[r.scopeHash,r]));
 const rows=design.plan.farms.map(r=>({path:r.farmPath,counts:r.expectedCounts,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow}));
 const result=await collect({db,rows,expectedRelease:design.plan.requiredRelease,expectedScope:design.plan.originalFarmExcluded,M,onRow:async(row,index)=>{
  const expected=byScope.get(row.scopeHash);
  if(expected&&row.projectedSnapshot){
   row.expectedFarmPlanHash=expected.farmPlanHash;row.sourceProjectedSnapshotSha256=expected.projectedSnapshotSha256;
   row.expectedProjectionContentHash=M.D.fingerprint(expected.projectedSnapshot);row.restoredProjectionContentHash=M.D.fingerprint(row.projectedSnapshot);
   row.projectionContentMatches=row.expectedProjectionContentHash===row.restoredProjectionContentHash;
   if(!row.projectionContentMatches)row.issues.push('RESTORED_PROJECTION_DIFFERS_FROM_REVIEW');
   if(row.inspection?.fingerprint!==expected.sourceFingerprint)row.issues.push('RESTORED_SOURCE_FINGERPRINT_MISMATCH');
  }else row.issues.push('RESTORED_SCOPE_OR_SNAPSHOT_NOT_RESOLVED');
  await onRow(row,index);
 }});
 const passed=result.summary.complete&&result.summary.blockedFarms===0&&result.summary.finalReleaseVerified;
 return{summary:{...result.summary,status:passed?'SCOPED_RESTORE_CHECKS_PASSED':'RESTORE_REVIEW_REQUIRED',project:PROJECT,database:DATABASE,planHash:design.planHash,comparisonScope:'26 planned farms; selected ownership/weapon fields only',snapshotTimeUtc:'2026-12-01T12:46:00Z',metadataEvidenceVerified:true,exportOperation:EXPORT,importOperation:IMPORT,restoredDocumentCountReportedByOperation:173281,productionPlayerDocumentReads:0,productionWrites:false,isolatedWrites:false,scopedRestoreComparisonPassed:passed,fullDatabaseEqualityVerified:false,offMachinePlanCopyVerified:false,fullFarmScopeBackupVerified:false,writeExecutorPrepared:false,currentProductionRechecked:false,releaseApproval:false,limitations:['selected 26 farms and projections; not full-database document/hash equality or complete financial history','restored release is the backup-time release, not the current live production state','property order is ignored in semantic comparison; original snapshot SHA remains bound separately','no live player reads, migration, refund, activation, deployment, import or automatic retry','off-machine plan copy and fresh per-farm full backups remain separate gates']},results:result.results};
}
async function main(args=process.argv.slice(2)){
 const flags=['--design-dir','--prepared-dir','--review-dir','--output'];if(args.length!==8||flags.some((f,i)=>args[i*2]!==f||!args[i*2+1]||args[i*2+1].startsWith('--')))throw Error('FIXED_READ_ONLY_ARGUMENTS_REQUIRED');
 process.umask(0o077);if(process.env.FIRESTORE_EMULATOR_HOST||process.env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('ISOLATED_CLOUD_AUDIT_REJECTS_EMULATOR_ENV');
 const[dir,prepared,review]=[args[1],args[3],args[5]].map(p=>fs.realpathSync(p)),requested=path.resolve(args[7]),out=path.join(fs.realpathSync(path.dirname(requested)),path.basename(requested));
 if(fs.existsSync(out))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 for(const[file,h]of Object.entries(PINS))if(sha(read(path.join(__dirname,file)))!==h)throw Error('PINNED_AUDIT_DEPENDENCY_CHANGED');
 const G=require('./lib/farm-batch-design.cjs'),M=require('./prepare-farm-batch-design.cjs').loadModels(prepared,review),design=JSON.parse(read(path.join(dir,'design.private.json')));
 G.verifyDesign(design,M);if(design.planHash!==PLAN_HASH||design.plan.farms.length!==26||design.plan.backupRequirements.proposedExport?.uri!==URI||design.plan.backupRequirements.proposedExport.snapshotTimeUtc!=='2026-12-01T12:46:00Z')throw Error('EXACT_APPROVED_BACKUP_DESIGN_REQUIRED');
 const proofs=await metadata();fs.mkdirSync(out,{mode:0o700});const save=(name,value)=>fs.writeFileSync(path.join(out,name),JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
 save('metadata-evidence.json',{...proofs,designPlanHash:PLAN_HASH});
 const sdk=require(path.join(prepared,'core/scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
 process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:PROJECT});
 try{
  const db=getFirestore(app,DATABASE); // Explicit named database; never use the default overload.
  const result=await audit({db,design,M,collect:require('./review-legacy-farms-readonly.cjs').collect,onRow:(r,n)=>save(`farm-${String(n).padStart(3,'0')}.private.json`,r)});
  result.summary.checkedAt=new Date().toISOString();result.summary.output=out;save('summary.json',result.summary);console.log(JSON.stringify(result.summary,null,2));return result;
 }finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('隔離唯讀對帳停止：',String(e.code||e.message||'UNKNOWN').replace(/[^A-Z0-9_: -]/gi,'').slice(0,160));process.exitCode=1;});
module.exports={audit,validateMetadata,main,PROJECT,DATABASE,RESOURCE,PLAN_HASH,URI,EXPORT,IMPORT,OBJECT};
