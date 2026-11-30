#!/usr/bin/env node
/** Read-only scoped incident reconciliation. No replay, refund, repair or feature changes. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const sha=x=>crypto.createHash('sha256').update(x).digest('hex'),PAUSED='release-4438c939323a6a69bf9c1a47a4a095dc7d9a6f32a34b9dfb990668ce9239f397';
function analyze({actor,M,farm,owner,release,receipts,wallets,intents,states,daily,gifts,chests,battles,reports,farmTransactions=[],activeBattle=null,truncated,checkpoint,observeOpen=false}){
 const {D,W,Core}=M,scope=W.scope(actor),errors=[],gaps=[],txs=[],ids=new Set(),byWallet=new Map(wallets.map(x=>[x.data.transactionId,x])),byIntent=new Map(intents.map(x=>[x.data.requestId,x]));
 W.assertOwner(actor,owner);W.assertProjection(farm,owner);if(states.length&&!owner.hasRefinementStates)errors.push('OWNER_STATE_SUMMARY_MISMATCH');
 const flags={instances:true,refinement:observeOpen,combat:true,reset:false,stoneSources:true};
 const versionMatches=observeOpen?/^release-[a-f0-9]{64}$/.test(release.version)&&Number.isSafeInteger(release.revision)&&release.revision>=4:release.version===PAUSED&&release.revision===3;
 const admissionVerified=versionMatches&&release.config.allowlist.length===1&&W.scope(release.config.allowlist[0])===scope&&D.fingerprint(release.config.flags)===D.fingerprint(flags);
 if(!admissionVerified)errors.push(observeOpen?'SINGLE_FARM_OPEN_RELEASE_NOT_VERIFIED':'PAUSED_RELEASE_NOT_VERIFIED');
 const add=(a,b)=>({coins:a.coins+b.coins,stones:a.stones+b.stones}),totals={success:{coins:0,stones:0},failure:{coins:0,stones:0},refund:{coins:0,stones:0}},perWeapon=new Map();
 for(const {id,data:r}of receipts){
  const x=r.response||{},tid=x.transactionId,w=byWallet.get(tid)?.data,i=byIntent.get(tid)?.data,reset=x.action==='resetRefinement';
  if(r.ownerId!==scope||!tid||ids.has(tid)||id!==D.hash(actor.uid+':'+tid)){errors.push('RECEIPT_IDENTITY_OR_DUPLICATE:'+id);continue;}ids.add(tid);
  const amount=reset?x.refund:x.actualCost;
  if(!w||w.ownerId!==scope||w.fingerprint!==r.fingerprint||w.receiptPath!=='ops_refinement_transactions/'+id||w.action!==(reset?'resetRefinement':'refineWeapon')||D.fingerprint(w.amount)!==D.fingerprint(amount))errors.push('WALLET_RECEIPT_MISMATCH:'+tid);
  else for(const k of ['coins','stones']){if(!Number.isSafeInteger(amount?.[k])||amount[k]<0||!Number.isSafeInteger(w.before?.[k])||!Number.isSafeInteger(w.after?.[k])||w.after[k]<0||BigInt(w.before[k])+BigInt(reset?amount[k]:-amount[k])!==BigInt(w.after[k])||x[k]!==w.after[k])errors.push('WALLET_ARITHMETIC:'+tid+':'+k);}
  if(!reset&&(!i||i.ownerId!==scope||i.status!=='completed'||i.fingerprint!==r.fingerprint||i.instanceId!==x.instanceId||i.expectedLevel!==x.previousLevel))errors.push('INTENT_RECEIPT_MISMATCH:'+tid);
  if(!reset&&(x.refineLevel!==(x.success?x.previousLevel+1:x.previousLevel)||x.previousLevel<0||x.refineLevel>9))errors.push('LEVEL_TRANSITION:'+tid);
  const bucket=reset?'refund':x.success?'success':'failure';if(amount&&['coins','stones'].every(k=>Number.isSafeInteger(amount[k])&&amount[k]>=0))totals[bucket]=add(totals[bucket],amount);
  if(!perWeapon.has(x.instanceId))perWeapon.set(x.instanceId,[]);perWeapon.get(x.instanceId).push({row:r,reset});
  txs.push({transactionId:tid,instanceId:x.instanceId,weaponId:r.analytics?.weaponId||null,timeTaipei:new Date(r.createdAt).toLocaleString('sv-SE',{timeZone:'Asia/Taipei'}),createdAt:r.createdAt,success:x.success??null,previousLevel:x.previousLevel,refineLevel:x.refineLevel,actualCost:reset?null:amount,refund:reset?amount:null,coinsAfter:x.coins,stonesAfter:x.stones,configVersion:x.configVersion});
 }
 for(const x of wallets)if(!ids.has(x.data.transactionId))errors.push('WALLET_WITHOUT_RECEIPT:'+x.id);
 const ironhammers=[];
 for(const {id,data:s}of states){
  if(s.ownerId!==scope||s.instanceId!==id||s.generation!==owner.generation){errors.push('STATE_OWNERSHIP:'+id);continue;}
  try{Core.validateState(s,{instanceId:id,weaponId:s.weaponId,ownerId:scope},owner.generation);}catch{errors.push('STATE_INVALID:'+id);}
  const rows=(perWeapon.get(id)||[]).sort((a,b)=>(a.row.response.stateRevision??0)-(b.row.response.stateRevision??0));
  if(rows.some(x=>x.reset)){gaps.push('RESET_EPOCH_REQUIRES_SEPARATE_COST_RECONCILIATION:'+id);continue;}
  let level=0,success={coins:0,stones:0},failure={coins:0,stones:0};
  for(const {row}of rows){const r=row.response;if(r.previousLevel!==level)errors.push('LEVEL_CHAIN_GAP:'+id);level=r.refineLevel;const cost=r.actualCost;if(r.success)success=add(success,cost);else failure=add(failure,cost);}
  if(level!==s.refineLevel||D.fingerprint(success)!==D.fingerprint(s.successfulRefineCost)||D.fingerprint(failure)!==D.fingerprint(s.failedRefineCost))errors.push('STATE_COST_OR_LEVEL_MISMATCH:'+id);
  if(s.weaponId==='ironhammer')ironhammers.push({instanceId:id,refineLevel:s.refineLevel,successfulRefineCost:s.successfulRefineCost,failedRefineCost:s.failedRefineCost,refineStatsVersion:s.refineStatsVersion,baseStatsSnapshot:s.baseStatsSnapshot,stats:s.baseStatsSnapshot?Core.calculateStats(s.baseStatsSnapshot,s.refineBonus):null,transactions:rows.length});
 }
 for(const [id,rows]of perWeapon)if(!states.some(s=>s.id===id))gaps.push('RECEIPT_WEAPON_STATE_NO_LONGER_PRESENT:'+id);
 const sourceRows=[...daily.map(x=>({source:'daily',id:x.id,time:x.data.createdAt,quantity:x.data.response?.refinementStoneReward?.quantity||0})),...gifts.map(x=>({source:'gift',id:x.id,time:x.data.createdAt,quantity:(x.data.response?.refinementStoneReward||x.data.refinementStoneReward)?.quantity||0})),...chests.filter(x=>x.data.status==='opened').map(x=>({source:'chest',id:x.id,time:x.data.openedAt,quantity:x.data.result?.refinementStoneReward?.quantity||0}))].filter(x=>x.quantity>0);
 if(truncated.length)gaps.push('QUERY_LIMIT_REACHED:'+truncated.join(','));
 const pending=intents.filter(x=>x.data.status==='pending');if(pending.length)gaps.push('PENDING_INTENTS:'+pending.length);
 gaps.push('FULL_COIN_AND_STONE_HISTORY_NOT_PROVEN_BY_PARTIAL_SOURCE_RECORDS');
 return{status:errors.length?'ASSET_RECONCILIATION_REVIEW_REQUIRED':observeOpen?'SINGLE_FARM_OBSERVATION_CHECKS_PASSED_WITH_LIMITATIONS':'SCOPED_LEDGER_CHECKS_PASSED_WITH_LIMITATIONS',errors:[...new Set(errors)],gaps:[...new Set(gaps)],admissionExpected:observeOpen?'ORIGINAL_FARM_OPEN':'ORIGINAL_FARM_PAUSED',admissionVerified,pausedVerified:!observeOpen&&admissionVerified,battleHistoryRescanned:!observeOpen,currentRelease:{version:release.version,revision:release.revision,flags:release.config.flags},resources:{coins:farm.coins,stones:farm.refinementStones??0},priorCheckpoint:checkpoint,totals,ironhammers,transactions:txs.sort((a,b)=>a.createdAt-b.createdAt),stoneSources:sourceRows,stoneSourceQuantity:sourceRows.reduce((n,x)=>n+x.quantity,0),observedBattleWins:battles.filter(x=>x.data.type==='DEFEAT_MONSTER'&&x.data.success===true).map(x=>({id:x.id,monster:x.data.monster,battleId:x.data.battleId,occurredAt:x.data.occurredAt,analytics:x.data.analytics||null})),recordedGiftCoins:gifts.reduce((n,x)=>n+(x.data.rewards||x.data.response?.rewards||[]).filter(r=>r.kind==='coins').reduce((a,r)=>a+(Number.isSafeInteger(r.amount)?r.amount:0),0),0),activeBattleSnapshot:activeBattle?{id:activeBattle.id,kind:activeBattle.kind,damageVersion:activeBattle.damageVersion,inputProtocol:activeBattle.inputProtocol,baseDamage:activeBattle.baseDamage,weaponAbilities:activeBattle.weaponAbilities,result:activeBattle.result||null}:null,storedBattleSnapshots:farmTransactions.filter(x=>x.data.response?.result?.challenge).map(x=>{const b=x.data.response.result.challenge;return{battleId:b.id,kind:b.kind,damageVersion:b.damageVersion,inputProtocol:b.inputProtocol,baseDamage:b.baseDamage,weaponAbilities:b.weaponAbilities,createdAt:x.data.createdAt};}).slice(-20),reportEventCount:reports.length,pendingIntentCount:pending.length,sourceRecordCounts:{receipts:receipts.length,wallets:wallets.length,states:states.length,daily:daily.length,gifts:gifts.length,chests:chests.length,battles:battles.length,reports:reports.length,farmTransactions:farmTransactions.length},statisticsRuntimeRechecked:false,productionWrites:false,replayedRequests:false,refundsExecuted:false,featureActivation:false,releaseApproval:false,limitations:['bounded single-farm snapshot; query caps or missing records prevent full reconciliation','battle win events show recorded settlement, not a full replay of historical collision/input packets','resource sources and report events may overlap; never sum them as a complete wallet balance','statistics are not used as authoritative evidence; no triggers enabled or reconciled']};
}
async function snapshot(db,actor,M,checkpoint,{observeOpen=false}={}){
 const {D,W,Release}=M,scope=W.scope(actor),truncated=[],rawEvidence={};
 const result=await db.runTransaction(async t=>{
  const get=async p=>(await t.get(db.doc(p))).data();
  const [profile,group,farmDoc,owner,activeBattle]=await Promise.all(['users/'+actor.uid,'groups/'+actor.groupId,W.farmPath(actor),W.ownerPath(actor),'ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId)].map(get));
  if(profile?.accountId!==actor.accountId||profile?.role==='removed'||!group?.members?.includes(actor.accountId))throw Error('MEMBERSHIP_MISMATCH');
  const release=await Release.createReleaseControl({db}).current(t);
  const query=async(name,q)=>{const s=await t.get(q.limit(501));if(s.docs.length>500)truncated.push(name);const rows=s.docs.slice(0,500).map(d=>({id:d.id,data:d.data()}));rawEvidence[name]=rows;return rows;};
  const owned=col=>db.collection(col).where('ownerId','==',scope),identity=col=>db.collection(col).where('uid','==',actor.uid).where('groupId','==',actor.groupId).where('accountId','==',actor.accountId);
  const [receipts,wallets,intents,states,daily,gifts,chests,battles,reports,farmTransactions]=await Promise.all([
   query('receipts',owned('ops_refinement_transactions')),query('wallets',owned('ops_refinement_wallet')),query('intents',owned('ops_refinement_intents')),query('states',db.collection(W.ownerPath(actor)+'/states')),
   query('daily',identity('ops_daily_grants')),query('gifts',identity('ops_redemptions')),query('chests',db.collection('ops_farm_chests/'+scope+'/boxes')),query('battles',identity('ops_verified_farm_events')),query('reports',db.collection('ops_farm_report_events').where('groupId','==',actor.groupId).where('accountId','==',actor.accountId)),observeOpen?Promise.resolve([]):query('farmTransactions',identity('ops_farm_transactions'))]);
  rawEvidence.header={farm:farmDoc?.farm,owner,release,activeBattle};return analyze({actor,M,farm:farmDoc?.farm,owner,release,receipts,wallets,intents,states,daily,gifts,chests,battles,reports,farmTransactions,activeBattle,truncated,checkpoint,observeOpen});
 },{readOnly:true});return{result,rawEvidence};
}
async function verifyStatistics(){
 const cp=require('node:child_process'),a=cp.spawnSync('gcloud',['auth','print-access-token','--quiet'],{encoding:'utf8'});if(a.status||!a.stdout.trim())throw Error('EXISTING_GCLOUD_AUTH_REQUIRED');const token=a.stdout.trim(),rows=[];
 for(const suffix of ['Receipt','DailyStone','GiftStone','ChestStone','Economy','Battle','State','FarmSnapshot']){
  const name='projects/homebasedb/locations/asia-east1/functions/gameOpsRefinement'+suffix;
  try{const r=await fetch('https://cloudfunctions.googleapis.com/v2/'+name,{redirect:'error',headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'},signal:AbortSignal.timeout(30000)});if(!r.ok){rows.push({function:'gameOpsRefinement'+suffix,verifiedClosed:false,http:r.status});continue;}const f=await r.json();rows.push({function:'gameOpsRefinement'+suffix,verifiedClosed:f.name===name&&f.state==='ACTIVE'&&f.serviceConfig?.environmentVariables?.NEXUS_REFINEMENT_STATISTICS_ENABLED==='false'});}catch{rows.push({function:'gameOpsRefinement'+suffix,verifiedClosed:false,error:'METADATA_UNAVAILABLE'});}
 }return rows;
}
async function main(args=process.argv.slice(2)){
 const observeOpen=args.length===7&&args[6]==='--observe-open';
 if((args.length!==6&&!observeOpen)||args[0]!=='--prepared-dir'||args[2]!=='--review-dir'||args[4]!=='--output')throw Error('READ_ONLY_ARGUMENTS_ONLY');
 if(process.env.FIRESTORE_EMULATOR_HOST||process.env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('NO_EMULATOR_ENV');process.umask(0o077);
 const prepared=fs.realpathSync(args[1]),review=fs.realpathSync(args[3]),out=path.resolve(args[5]);if(fs.existsSync(out))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 const helper=path.join(__dirname,'review-single-farm-paid-opening.cjs');if(sha(fs.readFileSync(helper))!=='081b068a229a80708ff7b56bac28dfc5054ffc92e30d9ea2b8a14453433ff929')throw Error('PINNED_REVIEW_HELPER_CHANGED');const R=require(helper);
 for(const [rel,key]of [['run-single-farm-migration.cjs','ed9bdd071469eb6a038d9d391d64497570620e39a8a7b8e9d8fc04f83f8222cc'],['lib/single-farm-migration-guard.cjs','aefce9d676c0319e5880be0254be837ba84298fa7633aebc539f33b8002970c6']])if(sha(fs.readFileSync(path.join(prepared,rel)))!==key)throw Error('ORIGINAL_BINDING_CHANGED');
 const b=require(path.join(prepared,'run-single-farm-migration.cjs')).bindings(prepared,'postcheck'),model=path.join(review,'pinned-model');for(const pin of Object.values(R.MODEL_PINS))if(sha(fs.readFileSync(path.join(model,pin.destination)))!==pin.sha256)throw Error('MODEL_CHANGED');if(JSON.parse(fs.readFileSync(path.join(model,'game-admin/functions/game/package.json'))).type!=='module')throw Error('MODEL_PACKAGE_CHANGED');const M=R.modules(model);if(M.W.scope(b.actor)!==R.SCOPE)throw Error('ONLY_ORIGINAL_FARM');
 const previous=JSON.parse(fs.readFileSync(path.join(review,'summary.json')));if(previous.scopeHash!==R.SCOPE||previous.currentRelease?.revision!==1)throw Error('CHECKPOINT_SCOPE_MISMATCH');
 const sdk=require(path.join(b.core,'scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:'homebasedb'});
 try{const {result,rawEvidence}=await snapshot(getFirestore(app),b.actor,M,{checkedAt:previous.checkedAt,resources:previous.resources,combatRevision:previous.combatRevision},{observeOpen});if(observeOpen){result.statistics=await verifyStatistics();result.statisticsRuntimeRechecked=true;if(result.statistics.some(x=>!x.verifiedClosed)){result.gaps.push('STATISTICS_RUNTIME_NOT_VERIFIED_CLOSED');result.status='OBSERVATION_REVIEW_REQUIRED';}}fs.mkdirSync(out,{mode:0o700});fs.writeFileSync(path.join(out,'evidence.private.json'),JSON.stringify(rawEvidence,null,2));const summary={...result,scopeHash:R.SCOPE,checkedAt:new Date().toISOString(),output:out};fs.writeFileSync(path.join(out,'summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary,null,2));return summary;}finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('唯讀對帳停止：',e.code||'',e.message);process.exitCode=1;});
module.exports={analyze,snapshot,main,PAUSED};
