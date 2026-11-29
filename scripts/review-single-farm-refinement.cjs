#!/usr/bin/env node
/** One migrated farm, read-only readiness review. Never publishes settings or changes runtime gates. */
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),crypto=require('node:crypto');
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const SCOPE='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e';
const PIN={runner:'ed9bdd071469eb6a038d9d391d64497570620e39a8a7b8e9d8fc04f83f8222cc',guard:'aefce9d676c0319e5880be0254be837ba84298fa7633aebc539f33b8002970c6'};
const FLAGS=['instances','refinement','combat','reset','stoneSources'];
function releaseState(raw,D){
 if(!raw)return{revision:0,version:null,flags:Object.fromEntries(FLAGS.map(k=>[k,false])),allowlist:[]};
 if(raw.schemaVersion!==1||!Number.isSafeInteger(raw.revision)||raw.revision<1||typeof raw.version!=='string'||!raw.version||!raw.flags||Object.keys(raw.flags).sort().join(',')!==FLAGS.slice().sort().join(',')||FLAGS.some(k=>typeof raw.flags[k]!=='boolean')||!Array.isArray(raw.allowlist)||raw.allowlist.length>100)throw Error('RELEASE_POINTER_INVALID');
 const seen=new Set();for(const a of raw.allowlist){if(Object.keys(a).sort().join(',')!=='accountId,groupId,uid')throw Error('RELEASE_SCOPE_INVALID');for(const s of Object.values(a))D.id(s);const k=JSON.stringify([a.uid,a.groupId,a.accountId]);if(seen.has(k))throw Error('RELEASE_SCOPE_DUPLICATE');seen.add(k);}
 const allowlist=raw.allowlist.map(a=>({uid:a.uid,groupId:a.groupId,accountId:a.accountId})).sort((a,b)=>JSON.stringify([a.uid,a.groupId,a.accountId]).localeCompare(JSON.stringify([b.uid,b.groupId,b.accountId])));
 const config={schemaVersion:1,flags:raw.flags,allowlist};
 if(D.fingerprint(config)!==raw.contentHash)throw Error('RELEASE_CONTENT_HASH_MISMATCH');
 if((raw.flags.refinement||raw.flags.reset)&&(!raw.flags.instances||!raw.flags.combat)||raw.flags.stoneSources&&!raw.flags.instances)throw Error('RELEASE_DEPENDENCY_INVALID');
 if(Object.values(raw.flags).some(Boolean)&&!allowlist.length)throw Error('OPEN_RELEASE_WITHOUT_SCOPE');
 return{revision:raw.revision,version:raw.version,flags:raw.flags,allowlist};
}
function assess({actor,farm,owner,profile,group,battle,pointer,version,release,D,W,Core,stamp,expectedScope=SCOPE}){
 const gaps=[];W.assertOwner(actor,owner);W.assertProjection(farm,owner);
 if(W.scope(actor)!==expectedScope||profile?.accountId!==actor.accountId||profile?.role==='removed'||!group?.members?.includes(actor.accountId))throw Error('CURRENT_MEMBERSHIP_MISMATCH');
 if(!W.isV2(farm)||owner.status!=='active'||farm.weaponGeneration!==owner.generation||farm.weaponMigrationState==='staging')throw Error('FARM_NOT_ACTIVE_V2');
 if(battle&&!battle.result)gaps.push('ACTIVE_BATTLE_MUST_FINISH_BEFORE_OPENING');
 if(owner.hasRefinementStates)gaps.push('EXISTING_REFINEMENT_STATES_REQUIRE_SEPARATE_REVIEW');
 const current=releaseState(release,D);if(Object.values(current.flags).some(Boolean))gaps.push('EXISTING_RELEASE_NOT_CLOSED_REQUIRES_REVIEW');
 let config=null;if(!pointer)gaps.push('REFINEMENT_CONFIG_NOT_PUBLISHED');else{
  try{config=Core.validateConfig(version);if(pointer.schemaVersion!==1||!Number.isSafeInteger(pointer.revision)||pointer.revision<1||pointer.activeVersion!==config.version||version.contentHash!==D.fingerprint(config)||config.effectiveAt>stamp)throw Error();}catch{config=null;gaps.push('REFINEMENT_CONFIG_INVALID_OR_NOT_EFFECTIVE');}
 }
 const coins=D.integer(farm.coins,0,Number.MAX_SAFE_INTEGER),stones=D.integer(farm.refinementStones??0,0,Number.MAX_SAFE_INTEGER),first=config?.levels[0];
 if(first?.enabled===false||first?.successRateBp===0&&!first?.pity.enabled)gaps.push('FIRST_LEVEL_NOT_AVAILABLE');
 if(first&&coins<first.coins)gaps.push('COINS_INSUFFICIENT_NO_AUTOMATIC_GRANT');
 if(first&&stones<first.stones)gaps.push('STONES_INSUFFICIENT_SOURCE_REVIEW_REQUIRED');
 const proposed={schemaVersion:1,flags:{instances:true,refinement:true,combat:true,reset:false,stoneSources:false},allowlist:[actor]};
 return{gaps,current,config,coins,stones,first,proposed};
}
async function runtimeMetadata(){
 const auth=cp.spawnSync('gcloud',['auth','print-access-token','--quiet'],{encoding:'utf8'});if(auth.status||!auth.stdout.trim())throw Error('EXISTING_GCLOUD_AUTH_REQUIRED');
 const token=auth.stdout.trim(),rows=[];
 for(const region of ['asia-east1','asia-southeast1'])for(const name of ['gameOpsFarmTransaction','gameOpsAdmin']){
  const r=await fetch(`https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/${region}/functions/${name}`,{redirect:'error',headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'},signal:AbortSignal.timeout(30000)});
  if(!r.ok)throw Error('FUNCTION_METADATA_HTTP_'+r.status);const f=await r.json(),vars=f.serviceConfig?.environmentVariables||{},gate=vars.NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED;
  rows.push({region,function:name,state:f.state,releaseControlEnabled:gate===undefined?false:gate==='true'?true:gate==='false'?false:null,statisticsEnabled:vars.NEXUS_REFINEMENT_STATISTICS_ENABLED==='true',revision:f.serviceConfig?.revision||null});
 }return rows;
}
async function main(args=process.argv.slice(2)){
 if(args.length!==4||args[0]!=='--prepared-dir'||args[2]!=='--output')throw Error('ONLY_PREPARED_DIR_AND_NEW_LOCAL_OUTPUT_SUPPORTED');
 const dir=fs.realpathSync(args[1]),requested=path.resolve(args[3]),out=path.join(fs.realpathSync(path.dirname(requested)),path.basename(requested));
 for(let parent=out;;parent=path.dirname(parent)){if(fs.existsSync(path.join(parent,'.git')))throw Error('PRIVATE_REVIEW_OUTSIDE_GIT_REQUIRED');if(parent===path.dirname(parent))break;}
 for(const [file,key]of [['run-single-farm-migration.cjs','runner'],['lib/single-farm-migration-guard.cjs','guard']])if(sha(fs.readFileSync(path.join(dir,file)))!==PIN[key])throw Error('ORIGINAL_PREPARED_TOOL_CHANGED');
 const runner=require(path.join(dir,'run-single-farm-migration.cjs')),G=require(path.join(dir,'lib/single-farm-migration-guard.cjs')),v=runner.bindings(dir,'postcheck'),{D,W}=G.modules(v.core),Core=require(path.join(v.core,'game-admin/functions/refinement-core.cjs'));
 const functions=await runtimeMetadata();process.umask(0o077);fs.mkdirSync(out,{mode:0o700});
 const sdk=require(path.join(v.core,'scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
 process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:'homebasedb'});
 try{
  const db=G.protectDatabase(getFirestore(app),{core:v.core,plan:v.plan,writeAllowed:false});
  const result=await db.runTransaction(async t=>{
   const get=async p=>(await t.get(db.doc(p))).data();
   const [farmDoc,owner,profile,group,battle,pointer,release]=await Promise.all([get(W.farmPath(v.actor)),get(W.ownerPath(v.actor)),get('users/'+v.actor.uid),get('groups/'+v.actor.groupId),get('ops_farm_active/'+D.hash(v.actor.uid+':'+v.actor.groupId)),get('ops_game_config/refining'),get('ops_refinement_release/current')]);
   let version=null;if(pointer){D.id(pointer.activeVersion);version=await get('ops_refinement_versions/'+pointer.activeVersion);}
   return assess({actor:v.actor,farm:farmDoc?.farm,owner,profile,group,battle,pointer,version,release,D,W,Core,stamp:Date.now()});
  },{readOnly:true});
  const job=require(path.join(v.core,'scripts/lib/weapon-migration-job.cjs')).createJob({db,plan:v.plan,project:'homebasedb',now:()=>v.plan.createdAt});const checked=await job.run({operation:'verify',batchSize:2,maxBatches:1});
  if(!checked.complete)throw Error('MIGRATED_ASSET_VERIFICATION_FAILED');
  const gaps=[...result.gaps];if(functions.some(f=>f.state!=='ACTIVE'))gaps.push('FUNCTION_NOT_ACTIVE');if(functions.some(f=>f.releaseControlEnabled!==true))gaps.push('RUNTIME_RELEASE_GATE_CLOSED_OR_UNKNOWN_SEPARATE_CHANGE_REQUIRED');if(functions.some(f=>f.statisticsEnabled))gaps.push('STATISTICS_STATUS_REVIEW_REQUIRED');
  // Deliberately not a valid preview/publish request: no requestId, reason, confirm or confirmationHash.
  fs.writeFileSync(path.join(out,'proposal.private.json'),JSON.stringify({config:result.proposed,expectedRevision:result.current.revision,previousVersion:result.current.version,configVersion:result.config?.version||null,configHash:result.config?D.fingerprint(result.config):null,proposalHash:D.fingerprint(result.proposed),publicationAuthorized:false},null,2),{flag:'wx',mode:0o600});
  const report={status:'WHITELIST_REVIEW_ONLY_NOT_AUTHORIZED',scopeHash:SCOPE,planHash:G.EXPECTED.planHash,snapshotSha256:G.EXPECTED.snapshotSha256,generation:v.row.generation,checkedAt:new Date().toISOString(),migrationVerified:true,functions,currentRelease:{revision:result.current.revision,version:result.current.version,flags:result.current.flags,allowlistCount:result.current.allowlist.length},configVersion:result.config?.version||null,firstLevel:result.first||null,resources:{coins:result.coins,stones:result.stones},proposedFlags:result.proposed.flags,proposedFarmCount:1,proposalHash:D.fingerprint(result.proposed),gaps,productionWrites:false,featureActivation:false,deploymentExecuted:false,playerFrontendRechecked:false,permissionGrantChanged:false,actualAdcPrincipalIndependentlyVerified:false,releaseApproval:false,remainingManualGates:['current production-config review','material source and spending consent','refined combat and pause plan','explicit approval of each runtime/config publication'],output:out};
  fs.writeFileSync(path.join(out,'summary.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx',mode:0o600});console.log(JSON.stringify(report,null,2));return report;
 }finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('Read-only review stopped:',e.code||'',e.message);process.exitCode=1;});
module.exports={releaseState,assess,main,SCOPE,PIN};
