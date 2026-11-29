#!/usr/bin/env python3
"""Scoped pre-migration dry-run. Only Firestore batchGet, never invokes migration or writes."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

CANDIDATE = '19002b89d2a5bfe6874ffc8b3a95f62253a9b837'
PROJECT = 'homebasedb'
BASE = 'projects/homebasedb/databases/(default)/documents/'
ENDPOINT = 'https://firestore.googleapis.com/v1/' + BASE.rstrip('/') + ':batchGet'
SOURCE = {'scripts/lib/weapon-migration-plan.cjs': 'b2724e04ac488abdd4ec8b34578e47081c98b02edf0717878100deea7209c6b8', 'scripts/lib/weapon-migration-job.cjs': '800145e8a53111bf8406340627f64fd7ac816a8b2e998ae6f533a19a7cc08ec8', 'scripts/weapon-migration-release.cjs': '9044c60c6e2fba0578ec01c049eb2f54f60ac37139e46f863c3d18cce83510aa', 'game-admin/functions/migrations/weapon-instances.cjs': '6443ceb4563b6d143565372bfdf594720afece3682ed8bc51aa99daba241b3fe', 'game-admin/functions/weapon-repository.cjs': '43e6e37c3405c2d51f065eb669c82f7964f10fed589846729f7f02452ecf3518', 'game-admin/functions/domain.cjs': '650e72f6ea0676a82107ed0ed768accb149041a03ec11652d502e1c324d5e5cc', 'game-admin/functions/refinement-core.cjs': 'b046b238e63e6c9c5d33d7e3069ab394cba37d7b5f4f438866ae880360196185'}
MASK = ['accountId', 'role', 'members', 'status', 'generation', 'fingerprint', 'completed', 'result'] + [
    'farm.' + k for k in ['mace', 'battleaxe', 'ironhammer', 'katana', 'shortbow', 'huntingbow',
                         'paladinbow', 'equippedWeapon', 'equippedBow', 'coins', 'refinementStones',
                         'weaponSchemaVersion', 'weaponMigrationState', 'weaponInstanceRevision']]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def save(path, value):
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())


def actor(value):
    if not isinstance(value, dict) or set(value) != {'uid', 'groupId', 'accountId'}:
        raise ValueError('需且僅含 uid/groupId/accountId，不能以管理員UID推定玩家')
    for v in value.values():
        if not isinstance(v, str) or not v.strip() or len(v) > 160 or '/' in v:
            raise ValueError('農場識別碼無效')
    return value


def scope(a):
    # Same JSON UTF-8 encoding as JavaScript JSON.stringify([uid,groupId,accountId]).
    return hashlib.sha256(json.dumps([a[k] for k in ('uid', 'groupId', 'accountId')],
                                   ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def paths(a):
    return ['groups/' + a['groupId'] + '/users/' + a['accountId'], 'users/' + a['uid'],
            'groups/' + a['groupId'], 'ops_weapon_owners/' + scope(a),
            'ops_refining_migrations/' + scope(a),
            'ops_farm_active/' + hashlib.sha256((a['uid'] + ':' + a['groupId']).encode()).hexdigest()]


def value(v):
    if 'integerValue' in v:
        if not re.fullmatch(r'-?[0-9]+', str(v['integerValue'])):
            raise ValueError('INVALID_FIRESTORE_INTEGER')
        return int(v['integerValue'])
    for key in ('stringValue', 'booleanValue', 'doubleValue', 'timestampValue'):
        if key in v:
            return v[key]
    if 'nullValue' in v:
        return None
    if 'mapValue' in v:
        return {k: value(x) for k, x in v['mapValue'].get('fields', {}).items()}
    if 'arrayValue' in v:
        return [value(x) for x in v['arrayValue'].get('values', [])]
    raise ValueError('UNEXPECTED_PROJECTED_VALUE_TYPE')


class Cloud:
    def __init__(self, allowed):
        self.allowed = {BASE + p for p in allowed}
        auth = subprocess.run(['gcloud', 'auth', 'print-access-token', '--quiet'], capture_output=True, text=True, timeout=60)
        if auth.returncode or not auth.stdout.strip():
            raise ValueError('GCLOUD_LOGIN_REQUIRED_NO_TOKEN_SAVED')
        self.token = auth.stdout.strip()
        self.opener = urllib.request.build_opener(NoRedirect())
        self.calls = 0

    def batch(self, documents, read_time=None):
        names = [BASE + p for p in documents]
        if not names or len(set(names)) != len(names) or not set(names) <= self.allowed:
            raise ValueError('OUTSIDE_EXPLICIT_FARM_SCOPE')
        body = {'documents': names, 'mask': {'fieldPaths': MASK}}
        if read_time:
            body['readTime'] = read_time
        request = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method='POST', headers={
            'Authorization': 'Bearer ' + self.token, 'X-Goog-User-Project': PROJECT, 'Content-Type': 'application/json'})
        self.calls += 1
        try:
            with self.opener.open(request, timeout=60) as response:
                raw = response.read(4 * 1024**2 + 1)
        except urllib.error.HTTPError as e:
            raise ValueError('FIRESTORE_READ_HTTP_' + str(e.code)) from None
        if len(raw) > 4 * 1024**2:
            raise ValueError('PROJECTED_RESPONSE_TOO_LARGE')
        return parse_batch(json.loads(raw), names, read_time)


def parse_batch(rows, expected, read_time=None):
    found, stamp = {}, read_time
    if not isinstance(rows, list):
        raise ValueError('BATCH_RESPONSE_NOT_ARRAY')
    for row in rows:
        doc = row.get('found')
        name = doc.get('name') if doc else row.get('missing')
        if name not in expected or name.removeprefix(BASE) in found or not row.get('readTime'):
            raise ValueError('BATCH_IDENTITY_OR_READ_TIME_MISMATCH')
        stamp = stamp or row['readTime']
        if row['readTime'] != stamp:
            raise ValueError('INCONSISTENT_SNAPSHOT_READ_TIME')
        found[name.removeprefix(BASE)] = None if doc is None else {k: value(v) for k, v in doc.get('fields', {}).items()}
    if len(found) != len(expected):
        raise ValueError('MISSING_BATCH_RESPONSE')
    return found, stamp


def bundle(out):
    dest = out / 'pinned-source'
    opener = urllib.request.build_opener(NoRedirect())
    for name, expected in SOURCE.items():
        with opener.open('https://raw.githubusercontent.com/duncanyen/kids-checkin/' + CANDIDATE + '/' + name, timeout=60) as response:
            data = response.read(1024**2 + 1)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('PINNED_SOURCE_HASH_MISMATCH:' + name)
        p = dest / name
        p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        p.write_bytes(data)
    return dest


INSPECT = r"""
const fs=require('node:fs'),root=process.argv[1],v=JSON.parse(fs.readFileSync(0,'utf8'));
const P=require(root+'/scripts/lib/weapon-migration-plan.cjs'),M=require(root+'/game-admin/functions/migrations/weapon-instances.cjs');
const D=require(root+'/game-admin/functions/domain.cjs'),W=require(root+'/game-admin/functions/weapon-repository.cjs');
const a=P.actor(v.actor),f=v.farm,r=M.inspect(f);let plan=null;
if(r.valid){D.integer(f.coins,0,Number.MAX_SAFE_INTEGER);D.integer(f.refinementStones??0,0,Number.MAX_SAFE_INTEGER);
const now=Date.now();plan=P.validate({schemaVersion:1,kind:'weapon-migration-release',project:'homebasedb',database:'(default)',
runId:v.runId,sourceHash:P.sourceHash(root),createdAt:now,expiresAt:now+86400000,
scopes:[{actor:a,generation:P.generation(v.runId,a),fingerprint:r.fingerprint,counts:r.counts,allocationCount:r.allocationCount}]},{project:'homebasedb',now});}
process.stdout.write(JSON.stringify({inspection:r,plan,planHash:plan?P.hash(plan):null,scopeHash:W.scope(a)}));
"""


def analyze(a, documents, root, node, run_id):
    p = paths(a)
    farm_doc, profile, group, owner, journal, active = [documents[x] for x in p]
    issues = []
    if not profile or profile.get('accountId') != a['accountId'] or profile.get('role') == 'removed':
        issues.append('PROFILE_ACCOUNT_MISMATCH_OR_REMOVED')
    if not group or not isinstance(group.get('members'), list) or a['accountId'] not in group['members']:
        issues.append('NOT_A_CURRENT_GROUP_MEMBER')
    farm = (farm_doc or {}).get('farm')
    if not isinstance(farm, dict):
        issues.append('FARM_MISSING')
    elif farm.get('weaponSchemaVersion', 1) != 1 or farm.get('weaponMigrationState') == 'staging':
        issues.append('V2_OR_STAGING_REQUIRES_EXISTING_PLAN_AUDIT')
    if owner and owner.get('status') != 'rolled-back':
        issues.append('EXISTING_OWNER_REQUIRES_REVIEW')
    if journal and journal.get('status') != 'rolled-back':
        issues.append('EXISTING_MIGRATION_JOURNAL')
    if active and not active.get('result'):
        issues.append('BATTLE_IN_PROGRESS')
    if issues:
        return {'issues': issues, 'plan': None, 'inspection': None}
    proc = subprocess.run([node, '-e', INSPECT, str(root)], input=json.dumps({'actor': a, 'farm': farm, 'runId': run_id}),
                          text=True, capture_output=True, timeout=30)
    if proc.returncode:
        return {'issues': ['PINNED_INSPECTOR_REJECTED_ASSETS_OR_PLAN'], 'plan': None, 'inspection': None}
    result = json.loads(proc.stdout)
    result['issues'] = [] if result['inspection']['valid'] else ['INVALID_WEAPON_COUNTS_OR_EQUIPMENT']
    return result


def find_node22():
    roots = [Path.home() / '.nexus-test-tools/node_modules',
             Path.home() / 'gugu-full-review.2FKOds/tools/node_modules']
    candidates = ([Path(shutil.which('node'))] if shutil.which('node') else [])
    candidates += [r / package / 'bin/node' for r in roots for package in ('node', 'node-linux-x64', 'node-linux-arm64')]
    for candidate in candidates:
        if candidate.is_file():
            try:
                if subprocess.check_output([str(candidate), '-p', 'process.versions.node.split(".")[0]'], text=True, timeout=10).strip() == '22':
                    return str(candidate)
            except (OSError, subprocess.SubprocessError):
                continue
    raise ValueError('USE_EXISTING_NODE22_NO_INSTALL')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--scope-file', required=True, type=Path, help='私人JSON：單一 uid/groupId/accountId')
    ap.add_argument('--output', required=True, type=Path)
    args = ap.parse_args()
    os.umask(0o077)
    if args.scope_file.stat().st_size > 4096:
        raise ValueError('SCOPE_FILE_TOO_LARGE')
    a = actor(json.loads(args.scope_file.read_text()))
    if any(os.environ.get(k) for k in ('FIRESTORE_EMULATOR_HOST', 'FIREBASE_AUTH_EMULATOR_HOST')):
        raise ValueError('EMULATOR_ENV_PRESENT_NO_PRODUCTION_READ')
    for k in ('GOOGLE_CLOUD_PROJECT', 'GCLOUD_PROJECT'):
        if os.environ.get(k) and os.environ[k] != PROJECT:
            raise ValueError('ENV_PROJECT_MISMATCH')
    node = find_node22()
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    root = bundle(args.output)
    cloud = Cloud(paths(a))
    _, stamp = cloud.batch(paths(a)[:1])
    documents, _ = cloud.batch(paths(a), stamp)
    # Persist only the selected farm projection, never token/profile passwords/chat.
    save(args.output / 'snapshot.private.json', {'actor': a, 'readTime': stamp, 'documents': documents})
    result = analyze(a, documents, root, node, str(uuid.uuid4()))
    if result.get('plan'):
        save(args.output / 'plan.private.json', result['plan'])
    save(args.output / 'inspection.private.json', result)
    report = {'mode': 'PRODUCTION_SCOPED_READ_ONLY_DRY_RUN', 'project': PROJECT, 'candidate': CANDIDATE,
              'scopeHash': scope(a), 'readTime': stamp, 'requestedDocumentReads': 7, 'apiRequests': cloud.calls,
              'productionWrites': False, 'approvalFileCreated': False, 'migrationExecuted': False,
              'featureActivation': False, 'releaseApproval': False, 'planHash': result.get('planHash'),
              'status': 'DRY_RUN_READY_FOR_REVIEW' if not result['issues'] else 'REVIEW_REQUIRED',
              'issues': result['issues'], 'weaponSummary': result.get('inspection'),
              'limitations': ['single farm only; no full historical/allocations/state reconciliation',
                              'not migration authorization; new gameplay may invalidate the source fingerprint',
                              'backup freshness, V2 client compatibility and write approval remain separate gates']}
    save(args.output / 'summary.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('私人報告目錄：' + str(args.output))
    return 0 if not result['issues'] else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print('停止：' + (str(error) if isinstance(error, ValueError) else type(error).__name__), file=sys.stderr)
        raise SystemExit(1)
