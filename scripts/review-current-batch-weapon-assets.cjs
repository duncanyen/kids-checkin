#!/usr/bin/env node
/** Read-only diagnostic review. No migration/approval path and no credential files written. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
function stop(code){const e=Error(code);e.safeCode=code;throw e;}
function tokenCredentials(token,now=Date.now()){
 if(!token||typeof token!=='object'||Array.isArray(token)||typeof token.access_token!=='string'||!token.access_token.trim()||!Number.isFinite(token.expires_in)||token.expires_in<=0||token.expires_in>86400)stop('ADC_TOKEN_INVALID');
 return {access_token:token.access_token,expiry_date:now+token.expires_in*1000};
}
async function createADCBridge({credential,GoogleAuth,OAuth2Client,now=Date.now}){
 // Both metadata identity checks and Firestore use this exact ADC provider.
 // Never substitute the gcloud principal or persist tokens/refresh credentials.
 const initial=tokenCredentials(await credential.getAccessToken(),now());
 const client=new OAuth2Client({quotaProjectId:'homebasedb'});client.setCredentials(initial);
 client.refreshHandler=async()=>tokenCredentials(await credential.getAccessToken(),now());
 // Older grpc-js expects a plain record; newer google-auth returns Headers.
 // Adapt this private client instance only, preserving authorization/quota values.
 const getHeaders=client.getRequestHeaders.bind(client);
 client.getRequestHeaders=async(...args)=>{
  const headers=await getHeaders(...args);
  return typeof headers?.entries==='function'?Object.fromEntries(headers.entries()):headers;
 };
 const auth=new GoogleAuth({authClient:client,projectId:'homebasedb',scopes:['https://www.googleapis.com/auth/cloud-platform']});
 return {auth,client,initialToken:{access_token:initial.access_token}};
}
function argumentsFor(args){
 if(args.length!==4||args[0]!=='--prepared-dir'||args[2]!=='--output')stop('READ_ONLY_ARGUMENTS_REQUIRED');
 return{dir:fs.realpathSync(args[1]),out:path.resolve(args[3])};
}
function validateCurrent({row,farm,h,j,allocations,states,W,D}){
 const issues=[],same=(a,b)=>D.fingerprint(a)===D.fingerprint(b),check=(ok,code)=>{if(!ok)issues.push(code);};
 check(!!farm&&!!h&&!!j,'FARM_HEADER_OR_JOURNAL_MISSING');
 if(!farm||!h||!j)return{issues};
 check(h.ownerId===row.scopeHash&&h.profileId===row.actor.uid&&h.groupId===row.actor.groupId&&h.accountId===row.actor.accountId,'OWNER_IDENTITY_MISMATCH');
 check(h.schemaVersion===2&&h.instanceIdVersion===2&&h.status==='active'&&farm.weaponSchemaVersion===2&&farm.weaponMigrationState==='complete','ACTIVE_SCHEMA_MISMATCH');
 check(h.generation===row.generation&&farm.weaponGeneration===row.generation&&j.generation===row.generation,'GENERATION_MISMATCH');
 check(j.fingerprint===row.sourceFingerprint&&same(j.counts,row.expectedCounts)&&j.status==='active','ORIGINAL_MIGRATION_JOURNAL_MISMATCH');
 check(Number.isSafeInteger(h.revision)&&h.revision>=0&&farm.weaponInstanceRevision===h.revision,'CURRENT_REVISION_MISMATCH');
 try{W.assertProjection(farm,h);}catch{issues.push('CURRENT_FARM_HEADER_PROJECTION_MISMATCH');}
 check(!states.length&&!h.hasRefinementStates,'REFINEMENT_STATE_REQUIRES_SEPARATE_REVIEW');
 check(allocations.length<501,'ALLOCATION_QUERY_LIMIT_REACHED');
 const totals=Object.fromEntries(W.WEAPON_IDS.map(id=>[id,0])),byId=new Map(),sources=new Set();
 const originals=W.WEAPON_IDS.flatMap(id=>W.allocations(row.actor,h,'migration',id,row.expectedCounts[id],h.createdAt));
 const originalMap=new Map(originals.map(a=>[a.id,a]));
 check(j.instanceIdVersion===2&&j.completed===originals.length&&j.allocationCount===originals.length&&same(j.validatedCounts,row.expectedCounts),'ORIGINAL_JOURNAL_PROGRESS_MISMATCH');
 for(const a of allocations){
  const valid=a.id===a.documentId&&a.ownerId===row.scopeHash&&a.generation===row.generation&&a.schemaVersion===2&&W.WEAPON_IDS.includes(a.weaponId)&&Number.isSafeInteger(a.quantity)&&a.quantity>=1&&a.quantity<=1000&&Array.isArray(a.removed)&&new Set(a.removed).size===a.removed.length&&a.removed.every(n=>Number.isSafeInteger(n)&&n>=0&&n<a.quantity);
  check(valid,'INVALID_ALLOCATION');if(!valid)continue;
  check(!byId.has(a.id),'DUPLICATE_ALLOCATION');byId.set(a.id,a);totals[a.weaponId]+=a.quantity-a.removed.length;
  if(a.source==='migration'){
   const old=originalMap.get(a.id);check(!!old&&['id','ownerId','generation','weaponId','quantity','schemaVersion','createdAt','source'].every(k=>same(a[k],old[k])),'ORIGINAL_ALLOCATION_CHANGED');
  }else if(typeof a.source==='string'&&/^[a-f0-9]{64}$/.test(a.source))sources.add(a.source);
  else issues.push('UNKNOWN_ALLOCATION_SOURCE_REQUIRES_REVIEW');
 }
 check(originals.every(a=>byId.has(a.id)),'ORIGINAL_ALLOCATION_MISSING');
 check(same(totals,h.counts),'LIVE_ALLOCATION_COUNTS_MISMATCH');
 function equipped(id,weaponId,ranged){
  if(id===W.clubId(row.actor))return weaponId==='club'&&!ranged;
  if(id===null||id===undefined)return !weaponId&&ranged;
  try{const parsed=W.parseId(id),a=byId.get(parsed.allocation);return !!a&&a.weaponId===weaponId&&parsed.index<a.quantity&&!a.removed.includes(parsed.index)&&W.RANGED.has(a.weaponId)===ranged;}catch{return false;}
 }
 check(equipped(h.equippedMeleeInstanceId,h.equippedWeapon,false)&&equipped(h.equippedBowInstanceId,h.equippedBow,true),'CURRENT_EQUIPPED_INSTANCE_INVALID');
 return{issues:[...new Set(issues)],counts:totals,revision:h.revision,equippedWeapon:h.equippedWeapon,equippedBow:h.equippedBow,sourceChanged:W.signature(farm)!==row.sourceFingerprint,receiptSources:[...sources]};
}
async function inspectCurrentAssets({db,local,D,sourceDir}){
 const W=require(path.join(sourceDir,'game-admin/functions/weapon-repository.cjs'));
 const Collector=require(path.join(sourceDir,'scripts/review-legacy-farms-readonly.cjs'));
 const Inspector=require(path.join(sourceDir,'game-admin/functions/migrations/weapon-instances.cjs'));
 const Release=require(path.join(sourceDir,'game-admin/functions/refinement-release.cjs'));
 const design=local.design,first=design.batches.find(b=>b.batchNumber===1),second=design.batches.find(b=>b.batchNumber===2);
 const receipts=()=>db.runTransaction(async t=>{const docs=await t.getAll(db.doc('ops_weapon_migration_batch_runs/'+first.batchPlanHash),db.doc('ops_weapon_migration_batch_runs/'+second.batchPlanHash));return docs.map(s=>s.data()||null);},{readOnly:true});
 const before=await receipts();
 const nickRows=design.plan.farms.filter(r=>first.farms.some(b=>b.scopeHash===r.scopeHash)&&r.actor.groupId==='SJxQm2XqOt7pl366Igcg'&&r.actor.accountId==='Nick');
 if(nickRows.length!==1)stop('EXACT_FIRST_BATCH_NICK_REQUIRED');
 const row=nickRows[0];
 const nick=await db.runTransaction(async t=>{
  const farmKeys=[...W.WEAPON_IDS,'equippedWeapon','equippedBow','weaponSchemaVersion','weaponMigrationState','weaponGeneration','weaponInstanceRevision'];
  const paths=[row.farmPath,W.ownerPath(row.actor),'ops_refining_migrations/'+row.scopeHash,'users/'+row.actor.uid,'groups/'+row.actor.groupId];
  const mask=[...farmKeys.map(k=>'farm.'+k),'ownerId','profileId','groupId','accountId','role','members','schemaVersion','instanceIdVersion','status','generation','revision','counts','fingerprint','hasRefinementStates','completed','allocationCount','validatedCounts','equippedWeapon','equippedBow','equippedMeleeInstanceId','equippedBowInstanceId','createdAt'];
  const snaps=await t.getAll(...paths.map(p=>db.doc(p)),{fieldMask:mask});
  const [f,h,j,profile,group]=snaps.map(s=>s.data());
  const allocations=(await t.get(db.collection(W.ownerPath(row.actor)+'/allocations').select('id','ownerId','generation','schemaVersion','weaponId','quantity','removed','source','createdAt').limit(501))).docs.map(s=>({...s.data(),documentId:s.id}));
  const states=(await t.get(db.collection(W.ownerPath(row.actor)+'/states').select('instanceId').limit(1))).docs;
  const result=validateCurrent({row,farm:f?.farm,h,j,allocations,states,W,D});
  if(profile?.accountId!==row.actor.accountId||profile?.role==='removed'||!group?.members?.includes(row.actor.accountId))result.issues.push('CURRENT_MEMBERSHIP_CHANGED');
  if((result.receiptSources||[]).length>50)result.issues.push('RECEIPT_BUDGET_EXCEEDED');
  const receipts=[];
  for(const source of (result.receiptSources||[]).slice(0,50)){
   const doc=(await t.getAll(db.doc('ops_farm_transactions/'+source),{fieldMask:['uid','groupId','accountId','response.transactionId','response.action','createdAt']}))[0],r=doc.data();
   const matched=!!r&&r.uid===row.actor.uid&&r.groupId===row.actor.groupId&&r.accountId===row.actor.accountId&&r.response?.transactionId===source;
   receipts.push({source,exists:doc.exists,identityMatched:matched,action:r?.response?.action||null});
   if(!matched||r.response.action!=='buyWeapon')result.issues.push('ALLOCATION_RECEIPT_REQUIRES_REVIEW');
  }
  return{...result,issues:[...new Set(result.issues)],scopeHash:row.scopeHash,readTime:snaps[0].readTime?.toDate().toISOString()||null,receipts};
 },{readOnly:true});
 const rows=second.farms.map(b=>design.plan.farms.find(r=>r.scopeHash===b.scopeHash)).map(r=>({path:r.farmPath,counts:r.expectedCounts,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow}));
 const current=await Collector.collect({db,rows,expectedRelease:design.plan.requiredRelease,expectedScope:design.plan.originalFarmExcluded,M:{W,D,Release,Inspector}});
 // Changed legacy equipment is evidence for a NEW plan, never permission to use the old plan.
 const secondBatch=current.results.map(r=>({...r,issues:r.issues.filter(i=>i!=='WEAPONS_OR_EQUIPMENT_CHANGED_SINCE_INVENTORY')}));
 const issues=[...nick.issues.map(code=>'NICK:'+code),...secondBatch.flatMap((r,i)=>r.issues.map(code=>'SECOND_'+(i+1)+':'+code))];
 if(!current.summary.complete||!current.summary.finalReleaseVerified)issues.push('SECOND_BATCH_READ_INCOMPLETE_OR_RELEASE_CHANGED');
 const after=await receipts();
 if(D.fingerprint(before)!==D.fingerprint(after)||after[0]?.status!=='complete'||after[0]?.mode!=='migrate'||after[0]?.planHash!==design.planHash||after[0]?.batchPlanHash!==first.batchPlanHash)issues.push('FIRST_BATCH_RECEIPT_MISSING_OR_CHANGED');
 if(before[1]||after[1])issues.push('SECOND_BATCH_ALREADY_ATTEMPTED_POSTCHECK_REQUIRED');
 return{nick,secondBatch,issues,previousReceiptHash:D.fingerprint(after[0]),originalSecondBatchReview:current.summary};
}

async function main(args=process.argv.slice(2)){
 process.umask(0o077);const {dir,out}=argumentsFor(args);
 if(out===dir||out.startsWith(dir+path.sep))stop('NEW_OUTPUT_OUTSIDE_PREPARED_REQUIRED');
 for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 if(fs.existsSync(out)&&fs.readdirSync(out).length)stop('NEW_EMPTY_OUTPUT_REQUIRED');
 const spec=JSON.parse(fs.readFileSync(path.join(dir,'operation.private.json')));
 // Verify every original runtime file before executing any of it.
 if(spec.mode!=='SECOND_BATCH_WRITE_READY'||spec.project!=='homebasedb'||spec.database!=='(default)'||Object.keys(spec.sourceSha256||{}).length!==15)stop('EXACT_SECOND_BATCH_PREPARED_REQUIRED');
 const sha=data=>crypto.createHash('sha256').update(data).digest('hex');
 const canonical=value=>Array.isArray(value)?value.map(canonical):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(k=>[k,canonical(value[k])])):value;
 if(sha(JSON.stringify(canonical(spec.sourceSha256)))!=='a77eecce7698e9158da580243cf011b0406e80482a9997d7e2bcc47e6702b4da')stop('FIXED_ORIGINAL_SOURCE_MANIFEST_REQUIRED');
 for(const[name,digest]of Object.entries(spec.sourceSha256)){
  if(!/^(scripts|game-admin)\//.test(name)||name.split('/').includes('..')||sha(fs.readFileSync(path.join(dir,'source',name)))!==digest)stop('PREPARED_SOURCE_CHANGED');
 }
 const Entry=require(path.join(dir,'source/scripts/run-second-batch-entry.cjs'));Entry.assertCloudEnvironment();
 const loaded=Entry.load(dir),local=loaded.local;
 fs.mkdirSync(out,{recursive:true,mode:0o700});
 const save=(name,value)=>fs.writeFileSync(path.join(out,name),JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});
 const sdk=require(spec.sdkLoader),{initializeApp,deleteApp,applicationDefault}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
 const authRequire=require('node:module').createRequire(sdk.resolve('firebase-admin/app')),{GoogleAuth,OAuth2Client}=authRequire('google-auth-library');
 const Live=require(path.join(dir,'source/scripts/lib/first-batch-live-review.cjs')),D=require(path.join(dir,'source/game-admin/functions/domain.cjs'));
 process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const credential=applicationDefault(),app=initializeApp({projectId:'homebasedb',credential});
 try{
  const bridge=await createADCBridge({credential,GoogleAuth,OAuth2Client});
  const live=await Live.inspect({adcToken:bridge.initialToken.access_token,gcloudToken:Live.gcloudToken(),local});
  const db=getFirestore(app);db.settings({auth:bridge.auth});
  if(db.projectId!=='homebasedb'||db.databaseId!=='(default)')stop('EXACT_DATABASE_REQUIRED');
  save('live-metadata.private.json',live);
  const facts=await Entry.inspectData({db,local});save('current-data-review.private.json',facts);
  const assets=await inspectCurrentAssets({db,local,D,sourceDir:path.join(dir,'source')});save('current-weapon-assets.private.json',assets);
  const review=Entry.buildReview({spec,local,live,facts});Entry.load(dir);
  const authEntry=authRequire.resolve('google-auth-library');
  const binding={mode:'SECOND_BATCH_ADC_BRIDGE_READ_ONLY',originalOperationHash:D.fingerprint(spec),originalLocalBindingHash:spec.localBindingHash,bridgeSourceSha256:sha(fs.readFileSync(__filename)),authEntrySha256:sha(fs.readFileSync(authEntry)),runtimeHash:live.runtimeHash,adcPrincipalSha256:live.adcPrincipalSha256,gcloudPrincipalSha256:live.gcloudPrincipalSha256};
  const issues=(facts.data.results||[]).flatMap((r,i)=>r.issues?.length?[{farmNumber:i+1,groupId:r.actor?.groupId,accountId:r.actor?.accountId,issues:r.issues,sourceChanged:r.sourceChanged}]:[]);
  binding.currentAssetsHash=D.fingerprint(assets);
  const report={status:assets.issues.length?'CURRENT_WEAPON_ASSETS_REVIEW_REQUIRED':'CURRENT_WEAPON_STRUCTURE_CHECKS_PASSED_NOT_AUTHORIZED',readOnlyBindingHash:D.fingerprint(binding),planHash:local.design.planHash,batchPlanHash:local.localBinding.batchPlanHash,nick:assets.nick,secondBatch:assets.secondBatch,issues:assets.issues,previousBatchReceiptVerified:facts.previousBatchReceiptVerified,oldMigrationPostcheckPassed:facts.firstPostcheck.complete,actualAdcPrincipalIndependentlyVerified:true,productionWrites:false,migrationExecuted:false,featureActivation:false,usableForMigrationApproval:false,fullTransactionHistoryReconciled:false,limitations:['current weapon structure and referenced purchase receipts only; not complete financial or sale-history reconciliation','selected fields only; not a fresh full-farm backup','old plan and snapshots remain expired; no approval or admission change'],output:out};
  save('read-only-binding.private.json',binding);save('summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }catch(e){save('failure.json',{status:'READ_ONLY_REVIEW_STOPPED',code:e.safeCode||String(e.code||'SDK_OR_NETWORK_ERROR'),errorType:e.name||'Error',productionWrites:false,migrationExecuted:false,usableForMigrationApproval:false});throw e;}
 finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('唯讀檢查停止：'+(e.safeCode||String(e.code||'SDK_OR_NETWORK_ERROR'))+'；保留證據，未執行移轉。');process.exitCode=1;});
module.exports={createADCBridge,tokenCredentials,argumentsFor,validateCurrent,inspectCurrentAssets,main};
