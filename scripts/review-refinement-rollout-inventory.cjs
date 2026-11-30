#!/usr/bin/env node
/** Bounded, projected, read-only rollout inventory. Never migrates or publishes. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
function analyze(rows,{W,D,release,limitReached=false,expectedScope}){
 const issues=[],farms=[],bySchema={legacy:0,v2:0,staging:0,uninitialized:0,invalid:0},totals=Object.fromEntries(W.WEAPON_IDS.map(k=>[k,0]));let ignoredProfiles=0,unknownUserDocuments=0;const seen=new Set();
 for(const row of rows){
  const match=/^groups\/([^/]+)\/users\/([^/]+)$/.exec(row.path);if(!match){if(/^users\/[^/]+$/.test(row.path))ignoredProfiles++;else unknownUserDocuments++;continue;}
  if(seen.has(row.path))throw Error('DUPLICATE_FARM_DOCUMENT');seen.add(row.path);const farm=row.data?.farm;
  if(!farm){bySchema.uninitialized++;farms.push({path:row.path,state:'uninitialized'});continue;}
  let counts;try{counts=W.counts(farm);}catch{bySchema.invalid++;issues.push('INVALID_WEAPON_COUNTS');farms.push({path:row.path,state:'invalid'});continue;}
  for(const id of W.WEAPON_IDS){totals[id]+=counts[id];if(!Number.isSafeInteger(totals[id]))throw Error('COUNT_OVERFLOW');}
  const schema=farm.weaponSchemaVersion??1;let state;
  if(farm.weaponMigrationState==='staging')state='staging';else if(schema===1)state='legacy';else if(schema===2&&typeof farm.weaponGeneration==='string'&&farm.weaponGeneration)state='v2';else state='invalid';bySchema[state]++;
  const melee=farm.equippedWeapon||'club',bow=farm.equippedBow||null;
  if(melee!=='club'&&(!W.WEAPON_IDS.includes(melee)||['shortbow','huntingbow','paladinbow'].includes(melee)||!counts[melee])||bow&&(!['shortbow','huntingbow','paladinbow'].includes(bow)||!counts[bow]))issues.push('EQUIPMENT_COUNT_REVIEW_REQUIRED');
  farms.push({path:row.path,state,counts,equippedWeapon:melee,equippedBow:bow});
 }
 const expectedFlags={instances:true,refinement:true,combat:true,reset:false,stoneSources:true},currentAdmissionVerified=release.config.allowlist.length===1&&W.scope(release.config.allowlist[0])===expectedScope&&D.fingerprint(release.config.flags)===D.fingerprint(expectedFlags);
 if(unknownUserDocuments)issues.push('UNRECOGNIZED_USER_DOCUMENT_SHAPE');if(!currentAdmissionVerified)issues.push('CURRENT_SINGLE_FARM_ADMISSION_CHANGED');if(limitReached)issues.push('QUERY_LIMIT_REACHED_COUNTS_INCOMPLETE');if(bySchema.staging)issues.push('STAGING_FARMS_REQUIRE_REVIEW');if(bySchema.invalid)issues.push('INVALID_FARM_SCHEMA_OR_GENERATION');
 return{status:'ROLLOUT_INVENTORY_REVIEW_ONLY',complete:!limitReached,returnedUserDocuments:rows.length,ignoredProfileDocuments:ignoredProfiles,unknownUserDocuments,farmDocuments:farms.length,bySchema,paidWeaponTotals:totals,currentAdmissionVerified,currentRelease:{version:release.version,revision:release.revision,flags:release.config.flags,allowlistCount:release.config.allowlist.length},issues:[...new Set(issues)],requiresMigrationReview:bySchema.legacy,additionalTestFarms:'SKIPPED_BY_USER_NOT_TESTED',newFarmsAdmitted:0,productionWrites:false,migrationExecuted:false,featuresActivated:false,releaseApproval:false,limitations:['projected inventory, not ownership/allocation/state or historical wallet reconciliation','V2 schema count does not prove a farm is migration-verified','at most 501 users-group documents; root profiles also count toward limit','current allowlist supports at most 100 explicit farm scopes; no wildcard/global admission exists','no runtime, Rules, indexes, backups or installed PWA recheck in this inventory'],farms};
}
async function snapshot(db,M,expectedScope){
 const fields=['farm.weaponSchemaVersion','farm.weaponMigrationState','farm.weaponGeneration','farm.equippedWeapon','farm.equippedBow',...M.W.WEAPON_IDS.map(id=>'farm.'+id)];
 return db.runTransaction(async t=>{
  const rows=await t.get(db.collectionGroup('users').select(...fields).limit(501));const release=await M.Release.createReleaseControl({db}).current(t);
  return analyze(rows.docs.slice(0,500).map(d=>({path:d.ref.path,data:d.data()})),{W:M.W,D:M.D,release,expectedScope,limitReached:rows.docs.length>500});
 },{readOnly:true});
}
async function main(args=process.argv.slice(2)){
 if(args.length!==6||args[0]!=='--prepared-dir'||args[2]!=='--review-dir'||args[4]!=='--output')throw Error('READ_ONLY_ARGUMENTS_ONLY');
 if(process.env.FIRESTORE_EMULATOR_HOST||process.env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_REVIEW_REJECTS_EMULATOR_ENV');process.umask(0o077);
 const prepared=fs.realpathSync(args[1]),review=fs.realpathSync(args[3]),out=path.resolve(args[5]);if(fs.existsSync(out))throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');for(let p=out;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED');if(p===path.dirname(p))break;}
 const helper=path.join(__dirname,'review-single-farm-paid-opening.cjs');if(sha(fs.readFileSync(helper))!=='081b068a229a80708ff7b56bac28dfc5054ffc92e30d9ea2b8a14453433ff929')throw Error('PINNED_HELPER_CHANGED');const R=require(helper);
 for(const [rel,h]of [['run-single-farm-migration.cjs','ed9bdd071469eb6a038d9d391d64497570620e39a8a7b8e9d8fc04f83f8222cc'],['lib/single-farm-migration-guard.cjs','aefce9d676c0319e5880be0254be837ba84298fa7633aebc539f33b8002970c6']])if(sha(fs.readFileSync(path.join(prepared,rel)))!==h)throw Error('ORIGINAL_BINDING_CHANGED');
 const b=require(path.join(prepared,'run-single-farm-migration.cjs')).bindings(prepared,'postcheck'),model=path.join(review,'pinned-model');for(const pin of Object.values(R.MODEL_PINS))if(sha(fs.readFileSync(path.join(model,pin.destination)))!==pin.sha256)throw Error('PINNED_MODEL_CHANGED');const M=R.modules(model);if(M.W.scope(b.actor)!==R.SCOPE)throw Error('ORIGINAL_FARM_BINDING_REQUIRED');
 const sdk=require(path.join(b.core,'scripts/firebase-admin-sdk.cjs')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');process.env.GOOGLE_CLOUD_QUOTA_PROJECT='homebasedb';const app=initializeApp({projectId:'homebasedb'});
 try{const result=await snapshot(getFirestore(app),M,R.SCOPE),{farms,...publicResult}=result;fs.mkdirSync(out,{mode:0o700});fs.writeFileSync(path.join(out,'farm-inventory.private.json'),JSON.stringify({project:'homebasedb',farms},null,2));const report={...publicResult,project:'homebasedb',checkedAt:new Date().toISOString(),output:out};fs.writeFileSync(path.join(out,'summary.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));return report;}finally{await deleteApp(app);}
}
if(require.main===module)main().catch(e=>{console.error('唯讀盤點停止：',e.code||'',e.message);process.exitCode=1;});
module.exports={analyze,snapshot,main};
