#!/usr/bin/env node
/** Read-only review and local server preview. No publish, pause, migration or upload command. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
if(require.main===module){try{
 const files=JSON.parse(fs.readFileSync(path.join(__dirname,'seven-farm-admission-sources.json'),'utf8')).files;
 if(Object.keys(files).length!==12)throw Error();
 for(const[n,h]of Object.entries(files)){
  if(!/^(scripts|game-admin)\//.test(n)||n.split('/').some(x=>!x||x==='.'||x==='..'))throw Error();
  const p=path.join(__dirname,'..',n),s=fs.lstatSync(p);
  if(!s.isFile()||s.isSymbolicLink()||s.size>4194304||crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex')!==h)throw Error();
 }
}catch{console.error('七農場唯讀來源核對停止；未連線：SOURCE_PINS_CHANGED');process.exit(2);}}
const D=require('../game-admin/functions/domain.cjs'),W=require('../game-admin/functions/weapon-repository.cjs');
const Release=require('../game-admin/functions/refinement-release.cjs');
const Assets=require('./review-current-batch-weapon-assets.cjs');
const THIRD={plan:'8db0f1f9d54b61feae9536a9b174026e828b746091bddbb08b26d2fe2b2e402e',
 batch:'162dfa82581c7f5ca18daaf274c73020c1ec97e5f210bdbfb1dec87ff359bcb8',
 entry:'d818d64e2ea492d32b215e0113e8401c8baddd36ae31f8cdd7cf7f4fcfa226fe',
 source:'d90cd156f94bc29ab294b136c68815a0170e6944af13ddc107c83bac0777df35'};
const OPERATOR='ZyfeaiSdpwQn3bHZkcZHtaXfJsm2';
const FLAGS={instances:true,refinement:true,combat:true,reset:false,stoneSources:true};
const read=p=>{const s=fs.lstatSync(p);if(!s.isFile()||s.isSymbolicLink()||s.size>33554432)throw Error('REGULAR_BOUNDED_FILE_REQUIRED');return fs.readFileSync(p);};
const json=p=>JSON.parse(read(p));
function save(dir,name,data){fs.writeFileSync(path.join(dir,name),JSON.stringify(data,null,2)+'\n',{flag:'wx',mode:0o600});}
function output(dir){dir=path.resolve(dir);for(let p=dir;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED');if(path.dirname(p)===p)break;}
 if(fs.existsSync(dir))throw Error('NEW_OUTPUT_REQUIRED');fs.mkdirSync(dir,{recursive:true,mode:0o700});return dir;}
// Expose reads only, including read-only transactions for server preview's default RW API.
function readOnly(db){return Object.freeze({doc:p=>db.doc(p),collection:p=>db.collection(p),
 runTransaction:fn=>db.runTransaction(t=>fn(new Proxy(t,{get(target,k){
  if(!['get','getAll'].includes(k))throw Error('WRITE_OR_UNKNOWN_TRANSACTION_METHOD_FORBIDDEN');
  return target[k].bind(target);
 }})),{readOnly:true})});}
function completed(dir){
 const op=json(path.join(dir,'operation.private.json')),r=json(path.join(dir,'entry-review.private.json'));
 if(op.planHash!==THIRD.plan||op.batchPlanHash!==THIRD.batch||D.fingerprint(op.sourceSha256)!==THIRD.source||
  r.entryBindingHash!==THIRD.entry||D.fingerprint(r.binding)!==THIRD.entry||r.binding.operationSpecHash!==D.fingerprint(op)||r.blockers.length)throw Error('EXACT_COMPLETED_THIRD_ENTRY_REQUIRED');
 for(const[n,h]of Object.entries(op.sourceSha256)){
  if(!/^(scripts|game-admin)\//.test(n)||n.split('/').some(x=>!x||x==='.'||x==='..')||crypto.createHash('sha256').update(read(path.join(dir,'source',n))).digest('hex')!==h)throw Error('THIRD_SOURCE_CHANGED');
 }
 const Third=require(path.join(dir,'source/scripts/run-selected-third-entry.cjs')),loaded=Third.load(dir);
 const proof=json(path.join(dir,'runs/postcheck-1796438011728-3135/postcheck.private.json'));
 if(!proof.result?.complete||proof.result.results?.length!==5||proof.claim?.status!=='complete'||proof.claim.mode!=='migrate'||proof.claim.planHash!==THIRD.plan||proof.claim.batchPlanHash!==THIRD.batch)throw Error('THIRD_COMPLETION_PROOF_REQUIRED');
 return{loaded,claim:proof.claim};
}
function selection(loaded){
 const first=loaded.completed.loaded.old.old.local.design,second=loaded.completed.loaded.design;
 const firstScopes=new Set(first.batches[0].farms.map(r=>r.scopeHash));
 const rows=[...first.plan.farms.filter(r=>firstScopes.has(r.scopeHash)),...second.plan.farms,...loaded.design.plan.farms];
 const actors=loaded.candidate.requestedOpeningScopes;
 const expected=[...['cindy','duncan','ethan','nelson'].map(accountId=>({groupId:'wJOpq0uAnXvO4ezZ1IK9',accountId})),
  ...['Nick','mama','papa'].map(accountId=>({groupId:'SJxQm2XqOt7pl366Igcg',accountId}))];
 if(actors.length!==7||new Set(actors.map(W.scope)).size!==7||actors.some((a,i)=>a.groupId!==expected[i].groupId||a.accountId!==expected[i].accountId))throw Error('EXACT_SEVEN_SCOPES_REQUIRED');
 return actors.map(a=>{const matches=rows.filter(r=>r.scopeHash===W.scope(a)&&Release.key(r.actor)===Release.key(a));
  if(matches.length!==1)throw Error('UNIQUE_MIGRATION_BINDING_REQUIRED');return matches[0];});
}
async function controls(db,context){return db.runTransaction(async t=>{
 const release=await Release.createReleaseControl({db}).current(t),raw=(await t.get(db.doc(Release.PATH))).data();
 const immutable=(await t.get(db.doc('ops_refinement_release_versions/'+D.id(release.version)))).data();
 if(!immutable||D.fingerprint(immutable)!==D.fingerprint({...raw,before:immutable.before}))throw Error('CURRENT_IMMUTABLE_RELEASE_MISMATCH');
 const required=context.loaded.design.plan.requiredRelease;
 if(release.version!==required.version||release.revision!==required.revision||D.fingerprint(release.config.flags)!==D.fingerprint(FLAGS)||release.config.allowlist.length!==1||W.scope(release.config.allowlist[0])!==context.loaded.design.plan.originalFarmExcluded)throw Error('CURRENT_ADMISSION_CHANGED_REVIEW_REQUIRED');
 const receipts=[];
 for(const p of [...context.loaded.design.plan.priorReceipts,{planHash:THIRD.plan,batchPlanHash:THIRD.batch,receiptHash:D.fingerprint(context.claim)}]){
  const live=(await t.get(db.doc('ops_weapon_migration_batch_runs/'+p.batchPlanHash))).data();
  if(live?.status!=='complete'||live.mode!=='migrate'||live.planHash!==p.planHash||live.batchPlanHash!==p.batchPlanHash||D.fingerprint(live)!==p.receiptHash)throw Error('MIGRATION_RECEIPT_CHANGED');
  receipts.push({planHash:p.planHash,batchPlanHash:p.batchPlanHash,receiptHash:p.receiptHash});
 }
 const plan=context.loaded.design.plan;
 const secondSlot=(await t.get(db.doc('ops_weapon_migration_rollout_slots/second-'+plan.secondFamilyHash))).data();
 const thirdSlot=(await t.get(db.doc('ops_weapon_migration_rollout_slots/third-after-'+plan.previousBatchPlanHash))).data();
 if(secondSlot?.planHash!==plan.previousPlanHash||secondSlot.batchPlanHash!==plan.previousBatchPlanHash||thirdSlot?.planHash!==THIRD.plan||thirdSlot.batchPlanHash!==THIRD.batch||thirdSlot.attemptId!==context.claim.attemptId)throw Error('COMPLETED_BATCH_SLOT_CHANGED');
 const identity=(await t.get(db.doc('ops_identity_state/global'))).data();
 if(identity?.ready!==true||identity.farmReady!==true)throw Error('TRUSTED_BACKEND_NOT_READY');
 const config={};for(const[name,module]of [['refining','refinement-config.cjs'],['stones','refinement-stone-rewards.cjs'],['reset','refinement-reset-config.cjs']]){
  const active=await require('../game-admin/functions/'+module).active(db,t,Date.now());
  if(!active)throw Error('ALL_THREE_CONFIGS_REQUIRED');config[name]=active;
 }
 const combat=(await t.get(db.doc('ops_game_config/combat'))).data();if(!combat)throw Error('COMBAT_CONFIG_REQUIRED');
 const balance=require('../game-admin/functions/combat-balance.cjs');
 for(const type of ['monsters','weapons'])for(const value of Object.values(combat[type]||{}))balance.validate(type,value);
 return{release,releaseContentHash:raw.contentHash,receipts,config,combat};
 });}
async function farm(db,row){return db.runTransaction(async t=>{
 const fields=[...W.WEAPON_IDS,'weaponSchemaVersion','weaponMigrationState','weaponGeneration','weaponInstanceRevision','equippedWeapon','equippedBow'];
 const mask=[...fields.map(k=>'farm.'+k),'ownerId','profileId','groupId','accountId','role','members','schemaVersion','instanceIdVersion','status','generation','revision','counts','fingerprint','hasRefinementStates','completed','allocationCount','validatedCounts','equippedWeapon','equippedBow','equippedMeleeInstanceId','equippedBowInstanceId','createdAt','result.outcome'];
 const snaps=await t.getAll(...[row.farmPath,W.ownerPath(row.actor),'ops_refining_migrations/'+row.scopeHash,'users/'+row.actor.uid,'groups/'+row.actor.groupId,
  'ops_farm_active/'+D.hash(row.actor.uid+':'+row.actor.groupId)].map(p=>db.doc(p)),{fieldMask:mask});
 const [f,h,j,p,g,b]=snaps.map(s=>s.data());
 const allocations=(await t.get(db.collection(W.ownerPath(row.actor)+'/allocations').limit(501))).docs.map(s=>({...s.data(),documentId:s.id}));
 const states=(await t.get(db.collection(W.ownerPath(row.actor)+'/states').limit(1))).docs;
 const check=Assets.validateCurrent({row,farm:f?.farm,h,j,allocations,states,W,D});
 if(p?.accountId!==row.actor.accountId||p?.role==='removed'||!g?.members?.includes(row.actor.accountId))check.issues.push('MEMBERSHIP_CHANGED');
 if(b&&!b.result?.outcome)check.issues.push('BATTLE_IN_PROGRESS_OR_UNPROVEN_SETTLEMENT');
 if((check.receiptSources||[]).length>50)check.issues.push('RECEIPT_BUDGET_EXCEEDED');
 for(const source of (check.receiptSources||[]).slice(0,50)){
  const r=(await t.get(db.doc('ops_farm_transactions/'+source))).data();
  if(!r||r.uid!==row.actor.uid||r.groupId!==row.actor.groupId||r.accountId!==row.actor.accountId||r.response?.transactionId!==source||r.response?.action!=='buyWeapon')check.issues.push('PURCHASE_RECEIPT_NOT_VERIFIED');
 }
 return{actor:row.actor,scopeHash:row.scopeHash,generation:row.generation,readTime:snaps[0].readTime.toDate().toISOString(),
  ...check,assetEvidenceHash:D.fingerprint({farm:f?.farm??null,owner:h??null,journal:j??null,allocations})};
 });}
function proposal(before,actors){
 const existing=new Set(before.release.config.allowlist.map(Release.key));
 if(actors.some(a=>existing.has(Release.key(a))))throw Error('SELECTED_FARM_ALREADY_ADMITTED');
 const config=Release.validate({...before.release.config,allowlist:[...before.release.config.allowlist,...actors]});
 if(config.allowlist.length!==8)throw Error('EXACT_EIGHT_FARM_PUBLICATION_REQUIRED');
 return{config,reason:'七個指定農場完成移轉與驗收；開放精煉交易、戰鬥及材料來源，解除與統計維持關閉',expectedRevision:before.release.revision};
}
async function preview(db,payload){return Release.createReleaseControl({db,enabled:()=>true}).admin({uid:OPERATOR,action:'refinementPreviewRelease',payload,
 requestId:'review-seven-'+D.fingerprint(payload).slice(0,32)});}
function pausePlan(previewed){
 const config={...previewed.config,flags:{...previewed.config.flags,refinement:false,reset:false}};
 return{action:'refinementPauseRelease',expectedRevision:previewed.nextRevision,
  payloadTemplate:{reason:'暫停新的精煉及解除，保留已取得能力與既有材料規則',expectedRevision:previewed.nextRevision,confirm:true,pauseStoneSources:false},
  resultingConfig:config,affectsAllAllowlistedFarms:true,affectedFarmCount:config.allowlist.length,
  optionalMaterialPause:{pauseStoneSources:true,stoneSources:false},
  preserves:['既有武器與精煉等級','既有戰鬥能力','原測試農場與七農場的武器買賣／換裝','既有寶箱鎖定獎勵'],
  requiresSeparateApproval:true,automaticPause:false,
  staleRevisionRule:'發布後以最新 revision 重新確認；不盲目重送、不恢復舊資產快照',
  scopeRemovalNotProposed:'移除白名單與關閉後端主開關不列入本次暫停方案'};
}
async function operator(token){
 const response=await fetch('https://identitytoolkit.googleapis.com/v1/projects/homebasedb/accounts:lookup',{
  method:'POST',redirect:'error',signal:AbortSignal.timeout(30000),headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb','Content-Type':'application/json'},body:JSON.stringify({localId:[OPERATOR]})});
 if(!response.ok)throw Error('NAMED_OPERATOR_LOOKUP_FAILED');const data=await response.json(),users=data.users;
 if(users?.length!==1||users[0].localId!==OPERATOR)throw Error('EXACT_OPERATOR_REQUIRED');
 const claims=JSON.parse(users[0].customAttributes||'{}'),permissions=claims.refinementPermissions;
 if(users[0].disabled===true||claims.role!=='admin'||!Array.isArray(permissions)||['read','edit','publish','risk'].some(k=>!permissions.includes(k)))throw Error('ADMIN_CAPABILITIES_NOT_VERIFIED');
 return{uidSha256:D.hash(OPERATOR),allFourVerified:true,disabled:false,browserIdTokenVerified:false,claimsChanged:false};
}
async function main(args=process.argv.slice(2)){
 process.umask(0o077);
 if(args.length!==4||args[0]!=='--completed-third-dir'||args[2]!=='--output')throw Error('READ_ONLY_ARGUMENTS_REQUIRED');
 if(process.env.FIRESTORE_EMULATOR_HOST||process.env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_READ_ONLY_REVIEW_REQUIRES_REAL_METADATA');
 const context=completed(fs.realpathSync(args[1])),rows=selection(context.loaded),out=output(args[3]);
 const sourceManifestHash=D.fingerprint(json(path.join(__dirname,'seven-farm-admission-sources.json')).files);
 const c=context.loaded.completed,session=await c.Second.connect(c.loaded.old);
 try{
  const db=readOnly(session.db),live=await c.Second.metadata(session,c.loaded.old),admin=await operator(session.token);
  save(out,'runtime.private.json',live);save(out,'operator.json',admin);
  const before=await controls(db,context);save(out,'controls-before.private.json',before);
  const farms=[];for(const row of rows){const r=await farm(db,row);farms.push(r);save(out,'farm-'+String(farms.length).padStart(2,'0')+'.private.json',r);}
  if(farms.some(r=>r.issues.length)){const summary={status:'SEVEN_FARM_ADMISSION_REVIEW_NO_GO',issues:farms.filter(r=>r.issues.length).map(r=>({accountId:r.actor.accountId,groupId:r.actor.groupId,issues:r.issues})),productionWrites:false,featureActivation:false};save(out,'summary.json',summary);console.log(JSON.stringify(summary,null,2));return;}
  const payload=proposal(before,rows.map(r=>r.actor)),previewed=await preview(db,payload),after=await controls(db,context);
  if(D.fingerprint(before)!==D.fingerprint(after))throw Error('CONFIG_OR_RELEASE_CHANGED_DURING_REVIEW');
  for(let i=0;i<rows.length;i++){const again=await farm(db,rows[i]);if(again.issues.length||again.assetEvidenceHash!==farms[i].assetEvidenceHash)throw Error('SELECTED_ASSETS_CHANGED_DURING_REVIEW');}
  const binding={schema:1,mode:'SEVEN_FARM_ADMISSION_REVIEW_ONLY',checkedAt:new Date().toISOString(),
   completedThirdEntry:THIRD.entry,sourceManifestHash,receipts:before.receipts,runtimeHash:live.runtimeHash,operator:admin,
   selectedAssets:farms.map(r=>({scopeHash:r.scopeHash,generation:r.generation,revision:r.revision,assetEvidenceHash:r.assetEvidenceHash,readTime:r.readTime})),
   configEvidenceHash:D.fingerprint(before),currentRelease:before.release,publication:{action:'refinementPublishRelease',preview:previewed,
    payload:{...payload,confirmationHash:previewed.confirmationHash,confirm:true},requiresSeparateApproval:true},pause:pausePlan(previewed)};
  const reviewHash=D.fingerprint(binding);save(out,'admission-proposal.private.json',{reviewHash,binding});
  const summary={status:'SEVEN_FARM_ADMISSION_READY_FOR_SEPARATE_APPROVAL',reviewHash,checkedAt:binding.checkedAt,
   farms:farms.map(r=>({groupId:r.actor.groupId,accountId:r.actor.accountId,counts:r.counts,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow,revision:r.revision,assetEvidenceHash:r.assetEvidenceHash})),
   threeConfigVersions:Object.fromEntries(Object.entries(before.config).map(([k,v])=>[k,{version:v.config.version,revision:v.revision,contentHash:v.contentHash}])),
   firstRefinementLevel:before.config.refining.config.levels[0],combatConfigHash:D.fingerprint(before.combat),
   currentRelease:{version:before.release.version,revision:before.release.revision,flags:before.release.config.flags,allowlistCount:1,contentHash:before.releaseContentHash},
   sourceManifestHash,proposedRelease:{expectedRevision:payload.expectedRevision,nextRevision:previewed.nextRevision,confirmationHash:previewed.confirmationHash,flags:payload.config.flags,
    preservedFarms:1,newlyAdmitted:7,allowlistCount:8},statisticsAllEightClosed:live.statistics.length===8,
   actualGcloudPrincipalVerified:live.tokenPrincipalVerified,operatorCapabilitiesVerified:true,serverPreviewMode:'LOCAL_SERVER_MODULE_WITH_READ_ONLY_TRANSACTION',
   pauseAffectsAllEight:true,productionWrites:false,migrationExecuted:false,featureActivation:false,publicationExecuted:false,
   limitations:['七農場分別唯讀交易，非全專案同一時間快照','未證明完整金流歷史；未檢查已安裝的 PWA 快取或重做人工驗收',
    '預覽使用固定來源伺服器模組；不是正式 Admin Function 的已登入瀏覽器呼叫',
    '發布前須重新核對資產／戰鬥狀態、參數／runtime、revision 與權限；本報告不授權寫入',
    '共享旗標會同時開放個體、精煉交易、戰鬥及材料來源；不是只開精煉石'],output:out};
  save(out,'summary.json',summary);console.log(JSON.stringify(summary,null,2));
 }finally{await session.close();}
}
if(require.main===module)main().catch(e=>{console.error('七農場唯讀審查停止；未發布或移轉：'+(e.code||e.message));process.exitCode=2;});
module.exports={THIRD,FLAGS,readOnly,selection,controls,farm,proposal,preview,pausePlan,operator,main};
