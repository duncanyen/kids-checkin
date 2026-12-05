#!/usr/bin/env python3
"""Review the user's seven selected farms; only legacy farms enter a migration candidate.

Does not migrate, upload, deploy, grant claims, or change release admission.
Original batch ordering is superseded by this explicit selection for the third cohort.
"""
import argparse
import collections
import hashlib
import importlib.util
import json
import os
from pathlib import Path

THIRD_HELPER_SHA256 = '760b8e8857c22aa24895d1cb3ae4b59991a299b515deab1ace3bdcbea75e5d47'
REQUESTED = [
    {'groupId': 'wJOpq0uAnXvO4ezZ1IK9', 'accountId': account}
    for account in ['cindy', 'duncan', 'ethan', 'nelson']
] + [
    {'groupId': 'SJxQm2XqOt7pl366Igcg', 'accountId': account}
    for account in ['Nick', 'mama', 'papa']
]


def helpers():
    file = Path(__file__).with_name('review-third-farm-batch-readonly.py')
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 1024 * 1024 or hashlib.sha256(file.read_bytes()).hexdigest() != THIRD_HELPER_SHA256:
        raise ValueError('PINNED_THIRD_READ_ONLY_HELPER_CHANGED')
    spec = importlib.util.spec_from_file_location('third_readonly', file)
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)
    return T, T.helper()


def resolve(M, reader, farm_map):
    profiles = collections.defaultdict(list)
    for raw in reader.query('users', ['accountId', 'role']):
        doc = M.document(raw)
        if doc.get('accountId') and doc.get('role') != 'removed':
            profiles[doc['accountId']].append(raw['name'].rsplit('/', 1)[1])
    rows = []
    for index, requested in enumerate(REQUESTED, 1):
        group, account = requested['groupId'], requested['accountId']
        path = f'groups/{group}/users/{account}'
        current = farm_map.get(path)
        row = {**requested, 'requestOrder': index, 'farmPath': path, 'actor': None,
               'scopeHash': None, 'schema': (current or {}).get('schema', 'missing'), 'issues': []}
        if len(profiles[account]) != 1:
            row['issues'].append('PROFILE_MAPPING_AMBIGUOUS_OR_MISSING')
        else:
            actor = {'uid': profiles[account][0], 'groupId': group, 'accountId': account}
            if not actor['uid'] or '/' in actor['uid']:
                raise ValueError('SAFE_PROFILE_ID_REQUIRED')
            row['actor'], row['scopeHash'] = actor, M.scope(actor)
            if current and current.get('actor') != actor:
                row['issues'].append('CURRENT_PROFILE_MAPPING_CHANGED')
        if current is None:
            row['issues'].append('REQUESTED_FARM_NOT_FOUND')
        rows.append(row)
    return rows


def review(T, M, reader, local):
    inventory, private = M.review(reader, local['second'], local['first'])
    farm_map = {r['farmPath']: r for r in private['farms']}
    selected = resolve(M, reader, farm_map)
    prior_rows = local['first'] + local['second']['plan']['farms']
    actors = [r['actor'] for r in prior_rows] + [r['actor'] for r in selected if r['actor']]
    identities = reader.get([p for a in actors for p in ['users/' + a['uid'], 'groups/' + a['groupId']]],
                            mask=['accountId', 'role', 'members'])
    prior_assets = T.review_prior_assets(M, reader, prior_rows, farm_map, identities)
    prior_by_scope = {r['scopeHash']: r for r in prior_assets}
    prior_by_path = {r['farmPath']: r for r in prior_rows}
    original_by_path = {r['farmPath']: r for r in local['original']['plan']['farms']}
    owner_headers = [M.document(raw) for raw in reader.query('ops_weapon_owners', ['ownerId', 'profileId', 'groupId', 'accountId'])]
    legacy_rows = []
    for row in selected:
        if row['actor']:
            row['issues'] += T.membership_issues(row['actor'], identities)
            previous_identity = original_by_path.get(row['farmPath'])
            if previous_identity and previous_identity['actor'] != row['actor']:
                row['issues'].append('PROFILE_CHANGED_SINCE_ORIGINAL_PLAN')
            if any(h.get('groupId') == row['groupId'] and h.get('accountId') == row['accountId'] and
                   (h.get('ownerId') != row['scopeHash'] or h.get('profileId') != row['actor']['uid']) for h in owner_headers):
                row['issues'].append('OTHER_PROFILE_OWNER_RECORD_REQUIRES_REVIEW')
        if row['issues']:
            continue
        if row['schema'] == 'v2':
            previous = prior_by_path.get(row['farmPath'])
            proof = prior_by_scope.get(row['scopeHash'])
            if not previous or previous['scopeHash'] != row['scopeHash'] or not proof or proof['issues']:
                row['issues'].append('EXISTING_V2_MIGRATION_PROOF_REQUIRES_REVIEW')
        elif row['schema'] == 'legacy':
            current = farm_map[row['farmPath']]
            try:
                projected = M.weapon_projection(current['farm'])
            except (ValueError, TypeError):
                row['issues'].append('INVALID_CURRENT_WEAPONS')
                continue
            previous = original_by_path.get(row['farmPath'])
            legacy_rows.append({'actor': row['actor'], 'scopeHash': row['scopeHash'], 'farmPath': row['farmPath'],
                                'sourceFingerprint': previous['sourceFingerprint'] if previous else projected['sourceFingerprint']})
            row['hasOriginal26FarmBaseline'] = previous is not None
        else:
            row['issues'].append('REQUESTED_FARM_SCHEMA_REQUIRES_REVIEW')
    checked = T.third_rows(M, reader, legacy_rows, farm_map, identities)
    checked_by_path = {r['farmPath']: r for r in checked}
    allowlist = {M.scope(a) for a in private['release'].get('allowlist', [])}
    for row in selected:
        row['currentlyAllowlisted'] = row['scopeHash'] in allowlist
        if row['farmPath'] in checked_by_path:
            candidate = checked_by_path[row['farmPath']]
            row['issues'] += candidate['issues']
            row['expectedCounts'] = candidate['expectedCounts']
            row['sourceFingerprint'] = candidate['sourceFingerprint']
            row['sourceChangedSinceOriginalPlan'] = candidate['sourceChangedSinceOriginalPlan']
        elif row['schema'] == 'v2' and row['scopeHash'] in prior_by_scope:
            row['expectedCounts'] = prior_by_scope[row['scopeHash']].get('currentCounts')
        row['issues'] = sorted(set(row['issues']))
        row['readiness'] = ('REVIEW_REQUIRED' if row['issues'] else
                            'ALREADY_MIGRATED_VERIFIED' if row['schema'] == 'v2' else 'MIGRATION_REQUIRED')
    receipts = private['allBatchReceipts']
    first, second = receipts.get(M.FIRST_BATCH), receipts.get(T.SECOND_BATCH)
    slot_path = 'ops_weapon_migration_rollout_slots/second-' + local['second']['plan']['parentRebasedBatchPlanHash']
    slot = reader.get([slot_path], mask=['planHash', 'batchPlanHash', 'attemptId'])[slot_path] or {}
    runtime = M.runtime(reader)
    blockers = []
    if (not inventory['firstBatch']['receiptAndCurrentProjectionChecksPassed'] or
            not inventory['secondBatch']['receiptAndCurrentProjectionChecksPassed'] or
            M.digest(first) != local['second']['plan']['previousBatchReceiptHash'] or M.digest(second) != local['secondReceiptHash']):
        blockers.append('PRIOR_BATCH_RECEIPT_OR_PROJECTION_NOT_VERIFIED')
    if (slot.get('planHash') != T.SECOND_PLAN or slot.get('batchPlanHash') != T.SECOND_BATCH or
            slot.get('attemptId') != (second or {}).get('attemptId')):
        blockers.append('SECOND_SLOT_NOT_BOUND_TO_COMPLETED_RECEIPT')
    if any(r['issues'] for r in prior_assets):
        blockers.append('PRIOR_BATCH_CURRENT_ASSETS_REQUIRE_REVIEW')
    if any(r['issues'] for r in selected):
        blockers.append('SELECTED_FARMS_REQUIRE_REVIEW')
    if any(key not in [M.FIRST_BATCH, T.SECOND_BATCH] for key in receipts):
        blockers.append('OTHER_BATCH_ATTEMPT_POSTCHECK_REQUIRED')
    release, required = private['release'], local['original']['plan']['requiredRelease']
    if (not inventory['currentRelease']['contentHashMatches'] or
            any(release.get(k) != required[k] for k in ['version', 'revision', 'flags']) or
            len(release.get('allowlist', [])) != 1 or
            M.scope(release['allowlist'][0]) != local['original']['plan']['originalFarmExcluded']):
        blockers.append('LIVE_ADMISSION_CHANGED')
    if len(runtime) != 12 or any(r.get('error') or r.get('state') != 'ACTIVE' or
                               (r.get('statistics') != 'false' if r['function'].startswith('gameOpsRefinement') else
                                r.get('releaseControl') != 'true') for r in runtime):
        blockers.append('CURRENT_RUNTIME_GATES_NOT_VERIFIED')
    if inventory['unknownUserDocuments'] or inventory['stagingFarms'] or inventory['ownerDocumentsWithoutObservedFarm']:
        blockers.append('GLOBAL_INVENTORY_REQUIRES_REVIEW')
    migration = [r for r in checked if not r['issues']]
    already = [r for r in selected if r['readiness'] == 'ALREADY_MIGRATED_VERIFIED']
    candidate = None
    if not blockers:
        candidate = {'schema': 1, 'kind': 'user-selected-third-cohort-readonly', 'project': 'homebasedb', 'database': '(default)',
                     'cohortNumber': 3, 'readTime': reader.read_time, 'requestedSelection': REQUESTED,
                     'requestedSelectionHash': M.digest(REQUESTED),
                     'requestedOpeningScopes': [r['actor'] for r in selected],
                     'migrationFarms': migration, 'alreadyMigratedVerifiedScopes': [r['scopeHash'] for r in already],
                     'previousBatchReceiptHashes': {M.FIRST_BATCH: M.digest(first), T.SECOND_BATCH: M.digest(second)},
                     'currentRelease': inventory['currentRelease'], 'runtimeMetadataHash': M.digest(runtime),
                     'sourceAuditSha256': M.digest({'selected': selected, 'prior': prior_assets, 'inventory': private}),
                     'writeExecutorPrepared': False, 'migrationAuthorized': False, 'admissionAuthorized': False,
                     'freshFullSnapshotsRequiredForMigration': True, 'offMachineFreshSnapshotsRequired': True}
    summary = {'status': 'SELECTED_THIRD_COHORT_REVIEW_PASSED_NOT_AUTHORIZED' if candidate else 'SELECTED_THIRD_COHORT_REVIEW_REQUIRED',
               'project': 'homebasedb', 'readTime': reader.read_time, 'farmDocuments': inventory['farmDocuments'],
               'bySchema': inventory['bySchema'], 'remainingLegacyFarms': inventory['remainingLegacyFarms'],
               'requestedFarmCount': len(REQUESTED), 'alreadyMigratedVerifiedCount': len(already),
               'migrationCandidateCount': len(migration), 'selectedFarmsWithIssues': sum(bool(r['issues']) for r in selected),
               'selectedFarms': [{k: v for k, v in r.items() if k not in ['actor', 'farmPath']} for r in selected],
               'priorBatchFarmsChecked': len(prior_assets), 'priorBatchFarmsWithIssues': sum(bool(r['issues']) for r in prior_assets),
               'candidatePlanHash': M.digest(candidate) if candidate else None, 'requestedSelectionHash': M.digest(REQUESTED),
               'blockers': blockers, 'currentRelease': inventory['currentRelease'],
               'newlyAllowlisted': 0, 'productionWrites': False, 'cloudUploadExecuted': False,
               'migrationExecuted': False, 'featureActivation': False, 'freshSnapshotsCreated': False,
               'writeExecutorPrepared': False, 'releaseApproval': False,
               'limitations': ['selected weapons, allocations and purchase receipts; not a full financial history',
                               'no Auth disabled-account/PWA or per-channel configuration semantic validation',
                               'selection is a requested opening scope, not admission approval',
                               'existing shared release flags apply to all admitted farms; opening flags require separate review'],
               'nextGate': 'review selected cohort; prepare isolated migration entry only for clean legacy farms; then fresh snapshots and separate migration/admission approvals'}
    return summary, {'inventory': private, 'priorBatchAssets': prior_assets, 'selected': selected,
                     'legacyChecks': checked, 'identities': identities, 'secondSlot': slot, 'runtime': runtime}, candidate


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-design-dir', type=Path, required=True)
    parser.add_argument('--completed-second-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get('FIRESTORE_EMULATOR_HOST'):
        raise ValueError('PRODUCTION_REVIEW_REJECTS_EMULATOR')
    out = args.output.resolve()
    if out.exists() or any((p / '.git').exists() for p in [out, *out.parents]):
        raise ValueError('NEW_PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    T, M = helpers()
    local = T.inputs(M, args.original_design_dir, args.completed_second_dir)
    reader = M.Reader()
    out.mkdir(parents=True, mode=0o700)
    summary, private, candidate = review(T, M, reader, local)
    M.save(out, 'review.private.json', private)
    if candidate:
        M.save(out, 'candidate-plan.private.json', {'plan': candidate, 'planHash': M.digest(candidate)})
    summary['apiRequests'] = reader.requests
    summary['documentReadsRequestedOrReturned'] = reader.documents
    summary['privateEvidenceSha256'] = M.digest(private)
    M.save(out, 'summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('私人報告目錄：' + str(out))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('指定農場唯讀審查停止；未移轉、未開放：' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
        raise SystemExit(2)
