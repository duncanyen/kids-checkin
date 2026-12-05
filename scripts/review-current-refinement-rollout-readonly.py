#!/usr/bin/env python3
"""Bounded production metadata/projection review. No ADC, SDK, commit or write API.

This report is NOT a migration permit, full asset reconciliation or fresh backup.
Private reports contain farm identities; keep the output outside a Git checkout.
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

PROJECT = 'homebasedb'
BASE = 'https://firestore.googleapis.com/v1/projects/homebasedb/databases/(default)/documents'
WEAPONS = ['mace', 'battleaxe', 'ironhammer', 'katana', 'shortbow', 'huntingbow', 'paladinbow']
FARM_FIELDS = WEAPONS + ['weaponSchemaVersion', 'weaponMigrationState', 'weaponGeneration',
                          'weaponInstanceRevision', 'equippedWeapon', 'equippedBow']
SECOND_PLAN = '526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e'
SECOND_BATCH = '9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a'
FIRST_BATCH = '772de6c8293158a895e15d8a22f3a16ab22d20256fc0c409e761a2a910ba3882'
FIRST_PLAN = '32ad5a0554ac69a566e29fa412ece6568cc75b79b7854e3811283e5857876acd'
OLD_SECOND = 'b4e2b6d3ae632eedef8370ce6841790036515d2b64fe90d6109168056079b0b4'
STAT_FUNCTIONS = ['Receipt', 'DailyStone', 'GiftStone', 'ChestStone', 'Economy', 'Battle', 'State', 'FarmSnapshot']


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def scope(actor):
    return digest([actor['uid'], actor['groupId'], actor['accountId']])


def decode(value):
    if 'mapValue' in value:
        return {k: decode(v) for k, v in value['mapValue'].get('fields', {}).items()}
    if 'arrayValue' in value:
        return [decode(v) for v in value['arrayValue'].get('values', [])]
    if 'integerValue' in value:
        return int(value['integerValue'])
    if 'doubleValue' in value:
        return value['doubleValue']
    for key in ['booleanValue', 'stringValue', 'timestampValue', 'referenceValue']:
        if key in value:
            return value[key]
    if 'nullValue' in value:
        return None
    raise ValueError('UNSUPPORTED_FIRESTORE_VALUE')


def document(row):
    return {k: decode(v) for k, v in row.get('fields', {}).items()}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Reader:
    def __init__(self):
        self.requests = 0
        self.documents = 0
        self.read_time = None
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, url, body=None):
        # An explicit allowlist makes accidentally adding a document write fail closed.
        child_query = re.fullmatch(re.escape(BASE) + r'/ops_weapon_owners/[a-f0-9]{64}:runQuery', url)
        valid = ((url == BASE + ':runQuery' or url == BASE + ':batchGet' or child_query is not None) and body is not None)
        valid |= url.startswith('https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/') and body is None
        if not valid:
            raise ValueError('READ_ONLY_ENDPOINT_REQUIRED')
        token = subprocess.run(['gcloud', 'auth', 'print-access-token', '--quiet'],
                               capture_output=True, text=True, check=True).stdout.strip()
        if not token:
            raise ValueError('GCLOUD_LOGIN_REQUIRED')
        req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                     headers={'Authorization': 'Bearer ' + token,
                                              'Content-Type': 'application/json',
                                              'X-Goog-User-Project': PROJECT})
        self.requests += 1
        try:
            with self.opener.open(req, timeout=60) as response:
                raw = response.read(16 * 1024 * 1024 + 1)
        except urllib.error.HTTPError as exc:
            raise ValueError('READ_API_HTTP_' + str(exc.code)) from None
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError('RESPONSE_TOO_LARGE')
        return json.loads(raw)

    def query(self, collection, fields=None, group=False, limit=501, parent=None):
        query = {'from': [{'collectionId': collection, 'allDescendants': group}], 'limit': limit}
        if fields:
            query['select'] = {'fields': [{'fieldPath': k} for k in fields]}
        body = {'structuredQuery': query}
        if self.read_time:
            body['readTime'] = self.read_time
        if parent is not None and not re.fullmatch(r'ops_weapon_owners/[a-f0-9]{64}', parent):
            raise ValueError('OWNER_QUERY_PARENT_REQUIRED')
        rows = self.request(BASE + ('/' + parent if parent else '') + ':runQuery', body)
        if not isinstance(rows, list) or not any(r.get('readTime') for r in rows):
            raise ValueError('READ_TIME_REQUIRED')
        if not self.read_time:
            # Use a single Firestore read timestamp for subsequent queries and point reads.
            self.read_time = next(r['readTime'] for r in rows if r.get('readTime'))
        docs = [r['document'] for r in rows if 'document' in r]
        self.documents += len(docs)
        if len(docs) >= limit:
            raise ValueError('QUERY_LIMIT_REACHED_' + collection)
        return docs

    def get(self, paths, mask=None):
        result = {}
        paths = list(dict.fromkeys(paths))
        for start in range(0, len(paths), 50):
            chunk = paths[start:start + 50]
            body = {
                'documents': [BASE.removeprefix('https://firestore.googleapis.com/v1/') + '/' + p for p in chunk],
                'readTime': self.read_time}
            if mask:
                body['mask'] = {'fieldPaths': mask}
            rows = self.request(BASE + ':batchGet', body)
            for row in rows:
                name = row.get('found', {}).get('name') or row.get('missing')
                if name:
                    result[name.split('/documents/', 1)[1]] = document(row['found']) if 'found' in row else None
            self.documents += len(chunk)
            if any(p not in result for p in chunk):
                raise ValueError('INCOMPLETE_POINT_READ_RESPONSE')
        return result


def load_second(prepared, expected_plan=None, expected_batch=None):
    expected_plan = SECOND_PLAN if expected_plan is None else expected_plan
    expected_batch = SECOND_BATCH if expected_batch is None else expected_batch
    path = prepared / 'design.private.json'
    if path.is_symlink() or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError('BOUNDED_REGULAR_DESIGN_REQUIRED')
    design = json.loads(path.read_text())
    plan, batch = design['plan'], design['batch']
    if (design['planHash'] != expected_plan or digest(plan) != expected_plan or
            batch['batchPlanHash'] != expected_batch or
            digest({k: v for k, v in batch.items() if k != 'batchPlanHash'}) != expected_batch or
            len(plan['farms']) != 5 or len({r['scopeHash'] for r in plan['farms']}) != 5):
        raise ValueError('REBASED_SECOND_FIVE_BINDING_MISMATCH')
    for row in plan['farms']:
        a = row['actor']
        if (scope(a) != row['scopeHash'] or row['farmPath'] != f"groups/{a['groupId']}/users/{a['accountId']}" or
                any('/' in a[k] for k in ['uid', 'groupId', 'accountId'])):
            raise ValueError('ACTOR_SCOPE_MISMATCH')
    return design


def classify(farm):
    if not isinstance(farm, dict):
        return 'uninitialized'
    if farm.get('weaponMigrationState') == 'staging':
        return 'staging'
    version = farm.get('weaponSchemaVersion', 1)
    return 'v2' if version == 2 else 'legacy' if version == 1 else 'invalid'


def weapon_projection(farm):
    counts = {k: farm.get(k, 0) for k in WEAPONS}
    if any(type(v) is not int or v < 0 or v > 9007199254740991 for v in counts.values()):
        raise ValueError('INVALID_WEAPON_COUNTS')
    melee, bow = farm.get('equippedWeapon') or 'club', farm.get('equippedBow') or None
    if (sum(counts.values()) > 9007199254740991 or
            (melee != 'club' and (melee not in WEAPONS[:4] or counts[melee] < 1)) or
            (bow is not None and (bow not in WEAPONS[4:] or counts[bow] < 1))):
        raise ValueError('INVALID_WEAPON_EQUIPMENT_OR_TOTAL')
    return {'counts': counts, 'sourceFingerprint': digest({'counts': counts, 'melee': melee, 'bow': bow})}


def check_projection(farm, owner, journal, actor):
    issues = []
    if not owner or not journal:
        return ['OWNER_OR_MIGRATION_JOURNAL_MISSING']
    if any(owner.get(k) != v for k, v in {
            'ownerId': scope(actor), 'profileId': actor['uid'], 'groupId': actor['groupId'],
            'accountId': actor['accountId']}.items()):
        issues.append('OWNER_IDENTITY_MISMATCH')
    if not (owner.get('status') == 'active' and farm.get('weaponMigrationState') == 'complete' and
            farm.get('weaponGeneration') and farm.get('weaponGeneration') == owner.get('generation') == journal.get('generation')):
        issues.append('MIGRATION_GENERATION_OR_STATE_MISMATCH')
    counts = {k: farm.get(k, 0) for k in WEAPONS}
    if any(type(v) is not int or v < 0 for v in counts.values()) or counts != owner.get('counts'):
        issues.append('CURRENT_COUNTS_MISMATCH')
    if farm.get('equippedWeapon') != owner.get('equippedWeapon') or (farm.get('equippedBow') or None) != owner.get('equippedBow'):
        issues.append('CURRENT_EQUIPMENT_MISMATCH')
    # Revision >0 and changed historical counts are expected after legitimate gameplay.
    return issues


def save(root, name, value):
    with (root / name).open('x', encoding='utf-8') as out:
        json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write('\n')


def load_original(directory):
    path = directory / 'design.private.json'
    if path.is_symlink() or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError('BOUNDED_REGULAR_DESIGN_REQUIRED')
    design = json.loads(path.read_text())
    first = design['batches'][0]
    if (design['planHash'] != FIRST_PLAN or digest(design['plan']) != FIRST_PLAN or
            first['batchPlanHash'] != FIRST_BATCH or len(first['farms']) != 5 or
            digest({k: v for k, v in first.items() if k != 'batchPlanHash'}) != FIRST_BATCH):
        raise ValueError('ORIGINAL_FIRST_BATCH_BINDING_MISMATCH')
    planned = {r['scopeHash']: r for r in design['plan']['farms']}
    result = [planned[r['scopeHash']] for r in first['farms']]
    if len({r['scopeHash'] for r in result}) != 5 or any(scope(r['actor']) != r['scopeHash'] for r in result):
        raise ValueError('FIRST_BATCH_ACTOR_MISMATCH')
    return result


def review(reader, design, first_farms=None):
    second_plan = design.get('planHash', SECOND_PLAN)
    second_batch = design.get('batch', {}).get('batchPlanHash', SECOND_BATCH)
    # Establish the timestamp before inventory, so even the first full query uses it.
    reader.query('ops_refinement_release', ['revision'])
    users = reader.query('users', ['accountId', 'role'] + ['farm.' + k for k in FARM_FIELDS], group=True)
    owners = reader.query('ops_weapon_owners', ['ownerId', 'profileId', 'groupId', 'accountId', 'counts',
                          'generation', 'status', 'revision', 'equippedWeapon', 'equippedBow'])
    receipts = reader.query('ops_weapon_migration_batch_runs', limit=101)
    farms, profiles, unknown = {}, collections.defaultdict(list), []
    for raw in users:
        path = raw['name'].split('/documents/', 1)[1]
        parts, data = path.split('/'), document(raw)
        if len(parts) == 2 and parts[0] == 'users':
            if data.get('accountId') and data.get('role') != 'removed':
                profiles[data['accountId']].append(parts[1])
        elif len(parts) == 4 and parts[0] == 'groups' and parts[2] == 'users':
            farms[path] = data.get('farm')
        else:
            unknown.append(path)
    by_scope = {r['name'].rsplit('/', 1)[1]: document(r) for r in owners}
    planned = {r['farmPath']: r for r in [*(first_farms or []), *design['plan']['farms']]}
    rows = []
    for path, farm in sorted(farms.items()):
        _, gid, _, aid = path.split('/')
        row = {'farmPath': path, 'schema': classify(farm), 'farm': farm, 'issues': []}
        if path in planned:
            actor = planned[path]['actor']
        elif len(profiles[aid]) == 1:
            actor = {'uid': profiles[aid][0], 'groupId': gid, 'accountId': aid}
        else:
            actor = None
            row['issues'].append('PROFILE_MAPPING_AMBIGUOUS_OR_MISSING')
        row['actor'] = actor
        row['scopeHash'] = scope(actor) if actor else None
        if isinstance(farm, dict):
            try:
                row.update(weapon_projection(farm))
            except ValueError as exc:
                row['issues'].append(str(exc))
        rows.append(row)
    paths = ['ops_refinement_release/current', 'ops_identity_state/global']
    channels = {'refining': 'ops_refinement_versions', 'refinement-stones': 'ops_refinement_stone_versions',
                'refinement-reset': 'ops_refinement_reset_versions'}
    paths += ['ops_game_config/' + k for k in channels]
    paths += ['ops_refining_migrations/' + r['scopeHash'] for r in rows if r['scopeHash']]
    found = reader.get(paths)
    config_paths = []
    for channel, collection in channels.items():
        version = (found['ops_game_config/' + channel] or {}).get('activeVersion')
        if version:
            if not isinstance(version, str) or '/' in version:
                raise ValueError('INVALID_CONFIG_VERSION_PATH')
            config_paths.append(collection + '/' + version)
    versions = reader.get(config_paths)
    release = found['ops_refinement_release/current']
    if not isinstance(release, dict):
        raise ValueError('CURRENT_RELEASE_MISSING')
    config = {k: release.get(k) for k in ['schemaVersion', 'flags', 'allowlist']}
    release_hash_ok = digest(config) == release.get('contentHash')
    allowed = release.get('allowlist')
    if not isinstance(allowed, list) or any(not isinstance(a, dict) or not all(a.get(k) for k in ['uid', 'groupId', 'accountId']) for a in allowed):
        raise ValueError('INVALID_ALLOWLIST')
    admitted = {scope(a) for a in allowed}
    for r in rows:
        sh = r['scopeHash']
        r['allowlisted'] = sh in admitted
        r['owner'] = by_scope.get(sh)
        r['migrationJournal'] = found.get('ops_refining_migrations/' + sh) if sh else None
        if r['schema'] == 'v2' and r['actor']:
            r['issues'] += check_projection(r['farm'], r['owner'], r['migrationJournal'], r['actor'])
        elif r['schema'] == 'legacy' and (r['owner'] or r['migrationJournal']):
            r['issues'].append('LEGACY_WITH_OWNER_OR_JOURNAL_REQUIRES_REVIEW')
    second = []
    for i, p in enumerate(design['plan']['farms'], 1):
        current = next((r for r in rows if r['farmPath'] == p['farmPath']), None)
        second.append({'farmNumber': i, 'scopeHash': p['scopeHash'],
                       'schema': current['schema'] if current else 'missing',
                       'projectionIssues': current['issues'] if current else ['FARM_MISSING'],
                       'sourceChangedSinceRebasedDesign': (current.get('sourceFingerprint') != p['sourceFingerprint'])
                       if current and p.get('sourceFingerprint') else None,
                       'expectedGenerationMatches': bool(current and current['owner'] and current['owner'].get('generation') == p['generation']),
                       'allowlisted': bool(current and current['allowlisted'])})
    receipt_map = {r['name'].rsplit('/', 1)[1]: document(r) for r in receipts}
    batch_receipts = {label: {'batchPlanHash': key, 'record': receipt_map.get(key)} for label, key in
                      [('first', FIRST_BATCH), ('historicalSecond', OLD_SECOND), ('rebasedSecond', second_batch)]}
    second_receipt = receipt_map.get(second_batch)
    second_complete = bool(second_receipt and second_receipt.get('planHash') == second_plan and
                           second_receipt.get('status') == 'complete' and second_receipt.get('mode') == 'migrate' and
                           all(r['schema'] == 'v2' and not r['projectionIssues'] and r['expectedGenerationMatches'] for r in second))
    first_checks = []
    for p in first_farms or []:
        current = next((r for r in rows if r['scopeHash'] == p['scopeHash']), None)
        first_checks.append({'scopeHash': p['scopeHash'], 'schema': current['schema'] if current else 'missing',
                             'projectionIssues': current['issues'] if current else ['FARM_MISSING'],
                             'expectedGenerationMatches': bool(current and current['owner'] and current['owner'].get('generation') == p['generation'])})
    first_receipt = receipt_map.get(FIRST_BATCH) or {}
    config_summary = {}
    for channel, collection in channels.items():
        pointer = found['ops_game_config/' + channel]
        version = (pointer or {}).get('activeVersion')
        raw = versions.get(collection + '/' + version) if version else None
        config_summary[channel] = {'activeVersion': version, 'revision': (pointer or {}).get('revision'),
                                   'versionDocumentExists': raw is not None,
                                   'declaredContentHash': (raw or {}).get('contentHash'),
                                   'rawDocumentSha256': digest(raw), 'semanticConfigValidationPerformed': False}
    schemas = dict(collections.Counter(r['schema'] for r in rows))
    summary = {'status': 'CURRENT_ROLLOUT_READ_ONLY_REVIEW', 'project': PROJECT, 'database': '(default)',
               'readTime': reader.read_time, 'farmDocuments': len(rows), 'bySchema': schemas,
               'remainingLegacyFarms': schemas.get('legacy', 0), 'stagingFarms': schemas.get('staging', 0),
               'unknownUserDocuments': len(unknown), 'farmsWithProjectionIssues': sum(bool(r['issues']) for r in rows),
               'ownerDocumentsWithoutObservedFarm': sum(
                   f"groups/{o.get('groupId')}/users/{o.get('accountId')}" not in farms for o in by_scope.values()),
               'firstBatch': {'farms': first_checks,
                              'receiptAndCurrentProjectionChecksPassed': len(first_checks) == 5 and
                              first_receipt.get('planHash') == FIRST_PLAN and first_receipt.get('status') == 'complete' and
                              first_receipt.get('mode') == 'migrate' and all(r['schema'] == 'v2' and
                              not r['projectionIssues'] and r['expectedGenerationMatches'] for r in first_checks)},
               'secondBatch': {'planHash': second_plan, 'batchPlanHash': second_batch,
                               'receiptAndCurrentProjectionChecksPassed': second_complete,
                               'receiptStatus': (second_receipt or {}).get('status'), 'farms': second},
               'batchReceiptStatuses': {k: (v['record'] or {}).get('status') for k, v in batch_receipts.items()},
               'currentRelease': {'version': release.get('version'), 'revision': release.get('revision'),
                                  'flags': release.get('flags'), 'allowlistCount': len(allowed), 'contentHashMatches': release_hash_ok},
               'publishedConfigurations': config_summary,
               'migrationAuthorized': False, 'productionWrites': False, 'migrationExecuted': False,
               'featureActivation': False, 'deploymentExecuted': False, 'approvalFileCreated': False,
               'limitations': ['selected farm and owner projections; no allocation/state or full financial reconciliation',
                               'receipt plus current projection is not a full migration asset postcheck',
                               'no active battle, Auth-account, group-membership or installed PWA validation',
                               'no fresh full snapshots or off-machine backup created; expired plans remain historical only',
                               'configuration hashes are reported; per-channel semantic validation remains a separate gate'],
               'nextGate': 'resolve discrepancies; refresh remaining-batch design, full snapshots and off-machine proof; separately approve exact write entry'}
    private = {'farms': rows, 'unknownUserPaths': unknown, 'batchReceipts': batch_receipts,
               'allBatchReceipts': receipt_map, 'release': release, 'configurationDocuments': {**found, **versions}}
    return summary, private


def runtime(reader):
    result = []
    targets = [(region, name) for region in ['asia-east1', 'asia-southeast1']
               for name in ['gameOpsFarmTransaction', 'gameOpsAdmin']]
    targets += [('asia-east1', 'gameOpsRefinement' + suffix) for suffix in STAT_FUNCTIONS]
    for region, name in targets:
        try:
            raw = reader.request(f'https://cloudfunctions.googleapis.com/v2/projects/{PROJECT}/locations/{region}/functions/{name}')
            env = raw.get('serviceConfig', {}).get('environmentVariables', {})
            result.append({'region': region, 'function': name, 'state': raw.get('state'),
                           'revision': raw.get('serviceConfig', {}).get('revision'),
                           'releaseControl': env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED'),
                           'statistics': env.get('NEXUS_REFINEMENT_STATISTICS_ENABLED')})
        except ValueError as exc:
            result.append({'region': region, 'function': name, 'error': str(exc)})
    return result


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--second-prepared', type=Path, required=True)
    parser.add_argument('--original-design-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get('FIRESTORE_EMULATOR_HOST'):
        raise ValueError('PRODUCTION_REVIEW_REJECTS_EMULATOR')
    out = args.output.resolve()
    if out.exists() or any((p / '.git').exists() for p in [out, *out.parents]):
        raise ValueError('NEW_OUTPUT_OUTSIDE_GIT_REQUIRED')
    design = load_second(args.second_prepared)
    first_farms = load_original(args.original_design_dir)
    out.mkdir(parents=True, mode=0o700)
    reader = Reader()
    summary, private = review(reader, design, first_farms)
    summary['runtimeFunctions'] = runtime(reader)
    stats = [r for r in summary['runtimeFunctions'] if r['function'].startswith('gameOpsRefinement')]
    summary['statisticsRuntimeAllEightVerifiedClosed'] = len(stats) == 8 and all(
        r.get('state') == 'ACTIVE' and str(r.get('statistics')).lower() == 'false' for r in stats)
    summary['runtimeCheckedAt'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    summary['apiRequests'] = reader.requests
    summary['documentReadsRequestedOrReturned'] = reader.documents
    summary['privateEvidenceSha256'] = digest(private)
    save(out, 'inventory.private.json', private)
    save(out, 'summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('私人報告目錄：' + str(out))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        # Never print HTTP response bodies, access tokens or subprocess credential output.
        print('唯讀盤點停止；未移轉、未部署：' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
        raise SystemExit(2)
