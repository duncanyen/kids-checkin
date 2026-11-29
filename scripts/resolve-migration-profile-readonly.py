#!/usr/bin/env python3
"""Resolve only the nominated account's root profile, then rerun the unchanged read-only review."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.error
import urllib.request

REVIEW_SHA = 'ca0a903e012cb9d4c6ff7ce5c12b91e259f4fe1dc531fee5141697b50f4ec4db'
BASE = 'projects/homebasedb/databases/(default)/documents/'
URL = 'https://firestore.googleapis.com/v1/' + BASE.rstrip('/') + ':runQuery'


def load_review(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != REVIEW_SHA:
        raise ValueError('ORIGINAL_READ_ONLY_REVIEW_HASH_MISMATCH')
    spec = importlib.util.spec_from_file_location('original_review', path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def diagnose(mod, snapshot):
    a = mod.actor(snapshot['actor'])
    docs = snapshot['documents']
    profile = docs.get('users/' + a['uid'])
    group = docs.get('groups/' + a['groupId'])
    if not group or not isinstance(group.get('members'), list) or a['accountId'] not in group['members']:
        raise ValueError('ORIGINAL_SNAPSHOT_GROUP_MEMBERSHIP_NOT_VERIFIED')
    if not (docs.get('groups/' + a['groupId'] + '/users/' + a['accountId']) or {}).get('farm'):
        raise ValueError('ORIGINAL_SNAPSHOT_FARM_NOT_VERIFIED')
    info = {'oldProfileExists': profile is not None,
            'oldProfileHasAccountId': isinstance(profile, dict) and 'accountId' in profile,
            'oldProfileAccountMatches': isinstance(profile, dict) and profile.get('accountId') == a['accountId'],
            'oldProfileMarkedRemoved': isinstance(profile, dict) and profile.get('role') == 'removed'}
    if info['oldProfileMarkedRemoved']:
        raise ValueError('REMOVED_PROFILE_REQUIRES_MANUAL_REVIEW_NO_REASSIGNMENT')
    return a, info


def query_body(account):
    return {'structuredQuery': {
        'select': {'fields': [{'fieldPath': 'accountId'}, {'fieldPath': 'role'}]},
        'from': [{'collectionId': 'users'}],
        'where': {'fieldFilter': {'field': {'fieldPath': 'accountId'}, 'op': 'EQUAL', 'value': {'stringValue': account}}},
        'limit': 2}}


def query_account(mod, account):
    result = subprocess.run(['gcloud', 'auth', 'print-access-token', '--quiet'], capture_output=True, text=True, timeout=60)
    if result.returncode or not result.stdout.strip():
        raise ValueError('GCLOUD_LOGIN_REQUIRED')
    request = urllib.request.Request(URL, data=json.dumps(query_body(account)).encode(), method='POST', headers={
        'Authorization': 'Bearer ' + result.stdout.strip(), 'X-Goog-User-Project': 'homebasedb', 'Content-Type': 'application/json'})
    try:
        with urllib.request.build_opener(mod.NoRedirect()).open(request, timeout=60) as response:
            raw = response.read(1024**2 + 1)
    except urllib.error.HTTPError as e:
        raise ValueError('PROFILE_READ_HTTP_' + str(e.code)) from None
    if len(raw) > 1024**2:
        raise ValueError('PROFILE_RESPONSE_TOO_LARGE')
    return json.loads(raw)


def select_profile(mod, a, rows):
    if not isinstance(rows, list):
        raise ValueError('INVALID_PROFILE_QUERY_RESPONSE')
    found = [r['document'] for r in rows if 'document' in r]
    if len(found) != 1:
        raise ValueError('EXACT_ACCOUNT_PROFILE_COUNT_' + str(len(found)) + '_STOP_NO_GUESS')
    doc = found[0]
    prefix = BASE + 'users/'
    name = doc.get('name', '')
    if not name.startswith(prefix) or '/' in name[len(prefix):]:
        raise ValueError('PROFILE_OUTSIDE_ROOT_USERS')
    data = {k: mod.value(v) for k, v in doc.get('fields', {}).items()}
    if data.get('accountId') != a['accountId'] or data.get('role') == 'removed':
        raise ValueError('PROFILE_ACCOUNT_OR_ROLE_NOT_ELIGIBLE')
    return mod.actor({**a, 'uid': name[len(prefix):]})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--previous-dir', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    os.umask(0o077)
    if any(os.environ.get(k) for k in ('FIRESTORE_EMULATOR_HOST', 'FIREBASE_AUTH_EMULATOR_HOST')):
        raise ValueError('EMULATOR_ENV_PRESENT')
    for k in ('GOOGLE_CLOUD_PROJECT', 'GCLOUD_PROJECT'):
        if os.environ.get(k) and os.environ[k] != 'homebasedb':
            raise ValueError('ENV_PROJECT_MISMATCH')
    previous = args.previous_dir.resolve()
    mod = load_review(previous / 'review.py')
    path = previous / 'result/snapshot.private.json'
    if path.stat().st_size > 4 * 1024**2:
        raise ValueError('SNAPSHOT_TOO_LARGE')
    snapshot = json.loads(path.read_text())
    old_actor, info = diagnose(mod, snapshot)
    if info['oldProfileAccountMatches']:
        raise ValueError('SNAPSHOT_DOES_NOT_REPRODUCE_PROFILE_FAILURE_STOP')
    summary = json.loads((previous / 'result/summary.json').read_text())
    if summary.get('scopeHash') != mod.scope(old_actor) or summary.get('issues') != ['PROFILE_ACCOUNT_MISMATCH_OR_REMOVED']:
        raise ValueError('NOT_THE_REVIEWED_PROFILE_ONLY_FAILURE')
    mod.find_node22()  # Check prerequisite before querying production.
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    mod.save(args.output / 'snapshot-diagnosis.json', info)
    print('原快照診斷：' + json.dumps(info, ensure_ascii=False), flush=True)
    rows = query_account(mod, old_actor['accountId'])
    new_actor = select_profile(mod, old_actor, rows)
    scope_file = args.output / 'resolved-scope.private.json'
    mod.save(scope_file, new_actor)
    mod.save(args.output / 'identity-resolution.json', {
        'source': 'root users exact accountId query, limit2, unique non-removed profile',
        'oldScopeHash': mod.scope(old_actor), 'newScopeHash': mod.scope(new_actor),
        'profileIdChanged': old_actor['uid'] != new_actor['uid'], 'accountAndGroupUnchanged': True,
        'productionWrites': False, 'migrationExecuted': False, 'featureActivation': False})
    print('唯一Profile已找到；同帳號、同群組重新做唯讀歸屬與資產核對。原scope與報告保留。', flush=True)
    result = subprocess.run([sys.executable, str(previous / 'review.py'), '--scope-file', str(scope_file),
                             '--output', str(args.output / 'review')])
    return result.returncode


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print('停止：' + (str(e) if isinstance(e, ValueError) else type(e).__name__), file=sys.stderr)
        raise SystemExit(1)
