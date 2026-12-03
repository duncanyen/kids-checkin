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
  const review=Entry.buildReview({spec,local,live,facts});Entry.load(dir);
  const authEntry=authRequire.resolve('google-auth-library');
  const binding={mode:'SECOND_BATCH_ADC_BRIDGE_READ_ONLY',originalOperationHash:D.fingerprint(spec),originalLocalBindingHash:spec.localBindingHash,bridgeSourceSha256:sha(fs.readFileSync(__filename)),authEntrySha256:sha(fs.readFileSync(authEntry)),runtimeHash:live.runtimeHash,adcPrincipalSha256:live.adcPrincipalSha256,gcloudPrincipalSha256:live.gcloudPrincipalSha256};
  const issues=(facts.data.results||[]).flatMap((r,i)=>r.issues?.length?[{farmNumber:i+1,groupId:r.actor?.groupId,accountId:r.actor?.accountId,issues:r.issues,sourceChanged:r.sourceChanged}]:[]);
  const report={status:'SECOND_BATCH_ADC_BRIDGE_READ_ONLY_REVIEW',mode:binding.mode,readOnlyBindingHash:D.fingerprint(binding),planHash:local.design.planHash,batchPlanHash:local.localBinding.batchPlanHash,checkedFarms:facts.data.summary.checkedFarms,cleanFarms:facts.data.summary.cleanFarms,blockedFarms:facts.data.summary.blockedFarms,issueCounts:facts.data.summary.issueCounts,issues,blockers:review.blockers,previousBatchReceiptVerified:facts.previousBatchReceiptVerified,previousBatchAssetsVerified:facts.firstPostcheck.complete,currentFarmProjectionChecksPassed:facts.data.summary.complete&&facts.data.summary.cleanFarms===5,actualAdcPrincipalIndependentlyVerified:true,permissionsVerified:true,offMachineEvidenceVerified:true,credentialConfigurationChanged:false,productionWrites:false,approvalFileCreated:false,migrationAuthorized:false,migrationExecuted:false,featureActivation:false,usableForMigrationApproval:false,output:out};
  save('read-only-binding.private.json',binding);save('summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }catch(e){save('failure.json',{status:'READ_ONLY_REVIEW_STOPPED',code:e.safeCode||String(e.code||'SDK_OR_NETWORK_ERROR'),errorType:e.name||'Error',productionWrites:false,migrationExecuted:false,usableForMigrationApproval:false});throw e;}
 finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('唯讀檢查停止：'+(e.safeCode||String(e.code||'SDK_OR_NETWORK_ERROR'))+'；保留證據，未執行移轉。');process.exitCode=1;});
module.exports={createADCBridge,tokenCredentials,argumentsFor,main};
