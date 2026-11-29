/** Scoped operational guard. Importing never loads SDK/credentials or connects to a database. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const EXPECTED=Object.freeze({project:'homebasedb',scopeHash:'7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e',planHash:'be1919e5f586015859a35911e5bf975a9307d1d9fc25ab41f47553fba8f89d88',fingerprint:'19b45ac04f0c59264d825f29a481773887d9192a1ee79974655832f199cb7f98',snapshotSha256:'196136e390b640d17b4c564fa0a6a459b1016ba10c628b0a3c417bf57936f71c',publicationCommit:'34fbba302f1d2357a1840edb9e34557d4dade885',backupUri:'gs://homebasedb-refinement-backup-476832900272/refinement-release-20261128T224608Z-8a63b5d8/firestore',exportOperation:'projects/homebasedb/databases/(default)/operations/ASA0MjcxYjdhYzBjZjYtY2U3OS1mODA0LTY4MDYtNjdiZTlhM2UkGnNlbmlsZXBpcAkKMxI',backupTime:'2026-11-28T22:41:00Z'});
const ALLOWED_FARM_KEYS=new Set(['weaponMigrationState','weaponSchemaVersion','weaponGeneration','weaponInstanceRevision','equippedWeapon','equippedBow']);
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
function modules(core){return{P:require(path.join(core,'scripts/lib/weapon-migration-plan.cjs')),W:require(path.join(core,'game-admin/functions/weapon-repository.cjs')),D:require(path.join(core,'game-admin/functions/domain.cjs'))};}
function validateEvidence({core,plan,snapshotBytes,manifest,expected=EXPECTED,now=Date.now(),historicalRead=false}){
 const {P,W}=modules(core);P.validate(plan,{project:expected.project,now:historicalRead?plan.createdAt:now});
 if(P.hash(plan)!==expected.planHash||plan.scopes.length!==1)throw Error('EXACT_REVIEWED_PLAN_REQUIRED');
 const row=plan.scopes[0];if(W.scope(row.actor)!==expected.scopeHash||row.fingerprint!==expected.fingerprint||row.allocationCount!==2)throw Error('SCOPE_SOURCE_OR_ALLOCATION_MISMATCH');
 if(sha(snapshotBytes)!==expected.snapshotSha256||manifest.sha256!==expected.snapshotSha256||manifest.boundPlanHash!==expected.planHash||manifest.sourceFingerprint!==expected.fingerprint||manifest.scopeHash!==expected.scopeHash||manifest.sameReadTimeAsPlan!==true)throw Error('FULL_SNAPSHOT_BINDING_MISMATCH');
 const snap=JSON.parse(snapshotBytes);if(snap.scopeHash!==expected.scopeHash||P.hash(snap.actor)!==P.hash(row.actor)||snap.readTime!==manifest.readTime||snap.project!==expected.project||snap.document?.name!==`projects/${expected.project}/databases/(default)/documents/${W.farmPath(row.actor)}`)throw Error('FULL_SNAPSHOT_IDENTITY_MISMATCH');
 return{P,W,row,actor:row.actor};
}
function nativeValue(value,seen=new Set()){
 if(typeof value==='number'){
  if(Number.isNaN(value))return{'$number':'NaN'};if(!Number.isFinite(value))return{'$number':String(value)};
  if(Number.isInteger(value)&&!Number.isSafeInteger(value))throw Error('UNSAFE_FARM_NUMBER_REQUIRES_REVIEW');
  return Object.is(value,-0)?{'$number':'-0'}:value;
 }
 if(typeof value==='bigint')return{'$bigint':String(value)};
 if(!value||typeof value!=='object')return value;
 if(Buffer.isBuffer(value)||value instanceof Uint8Array)return{'$bytes':Buffer.from(value).toString('base64')};
 if(value instanceof Date)return{'$date':value.toISOString()};
 if(value.constructor?.name==='Timestamp'&&Number.isInteger(value.seconds)&&Number.isInteger(value.nanoseconds))return{'$timestamp':[value.seconds,value.nanoseconds]};
 if(value.constructor?.name==='GeoPoint')return{'$geo':[value.latitude,value.longitude]};
 if(typeof value.path==='string'&&typeof value.get==='function'&&value.firestore)return{'$reference':[value.firestore.projectId,value.firestore.databaseId||'(default)',value.path]};
 if(seen.has(value))throw Error('UNEXPECTED_CYCLIC_FARM_VALUE');seen.add(value);
 const result=Array.isArray(value)?value.map(v=>nativeValue(v,seen)):Object.fromEntries(Object.keys(value).sort().map(k=>[k,nativeValue(value[k],seen)]));seen.delete(value);return result;
}
function nonWeaponHash(value){return sha(JSON.stringify(nativeValue(Object.fromEntries(Object.entries(value||{}).filter(([k])=>!ALLOWED_FARM_KEYS.has(k))))));}
function protectDatabase(db,{core,plan,writeAllowed=false,audit=[]}){
 const{W,D}=modules(core),row=plan.scopes[0],actor=row.actor,scope=W.scope(actor),farm=W.farmPath(actor),owner=W.ownerPath(actor),journal='ops_refining_migrations/'+scope,quarantine='ops_weapon_quarantine/'+scope;
 const batches=new Map();for(const id of W.WEAPON_IDS)for(let chunk=0;chunk<Math.ceil(row.counts[id]/W.BATCH_SIZE);chunk++)batches.set(owner+'/allocations/'+W.allocationId(row.generation,'migration',id,chunk,scope),{weaponId:id,quantity:Math.min(W.BATCH_SIZE,row.counts[id]-chunk*W.BATCH_SIZE)});
 return{doc:p=>db.doc(p),collection:p=>db.collection(p),runTransaction:async(fn,options)=>{
  let last=[];
  const result=await db.runTransaction(async t=>{
   last=[];let beforeHash=null;
   if(writeAllowed&&options?.readOnly!==true){const active=(await t.get(db.doc('ops_farm_active/'+D.hash(actor.uid+':'+actor.groupId)))).data();if(active&&!active.result)throw Error('BATTLE_STARTED_DURING_MIGRATION_STOP_FOR_REVIEW');}
   function guard(method,ref,data){
    if(!writeAllowed)throw Error('READ_ONLY_OPERATION_CANNOT_WRITE');
    const p=ref.path;
    if(p===farm){
     if(method!=='update'||Object.keys(data).join(',')!=='farm'||beforeHash===null||!data.farm||typeof data.farm!=='object')throw Error('FARM_WRITE_REQUIRES_CURRENT_TRANSACTION_READ');
     const afterHash=nonWeaponHash(data.farm);if(afterHash!==beforeHash)throw Error('NON_WEAPON_OR_QUANTITY_CHANGE_BLOCKED');
     last.push({kind:'farm',nonWeaponBeforeSha256:beforeHash,nonWeaponAfterSha256:afterHash,unchanged:true});
    }else if(p===owner){
     if(method!=='set'||data.ownerId!==scope||data.profileId!==actor.uid||data.groupId!==actor.groupId||data.accountId!==actor.accountId||data.generation!==row.generation)throw Error('OWNER_WRITE_OUTSIDE_REVIEWED_SCOPE');
     last.push({kind:'owner',status:data.status,revision:data.revision});
    }else if(p===journal){
     if(method!=='set'||data.generation!==row.generation||data.fingerprint!==row.fingerprint)throw Error('JOURNAL_WRITE_OUTSIDE_REVIEWED_GENERATION');
     last.push({kind:'journal',status:data.status,completed:data.completed});
    }else if(batches.has(p)){
     const b=batches.get(p);if(method!=='create'||data.id!==p.split('/').at(-1)||data.ownerId!==scope||data.generation!==row.generation||data.weaponId!==b.weaponId||data.quantity!==b.quantity||data.removed?.length!==0)throw Error('UNREVIEWED_ALLOCATION_WRITE');
     last.push({kind:'allocation',id:data.id,weaponId:data.weaponId,quantity:data.quantity});
    }else if(p===quarantine&&method==='set'&&data.ownerId===scope){last.push({kind:'quarantine'});}
    else throw Error('WRITE_OUTSIDE_REVIEWED_SINGLE_FARM');
   }
   const tx={get:async ref=>{const s=await t.get(ref);if(ref.path===farm&&typeof s.data==='function'){const current=s.data()?.farm;if(current){D.integer(current.coins,0,Number.MAX_SAFE_INTEGER);D.integer(current.refinementStones??0,0,Number.MAX_SAFE_INTEGER);}beforeHash=nonWeaponHash(current);}return s;},
    set:(ref,data,...args)=>{guard('set',ref,data);t.set(ref,data,...args);return tx;},
    create:(ref,data)=>{guard('create',ref,data);t.create(ref,data);return tx;},
    update:(ref,data)=>{guard('update',ref,data);t.update(ref,data);return tx;},
    delete:()=>{throw Error('MIGRATION_NEVER_DELETES_DOCUMENTS');}};
   return fn(tx);
  },writeAllowed?options:{...options,readOnly:true});
  // Only the final successfully committed callback attempt is evidence, not aborted retries.
  if(last.length)audit.push({committed:true,writes:last});return result;
 }};
}
function reserveAttempt(file,value){const fd=fs.openSync(file,'wx',0o600);try{fs.writeFileSync(fd,JSON.stringify(value,null,2));fs.fsyncSync(fd);}finally{fs.closeSync(fd);}}
module.exports={EXPECTED,ALLOWED_FARM_KEYS,sha,modules,validateEvidence,nativeValue,nonWeaponHash,protectDatabase,reserveAttempt};
