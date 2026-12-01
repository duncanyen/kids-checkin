#!/usr/bin/env node
/** Legacy-farm ownership/weapon review only. No migration API, approval or write operation. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const hash=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const RELEASE_PATH='ops_refinement_release/current';
const FARM_KEYS=['weaponSchemaVersion','weaponMigrationState','weaponGeneration','weaponInstanceRevision','equippedWeapon','equippedBow','mace','battleaxe','ironhammer','katana','shortbow','huntingbow','paladinbow'];
const FIELD_MASK=[...FARM_KEYS.map(k=>'farm.'+k),'accountId','role','members','ownerId','profileId','groupId','status','generation','fingerprint','completed','result.outcome','schemaVersion','flags','allowlist','revision','version','contentHash','updatedAt'];
const EXPECTED_FLAGS={instances:true,refinement:true,combat:true,reset:false,stoneSources:true};
function readBounded(file){if(fs.statSync(file).size>8*1024*1024)throw Error('PRIVATE_INPUT_TOO_LARGE');return fs.readFileSync(file);}
function validateInventory(summary,inventory,{W,D,now=Date.now()}){
 if(summary.project!=='homebasedb'||inventory.project!=='homebasedb'||summary.status!=='ROLLOUT_INVENTORY_REVIEW_ONLY'||summary.complete!==true||summary.currentAdmissionVerified!==true||summary.issues?.length!==0)throw Error('COMPLETE_CLEAN_INVENTORY_REQUIRED');
 const at=Date.parse(summary.checkedAt);if(!Number.isFinite(at)||now-at>86400000||at-now>300000)throw Error('INVENTORY_OLDER_THAN_24_HOURS_OR_FUTURE');
 if(!Array.isArray(inventory.farms)||inventory.farms.length!==summary.farmDocuments||inventory.farms.length>100)throw Error('INVENTORY_FARM_COUNT_MISMATCH');
 const seen=new Set(),counts={legacy:0,v2:0},totals=Object.fromEntries(W.WEAPON_IDS.map(id=>[id,0]));
 for(const row of inventory.farms){
  const match=/^groups\/([^/]+)\/users\/([^/]+)$/.exec(row.path||'');if(!match||seen.has(row.path)||!Object.hasOwn(counts,row.state))throw Error('UNSAFE_DUPLICATE_OR_NONREADY_FARM_PATH');
  match.slice(1).forEach(D.id);seen.add(row.path);counts[row.state]++;
  if(!row.counts||Object.keys(row.counts).sort().join(',')!==W.WEAPON_IDS.slice().sort().join(','))throw Error('INVENTORY_COUNTS_REQUIRED');
  for(const id of W.WEAPON_IDS){D.integer(row.counts[id],0,Number.MAX_SAFE_INTEGER);totals[id]+=row.counts[id];if(!Number.isSafeInteger(totals[id]))throw Error('INVENTORY_COUNT_OVERFLOW');}
 }
 if(counts.legacy!==summary.bySchema?.legacy||counts.v2!==summary.bySchema?.v2||summary.bySchema?.staging!==0||summary.bySchema?.invalid!==0||summary.bySchema?.uninitialized!==0||D.fingerprint(totals)!==D.fingerprint(summary.paidWeaponTotals))throw Error('INVENTORY_AGGREGATES_MISMATCH');
 const selected=inventory.farms.filter(row=>row.state==='legacy');if(!selected.length||selected.length>50)throw Error('REVIEW_BATCH_REQUIRES_1_TO_50_LEGACY_FARMS');
 return selected;
}
function releaseMatches(release,expected,{W,D,expectedScope}){
 return release.version===expected.version&&release.revision===expected.revision&&release.config.allowlist.length===1&&W.scope(release.config.allowlist[0])===expectedScope&&D.fingerprint(release.config.flags)===D.fingerprint(EXPECTED_FLAGS)&&D.fingerprint(expected.flags)===D.fingerprint(EXPECTED_FLAGS);
}
function readTime(snapshot){return snapshot.readTime?.toDate?.().toISOString()||null;}
async function collect({db,rows,expectedRelease,expectedScope,M,onRow=()=>{}}){
 const {W,D,Release,Inspector}=M,results=[],stats={transactions:0,pointDocumentReadsRequested:0,projectedQueries:0};
 const releaseIn=async(t)=>{
  const control=Release.createReleaseControl({db});
  return control.current({get:async ref=>{if(ref.path!==RELEASE_PATH)throw Error('READ_OUTSIDE_RELEASE_PATH');stats.pointDocumentReadsRequested++;return(await t.getAll(ref,{fieldMask:FIELD_MASK}))[0];}});
 };
 const checkRelease=()=>{stats.transactions++;return db.runTransaction(async t=>{const r=await releaseIn(t);if(!releaseMatches(r,expectedRelease,{W,D,expectedScope}))throw Error('CURRENT_SINGLE_FARM_RELEASE_CHANGED');return{version:r.version,revision:r.revision,flags:r.config.flags,allowlistCount:1};},{readOnly:true});};
 const firstRelease=await checkRelease();
 let stopped=null;
 for(const row of rows){
  try{
   stats.transactions++;
   const result=await db.runTransaction(async t=>{
    const release=await releaseIn(t);if(!releaseMatches(release,expectedRelease,{W,D,expectedScope}))throw Error('CURRENT_SINGLE_FARM_RELEASE_CHANGED');
    const [,groupId,,accountId]=row.path.split('/');
    const query=db.collection('users').where('accountId','==',accountId).select('accountId','role').limit(2);
    stats.projectedQueries++;
    const profiles=await t.get(query);
    if(profiles.docs.length!==1)return{path:row.path,issues:[profiles.docs.length?'PROFILE_NOT_UNIQUE_OR_QUERY_LIMIT_REACHED':'PROFILE_NOT_FOUND']};
    const profile=profiles.docs[0],p=profile.data();
    if(p.accountId!==accountId||p.role==='removed')return{path:row.path,issues:['PROFILE_ACCOUNT_MISMATCH_OR_REMOVED']};
    const actor={uid:D.id(profile.id),groupId:D.id(groupId),accountId:D.id(accountId)},scopeHash=W.scope(actor);
    const paths=[W.farmPath(actor),'groups/'+actor.groupId,W.ownerPath(actor),'ops_refining_migrations/'+scopeHash,'ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId)];
    stats.pointDocumentReadsRequested+=paths.length;
    const snapshots=await t.getAll(...paths.map(p=>db.doc(p)),{fieldMask:FIELD_MASK});
    const [farmDoc,group,owner,journal,battle]=snapshots.map(s=>s.data()),farm=farmDoc?.farm,issues=[];
    if(!group?.members?.includes(actor.accountId))issues.push('NOT_A_CURRENT_GROUP_MEMBER');
    if(!farm)issues.push('FARM_MISSING');
    else if((farm.weaponSchemaVersion??1)!==1||farm.weaponMigrationState==='staging'||farm.weaponGeneration)issues.push('FARM_NO_LONGER_CLEAN_LEGACY');
    if(owner!==undefined)issues.push('EXISTING_OWNER_REQUIRES_RECONCILIATION');
    if(journal!==undefined)issues.push('EXISTING_MIGRATION_JOURNAL_REQUIRES_REVIEW');
    if(battle&&!battle.result?.outcome)issues.push('BATTLE_IN_PROGRESS_OR_UNPROVEN_SETTLEMENT');
    const childFlags={};
    for(const name of ['allocations','states']){
     stats.projectedQueries++;
     const found=await t.get(db.collection(W.ownerPath(actor)+'/'+name).select('ownerId').limit(1));
     childFlags[name]=found.docs.length>0;
     if(childFlags[name])issues.push('EXISTING_'+name.toUpperCase()+'_REQUIRES_RECONCILIATION');
    }
    const inspection=Inspector.inspect(farm);
    if(!inspection.valid)issues.push('INVALID_WEAPON_COUNTS_OR_EQUIPMENT');
    const changed=inspection.valid&&(D.fingerprint(inspection.counts)!==D.fingerprint(row.counts)||inspection.equippedWeapon!==row.equippedWeapon||inspection.equippedBow!==row.equippedBow);
    if(changed)issues.push('WEAPONS_OR_EQUIPMENT_CHANGED_SINCE_INVENTORY');
    const snapshot={actor,farm:farm||null,groupMember:group?.members?.includes(actor.accountId)===true,profileActive:p.role!=='removed',ownerPresent:owner!==undefined,journalPresent:journal!==undefined,activeBattle:!!battle&&!battle.result?.outcome,childFlags};
    return{path:row.path,actor,scopeHash,readTime:readTime(snapshots[0]),inspection:inspection.valid?inspection:null,sourceChanged:changed,snapshotSha256:hash(JSON.stringify(snapshot)),projectedSnapshot:snapshot,issues};
   },{readOnly:true});
   results.push(result);await onRow(result,results.length);
  }catch(error){stopped=error.message==='CURRENT_SINGLE_FARM_RELEASE_CHANGED'?'CURRENT_SINGLE_FARM_RELEASE_CHANGED':'READ_FAILED_'+String(error.code||'UNKNOWN').replace(/[^a-zA-Z0-9_-]/g,'');break;}
 }
 let finalRelease=null;
 try{finalRelease=await checkRelease();}catch{stopped=stopped||'FINAL_RELEASE_NOT_VERIFIED';}
 const issueCounts={};for(const r of results)for(const issue of r.issues)issueCounts[issue]=(issueCounts[issue]||0)+1;
 if(stopped)issueCounts[stopped]=(issueCounts[stopped]||0)+1;
 const checked=results.length,clean=results.filter(r=>r.issues.length===0),complete=checked===rows.length&&!stopped;
 const counts=Object.fromEntries(W.WEAPON_IDS.map(id=>[id,0]));for(const r of clean)for(const id of W.WEAPON_IDS){if(counts[id]!==null){counts[id]+=r.inspection.counts[id];if(!Number.isSafeInteger(counts[id])){counts[id]=null;issueCounts.AGGREGATE_COUNT_OVERFLOW=1;}}}
 return{summary:{status:complete&&clean.length===checked&&Object.keys(issueCounts).length===0?'DRY_RUN_CHECKS_PASSED_NOT_AUTHORIZED':'REVIEW_REQUIRED',project:'homebasedb',complete,selectedLegacyFarms:rows.length,checkedFarms:checked,cleanFarms:clean.length,blockedFarms:checked-clean.length,unreadFarms:rows.length-checked,issueCounts,cleanFarmWeaponTotals:counts,currentRelease:firstRelease,finalReleaseVerified:!!finalRelease,readStatistics:stats,productionWrites:false,migrationExecuted:false,approvalFileCreated:false,featureActivation:false,releaseApproval:false,limitations:['selected weapon/schema fields only; no coin/stone balances, history, full farm backup or restore verification','each farm uses its own readOnly transaction; not one global snapshot','single shared feature flag set still applies to every allowlisted farm; no new admission published','no current runtime/Rules/index/PWA or disabled Auth-account audit','clean means ready for backup/migration-design review, never authorization to migrate or enable']},results};
}
async function main(args=process.argv.slice(2)){
 const flags=['--inventory-dir','--prepared-dir','--review-dir','--output'];
 if(args.length!==8||flags.some((flag,i)=>args[i*2]!==flag||!args[i*2+1]||args[i*2+1].startsWith('--')))throw Error('READ_ONLY_ARGUMENTS_ONLY');
 process.umask(0o077);
 for(const name of ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST'])if(process.env[name])throw Error('PRODUCTION_REVIEW_REJECTS_EMULATOR_ENV');
 for(const [name,value]of [['GOOGLE_CLOUD_PROJECT','homebasedb'],['GCLOUD_PROJECT','homebasedb'],['FIRESTORE_DATABASE_ID','(default)']])if(process.env[name]&&process.env[name]!==value)throw Error('ENV_PROJECT_OR_DATABASE_MISMATCH');
 const inventoryDir=fs.realpathSync(args[1]),prepared=fs.realpathSync(args[3]),review=fs.realpathSync(args[5]);
 const out=path.join(fs.realpathSync(path.dirname(path.resolve(args[7]))),path.basename(args[7]));
 if(fs.existsSync(out))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 const helper=path.join(__dirname,'review-single-farm-paid-opening.cjs');if(hash(fs.readFileSync(helper))!=='081b068a229a80708ff7b56bac28dfc5054ffc92e30d9ea2b8a14453433ff929')throw Error('PINNED_REVIEW_HELPER_CHANGED');const R=require(helper);
 for(const [file,digest]of [['run-single-farm-migration.cjs','ed9bdd071469eb6a038d9d391d64497570620e39a8a7b8e9d8fc04f83f8222cc'],['lib/single-farm-migration-guard.cjs','aefce9d676c0319e5880be0254be837ba84298fa7633aebc539f33b8002970c6']])if(hash(fs.readFileSync(path.join(prepared,file)))!==digest)throw Error('ORIGINAL_PREPARED_BINDINGS_CHANGED');
 const binding=require(path.join(prepared,'run-single-farm-migration.cjs')).bindings(prepared,'postcheck'),model=path.join(review,'pinned-model');
 for(const pin of Object.values(R.MODEL_PINS))if(hash(fs.readFileSync(path.join(model,pin.destination)))!==pin.sha256)throw Error('PINNED_READ_MODEL_CHANGED');
 const inspector=path.join(binding.core,'game-admin/functions/migrations/weapon-instances.cjs');if(hash(fs.readFileSync(inspector))!=='6443ceb4563b6d143565372bfdf594720afece3682ed8bc51aa99daba241b3fe')throw Error('PINNED_INSPECTOR_CHANGED');
 const M={...R.modules(model),Inspector:require(inspector)};if(M.W.scope(binding.actor)!==R.SCOPE)throw Error('ORIGINAL_TEST_FARM_BINDING_REQUIRED');
 const summaryBytes=readBounded(path.join(inventoryDir,'summary.json')),farmBytes=readBounded(path.join(inventoryDir,'farm-inventory.private.json'));
 const summary=JSON.parse(summaryBytes.toString('utf8')),inventory=JSON.parse(farmBytes.toString('utf8')),rows=validateInventory(summary,inventory,M);
 fs.mkdirSync(out,{mode:0o700});fs.writeFileSync(path.join(out,'input-binding.json'),JSON.stringify({project:'homebasedb',inventorySummarySha256:hash(summaryBytes),inventoryFarmsSha256:hash(farmBytes),selectedLegacyFarms:rows.length,originalV2FarmsExcluded:summary.bySchema.v2,sourceInspectorSha256:hash(fs.readFileSync(inspector))},null,2),{flag:'wx',mode:0o600});
 const sdk=require(path.join(binding.core,'scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');
 process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:'homebasedb'});
 try{
  const result=await collect({db:getFirestore(app),rows,expectedRelease:summary.currentRelease,expectedScope:R.SCOPE,M,onRow:(row,index)=>fs.writeFileSync(path.join(out,`farm-${String(index).padStart(3,'0')}.private.json`),JSON.stringify(row,null,2),{flag:'wx',mode:0o600})});
  result.summary.checkedAt=new Date().toISOString();result.summary.output=out;
  fs.writeFileSync(path.join(out,'summary.json'),JSON.stringify(result.summary,null,2)+'\n',{flag:'wx',mode:0o600});console.log(JSON.stringify(result.summary,null,2));return result.summary;
 }finally{await deleteApp(app);}
}
if(require.main===module)main().catch(error=>{console.error('唯讀檢查停止：',String(error.code||error.message||'UNKNOWN').replace(/[^a-zA-Z0-9_: -]/g,'').slice(0,180));process.exitCode=1;});
module.exports={validateInventory,collect,main,FIELD_MASK,FARM_KEYS};
