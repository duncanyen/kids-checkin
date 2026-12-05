/** Dynamic expiry produces a NEW plan and permit; old approval never carries forward. */
const D = require('../../game-admin/functions/domain.cjs');
const R = require('../prepare-rebased-second-batch.cjs');
const W = require('../../game-admin/functions/weapon-repository.cjs');
const M = require('../../game-admin/functions/migrations/weapon-instances.cjs');
const PLAN = '526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e';
const BATCH = '9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a';
const SCOPES = Object.freeze([
 '36a9588dd0e1d9d970c80af6728e08ad2c1cc179dcb2d66c09169c782121ea3b',
 '3893db022aba0b37afba63dd8193ec4f334105f8efe028b79cceef0cdc23b140',
 '441e0703903e5c8e8ba0c152071c2c5245ded46c39a491b9f501e7725381d046',
 '617289e30a4d9781e9a51df2df6e17b5cae6adc70f6960949d37a96999642fa2',
 '7523ebd0cc3668b098b795c7dfede392ab61c182f6f913aa6fa761af0ee6fb93'
]);
const permits = new WeakMap();
const hex = v => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
function attemptId(batchHash) {
 if(!hex(batchHash))throw Error('VALID_BATCH_HASH_REQUIRED');
 return D.requestId('second-v2-' + batchHash);
}
function environment(env) {
 if (env.FIRESTORE_EMULATOR_HOST || env.FIREBASE_AUTH_EMULATOR_HOST) throw Error('PRODUCTION_REJECTS_EMULATOR');
 for (const k of ['GOOGLE_CLOUD_PROJECT', 'GCLOUD_PROJECT']) if (env[k] && env[k] !== 'homebasedb') throw Error('ENV_PROJECT_MISMATCH');
 if (env.FIRESTORE_DATABASE_ID && env.FIRESTORE_DATABASE_ID !== '(default)') throw Error('ENV_DATABASE_MISMATCH');
}
function validate(design) {
 R.validateDesign(design);
 const p = design.plan;
 if (p.parentRebasedPlanHash !== PLAN || p.parentRebasedBatchPlanHash !== BATCH ||
     p.project !== 'homebasedb' || p.database !== '(default)' || p.batchNumber !== 2 ||
     p.farms.length !== 5 || !Number.isSafeInteger(p.createdAt) || p.expiresAt !== p.createdAt + 86400000 ||
     D.fingerprint(p.farms.map(r => r.scopeHash)) !== D.fingerprint(SCOPES) ||
     design.batch.batchNumber !== 2 || design.batch.farms.length !== 5 ||
     p.farms.some((r,i) => W.scope(r.actor) !== r.scopeHash || W.farmPath(r.actor) !== r.farmPath ||
      D.fingerprint(design.batch.farms[i]) !== D.fingerprint({scopeHash:r.scopeHash,farmPlanHash:r.farmPlanHash,generation:r.generation}))) throw Error('EXACT_REFRESHED_SECOND_FIVE_REQUIRED');
 for(const r of p.farms){const inspected=M.inspect({...r.expectedCounts,equippedWeapon:r.equippedWeapon,equippedBow:r.equippedBow});
  if(!inspected.valid||inspected.fingerprint!==r.sourceFingerprint||inspected.total!==r.expectedPaidWeapons||inspected.allocationCount!==r.expectedAllocationCount)throw Error('PLANNED_WEAPONS_OR_EQUIPMENT_CHANGED');}
 return design;
}
function renew(parent, {now, live, sourceHashes, readTimes}) {
 R.validateDesign(parent);
 if (parent.planHash !== PLAN || parent.batch.batchPlanHash !== BATCH ||
     D.fingerprint(parent.plan.farms.map(r => r.scopeHash)) !== D.fingerprint(SCOPES)) throw Error('EXACT_PARENT_REBASE_REQUIRED');
 if (!Number.isSafeInteger(now) || readTimes.length !== 5 || readTimes.some(t => !Number.isFinite(Date.parse(t)) || now - Date.parse(t) > 300000 || Date.parse(t) > now + 300000)) throw Error('FRESH_REVIEW_REQUIRED');
 const context = {parentPlanHash: PLAN, now, runtimeHash: live.runtimeHash, operatorPrincipalSha256: live.operatorPrincipalSha256, sourceHashes};
 const farms = parent.plan.farms.map((r, i) => {
  const row = {actor: r.actor, scopeHash: r.scopeHash, farmPath: r.farmPath, sourceFingerprint: r.sourceFingerprint,
   expectedCounts: r.expectedCounts, expectedPaidWeapons: r.expectedPaidWeapons, expectedAllocationCount: r.expectedAllocationCount,
   equippedWeapon: r.equippedWeapon, equippedBow: r.equippedBow, readTime: readTimes[i],
   historicalFarmPlanHash: r.farmPlanHash, generation: 'migrate-' + D.fingerprint([context, r.scopeHash])};
  return {...row, farmPlanHash: D.fingerprint(row)};
 });
 const plan = {...parent.plan, kind: 'refreshed-second-batch-write-review', createdAt: now, expiresAt: now + 86400000,
  parentRebasedPlanHash: PLAN, parentRebasedBatchPlanHash: BATCH, runtimeHash: live.runtimeHash,
  operatorPrincipalSha256: live.operatorPrincipalSha256, sourceHashes, farms,
  policy: {...parent.plan.policy, writeExecutorPrepared: true, migrationAuthorized: false, admissionAuthorized: false}};
 const planHash = D.fingerprint(plan), body = {designPlanHash: planHash, batchNumber: 2,
  farms: farms.map(r => ({scopeHash: r.scopeHash, farmPlanHash: r.farmPlanHash, generation: r.generation})), authorized: false};
 return validate({plan, planHash, batch: {...body, batchPlanHash: D.fingerprint(body)}});
}
function approval(env, bindingHash, operation) {
 const key = operation === 'resume' ? 'NEXUS_REFRESHED_SECOND_RESUME_APPROVAL' : 'NEXUS_REFRESHED_SECOND_MIGRATION_APPROVAL';
 const prefix = operation === 'resume' ? 'APPROVE_REFRESHED_SECOND_RESUME:' : 'APPROVE_REFRESHED_SECOND_MIGRATION:';
 if (env[key] !== prefix + bindingHash) throw Error('SEPARATE_EXACT_ENTRY_APPROVAL_REQUIRED');
}
function admit({binding, entryBindingHash, design, live, operation, env = process.env, now = Date.now()}) {
 environment(env); validate(design); approval(env, entryBindingHash, operation);
 D.requestId(binding.attemptId);
 if (!['migrate', 'resume'].includes(operation) || D.fingerprint(binding) !== entryBindingHash ||
     binding.mode !== 'REFRESHED_SECOND_FINAL_ENTRY' || binding.planHash !== design.planHash ||
     binding.batchPlanHash !== design.batch.batchPlanHash || binding.farmCount !== 5 ||
     binding.attemptId !== attemptId(design.batch.batchPlanHash) ||
     binding.operatorPrincipalSha256 !== live.operatorPrincipalSha256 || binding.runtimeHash !== live.runtimeHash ||
     binding.operatorPrincipalSha256 !== design.plan.operatorPrincipalSha256 || binding.runtimeHash !== design.plan.runtimeHash ||
     binding.sourceManifestHash !== D.fingerprint(design.plan.sourceHashes) ||
     !live.permissionsVerified || !live.bucketPrivate || !live.backupsVerified || !live.firstAssetsVerified ||
     binding.previousBatchReceiptHash !== design.plan.previousBatchReceiptHash ||
     !binding.offMachineVerified || !/^\d+$/.test(binding.snapshotGeneration || '') ||
     ['operationSpecHash','sourceManifestHash', 'snapshotArchiveSha256', 'snapshotProofHash', 'preflightHash'].some(k => !hex(binding[k])) ||
     !Number.isSafeInteger(binding.snapshotExpiresAt) || now >= binding.snapshotExpiresAt ||
     binding.snapshotExpiresAt > now + 900000 || binding.snapshotExpiresAt > design.plan.expiresAt || now >= design.plan.expiresAt) throw Error('COMPLETE_FRESH_ENTRY_REQUIRED');
 if (D.fingerprint(binding.scopes) !== D.fingerprint(design.plan.farms.map(r => ({scopeHash: r.scopeHash, farmPlanHash: r.farmPlanHash, sourceFingerprint: r.sourceFingerprint})))) throw Error('FIVE_SCOPES_CHANGED');
 const permit = Object.freeze({entryBindingHash});
 permits.set(permit, {...structuredClone(binding), planExpiresAt: design.plan.expiresAt});
 return permit;
}
function check(permit, {design, batchNumber, project, db, operation = 'migrate', attemptId, now = Date.now(), env = process.env}) {
 environment(env); validate(design);
 const p = permits.get(permit);
 if (!p || operation !== 'migrate' || project !== 'homebasedb' || db.projectId !== project || db.databaseId !== '(default)' ||
     batchNumber !== 2 || design.planHash !== p.planHash || design.batch.batchPlanHash !== p.batchPlanHash ||
     attemptId && attemptId !== p.attemptId || now >= p.snapshotExpiresAt || now >= p.planExpiresAt ||
     design.plan.previousBatchReceiptHash !== p.previousBatchReceiptHash) throw Error('TRUSTED_REFRESHED_PERMIT_REQUIRED');
 return p;
}
module.exports = {PLAN, BATCH, SCOPES, environment, validate, renew, admit, check, approval, attemptId};
