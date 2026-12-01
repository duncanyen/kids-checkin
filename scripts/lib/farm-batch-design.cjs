/** Offline design only: no SDK, credentials, network or database writes. */
const crypto=require('node:crypto');
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const ORIGINAL_SCOPE='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e';
const FLAGS={instances:true,refinement:true,combat:true,reset:false,stoneSources:true};
const FARM_KEYS=['weaponSchemaVersion','weaponMigrationState','weaponGeneration','weaponInstanceRevision','equippedWeapon','equippedBow','mace','battleaxe','ironhammer','katana','shortbow','huntingbow','paladinbow'];
const fail=code=>{throw Error(code);};
function build({summary,summarySha256,files,M,backupPlan=null,backupPlanSha256=null,now=Date.now()}){
 const{W,D,Inspector}=M;
 if(summary.project!=='homebasedb'||summary.status!=='DRY_RUN_CHECKS_PASSED_NOT_AUTHORIZED'||summary.complete!==true||summary.selectedLegacyFarms!==26||summary.checkedFarms!==26||summary.cleanFarms!==26||summary.blockedFarms!==0||summary.unreadFarms!==0||Object.keys(summary.issueCounts||{}).length||summary.finalReleaseVerified!==true)fail('ALL_26_CLEAN_REQUIRED');
 for(const key of ['productionWrites','migrationExecuted','approvalFileCreated','featureActivation','releaseApproval'])if(summary[key]!==false)fail('READ_ONLY_SOURCE_REQUIRED');
 const stamp=Date.parse(summary.checkedAt);if(!Number.isFinite(stamp)||now-stamp>86400000||stamp-now>300000)fail('REVIEW_MUST_BE_WITHIN_24_HOURS');
 if(!/^[a-f0-9]{64}$/.test(summarySha256)||files.length!==26)fail('INPUT_BINDINGS_REQUIRED');
 const release=summary.currentRelease;if(release?.allowlistCount!==1||release.revision!==4||release.version!=='release-f00f74aa6f407c7caa2cbcf4209889531553b5834170fb1097f10d5f3677b7fe'||D.fingerprint(release.flags)!==D.fingerprint(FLAGS))fail('REVIEWED_SINGLE_FARM_RELEASE_REQUIRED');
 const scopeSet=new Set(),pathSet=new Set(),totals=Object.fromEntries(W.WEAPON_IDS.map(k=>[k,0]));
 const sourceRows=files.map(({bytes,name})=>{
  if(!/^farm-\d{3}\.private\.json$/.test(name))fail('UNEXPECTED_PRIVATE_FILE_NAME');
  const row=JSON.parse(bytes.toString('utf8')),a=row.actor,s=row.projectedSnapshot;
  if(!a||Object.keys(a).sort().join(',')!=='accountId,groupId,uid')fail('EXACT_ACTOR_REQUIRED');Object.values(a).forEach(D.id);
  const scope=W.scope(a),farmPath=W.farmPath(a),time=Date.parse(row.readTime);
  if(scope===ORIGINAL_SCOPE||scopeSet.has(scope)||pathSet.has(farmPath)||scope!==row.scopeHash||farmPath!==row.path)fail('DUPLICATE_OR_UNREVIEWED_SCOPE');
  scopeSet.add(scope);pathSet.add(farmPath);
  if(!Number.isFinite(time)||time>stamp||now-time>86400000)fail('FARM_SNAPSHOT_TIME_INVALID');
  if(row.sourceChanged!==false||!Array.isArray(row.issues)||row.issues.length)fail('FARM_NOT_CLEAN');
  if(!s||Object.keys(s).sort().join(',')!=='activeBattle,actor,childFlags,farm,groupMember,journalPresent,ownerPresent,profileActive'||D.fingerprint(s.actor)!==D.fingerprint(a)||s.groupMember!==true||s.profileActive!==true||s.ownerPresent!==false||s.journalPresent!==false||s.activeBattle!==false||s.childFlags?.allocations!==false||s.childFlags?.states!==false)fail('PROJECTED_SNAPSHOT_NOT_CLEAN');
  if(sha(JSON.stringify(s))!==row.snapshotSha256)fail('PROJECTED_SNAPSHOT_HASH_MISMATCH');
  if(!s.farm||Object.keys(s.farm).some(k=>!FARM_KEYS.includes(k))||(s.farm.weaponSchemaVersion??1)!==1||s.farm.weaponGeneration||s.farm.weaponMigrationState==='staging')fail('ONLY_LEGACY_WEAPON_PROJECTION_ALLOWED');
  const inspected=Inspector.inspect(s.farm);if(!inspected.valid||D.fingerprint(inspected)!==D.fingerprint(row.inspection))fail('SOURCE_FINGERPRINT_OR_INSPECTION_CHANGED');
  if(inspected.allocationCount>10000)fail('ALLOCATION_LIMIT_REQUIRES_SEPARATE_DESIGN');
  for(const id of W.WEAPON_IDS){totals[id]+=inspected.counts[id];if(!Number.isSafeInteger(totals[id]))fail('AGGREGATE_OVERFLOW');}
  return{actor:a,scopeHash:scope,farmPath,readTime:row.readTime,sourceFingerprint:inspected.fingerprint,projectedSnapshotSha256:row.snapshotSha256,sourceReportSha256:sha(bytes),sourceReportName:name,expectedCounts:inspected.counts,expectedPaidWeapons:inspected.total,expectedAllocationCount:inspected.allocationCount,equippedWeapon:inspected.equippedWeapon,equippedBow:inspected.equippedBow,projectedSnapshot:s};
 }).sort((a,b)=>a.scopeHash.localeCompare(b.scopeHash,'en'));
 if(D.fingerprint(totals)!==D.fingerprint(summary.cleanFarmWeaponTotals))fail('AGGREGATE_COUNTS_MISMATCH');
 let proposedExport=null;
 if(backupPlan){
  const b=backupPlan,time=Date.parse(b.snapshotTimeUtc),latest=Math.max(...sourceRows.map(r=>Date.parse(r.readTime)));
  const args=['gcloud','firestore','export',b.backupUri,'--project=homebasedb','--billing-project=homebasedb','--database=(default)','--snapshot-time='+b.snapshotTimeUtc,'--async','--format=json'];
  if(!/^[a-f0-9]{64}$/.test(backupPlanSha256||'')||b.mode!=='READ_ONLY_PLAN'||b.productionWrites!==false||b.playerDocumentReads!==0||b.exportExecuted!==false||b.importExecuted!==false||b.deploymentExecuted!==false||b.sourceDatabase!=='projects/homebasedb/databases/(default)'||b.sourceLocation!=='asia-east1'||b.sourcePitrEnabled!==true||!Number.isFinite(time)||time%60000!==0||time<latest||time>now||now-time>86400000||!/^gs:\/\/homebasedb-refinement-backup-476832900272\/refinement-release-[a-zA-Z0-9-]+\/firestore$/.test(b.backupUri||'')||D.fingerprint(args)!==D.fingerprint(b.exportCommandArguments))fail('NEWER_BOUND_READ_ONLY_BACKUP_PLAN_REQUIRED');
  proposedExport={planSha256:backupPlanSha256,snapshotTimeUtc:b.snapshotTimeUtc,uri:b.backupUri,commandArguments:args,operation:null,executed:false};
 }
 const runId='batch-'+D.fingerprint({summarySha256,reports:sourceRows.map(r=>({scope:r.scopeHash,sha256:r.sourceReportSha256}))});
 const farms=sourceRows.map(r=>{const generation='migrate-'+D.hash(JSON.stringify([runId,r.scopeHash]));const body={...r,generation,targetSchema:2,targetRefineLevel:0};return{...body,farmPlanHash:D.fingerprint(body)};});
 const plan={schemaVersion:1,kind:'weapon-migration-batch-design-only',project:'homebasedb',database:'(default)',sourceCandidate:'19002b89d2a5bfe6874ffc8b3a95f62253a9b837',sourceSummarySha256:summarySha256,sourceCheckedAt:summary.checkedAt,expiresAt:stamp+86400000,runId,requiredRelease:release,originalFarmExcluded:ORIGINAL_SCOPE,batchSize:5,farms,
  backupRequirements:{freshManagedExport:true,managedBackupMaximumAgeHoursProposed:24,privateOffMachinePlanCopy:true,isolatedRestoreAnd26ScopeComparison:true,preStageCurrentSnapshotMaximumAgeMinutesProposed:15,fullFarmScopeBackupStillMissing:true,exportOperation:null,backupUri:null,restoreOperation:null,proofVerified:false,proposedExport},
  executionPolicy:{migrationAuthorized:false,activationAuthorized:false,automaticResume:false,automaticRollback:false,stopRemainingBatchOnFirstError:true,perFarmStageAndResumeTransactions:true,noWholeFarmRestore:true,preserveLatestNonWeaponFields:true,requireSeparateBatchApproval:true,writeExecutorPrepared:false}};
 const planHash=D.fingerprint(plan),batches=[];
 for(let start=0;start<farms.length;start+=5){const body={schemaVersion:1,kind:'weapon-migration-batch-review-only',designPlanHash:planHash,batchNumber:batches.length+1,farms:farms.slice(start,start+5).map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation})),authorized:false};batches.push({...body,batchPlanHash:D.fingerprint(body)});}
 const allocations=farms.reduce((n,r)=>n+r.expectedAllocationCount,0),resumeTransactions=farms.reduce((n,r)=>n+Math.max(1,Math.ceil(r.expectedAllocationCount/20)),0);
 return{plan,planHash,batches,summary:{status:'BATCH_DESIGN_PREPARED_NOT_AUTHORIZED',project:'homebasedb',planHash,sourceSummarySha256:summarySha256,farmCount:farms.length,batchSizes:batches.map(b=>b.farms.length),paidWeaponTotals:totals,paidWeaponCount:Object.values(totals).reduce((a,b)=>a+b,0),allocationDocuments:allocations,estimatedMigrationDocumentWrites:farms.length*5+allocations+resumeTransactions,estimatedConditionalRollbackDocumentWrites:farms.length*3,backupVerified:false,backupProposalBound:!!proposedExport,writeExecutorPrepared:false,productionDataReads:0,productionWrites:false,backupExecuted:false,restoreExecuted:false,migrationExecuted:false,featureActivation:false,approvalFileCreated:false}};
}
function verifyDesign(result,M){
 const{D}=M;if(D.fingerprint(result.plan)!==result.planHash)fail('PLAN_HASH_MISMATCH');
 for(const farm of result.plan.farms){const{farmPlanHash,...body}=farm;if(D.fingerprint(body)!==farmPlanHash)fail('FARM_PLAN_HASH_MISMATCH');}
 const flat=[];for(const batch of result.batches){const{batchPlanHash,...body}=batch;if(D.fingerprint(body)!==batchPlanHash||batch.designPlanHash!==result.planHash||batch.authorized!==false)fail('BATCH_HASH_MISMATCH');flat.push(...batch.farms);}
 if(D.fingerprint(flat)!==D.fingerprint(result.plan.farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation}))))fail('BATCH_SCOPE_COVERAGE_MISMATCH');
 return true;
}
module.exports={build,verifyDesign,sha,ORIGINAL_SCOPE};
