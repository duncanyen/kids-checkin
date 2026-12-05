#!/usr/bin/env node
/** Prepare/review/capture/bind are read-only. Writes require a separate exact final permit. */
const fs = require('node:fs'), path = require('node:path'), cp = require('node:child_process'), crypto = require('node:crypto');
const sha = b => crypto.createHash('sha256').update(b).digest('hex');
function read(file) {
 const s = fs.lstatSync(file);
 if (!s.isFile() || s.isSymbolicLink() || s.size > 32 * 1024 * 1024) throw Error('BOUNDED_REGULAR_FILE_REQUIRED');
 return fs.readFileSync(file);
}
const json = file => JSON.parse(read(file));
function verifySources(root, pins) {
 for (const [name, hash] of Object.entries(pins)) {
  if (!/^(scripts|game-admin)\//.test(name) || name.split('/').some(s => !s || s === '.' || s === '..') ||
      sha(read(path.join(root, name))) !== hash) throw Error('PINNED_SOURCE_CHANGED');
 }
}
if (require.main === module) {
 try { verifySources(path.resolve(__dirname, '..'), json(path.join(__dirname, 'refreshed-second-sources.json')).files); }
 catch { console.error('來源核對停止；未連線或寫入：PINNED_SOURCE_CHANGED'); process.exit(2); }
}
const D = require('../game-admin/functions/domain.cjs'), W = require('../game-admin/functions/weapon-repository.cjs');
const M = require('../game-admin/functions/migrations/weapon-instances.cjs'), Release = require('../game-admin/functions/refinement-release.cjs');
const G = require('./lib/single-farm-migration-guard.cjs'), Policy = require('./lib/refreshed-second-batch-policy.cjs');
const Core = require('./lib/refreshed-second-batch-executor.cjs'), Live = require('./lib/first-batch-live-review.cjs');
const Assets = require('./review-current-batch-weapon-assets.cjs'), Snapshots = require('./snapshot-rebased-second-batch.cjs');
const HEADER_FIELDS = ['ownerId','profileId','groupId','accountId','role','members','schemaVersion','instanceIdVersion',
 'status','generation','revision','counts','fingerprint','hasRefinementStates','completed','allocationCount','validatedCounts',
 'equippedWeapon','equippedBow','equippedMeleeInstanceId','equippedBowInstanceId','createdAt'];
function save(dir, name, value) { fs.writeFileSync(path.join(dir, name), JSON.stringify(value, null, 2) + '\n', {flag: 'wx', mode: 0o600}); }
function output(dir) {
 dir = path.resolve(dir);
 if (fs.existsSync(dir)) throw Error('NEW_PRIVATE_OUTPUT_REQUIRED');
 for (let p = dir;; p = path.dirname(p)) { if (fs.existsSync(path.join(p, '.git'))) throw Error('OUTPUT_OUTSIDE_GIT_REQUIRED'); if (p === path.dirname(p)) break; }
 fs.mkdirSync(dir, {recursive: true, mode: 0o700}); return dir;
}
function parent(dir) {
 const spec = json(path.join(dir, 'operation.private.json'));
 if (spec.mode !== 'REBASED_SECOND_BATCH_WRITE_KIT' || spec.planHash !== Policy.PLAN || spec.batchPlanHash !== Policy.BATCH ||
     D.fingerprint(spec.sourceSha256) !== 'ebec4059eefbb175b1fecbd850dac32e2946cee2a4a77313bea1cf2e34072f17') throw Error('EXACT_HISTORICAL_WRITE_KIT_REQUIRED');
 verifySources(path.join(dir, 'source'), spec.sourceSha256);
 // All historical executable dependencies have been checked before require.
 return require(path.join(dir, 'source/scripts/lib/rebased-second-batch-evidence.cjs')).load(dir);
}
function load(dir) {
 const op = json(path.join(dir, 'operation.private.json')), design = json(path.join(dir, 'design.private.json'));
 if (op.mode !== 'REFRESHED_SECOND_WRITE_KIT' || op.project !== 'homebasedb' || op.database !== '(default)' ||
     op.planHash !== design.planHash || op.batchPlanHash !== design.batch.batchPlanHash) throw Error('EXACT_REFRESHED_KIT_REQUIRED');
 verifySources(path.join(dir, 'source'), op.sourceSha256); Policy.validate(design);
 if (D.fingerprint(design.plan.sourceHashes) !== D.fingerprint(op.sourceSha256)) throw Error('PLAN_SOURCE_BINDING_CHANGED');
 const old = parent(op.parentPrepared);
 if (op.parentOperationHash !== D.fingerprint(old.spec) || design.plan.firstBatchPlanHash !== old.design.plan.firstBatchPlanHash ||
     design.plan.previousBatchReceiptHash !== old.design.plan.previousBatchReceiptHash) throw Error('PARENT_EVIDENCE_CHANGED');
 return {op, design: {...design, batches: [old.old.local.design.batches[0], design.batch]}, old};
}
async function connect(old) {
 Policy.environment(process.env);
 const sdk = require(old.old.spec.sdkLoader);
 const authRequire = require('node:module').createRequire(sdk.resolve('firebase-admin/app'));
 const {GoogleAuth, OAuth2Client} = authRequire('google-auth-library'),{Firestore}=authRequire('@google-cloud/firestore');
 const client = new OAuth2Client({quotaProjectId:'homebasedb',eagerRefreshThresholdMillis:30000});
 const tokens = async () => {
  const access_token=Live.gcloudToken(),info=await client.getTokenInfo(access_token);
  if(!Number.isFinite(info.expiry_date)||info.expiry_date<=Date.now()+30000)throw Error('FRESH_GCLOUD_TOKEN_REQUIRED');
  return{access_token,expiry_date:info.expiry_date,expires_in:Math.floor((info.expiry_date-Date.now())/1000)};
 };
 let db;
 try {
  const initial = await tokens();
  client.setCredentials({access_token: initial.access_token, expiry_date: initial.expiry_date});
  client.refreshHandler = async () => {const t=await tokens();return{access_token:t.access_token,expiry_date:t.expiry_date};};
  const getHeaders = client.getRequestHeaders.bind(client);
  client.getRequestHeaders = async (...args) => { const h = await getHeaders(...args); return typeof h?.entries === 'function' ? Object.fromEntries(h.entries()) : h; };
  const auth = new GoogleAuth({authClient: client, projectId: 'homebasedb', scopes: ['https://www.googleapis.com/auth/cloud-platform']});
  db = new Firestore({projectId:'homebasedb',databaseId:'(default)',auth});
  if (db.projectId !== 'homebasedb' || db.databaseId !== '(default)') throw Error('EXACT_DATABASE_REQUIRED');
  return {db, token: initial.access_token, close: () => db.terminate()};
 } catch (e) { if(db)await db.terminate();throw e; }
}
async function metadata(session, old) {
 const info = await Live.inspect({adcToken: session.token, gcloudToken: Live.gcloudToken(), local: old.old.local});
 const account = cp.execFileSync('gcloud', ['config','get-value','account'], {encoding:'utf8', timeout:30000, stdio:['ignore','pipe','pipe']}).trim().toLowerCase();
 if (!account || D.hash(account) !== info.gcloudPrincipalSha256) throw Error('GCLOUD_TOKEN_ACCOUNT_MISMATCH');
 const statistics = [];
 for (const name of ['Receipt','DailyStone','GiftStone','ChestStone','Economy','Battle','State','FarmSnapshot']) {
  const response = await fetch('https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/asia-east1/functions/gameOpsRefinement' + name,
   {redirect:'error', signal:AbortSignal.timeout(30000), headers:{Authorization:'Bearer ' + session.token,'X-Goog-User-Project':'homebasedb'}});
  if (!response.ok) throw Error('STATISTICS_METADATA_UNAVAILABLE');
  const f = await response.json();
  if (f.state !== 'ACTIVE' || f.serviceConfig?.environmentVariables?.NEXUS_REFINEMENT_STATISTICS_ENABLED !== 'false') throw Error('STATISTICS_NOT_CONFIRMED_CLOSED');
  statistics.push({name:f.name, revision:f.serviceConfig.revision});
 }
 return {runtime:info.runtime, runtimeHash:info.runtimeHash, operatorPrincipalSha256:info.gcloudPrincipalSha256,
  credentialMode:'EXISTING_GCLOUD_OAUTH_NO_ADC', tokenPrincipalVerified:true, permissionsVerified:info.permissionsVerified,
  bucketPrivate:info.bucketPrivate, backupsVerified:info.backupsVerified, statistics};
}
async function releaseAndClaims(db, design, {allowOwn=false}={}) {
 return db.runTransaction(async t => {
  const release = await Release.createReleaseControl({db}).current(t), required = design.plan.requiredRelease;
  if (release.version !== required.version || release.revision !== required.revision ||
      D.fingerprint(release.config.flags) !== D.fingerprint(required.flags) || release.config.allowlist.length !== 1 ||
      W.scope(release.config.allowlist[0]) !== design.plan.originalFarmExcluded) throw Error('LIVE_ADMISSION_CHANGED');
  const first = (await t.get(db.doc('ops_weapon_migration_batch_runs/' + design.plan.firstBatchPlanHash))).data();
  if (first?.status !== 'complete' || first.mode !== 'migrate' || first.planHash !== design.plan.historicalPlanHash ||
      first.batchPlanHash !== design.plan.firstBatchPlanHash || D.fingerprint(first) !== design.plan.previousBatchReceiptHash) throw Error('FIRST_BATCH_RECEIPT_CHANGED');
  const claims = (await t.get(db.collection('ops_weapon_migration_batch_runs').limit(101))).docs;
  if (claims.length >= 101 || claims.some(s => s.id !== design.plan.firstBatchPlanHash && !(allowOwn && s.id === design.batch.batchPlanHash))) throw Error('OTHER_BATCH_ATTEMPT_POSTCHECK_REQUIRED');
  const slot=(await t.get(db.doc('ops_weapon_migration_rollout_slots/second-'+Policy.BATCH))).data();
  if(slot&&(!allowOwn||slot.planHash!==design.planHash||slot.batchPlanHash!==design.batch.batchPlanHash))throw Error('SECOND_BATCH_SLOT_ALREADY_BOUND');
  const identity = (await t.get(db.doc('ops_identity_state/global'))).data();
  if (identity?.ready !== true || identity?.farmReady !== true) throw Error('TRUSTED_BACKEND_NOT_READY');
  return {release, first, ownClaim:claims.find(s => s.id === design.batch.batchPlanHash)?.data() || null};
 }, {readOnly:true});
}
async function inspectFirst(db, original) {
 const first = original.batches[0], results = [];
 for (const binding of first.farms) {
  const row = original.plan.farms.find(r => r.scopeHash === binding.scopeHash);
  if (!row) throw Error('FIRST_FARM_BINDING_MISSING');
  results.push(await db.runTransaction(async t => {
   const fields = [...W.WEAPON_IDS,'weaponSchemaVersion','weaponMigrationState','weaponGeneration','weaponInstanceRevision','equippedWeapon','equippedBow'];
   const docs = await t.getAll(db.doc(row.farmPath), db.doc(W.ownerPath(row.actor)), db.doc('ops_refining_migrations/' + row.scopeHash),
    db.doc('users/' + row.actor.uid), db.doc('groups/' + row.actor.groupId), {fieldMask:[...HEADER_FIELDS,...fields.map(k=>'farm.' + k)]});
   const [farm, owner, journal, profile, group] = docs.map(s => s.data());
   const allocations = (await t.get(db.collection(W.ownerPath(row.actor) + '/allocations').limit(501))).docs.map(s => ({...s.data(), documentId:s.id}));
   const states = (await t.get(db.collection(W.ownerPath(row.actor) + '/states').limit(1))).docs;
   const result = Assets.validateCurrent({row,farm:farm?.farm,h:owner,j:journal,allocations,states,W,D});
   if (profile?.accountId !== row.actor.accountId || profile?.role === 'removed' || !group?.members?.includes(row.actor.accountId)) result.issues.push('FIRST_MEMBERSHIP_CHANGED');
   if ((result.receiptSources || []).length > 50) result.issues.push('RECEIPT_BUDGET_EXCEEDED');
   for (const source of (result.receiptSources || []).slice(0,50)) {
    const r = (await t.get(db.doc('ops_farm_transactions/' + source))).data();
    if (!r || r.uid !== row.actor.uid || r.groupId !== row.actor.groupId || r.accountId !== row.actor.accountId ||
        r.response?.transactionId !== source || r.response?.action !== 'buyWeapon') result.issues.push('PURCHASE_RECEIPT_NOT_VERIFIED');
   }
   return {scopeHash:row.scopeHash,...result};
  }, {readOnly:true}));
 }
 if (results.length !== 5 || results.some(r => r.issues.length)) throw Object.assign(Error('FIRST_BATCH_CURRENT_ASSETS_REQUIRE_REVIEW'), {evidence:results});
 return results;
}
async function inspectLegacy(db, design) {
 const results = [];
 for (const row of design.plan.farms) results.push(await db.runTransaction(async t => {
  const fields = [...W.WEAPON_IDS,'equippedWeapon','equippedBow','weaponSchemaVersion','weaponMigrationState','weaponGeneration'];
  const docs = await t.getAll(db.doc(row.farmPath), db.doc('users/' + row.actor.uid), db.doc('groups/' + row.actor.groupId),
   db.doc(W.ownerPath(row.actor)), db.doc('ops_refining_migrations/' + row.scopeHash),
   db.doc('ops_farm_active/' + D.hash(row.actor.uid + ':' + row.actor.groupId)),
   {fieldMask:[...fields.map(k=>'farm.'+k),'accountId','role','members','result.outcome','ownerId','generation','status']});
  const [f,p,g,h,j,b] = docs, farm = f.data()?.farm, inspection = M.inspect(farm);
  const profiles = (await t.get(db.collection('users').where('accountId','==',row.actor.accountId).select('accountId','role').limit(2))).docs;
  if (profiles.length !== 1 || profiles[0].id !== row.actor.uid || p.data()?.accountId !== row.actor.accountId ||
      p.data()?.role === 'removed' || !g.data()?.members?.includes(row.actor.accountId)) throw Error('CURRENT_MEMBERSHIP_CHANGED');
  if (!inspection.valid || inspection.fingerprint !== row.sourceFingerprint || (farm.weaponSchemaVersion ?? 1) !== 1 ||
      farm.weaponGeneration || farm.weaponMigrationState === 'staging') throw Error('CURRENT_SECOND_WEAPON_SOURCE_CHANGED');
  if (h.exists || j.exists || b.exists && !b.data().result?.outcome) throw Error('EXISTING_OWNER_OR_UNSETTLED_BATTLE');
  for (const name of ['allocations','states']) if ((await t.get(db.collection(W.ownerPath(row.actor)+'/'+name).limit(1))).size) throw Error('ORPHAN_INSTANCE_DATA');
  return {scopeHash:row.scopeHash, readTime:f.readTime.toDate().toISOString(), inspection};
 }, {readOnly:true}));
 return results;
}
async function inspect(session, loaded, {allowOwn=false, legacy=true}={}) {
 const live = await metadata(session, loaded.old), before = await releaseAndClaims(session.db, loaded.design, {allowOwn});
 const first = await inspectFirst(session.db, loaded.old.old.local.design);
 const second = legacy ? await inspectLegacy(session.db, loaded.design) : [];
 const after = await releaseAndClaims(session.db, loaded.design, {allowOwn});
 if (D.fingerprint(before) !== D.fingerprint(after)) throw Error('RELEASE_OR_RECEIPT_CHANGED_DURING_REVIEW');
 return {live:{...live,firstAssetsVerified:true}, first, second, release:after.release, ownClaim:after.ownClaim};
}
function copySources(root, dest, pins) {
 verifySources(root,pins);
 for (const name of Object.keys(pins)) { const target=path.join(dest,'source',name); fs.mkdirSync(path.dirname(target),{recursive:true,mode:0o700}); fs.writeFileSync(target,read(path.join(root,name)),{flag:'wx',mode:0o600}); }
 save(path.join(dest,'source/scripts'),'refreshed-second-sources.json',{schema:1,files:pins});
}
function binding(loaded, proof=null) {
 const design=loaded.design, op=loaded.op;
 return {mode:'REFRESHED_SECOND_FINAL_ENTRY', project:'homebasedb', database:'(default)', farmCount:5,
  planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,operationSpecHash:D.fingerprint(op),
  sourceManifestHash:D.fingerprint(op.sourceSha256),runtimeHash:design.plan.runtimeHash,operatorPrincipalSha256:design.plan.operatorPrincipalSha256,
  previousBatchReceiptHash:design.plan.previousBatchReceiptHash,attemptId:Policy.attemptId(design.batch.batchPlanHash),
  scopes:design.plan.farms.map(r=>({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,sourceFingerprint:r.sourceFingerprint})),
  preflightHash:proof?.proposal.preflightHash ?? null,snapshotProofHash:proof?.proofHash ?? null,
  snapshotArchiveSha256:proof?.proposal.archiveSha256 ?? null,snapshotGeneration:proof?.generation ?? null,
  snapshotExpiresAt:proof?.expiresAt ?? null,offMachineVerified:!!proof};
}
function reviewBinding(loaded, evidence, proof=null, now=Date.now()) {
 const blockers=[];
 if (now>=loaded.design.plan.expiresAt) blockers.push('PLAN_EXPIRED');
 if (evidence.live.runtimeHash!==loaded.design.plan.runtimeHash || evidence.live.operatorPrincipalSha256!==loaded.design.plan.operatorPrincipalSha256) blockers.push('RUNTIME_OR_OPERATOR_CHANGED');
 if (!proof) blockers.push('FRESH_FULL_SNAPSHOTS_AND_OFF_MACHINE_PROOF_REQUIRED');
 else if (now>=proof.expiresAt) blockers.push('SNAPSHOTS_EXPIRED');
 if (evidence.ownClaim) blockers.push('EXISTING_ATTEMPT_POSTCHECK_REQUIRED');
 const bound=binding(loaded,proof);
 return {binding:bound,entryBindingHash:D.fingerprint(bound),blockers};
}
function assertWriteSource(dir, loaded) {
 verifySources(path.join(dir,'source'),loaded.op.sourceSha256);
 if (sha(read(__filename))!==loaded.op.sourceSha256['scripts/refresh-second-batch-entry.cjs']) throw Error('RUNNER_SOURCE_CHANGED');
}
async function main(args=process.argv.slice(2)) {
 process.umask(0o077);
 const operation=args[0],opts={};
 for(let i=1;i<args.length;i+=2){if(!args[i]?.startsWith('--')||!args[i+1]||opts[args[i]])throw Error('EXACT_ARGUMENTS_REQUIRED');opts[args[i]]=args[i+1];}
 if(operation==='prepare') {
  if(Object.keys(opts).sort().join(',')!=='--output,--parent-prepared')throw Error('PREPARE_ARGUMENTS_REQUIRED');
  const root=path.resolve(__dirname,'..'),pins=json(path.join(__dirname,'refreshed-second-sources.json')).files;
  verifySources(root,pins);const previous=path.resolve(opts['--parent-prepared']),old=parent(previous),session=await connect(old);
  try {
   const prior={old,design:old.compatible},evidence=await inspect(session,prior),now=Date.now();
   const design=Policy.renew(old.design,{now,live:evidence.live,sourceHashes:pins,readTimes:evidence.second.map(r=>r.readTime)});
   const dir=output(opts['--output']);copySources(root,dir,pins);save(dir,'design.private.json',design);
   const op={schema:1,mode:'REFRESHED_SECOND_WRITE_KIT',project:'homebasedb',database:'(default)',parentPrepared:previous,
    parentOperationHash:D.fingerprint(old.spec),planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,sourceSha256:pins};
   save(dir,'operation.private.json',op);save(dir,'preparation-review.private.json',evidence);
   const loaded=load(dir),review=reviewBinding(loaded,evidence);save(dir,'entry-review.private.json',review);
   const report={status:'REFRESHED_SECOND_ENTRY_PREPARED_READY_FOR_SNAPSHOT',planHash:design.planHash,batchPlanHash:design.batch.batchPlanHash,
    entryBindingHash:review.entryBindingHash,sourceManifestHash:D.fingerprint(pins),farmCount:5,
    expectedPaidWeapons:design.plan.farms.reduce((n,r)=>n+r.expectedPaidWeapons,0),planExpiresAt:new Date(design.plan.expiresAt).toISOString(),
    firstBatchCurrentAssetsVerified:true,secondBatchLegacyChecksPassed:true,credentialMode:evidence.live.credentialMode,
    historicalLocalAttemptMarkerPreserved:fs.existsSync(path.join(require('node:os').homedir(),'.nexus-refreshed-second-attempt-'+Policy.BATCH+'.json')),
    statisticsAllEightClosed:true,writeExecutorPrepared:true,blockers:review.blockers,freshSnapshotsCreated:false,
    cloudWrites:false,productionWrites:false,migrationAuthorized:false,migrationExecuted:false,featureActivation:false,preparedDirectory:dir};
   save(dir,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
  } finally {await session.close();}
 }
 return await laterOperations(operation,opts);
}
function packageSnapshots({loaded, raw, rows, dir}) {
 const expiresAt=Math.min(raw.binding.expiresAt,loaded.design.plan.expiresAt);
 const bound={...raw.binding,expiresAt,operationSpecHash:D.fingerprint(loaded.op),sourceManifestHash:D.fingerprint(loaded.op.sourceSha256),
  runtimeHash:loaded.design.plan.runtimeHash,operatorPrincipalSha256:loaded.design.plan.operatorPrincipalSha256,
  previousBatchReceiptHash:loaded.design.plan.previousBatchReceiptHash};
 const preflightHash=D.fingerprint(bound),payload=path.join(dir,'payload');fs.mkdirSync(payload,{mode:0o700});
 const summary={...raw.summary,status:'REFRESHED_SECOND_FINAL_PREFLIGHT_PASSED',preflightHash,expiresAt:new Date(expiresAt).toISOString(),
  writeExecutorPrepared:true,offMachineVerified:false};
 save(payload,'preflight-binding.private.json',bound);save(payload,'summary.json',summary);
 save(payload,'design.private.json',{plan:loaded.design.plan,planHash:loaded.design.planHash,batch:loaded.design.batch});
 save(payload,'operation-spec.private.json',loaded.op);save(payload,'source-manifest.private.json',loaded.op.sourceSha256);
 rows.forEach((row,i)=>save(payload,`farm-${String(i+1).padStart(3,'0')}.full.private.json`,row));
 const files=fs.readdirSync(payload).sort(),manifest={schema:1,planHash:loaded.design.planHash,batchPlanHash:loaded.design.batch.batchPlanHash,
  preflightHash,expiresAt:summary.expiresAt,entries:files.map(name=>{const b=read(path.join(payload,name));return{path:name,bytes:b.length,sha256:sha(b)};})};
 save(payload,'manifest.private.json',manifest);
 const archive=path.join(dir,'second-batch-final-snapshots.private.tar.gz');
 cp.execFileSync('tar',['--sort=name','--mtime=@0','--owner=0','--group=0','--numeric-owner','-czf',archive,'-C',payload,'.'],{stdio:['ignore','ignore','pipe'],timeout:45000});
 const bytes=read(archive),hash=sha(bytes),uri='gs://homebasedb-refinement-backup-476832900272/weapon-migration-snapshots/'+loaded.design.planHash+'/'+loaded.design.batch.batchPlanHash+'/'+preflightHash+'/'+hash+'.tar.gz';
 const proposal={schema:1,status:'REFRESHED_SECOND_SNAPSHOT_UPLOAD_PROPOSAL_ONLY',planHash:loaded.design.planHash,batchPlanHash:loaded.design.batch.batchPlanHash,
  preflightHash,expiresAt:summary.expiresAt,fileCountIncludingManifest:11,archiveBytes:bytes.length,archiveSha256:hash,
  manifestSha256:sha(read(path.join(payload,'manifest.private.json'))),archivePath:archive,proposedUri:uri,
  uploadCommandArguments:['gcloud','storage','cp',archive,uri,'--if-generation-match=0','--billing-project=homebasedb'],
  cloudWrites:false,productionWrites:false,uploadExecuted:false,migrationAuthorized:false,migrationExecuted:false,featureActivation:false};
 proposal.uploadProposalHash=D.fingerprint(proposal);save(dir,'upload-proposal.json',proposal);return proposal;
}
function unpack(file) {
 const code=`import base64,json,sys,tarfile
allowed={'manifest.private.json','summary.json','preflight-binding.private.json','design.private.json','operation-spec.private.json','source-manifest.private.json'}|{f'farm-{i:03d}.full.private.json' for i in range(1,6)}
files={};total=0
with tarfile.open(sys.argv[1],'r:gz') as archive:
 for member in archive:
  if member.isdir() and member.name in ('.','./'):continue
  name=member.name.removeprefix('./')
  if not member.isfile() or name not in allowed or name in files or member.size<0 or member.size>8388608:raise ValueError('unsafe member')
  total+=member.size
  if total>33554432:raise ValueError('archive too large')
  files[name]=base64.b64encode(archive.extractfile(member).read()).decode()
if set(files)!=allowed:raise ValueError('exact eleven files required')
print(json.dumps(files))`;
 let entries;try{entries=JSON.parse(cp.execFileSync('python3',['-c',code,file],{stdio:['ignore','pipe','pipe'],timeout:45000,maxBuffer:48*1024*1024}));}
 catch{throw Error('UNSAFE_OR_INCOMPLETE_ELEVEN_FILE_ARCHIVE');}
 return Object.fromEntries(Object.entries(entries).map(([k,v])=>[k,Buffer.from(v,'base64')]));
}
function baseOperation(op){const {freshInputs,...base}=op;return base;}
function validatePackage(loaded,packageDir,archiveFile) {
 const proposal=json(path.join(packageDir,'upload-proposal.json')),{uploadProposalHash,...body}=proposal;
 const bytes=read(archiveFile);
 const expectedUri='gs://homebasedb-refinement-backup-476832900272/weapon-migration-snapshots/'+loaded.design.planHash+'/'+loaded.design.batch.batchPlanHash+'/'+proposal.preflightHash+'/'+proposal.archiveSha256+'.tar.gz';
 if(D.fingerprint(body)!==uploadProposalHash||proposal.planHash!==loaded.design.planHash||proposal.batchPlanHash!==loaded.design.batch.batchPlanHash||
  proposal.proposedUri!==expectedUri||proposal.fileCountIncludingManifest!==11||sha(bytes)!==proposal.archiveSha256||bytes.length!==proposal.archiveBytes)throw Error('PACKAGE_PROPOSAL_OR_ARCHIVE_CHANGED');
 const files=unpack(archiveFile),parse=name=>JSON.parse(files[name]),manifest=parse('manifest.private.json');
 if(sha(files['manifest.private.json'])!==proposal.manifestSha256||manifest.entries.length!==10||new Set(manifest.entries.map(r=>r.path)).size!==10||
  manifest.preflightHash!==proposal.preflightHash||manifest.planHash!==proposal.planHash||manifest.batchPlanHash!==proposal.batchPlanHash||manifest.expiresAt!==proposal.expiresAt)throw Error('MANIFEST_BINDING_CHANGED');
 for(const e of manifest.entries)if(e.path==='manifest.private.json'||!files[e.path]||sha(files[e.path])!==e.sha256||files[e.path].length!==e.bytes)throw Error('PACKAGE_FILE_HASH_MISMATCH');
 const binding=parse('preflight-binding.private.json'),spec=parse('operation-spec.private.json'),design=parse('design.private.json'),summary=parse('summary.json');
 if(D.fingerprint(binding)!==proposal.preflightHash||D.fingerprint(spec)!==D.fingerprint(baseOperation(loaded.op))||
  D.fingerprint(design.plan)!==loaded.design.planHash||design.batch.batchPlanHash!==loaded.design.batch.batchPlanHash||
  D.fingerprint(design)!==D.fingerprint({plan:loaded.design.plan,planHash:loaded.design.planHash,batch:loaded.design.batch})||
  D.fingerprint(parse('source-manifest.private.json'))!==D.fingerprint(loaded.op.sourceSha256)||binding.operationSpecHash!==D.fingerprint(spec)||
  binding.sourceManifestHash!==D.fingerprint(loaded.op.sourceSha256)||binding.runtimeHash!==loaded.design.plan.runtimeHash||
  binding.operatorPrincipalSha256!==loaded.design.plan.operatorPrincipalSha256||binding.previousBatchReceiptHash!==loaded.design.plan.previousBatchReceiptHash||
  summary.status!=='REFRESHED_SECOND_FINAL_PREFLIGHT_PASSED'||summary.preflightHash!==proposal.preflightHash||summary.localFullFarmSnapshots!==5||
  summary.productionWrites!==false||summary.migrationExecuted!==false||summary.migrationAuthorized!==false||binding.scopes?.length!==5)throw Error('OFF_MACHINE_PLAN_SOURCE_OR_REVIEW_CHANGED');
 const times=[];
 for(let i=0;i<5;i++){
  const row=loaded.design.plan.farms[i],b=binding.scopes[i],saved=parse(`farm-${String(i+1).padStart(3,'0')}.full.private.json`),s=saved.snapshot;
  if(b.scopeHash!==row.scopeHash||b.farmPlanHash!==row.farmPlanHash||b.sourceFingerprint!==row.sourceFingerprint||
   saved.scopeHash!==row.scopeHash||sha(JSON.stringify(s))!==saved.sha256||b.snapshotSha256!==saved.sha256||
   s.project!=='homebasedb'||s.database!=='(default)'||s.planHash!==loaded.design.planHash||s.batchPlanHash!==loaded.design.batch.batchPlanHash||
   s.farmPlanHash!==row.farmPlanHash||s.sourceFingerprint!==row.sourceFingerprint||D.fingerprint(s.actor)!==D.fingerprint(row.actor)||
   s.readTime!==b.readTime||s.updateTime!==b.updateTime||!Number.isFinite(Date.parse(s.updateTime))||Date.parse(s.updateTime)>Date.parse(s.readTime)||
   !M.inspect(s.fullFarm).valid||M.inspect(s.fullFarm).fingerprint!==row.sourceFingerprint||
   (s.fullFarm.weaponSchemaVersion??1)!==1||s.fullFarm.weaponGeneration||s.fullFarm.weaponMigrationState==='staging')throw Error('FULL_FARM_SNAPSHOT_BINDING_CHANGED');
  D.integer(s.fullFarm.coins,0,Number.MAX_SAFE_INTEGER);D.integer(s.fullFarm.refinementStones??0,0,Number.MAX_SAFE_INTEGER);
  times.push(Date.parse(s.readTime));
 }
 const expiresAt=Math.min(...times.map(t=>t+900000),loaded.design.plan.expiresAt);
 if(times.some(t=>!Number.isFinite(t)||t>Date.now()+300000)||binding.expiresAt!==expiresAt||proposal.expiresAt!==new Date(expiresAt).toISOString()||summary.expiresAt!==proposal.expiresAt)throw Error('SNAPSHOT_EXPIRY_CHANGED');
 return{proposal,expiresAt};
}
async function remoteDownload(loaded,packageDir,proofDir,token) {
 const local=validatePackage(loaded,packageDir,path.join(packageDir,'second-batch-final-snapshots.private.tar.gz'));
 const {proposal}=local,tail=proposal.proposedUri.slice('gs://'.length),split=tail.indexOf('/'),bucket=tail.slice(0,split),name=tail.slice(split+1);
 const url='https://storage.googleapis.com/storage/v1/b/'+bucket+'/o/'+encodeURIComponent(name);
 const headers={Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'};
 const response=await fetch(url,{headers,redirect:'error',signal:AbortSignal.timeout(45000)});
 if(!response.ok)throw Error('UPLOADED_OBJECT_NOT_AVAILABLE');const object=await response.json();
 if(object.bucket!==bucket||object.name!==name||!/^\d+$/.test(String(object.generation))||String(object.size)!==String(proposal.archiveBytes))throw Error('REMOTE_OBJECT_METADATA_MISMATCH');
 const media=await fetch(url+'?alt=media&generation='+object.generation,{headers,redirect:'error',signal:AbortSignal.timeout(45000)});
 if(!media.ok||Number(media.headers.get('content-length'))>32*1024*1024)throw Error('REMOTE_GENERATION_READBACK_FAILED');
 const reader=media.body.getReader(),chunks=[];let total=0;
 for(;;){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;if(total>proposal.archiveBytes||total>32*1024*1024){await reader.cancel();throw Error('REMOTE_ARCHIVE_TOO_LARGE');}chunks.push(Buffer.from(value));}
 const bytes=Buffer.concat(chunks);
 if(sha(bytes)!==proposal.archiveSha256||crypto.createHash('md5').update(bytes).digest('base64')!==object.md5Hash)throw Error('REMOTE_READBACK_HASH_MISMATCH');
 fs.writeFileSync(path.join(proofDir,'readback.private.tar.gz'),bytes,{flag:'wx',mode:0o600});
 validatePackage(loaded,packageDir,path.join(proofDir,'readback.private.tar.gz'));save(proofDir,'object.json',object);
 const verification={status:'REFRESHED_SECOND_SNAPSHOT_OFF_MACHINE_VERIFIED',generation:String(object.generation),
  archiveSha256:proposal.archiveSha256,uploadProposalHash:proposal.uploadProposalHash,verifiedFilesIncludingManifest:11,
  preflightHash:proposal.preflightHash,expiresAt:proposal.expiresAt,expiredAtVerification:Date.now()>=local.expiresAt,
  cloudWrites:false,productionWrites:false,migrationExecuted:false,featureActivation:false};
 save(proofDir,'verification.json',verification);return verification;
}
function localProof(loaded) {
 const f=loaded.op.freshInputs;if(!f)return null;
 const saved=validatePackage(loaded,f.packageDir,path.join(f.proofDir,'readback.private.tar.gz')),object=json(path.join(f.proofDir,'object.json')),
  verification=json(path.join(f.proofDir,'verification.json'));
 if(verification.status!=='REFRESHED_SECOND_SNAPSHOT_OFF_MACHINE_VERIFIED'||verification.verifiedFilesIncludingManifest!==11||
  verification.archiveSha256!==saved.proposal.archiveSha256||verification.uploadProposalHash!==saved.proposal.uploadProposalHash||
  verification.preflightHash!==saved.proposal.preflightHash||!/^\d+$/.test(String(object.generation))||String(object.generation)!==String(verification.generation)||
  'gs://'+object.bucket+'/'+object.name!==saved.proposal.proposedUri||String(object.size)!==String(saved.proposal.archiveBytes)||
  object.md5Hash!==crypto.createHash('md5').update(read(path.join(f.proofDir,'readback.private.tar.gz'))).digest('base64'))throw Error('GENERATION_PROOF_CHANGED');
 return{...saved,generation:String(object.generation),proofHash:D.fingerprint({object,verification}),object};
}
async function recheckRemote(proof,token) {
 const url='https://storage.googleapis.com/storage/v1/b/'+proof.object.bucket+'/o/'+encodeURIComponent(proof.object.name)+'?generation='+proof.generation;
 const response=await fetch(url,{headers:{Authorization:'Bearer '+token,'X-Goog-User-Project':'homebasedb'},redirect:'error',signal:AbortSignal.timeout(45000)});
 if(!response.ok)throw Error('BOUND_REMOTE_GENERATION_UNAVAILABLE');const object=await response.json();
 if(String(object.generation)!==proof.generation||object.md5Hash!==proof.object.md5Hash||String(object.size)!==String(proof.proposal.archiveBytes))throw Error('BOUND_REMOTE_GENERATION_CHANGED');
}
async function laterOperations(operation,opts){
 if(!['review','capture','verify-upload','bind','migrate','resume','postcheck','rollback-review'].includes(operation))throw Error('UNRECOGNIZED_OPERATION');
 const expected={review:'--prepared-dir',capture:'--output,--prepared-dir',
  'verify-upload':'--output,--package-dir,--prepared-dir',bind:'--output,--package-dir,--prepared-dir,--proof-dir',
  migrate:'--prepared-dir',resume:'--prepared-dir',postcheck:'--prepared-dir','rollback-review':'--prepared-dir'}[operation];
 if(Object.keys(opts).sort().join(',')!==expected)throw Error('EXACT_OPERATION_ARGUMENTS_REQUIRED');
 const dir=fs.realpathSync(opts['--prepared-dir']),loaded=load(dir);assertWriteSource(dir,loaded);
 if(operation==='bind'){
  if(loaded.op.freshInputs)throw Error('BIND_FROM_BASE_KIT_ONLY');
  const dest=output(opts['--output']);copySources(path.join(dir,'source'),dest,loaded.op.sourceSha256);
  save(dest,'design.private.json',{plan:loaded.design.plan,planHash:loaded.design.planHash,batch:loaded.design.batch});
  const op={...loaded.op,freshInputs:{packageDir:fs.realpathSync(opts['--package-dir']),proofDir:fs.realpathSync(opts['--proof-dir'])}};
  save(dest,'operation.private.json',op);const final=load(dest),proof=localProof(final);
  const report={status:'REFRESHED_SECOND_FINAL_BINDING_PREPARED_NOT_AUTHORIZED',planHash:final.design.planHash,
   batchPlanHash:final.design.batch.batchPlanHash,offMachineVerified:true,snapshotExpiresAt:new Date(proof.expiresAt).toISOString(),
   snapshotExpired:Date.now()>=proof.expiresAt,productionWrites:false,migrationExecuted:false,featureActivation:false,preparedDirectory:dest};
  save(dest,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }
 const write=['migrate','resume'].includes(operation),proof=localProof(loaded);
 let reviewed;
 if(write){reviewed=json(path.join(dir,'entry-review.private.json'));Policy.approval(process.env,reviewed.entryBindingHash,operation);
  if(reviewed.blockers.length||!proof||Date.now()>=proof.expiresAt||D.fingerprint(binding(loaded,proof))!==reviewed.entryBindingHash)throw Error('FRESH_FINAL_REVIEW_REQUIRED');}
 const run=output(path.join(dir,'runs',operation+'-'+Date.now()+'-'+process.pid)),session=await connect(loaded.old);
 try{
  if(operation==='postcheck'||operation==='rollback-review'){
   const result=await Core.createExecutor({db:session.db,design:loaded.design,batchNumber:2,project:'homebasedb',productionReadOnly:true}).postcheck();
   const claim=(await session.db.doc('ops_weapon_migration_batch_runs/'+loaded.design.batch.batchPlanHash).get()).data()||null;
   save(run,'postcheck.private.json',{result,claim});const report={status:operation==='rollback-review'?'CONDITIONAL_ROLLBACK_REVIEW_ONLY':result.complete&&claim?.status==='complete'?'REFRESHED_SECOND_POSTCHECK_PASSED':'REFRESHED_SECOND_POSTCHECK_REVIEW_REQUIRED',
    checkedFarms:result.results.length,byState:result.results.reduce((a,r)=>(a[r.status]=(a[r.status]||0)+1,a),{}),claimStatus:claim?.status||null,
    conditionalRollback:operation==='rollback-review'?{farms:result.results.map(r=>({scopeHash:r.scopeHash,status:r.status,eligible:r.rollbackEligible===true})),
     rollbackExecuted:false,separateApprovalAndWriteEntryRequired:true,noWholeFarmRestore:true}:undefined,
    productionWrites:false,migrationExecuted:false,featureActivation:false,runDirectory:run};save(run,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
  }
  if(operation==='verify-upload'){
   const out=output(opts['--output']),report=await remoteDownload(loaded,fs.realpathSync(opts['--package-dir']),out,session.token);
   console.log(JSON.stringify({...report,proofDirectory:out},null,2));return report;
  }
  const evidence=await inspect(session,loaded,{allowOwn:operation==='resume',legacy:operation!=='resume'});save(run,'review-evidence.private.json',evidence);
  if(evidence.live.runtimeHash!==loaded.design.plan.runtimeHash||evidence.live.operatorPrincipalSha256!==loaded.design.plan.operatorPrincipalSha256)throw Error('RUNTIME_OR_OPERATOR_CHANGED');
  if(Date.now()>=loaded.design.plan.expiresAt)throw Error('PLAN_EXPIRED');
  if(proof)await recheckRemote(proof,session.token);
  if(operation==='capture'){
   if(proof)throw Error('CAPTURE_FROM_BASE_KIT_ONLY');const out=output(opts['--output']),rows=[];
   const raw=await Snapshots.collect({db:session.db,design:loaded.design,M:{D,W,Inspector:M,Release},nativeValue:G.nativeValue,
    onRow:row=>rows.push(row)});
   const proposal=packageSnapshots({loaded,raw,rows,dir:out});save(run,'capture-proposal.json',proposal);console.log(JSON.stringify(proposal,null,2));return proposal;
  }
  const current=reviewBinding(loaded,evidence,proof);
  if(operation==='review'){
   save(run,'entry-review.private.json',current);const target=path.join(dir,'entry-review.private.json');
   if(!fs.existsSync(target))save(dir,'entry-review.private.json',current);
   else if(D.fingerprint(json(target))!==D.fingerprint(current))throw Error('REVIEW_CHANGED_USE_NEW_BINDING');
   const report={status:current.blockers.length?'REFRESHED_SECOND_ENTRY_READY_FOR_SNAPSHOT':'REFRESHED_SECOND_FINAL_READY_FOR_SEPARATE_APPROVAL',
    planHash:loaded.design.planHash,batchPlanHash:loaded.design.batch.batchPlanHash,entryBindingHash:current.entryBindingHash,
    sourceManifestHash:D.fingerprint(loaded.op.sourceSha256),farmCount:5,blockers:current.blockers,
    snapshotExpiresAt:proof?new Date(proof.expiresAt).toISOString():null,productionWrites:false,migrationAuthorized:false,
    migrationExecuted:false,featureActivation:false,runDirectory:run};save(run,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
  }
  const permit=Policy.admit({binding:reviewed.binding,entryBindingHash:reviewed.entryBindingHash,design:loaded.design,live:evidence.live,operation});
  D.requestId(reviewed.binding.attemptId); // Validate before reserving any local attempt or invoking the writer.
  const marker=path.join(require('node:os').homedir(),'.nexus-refreshed-second-v2-attempt-'+Policy.BATCH+'.json');
  if(operation==='migrate')G.reserveAttempt(marker,{entryBindingHash:reviewed.entryBindingHash,attemptId:reviewed.binding.attemptId,runDirectory:run});
  else{const old=json(marker);if(old.entryBindingHash!==reviewed.entryBindingHash||old.attemptId!==reviewed.binding.attemptId)throw Error('EXACT_ORIGINAL_ATTEMPT_REQUIRED');}
  save(run,'approval.private.json',{operation,entryBindingHash:reviewed.entryBindingHash,attemptId:reviewed.binding.attemptId});
  const result=await Core.createExecutor({db:session.db,design:loaded.design,batchNumber:2,project:'homebasedb',productionPermit:permit,
   hook:async()=>{load(dir);if(Date.now()>=proof.expiresAt)throw Error('SNAPSHOT_EXPIRED');}}).run({attemptId:reviewed.binding.attemptId,
    resumeConfirmation:operation==='resume'?'CONFIRM_REVIEWED_SAME_BATCH_STAGING':null});
  save(run,'result.private.json',result);const farmWrites=result.assetAudit.flatMap(r=>r.writes).filter(r=>r.kind==='farm');
  const report={status:result.complete?'REFRESHED_SECOND_MIGRATION_VERIFIED':'POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY',
   planHash:loaded.design.planHash,batchPlanHash:loaded.design.batch.batchPlanHash,entryBindingHash:reviewed.entryBindingHash,
   complete:result.complete,farmCount:5,nonWeaponFieldsPreserved:farmWrites.length?farmWrites.every(r=>r.unchanged):null,
   committedAssetTransactions:result.assetAudit.length,productionWrites:true,migrationExecuted:result.assetAudit.length>0,
   featureActivation:false,automaticRetry:false,automaticRollback:false,runDirectory:run};save(run,'summary.json',report);console.log(JSON.stringify(report,null,2));return report;
 }catch(e){save(run,'failure.json',{operation,code:String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160),productionWritesUnknown:write,automaticRetry:false,automaticRollback:false});throw e;}
 finally{await session.close();}
}
if(require.main===module)main().catch(e=>{console.error('第二批新入口停止；不自動移轉或重送：'+String(e.code||e.message).replace(/[^A-Z0-9_: -]/gi,'').slice(0,160));process.exitCode=2;});
module.exports={read,json,sha,verifySources,parent,load,output,save,connect,metadata,releaseAndClaims,inspectFirst,inspectLegacy,inspect,
 copySources,binding,reviewBinding,packageSnapshots,validatePackage,localProof,unpack,baseOperation,main};
