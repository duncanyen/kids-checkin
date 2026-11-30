#!/usr/bin/env node
/** Read-only review: never calls previewRefinement (which writes a quote), publishes, charges or creates a battle. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),cp=require('node:child_process');
const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
const SCOPE='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e';
const RELEASE='release-26daa89864a1f3e81ad5c9cf2189342f3151206442399475bd949c922acd2395';
const VERSION='ops-28cb6746cd3db8c3a5c422d1cf07bdb3696bfe1358fda9df47f54d7b12857af3';
const STONE_FLAGS={instances:true,refinement:false,combat:false,reset:false,stoneSources:true};
const OPEN_FLAGS={...STONE_FLAGS,refinement:true,combat:true};
const PINS={runner:'ed9bdd071469eb6a038d9d391d64497570620e39a8a7b8e9d8fc04f83f8222cc',guard:'aefce9d676c0319e5880be0254be837ba84298fa7633aebc539f33b8002970c6'};
const configHashes={refining:'aa2e17683d64e812fd80255ba7cfdcb85db797457eb556225ad7aa18441286b9',reset:'2f7547492fdb45c0660900d98ddd74685d7c6712419d6acd51f0e89e678f1301',stones:'293e1c2a16d0297ffd988eb8d99bfcdbed4eccb77fd321ff896ea78459412e8a'};
const MODEL_COMMIT="19002b89d2a5bfe6874ffc8b3a95f62253a9b837",MODEL_PINS={"game-admin/functions/domain.cjs":{"sha256":"650e72f6ea0676a82107ed0ed768accb149041a03ec11652d502e1c324d5e5cc","destination":"game-admin/functions/domain.cjs"},"game-admin/functions/weapon-repository.cjs":{"sha256":"43e6e37c3405c2d51f065eb669c82f7964f10fed589846729f7f02452ecf3518","destination":"game-admin/functions/weapon-repository.cjs"},"game-admin/functions/refinement-core.cjs":{"sha256":"b046b238e63e6c9c5d33d7e3069ab394cba37d7b5f4f438866ae880360196185","destination":"game-admin/functions/refinement-core.cjs"},"game-admin/functions/combat-balance.cjs":{"sha256":"918b893f4a9e9205a9c26253e215719275cb0fed8a73554f9b15ab13c52ea3b3","destination":"game-admin/functions/combat-balance.cjs"},"game-admin/functions/weapon-abilities.cjs":{"sha256":"b883350c807eac04fb90662fbea3e385071830e2c6093b3a26b90fe703dceb81","destination":"game-admin/functions/weapon-abilities.cjs"},"game-admin/functions/refinement-release.cjs":{"sha256":"c59d57c21da0fa7de728d27d5e75b47f2a977f9e9898e11322dae472b5683d32","destination":"game-admin/functions/refinement-release.cjs"},"game-admin/functions/refinement-reset-config.cjs":{"sha256":"d766ae899559734ccd4f4b397760f3395ff1803fc2a1bd3ccf323721dd0f1eaa","destination":"game-admin/functions/refinement-reset-config.cjs"},"game-admin/functions/refinement-stone-rewards.cjs":{"sha256":"e3efcee4ff45442ba90513ca44485e87a4392fda4a45ef202b80f1073d1ba495","destination":"game-admin/functions/refinement-stone-rewards.cjs"},"game-admin/functions/chests.cjs":{"sha256":"13f162399755e3377a8befb6b92da1174aa52eac1de911f0b3a82e41cff0076c","destination":"game-admin/functions/chests.cjs"},"game-admin/functions/transaction-reads.cjs":{"sha256":"208318a95d4cc8f365ad07109ca3c3619196a0f599f39691eda8637f34b74a61","destination":"game-admin/functions/transaction-reads.cjs"},"js/farm/combat-damage.js":{"sha256":"b21bdf699cf7c999123edb764430c48ffae750a17f41bfee534631176bea6a8c","destination":"game-admin/functions/game/combat-damage.js"},"js/farm/combat-rules.js":{"sha256":"33a4b0df6dcf06c65139806d9d5de0815faaf998851db189dcc3f1cead0d879a","destination":"game-admin/functions/game/combat-rules.js"}},PUBLIC_PINS={"js/farm/weapon-refinement-ui.js":"c76b9c2c2f12631004625564b14ba87fd9c07f0019213c25add39dae28621212","js/farm/refinement-client.js":"e19d1a0f62203badfe99de6205005e0b415fe416515567d55402f3ce5e6d256d","js/farm/backend-client.js":"0dceba3e52de80171b77772dfab8ddbd7df8a1922b54d8df90de24e146332213","js/farm/verified-combat.js":"d48d9bf24ecf4b444cf36319ef8edc5d22237485fcc00c6455eaa246549c46d2","js/farm/safety-runtime.js":"35ff14130d0a6ce4c0dd5297eadc21390067bafc0905ce6d36e8b8e99e4a20cb","js/farm/safe-update.js":"9510e9484e8dc594cb6207b00688bb37c5ae3dceedaa62fefc132e46b6bd10af","js/farm/transaction-journal.js":"0525e213a7ed61b4fcb5c94ce75199b7c209c62fa141353074e80c5d24f59d87","js/farm/tab-coordinator.js":"d9baec44ad32c7857482ff1bd13cacd3415947b5aa6f4f81c62b1fd93d570303","js/farm/WarehouseScene.js":"3f1ea14c510fe4e238ee2a94edaf968e06711ecaf13917745394f57646b1feef"};
async function downloadModel(directory,fetcher=fetch){
 for(const [rel,pin]of Object.entries(MODEL_PINS)){
  const r=await fetcher('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+MODEL_COMMIT+'/'+rel,{redirect:'error',signal:AbortSignal.timeout(45000)});if(!r.ok)throw Error('MODEL_DOWNLOAD_HTTP_'+r.status);const data=Buffer.from(await r.arrayBuffer());if(hash(data)!==pin.sha256)throw Error('PINNED_MODEL_HASH_MISMATCH');const dest=path.join(directory,pin.destination);fs.mkdirSync(path.dirname(dest),{recursive:true,mode:0o700});fs.writeFileSync(dest,data,{flag:'wx',mode:0o600});
 }
 fs.writeFileSync(path.join(directory,'game-admin/functions/game/package.json'),JSON.stringify({type:'module'}),{flag:'wx',mode:0o600});
}
function modules(core){const f=n=>require(path.join(core,'game-admin/functions',n+'.cjs'));return{D:f('domain'),W:f('weapon-repository'),Core:f('refinement-core'),Balance:f('combat-balance'),Abilities:f('weapon-abilities'),Release:f('refinement-release'),Reset:f('refinement-reset-config'),Stone:f('refinement-stone-rewards')};}
function reader(db,actor,W,D){
 const base=new Set([W.farmPath(actor),W.ownerPath(actor),'users/'+actor.uid,'groups/'+actor.groupId,'ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId),'ops_identity_state/global','ops_refinement_release/current','ops_game_config/combat','ops_game_config/refining','ops_game_config/refinement-reset','ops_game_config/refinement-stones']);const seen=new Set();let requests=0;
 const doc=p=>{if(!base.has(p))throw Error('READ_OUTSIDE_EXACT_SCOPE');return db.doc(p);};
 return{doc,allow:p=>base.add(p),counts:()=>({distinctDocuments:seen.size,transactionReadCalls:requests}),run:fn=>db.runTransaction(async raw=>{
  const t={get:async ref=>{if(!base.has(ref.path))throw Error('READ_OUTSIDE_EXACT_SCOPE');seen.add(ref.path);requests++;return raw.get(ref);},set:()=>{throw Error('READ_ONLY');},create:()=>{throw Error('READ_ONLY');},update:()=>{throw Error('READ_ONLY');},delete:()=>{throw Error('READ_ONLY');}};
  return fn(t);
 },{readOnly:true})};
}
async function collect({db,actor,M,stamp=Date.now(),expectedScope=SCOPE,expectedRelease=RELEASE,expectedVersion=VERSION,expectedConfigHashes=configHashes,damageModel}){
 const {D,W,Core,Balance,Abilities,Release,Reset,Stone}=M;
 if(W.scope(actor)!==expectedScope)throw Error('ONLY_ORIGINAL_TEST_FARM_ALLOWED');
 const ro=reader(db,actor,W,D),gaps=[];
 const result=await ro.run(async t=>{
  const get=async p=>(await t.get(ro.doc(p))).data();
  const [farmDoc,owner,profile,group,battle,ready,releaseRaw,combat]=await Promise.all([W.farmPath(actor),W.ownerPath(actor),'users/'+actor.uid,'groups/'+actor.groupId,'ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId),'ops_identity_state/global','ops_refinement_release/current','ops_game_config/combat'].map(get));
  const farm=farmDoc?.farm;W.assertOwner(actor,owner);W.assertProjection(farm,owner);
  if(profile?.accountId!==actor.accountId||profile?.role==='removed'||!group?.members?.includes(actor.accountId))throw Error('MEMBERSHIP_MISMATCH');
  if(!W.isV2(farm)||owner.status!=='active'||farm.weaponGeneration!==owner.generation||farm.weaponMigrationState==='staging')throw Error('ACTIVE_V2_REQUIRED');
  if(ready?.ready!==true||ready?.farmReady!==true)gaps.push('TRUSTED_BACKEND_NOT_READY');
  if(battle&&!battle.result)gaps.push('ACTIVE_BATTLE_MUST_FINISH');
  const control=Release.createReleaseControl({db:ro});const release=await control.current(t);
  if(release.version!==expectedRelease||release.revision!==1||D.fingerprint(release.config.flags)!==D.fingerprint(STONE_FLAGS)||release.config.allowlist.length!==1||W.scope(release.config.allowlist[0])!==expectedScope)throw Error('CURRENT_STONE_ONLY_RELEASE_CHANGED');
  const channelSpecs={refining:{pointer:'ops_game_config/refining',prefix:'ops_refinement_versions/',validate:Core.validateConfig},reset:{pointer:Reset.pointerPath,prefix:'ops_refinement_reset_versions/',validate:Reset.validate},stones:{pointer:Stone.POINTER,prefix:'ops_refinement_stone_versions/',validate:Stone.validate}},channels={},configs={};
  for(const [key,s]of Object.entries(channelSpecs)){
   const p=await get(s.pointer);if(p?.schemaVersion!==1||p.revision!==1||p.activeVersion!==expectedVersion)throw Error('PUBLISHED_POINTER_CHANGED:'+key);
   ro.allow(s.prefix+expectedVersion);const raw=await get(s.prefix+expectedVersion),config=s.validate(raw);
   if(config.effectiveAt>stamp||config.version!==expectedVersion||D.fingerprint(config)!==raw.contentHash||raw.contentHash!==expectedConfigHashes[key])throw Error('PUBLISHED_CONTENT_CHANGED:'+key);
   channels[key]={version:expectedVersion,revision:p.revision,contentHash:raw.contentHash};configs[key]=config;
  }
  const balance=await Balance.merge(combat),repo=W.createWeaponRepository({db:ro});
  for(const id of [owner.equippedMeleeInstanceId,owner.equippedBowInstanceId].filter(Boolean)){
   if(id!==W.clubId(actor))ro.allow(W.ownerPath(actor)+'/allocations/'+W.parseId(id).allocation);
   ro.allow(W.statePath(actor,id));
  }
  const abilities=await Abilities.equippedAbilities({db:ro,t,actor,farm,balance}),weapons=[];
  for(const [slot,id]of [['melee',owner.equippedMeleeInstanceId],['ranged',owner.equippedBowInstanceId]]){
   if(!id){gaps.push('MISSING_EQUIPPED_SLOT:'+slot);continue;}
   const item=await repo.get(t,actor,farm,id,owner),raw=await get(W.statePath(actor,id));
   if(raw&&!owner.hasRefinementStates)throw Error('STATE_SUMMARY_INCONSISTENT');
   const state=raw?Core.validateState(raw,item,owner.generation):Core.initialState(item,owner.generation);
   if(state.refineLevel!==0){gaps.push('WEAPON_NOT_PLUS_ZERO:'+slot);continue;}
   const base=Core.baseSnapshot(balance.weapons[item.weaponId],balance.revision),view=Core.preview(state,configs.refining,base),eligibility=Core.eligibility(view,{coins:farm.coins,stones:farm.refinementStones??0});
   if(!eligibility.eligible)gaps.push(...eligibility.reasons.map(x=>slot+':'+x));
   const hypothetical=structuredClone(abilities);Object.assign(hypothetical.slots[slot],{refineLevel:1,refineBonus:view.bonus,stats:view.nextStats,criticalRatePercent:view.nextStats.criticalRateBp/100,chainCriticalRatePercent:view.nextStats.chainCriticalRateBp/100,refineStatsVersion:expectedVersion});
   const monsters=Object.keys(balance.monsters).map(kind=>{
    const before=damageModel.makeCombatSnapshot(farm,kind,'read-only-review',balance),after=Abilities.applyAbilities(before,hypothetical);
    return{monster:kind,compatible:before.baseDamage[slot]>0,beforeAttack:before.baseDamage[slot],afterAttack:after.baseDamage[slot],beforeCriticalRate:before.criticalRate[slot],afterCriticalRate:after.criticalRate[slot],afterChainCriticalRate:after.chainCriticalRate[slot],hpUnchanged:before.maxHealth===after.maxHealth,damageVersion:after.damageVersion};
   });
   weapons.push({instanceId:id,weaponId:item.weaponId,slot,view,eligibility,criticalMultiplier:1.5,damageSpread:10,nextCriticalAfterCriticalPercent:(1-(1-view.nextStats.criticalRateBp/10000)*(1-view.nextStats.chainCriticalRateBp/10000))*100,allowedMonsters:abilities.slots[slot].allowedMonsters,monsters});
  }
  const config={schemaVersion:1,flags:OPEN_FLAGS,allowlist:[actor]};
  return{channels,combatRevision:balance.revision,combatConfigHash:D.fingerprint(balance),currentRelease:{version:release.version,revision:release.revision,flags:release.config.flags,allowlistCount:1},ownerRevision:owner.revision,generation:owner.generation,resources:{coins:farm.coins,stones:farm.refinementStones??0},weapons,proposal:{config,expectedRevision:release.revision,previousVersion:release.version,proposalHash:D.fingerprint(config),publicationAuthorized:false}};
 });
 return{...result,gaps:[...new Set(gaps)],readCounts:ro.counts(),projectionOnly:true,quoteKind:'OFFLINE_PREVIEW_NOT_SERVER_QUOTE',quoteCreated:false,charges:false,productionWrites:false,featureActivation:false,releaseApproval:false};
}
async function main(args=process.argv.slice(2)){
 if(args.length!==6||args[0]!=='--prepared-dir'||args[2]!=='--runtime-dir'||args[4]!=='--output')throw Error('READ_ONLY_ARGUMENTS_ONLY');
 if(process.env.FIRESTORE_EMULATOR_HOST||process.env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_REVIEW_REJECTS_EMULATOR_ENV');
 process.umask(0o077);const prepared=fs.realpathSync(args[1]),runtime=fs.realpathSync(args[3]),out=path.resolve(args[5]);
 for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 if(fs.existsSync(out))throw Error('NEW_OUTPUT_DIRECTORY_REQUIRED');
 for(const [file,key]of [['run-single-farm-migration.cjs','runner'],['lib/single-farm-migration-guard.cjs','guard']])if(hash(fs.readFileSync(path.join(prepared,file)))!==PINS[key])throw Error('ORIGINAL_BINDING_CHANGED');
 const baseline=JSON.parse(fs.readFileSync(path.join(runtime,'plan.private.json'))),post=JSON.parse(fs.readFileSync(path.join(runtime,'postcheck-summary.json')));
 // Once the stone allowlist has been published, the old closed-allowlist postcheck must NOT be rerun.
 const expectedTargets=['asia-east1','asia-southeast1'].flatMap(r=>['gameOpsFarmTransaction','gameOpsDailyChallenges','gameOpsRedeem','gameOpsAdmin'].map(n=>r+'/'+n)).sort();
 if(JSON.stringify(baseline.targets?.map(x=>x.region+'/'+x.function).sort())!==JSON.stringify(expectedTargets))throw Error('RUNTIME_TARGET_SET_MISMATCH');
 if(post.status!=='RUNTIME_GATE_ENABLED_WHITELIST_CLOSED_VERIFIED'||post.planHash!=='c60e264d4de67943ba4941e3a8f1ad37869416e60af73edc607186b3ad6e442b')throw Error('ORIGINAL_RUNTIME_POSTCHECK_REQUIRED');
 const bound=require(path.join(prepared,'run-single-farm-migration.cjs')).bindings(prepared,'postcheck');fs.mkdirSync(out,{mode:0o700});const model=path.join(out,'pinned-model');await downloadModel(model);const M=modules(model);
 if(M.W.scope(bound.actor)!==SCOPE)throw Error('WRONG_SCOPE');if(M.D.fingerprint(baseline)!==post.planHash)throw Error('RUNTIME_PLAN_HASH_CHANGED');
 const auth=cp.spawnSync('gcloud',['auth','print-access-token','--quiet'],{encoding:'utf8'});if(auth.status||!auth.stdout.trim())throw Error('EXISTING_GCLOUD_LOGIN_REQUIRED');const token=auth.stdout.trim(),functions=[];
 for(const target of baseline.targets){
  const name=`projects/homebasedb/locations/${target.region}/functions/${target.function}`,r=await fetch('https://cloudfunctions.googleapis.com/v2/'+name,{redirect:'error',headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'},signal:AbortSignal.timeout(30000)});
  if(!r.ok)throw Error('METADATA_HTTP_'+r.status);const f=await r.json(),prior=JSON.parse(fs.readFileSync(path.join(runtime,target.region+'-'+target.function+'-enabled.private.json'))),env=f.serviceConfig?.environmentVariables||{};
  if(f.name!==name||f.state!=='ACTIVE'||f.serviceConfig?.revision!==prior.serviceConfig?.revision||env.NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED!=='true'||env.NEXUS_REFINEMENT_STATISTICS_ENABLED==='true')throw Error('RUNTIME_CHANGED_SINCE_MASTER_POSTCHECK');
  functions.push({region:target.region,function:target.function,revision:f.serviceConfig.revision,masterEnabled:true,statisticsEnabled:false});
 }
 if(functions.length!==8||new Set(functions.map(x=>x.region+'/'+x.function)).size!==8)throw Error('EIGHT_RUNTIME_INSTANCES_REQUIRED');
 const statistics=[];
 for(const suffix of ['Receipt','DailyStone','GiftStone','ChestStone','Economy','Battle','State','FarmSnapshot']){
  const name='projects/homebasedb/locations/asia-east1/functions/gameOpsRefinement'+suffix,r=await fetch('https://cloudfunctions.googleapis.com/v2/'+name,{redirect:'error',headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'},signal:AbortSignal.timeout(30000)});
  if(!r.ok)throw Error('STATISTICS_METADATA_HTTP_'+r.status);const f=await r.json();if(f.name!==name||f.state!=='ACTIVE'||f.serviceConfig?.environmentVariables?.NEXUS_REFINEMENT_STATISTICS_ENABLED!=='false')throw Error('STATISTICS_NOT_VERIFIED_CLOSED');statistics.push({function:'gameOpsRefinement'+suffix,statisticsEnabled:false});
 }
 const publicArtifacts=[];
 for(const [rel,expected]of Object.entries(PUBLIC_PINS)){
  let matches=false;
  try{const r=await fetch('https://duncanyen.github.io/kids-checkin/'+rel+'?paid_review=20261130',{redirect:'error',headers:{'Cache-Control':'no-cache'},signal:AbortSignal.timeout(30000)});matches=r.ok&&hash(Buffer.from(await r.arrayBuffer()))===expected;}catch{}
  publicArtifacts.push({path:rel,matches});
 }
 const sdk=require(path.join(bound.core,'scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:'homebasedb'});
 try{
  const damageModel=await import(require('node:url').pathToFileURL(path.join(model,'game-admin/functions/game/combat-damage.js')).href);
  const result=await collect({db:getFirestore(app),actor:bound.actor,M,damageModel});if(publicArtifacts.some(x=>!x.matches))result.gaps.push('PUBLIC_PWA_CRITICAL_ARTIFACTS_NOT_VERIFIED');
  fs.writeFileSync(path.join(out,'proposal.private.json'),JSON.stringify(result.proposal,null,2));
  const report={...result,proposal:undefined,status:'PAID_OPENING_REVIEW_ONLY_NOT_AUTHORIZED',scopeHash:SCOPE,checkedAt:new Date().toISOString(),functions,statistics,publicArtifacts,proposedFlags:OPEN_FLAGS,proposedFarmCount:1,proposalHash:result.proposal.proposalHash,pauseProposal:{flags:{...OPEN_FLAGS,refinement:false},keepStoneSources:true,keepEarnedAbilities:true,execute:false},limits:['equipped weapons only; not a full inventory or historical resource reconciliation','offline calculations are not an executable quote; actual quote is written by backend only after separate opening approval','runtime revision matches prior source-verified deployment; source bytes/IAM not independently re-downloaded in this review','selected public files matched does not prove installed PWA cache or physical device update; actual refined battle remains separate acceptance'],output:out};
  fs.writeFileSync(path.join(out,'summary.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));return report;
 }finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('唯讀審查停止：',e.code||'',e.message);process.exitCode=1;});
module.exports={collect,reader,modules,main,downloadModel,MODEL_PINS,MODEL_COMMIT,PUBLIC_PINS,SCOPE,RELEASE,VERSION,STONE_FLAGS,OPEN_FLAGS};
