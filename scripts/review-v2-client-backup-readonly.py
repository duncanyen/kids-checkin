#!/usr/bin/env python3
"""Read-only public V2 artifact and prior backup/restore review; no production player reads or writes."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

CANDIDATE = '19002b89d2a5bfe6874ffc8b3a95f62253a9b837'
PUBLIC = 'https://duncanyen.github.io/kids-checkin/'
RESTORE = 'gugu-rf-restore-476832900272'
EXPORT_OP = 'projects/homebasedb/databases/(default)/operations/ASA0MjcxYjdhYzBjZjYtY2U3OS1mODA0LTY4MDYtNjdiZTlhM2UkGnNlbmlsZXBpcAkKMxI'
IMPORT_OP = 'projects/gugu-rf-restore-476832900272/databases/(default)/operations/AiBjZDNkMmViNjhkNGEtNmEzYS1lYWY0LTYyZDgtMGM0M2ZiMGEkGnNlbmlsZXBpcAkKMxI'
BUCKET = 'homebasedb-refinement-backup-476832900272'
PREFIX = 'refinement-release-20261128T224608Z-8a63b5d8/firestore'
SNAPSHOT = '2026-11-28T22:41:00Z'
FILES = {'farmgame.html': 'e5fcda9454238688c2f69fd88a0b98c30c0cb182839a803217e91a2b08e78760', 'js/farm/entry.js': '0f872eabfb8fcf8912a7ee2a2e56e9a6674913687d19280a04817c9606077d58', 'js/farm/main.js': '91b9835523b98110671558530eaa67f1dd6ed5e598b7d43c2912b6c70a85ffee', 'js/farm/WarehouseScene.js': '3f1ea14c510fe4e238ee2a94edaf968e06711ecaf13917745394f57646b1feef', 'js/farm/ShopScene.js': '610f959070967fed95558b2ea9b65155d122d6a48df2eb218986eff40e553983', 'js/farm/weapon-instance-client.js': '2d1b25637b5eed9d88159321d7840a37b33f612a356bce9d12aa4ace9655e3fb', 'js/farm/weapon-instance-ui.js': '82dc32e78482f7e1896d65952cd4b18cf0ed2094f77c0f4b9b68854c27f1a7ab', 'js/farm/weapon-refinement-ui.js': 'c76b9c2c2f12631004625564b14ba87fd9c07f0019213c25add39dae28621212', 'js/farm/refinement-client.js': 'e19d1a0f62203badfe99de6205005e0b415fe416515567d55402f3ce5e6d256d', 'js/farm/backend-client.js': '0dceba3e52de80171b77772dfab8ddbd7df8a1922b54d8df90de24e146332213', 'js/farm/operations-client.js': '8fc58e88128e95a45617229827acd09f1b35cfba85c1c4456355ab8162f780b7', 'js/game-context.js': 'dea8a42cb7671cda5fba626ccf1e8d3979bffe6294ffeb2b1cd84ecbab235736', 'js/private-auth-client.js': '6d83a337eb5d90c236bd0b5a366989a049243d6dc4f538830c54be01b697fb3b', 'js/farm/safety-runtime.js': '35ff14130d0a6ce4c0dd5297eadc21390067bafc0905ce6d36e8b8e99e4a20cb', 'js/farm/safe-update.js': '9510e9484e8dc594cb6207b00688bb37c5ae3dceedaa62fefc132e46b6bd10af', 'js/farm/transaction-journal.js': '0525e213a7ed61b4fcb5c94ce75199b7c209c62fa141353074e80c5d24f59d87', 'js/farm/tab-coordinator.js': 'd9baec44ad32c7857482ff1bd13cacd3415947b5aa6f4f81c62b1fd93d570303', 'js/farm/client-release.js': '4a83d3a148f121893b765f1d40d3792aaf721f9da83cf0a2d633438a165c36c0', 'farm-daily-sw.js': '49d42cdc4767db700aa74a30557be7ad0fa55caae5fc7d21c50086ada08ed537', 'js/farm/public-art-worker.js': 'b10c8f273505f3cf2eaa32c2d3bf27f5aa7a6ab14b226b228284897f9ebb9227', 'js/farm/public-art-cache.js': 'fa386a14bb61944c0e637dd9ec36d27e128d1a3746d5f8cfa5f473f39dc4dce1'}
FIELDS = ['mace', 'battleaxe', 'ironhammer', 'katana', 'shortbow', 'huntingbow', 'paladinbow',
          'equippedWeapon', 'equippedBow', 'coins', 'refinementStones', 'weaponSchemaVersion', 'weaponMigrationState']


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args): return None


def save(path, value):
    with path.open('x') as f:
        json.dump(value, f, ensure_ascii=False, indent=2); f.flush(); os.fsync(f.fileno())


def scope(a):
    if set(a) != {'uid', 'groupId', 'accountId'} or any(not isinstance(v, str) or not v.strip() or '/' in v or len(v) > 160 for v in a.values()):
        raise ValueError('INVALID_EXPLICIT_SCOPE')
    return hashlib.sha256(json.dumps([a[k] for k in ('uid', 'groupId', 'accountId')], ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def decode(v):
    if 'integerValue' in v: return int(v['integerValue'])
    for k in ('stringValue', 'booleanValue', 'doubleValue', 'timestampValue'):
        if k in v: return v[k]
    if 'nullValue' in v: return None
    if 'mapValue' in v: return {k: decode(x) for k, x in v['mapValue'].get('fields', {}).items()}
    if 'arrayValue' in v: return [decode(x) for x in v['arrayValue'].get('values', [])]
    raise ValueError('UNEXPECTED_FIRESTORE_VALUE')


def public_audit(fetch):
    rows = []
    for name, expected in FILES.items():
        try:
            data = fetch(PUBLIC + name + '?v2review=' + CANDIDATE)
            actual = hashlib.sha256(data).hexdigest()
            rows.append({'path': name, 'match': actual == expected, 'sha256': actual, 'expectedSha256': expected})
        except Exception as e:
            rows.append({'path': name, 'match': False, 'error': 'HTTP_' + str(e.code) if isinstance(e, urllib.error.HTTPError) else type(e).__name__})
    return {'status': 'SELECTED_PUBLIC_ARTIFACTS_MATCH' if all(r['match'] for r in rows) else 'LIVE_V2_ARTIFACTS_NOT_VERIFIED',
            'baseUrl': PUBLIC, 'candidate': CANDIDATE, 'checkedFiles': len(rows),
            'mismatchCount': sum(not r['match'] for r in rows), 'files': rows,
            'limitations': ['selected critical files, not complete dependency closure',
                            'does not inspect already-open browser tabs or installed PWA cache',
                            'not a production V2 UI transaction test']}


def backup_diff(current, restored):
    if not isinstance(current, dict) or not isinstance(restored, dict):
        raise ValueError('SELECTED_FARM_MISSING_FROM_RESTORE_OR_REVIEW')
    # Mirrors legacy defaults only for comparison, never modifies either source.
    def normalized(f):
        return {k: f.get(k, 'club' if k == 'equippedWeapon' else None if k in ('equippedBow', 'weaponMigrationState') else 1 if k == 'weaponSchemaVersion' else 0) for k in FIELDS}
    a, b = normalized(current), normalized(restored)
    changed = [k for k in FIELDS if a[k] != b[k]]
    return {'status': 'OLD_BACKUP_DIFFERS_FROM_REVIEWED_ASSETS' if changed else 'SELECTED_FIELDS_MATCH_AGE_REVIEW_REQUIRED',
            'changedFields': changed, 'selectedFieldsCompared': len(FIELDS),
            'currentIsPreviousDryRunSnapshot': True, 'fullFarmCompared': False,
            'restoreIsSafeToOverwriteProduction': False}


def time_gap(stamp):
    return (dt.datetime.fromisoformat(stamp.replace('Z', '+00:00')) - dt.datetime.fromisoformat(SNAPSHOT.replace('Z', '+00:00'))).total_seconds()


class Reader:
    def __init__(self, farm_path):
        encoded = '/'.join(urllib.parse.quote(s, safe='') for s in farm_path.split('/'))
        restore = 'https://firestore.googleapis.com/v1/projects/' + RESTORE + '/databases/(default)/documents/' + encoded
        restore += '?' + urllib.parse.urlencode([('mask.fieldPaths', 'farm.' + k) for k in FIELDS])
        self.urls = {'export': 'https://firestore.googleapis.com/v1/' + EXPORT_OP,
                     'import': 'https://firestore.googleapis.com/v1/' + IMPORT_OP,
                     'object': 'https://storage.googleapis.com/storage/v1/b/' + BUCKET + '/o/' + urllib.parse.quote(PREFIX + '/firestore.overall_export_metadata', safe=''),
                     'restoreFarm': restore}
        auth = subprocess.run(['gcloud', 'auth', 'print-access-token', '--quiet'], capture_output=True, text=True, timeout=60)
        if auth.returncode or not auth.stdout.strip(): raise ValueError('GCLOUD_LOGIN_REQUIRED')
        self.token = auth.stdout.strip(); self.opener = urllib.request.build_opener(NoRedirect())

    def get(self, key):
        req = urllib.request.Request(self.urls[key], method='GET', headers={
            'Authorization': 'Bearer ' + self.token, 'X-Goog-User-Project': 'homebasedb'})
        with self.opener.open(req, timeout=60) as r: data = r.read(2 * 1024**2 + 1)
        if len(data) > 2 * 1024**2: raise ValueError('BOUNDED_RESPONSE_TOO_LARGE')
        return json.loads(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--previous-review', required=True, type=Path)
    ap.add_argument('--output', required=True, type=Path)
    args = ap.parse_args(); os.umask(0o077)
    if any(os.environ.get(k) for k in ('FIRESTORE_EMULATOR_HOST', 'FIREBASE_AUTH_EMULATOR_HOST')): raise ValueError('EMULATOR_ENV_PRESENT')
    for k in ('GOOGLE_CLOUD_PROJECT', 'GCLOUD_PROJECT'):
        if os.environ.get(k) and os.environ[k] != 'homebasedb': raise ValueError('ENV_PROJECT_MISMATCH')
    snapshot = json.loads((args.previous_review / 'snapshot.private.json').read_text())
    prior = json.loads((args.previous_review / 'summary.json').read_text())
    a = snapshot['actor']; scope_hash = scope(a)
    if prior.get('status') != 'DRY_RUN_READY_FOR_REVIEW' or prior.get('scopeHash') != scope_hash or prior.get('readTime') != snapshot.get('readTime') or prior.get('project') != 'homebasedb':
        raise ValueError('NEED_ORIGINAL_VALID_SCOPE_REVIEW')
    farm_path = 'groups/' + a['groupId'] + '/users/' + a['accountId']
    current = snapshot['documents'][farm_path]['farm']
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    opener = urllib.request.build_opener(NoRedirect())
    def fetch(url):
        req = urllib.request.Request(url, method='GET', headers={'Cache-Control': 'no-cache', 'Accept-Encoding': 'identity'})
        with opener.open(req, timeout=30) as r: data = r.read(2 * 1024**2 + 1)
        if len(data) > 2 * 1024**2: raise ValueError('PUBLIC_FILE_TOO_LARGE')
        return data
    public = public_audit(fetch)
    save(args.output / 'public-client.json', public)
    reader = Reader(farm_path)
    backup = {'snapshotTime': SNAPSHOT, 'gapSecondsToPreviousReview': time_gap(snapshot['readTime']),
              'previousReviewTime': snapshot['readTime'], 'checks': {}, 'errors': []}
    for key in ('export', 'import', 'object', 'restoreFarm'):
        try:
            data = reader.get(key)
            if key in ('export', 'import'):
                meta = data.get('metadata', {})
                expected_op = EXPORT_OP if key == 'export' else IMPORT_OP
                expected_uri = 'gs://' + BUCKET + '/' + PREFIX
                if data.get('name') != expected_op or data.get('done') is not True or data.get('error') or meta.get('operationState') != 'SUCCESSFUL' or meta.get('outputUriPrefix' if key == 'export' else 'inputUriPrefix') != expected_uri:
                    raise ValueError('OPERATION_IDENTITY_OR_SUCCESS_NOT_VERIFIED')
                if key == 'export' and meta.get('snapshotTime') != SNAPSHOT: raise ValueError('BACKUP_SNAPSHOT_TIME_MISMATCH')
                backup['checks'][key] = {'status': 'SUCCESSFUL', 'completedDocuments': meta.get('progressDocuments', {}).get('completedWork'), 'endTime': meta.get('endTime')}
            elif key == 'object':
                if data.get('bucket') != BUCKET or data.get('name') != PREFIX + '/firestore.overall_export_metadata' or int(data.get('size', 0)) <= 0:
                    raise ValueError('EXPORT_METADATA_OBJECT_MISMATCH')
                backup['checks'][key] = {'exists': True, 'size': data['size'], 'generation': data.get('generation')}
            else:
                expected_name = 'projects/' + RESTORE + '/databases/(default)/documents/' + farm_path
                if data.get('name') != expected_name: raise ValueError('ISOLATED_FARM_IDENTITY_MISMATCH')
                decoded = {k: decode(v) for k, v in data.get('fields', {}).items()}
                backup['checks'][key] = backup_diff(current, decoded.get('farm'))
                save(args.output / 'restore-comparison.private.json', {'scope': a, 'reviewFarm': current, 'restoredFarm': decoded.get('farm')})
        except Exception as e:
            backup['errors'].append({'check': key, 'error': 'HTTP_' + str(e.code) if isinstance(e, urllib.error.HTTPError) else str(e) if isinstance(e, ValueError) else type(e).__name__})
    save(args.output / 'backup-review.json', backup)
    report = {'status': 'PRE_MIGRATION_REVIEW_REQUIRED', 'scopeHash': scope_hash,
              'productionPlayerDocumentReads': 0, 'isolatedFarmDocumentReadsRequested': 1,
              'productionWrites': False, 'deploymentExecuted': False, 'migrationExecuted': False, 'featureActivation': False,
              'publicClientStatus': public['status'], 'publicMismatches': public['mismatchCount'],
              'backupMetadataVerified': not backup['errors'], 'backupGapSecondsToPreviousReview': backup['gapSecondsToPreviousReview'],
              'backupAssetComparison': backup['checks'].get('restoreFarm'), 'backupErrors': backup['errors'],
              'releaseApproval': False, 'rollbackRule': 'revision0, fingerprint unchanged, no active battle, no combatInputProtocol1; separate approval',
              'nextGate': 'review live client artifacts, cached-client compatibility, fresh scope evidence and rollback/forward-repair plan; no automatic migration'}
    save(args.output / 'summary.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2)); print('私人審查目錄：' + str(args.output))
    return 0 if public['mismatchCount'] == 0 and not backup['errors'] else 2


if __name__ == '__main__':
    try: raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print('停止：' + (str(e) if isinstance(e, ValueError) else type(e).__name__), file=sys.stderr); raise SystemExit(1)
