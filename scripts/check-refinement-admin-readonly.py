#!/usr/bin/env python3
"""Check one named Auth operator, effective Hosting target and saved rollback version. Never deploy or grant claims."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

PROJECT = 'homebasedb'
VERSION = 'a1c8db8ea7bb3871'
HOST = 'https://firebasehosting.googleapis.com/v1beta1/'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def local_target(checkout):
    root = Path(checkout).expanduser().resolve()
    config = root / 'game-admin/firebase.json'
    hosting = json.loads(config.read_text()).get('hosting', {})
    # Firebase CLI --config game-admin/firebase.json resolves RC from game-admin,
    # not the repository root; checked against firebase-tools detectProjectRoot/loadRC.
    rc = config.parent / '.firebaserc'
    data = json.loads(rc.read_text()) if rc.exists() else {}
    mapping = data.get('targets', {}).get(PROJECT, {}).get('hosting', {}).get('nexus-game-admin')
    return {'configPath': str(config), 'effectiveRcPath': str(rc),
            'target': hosting.get('target'), 'public': hosting.get('public'),
            'mappedSites': mapping,
            'verified': hosting.get('target') == 'nexus-game-admin'
                        and hosting.get('public') == 'site' and mapping == [PROJECT],
            'rootRcPresentButNotUsedByThisConfig': (root / '.firebaserc').exists()}

def operator_summary(users, uid):
    if not isinstance(users, list) or len(users) != 1 or users[0].get('localId') != uid:
        return {'verified': False, 'gap': 'EXACT_OPERATOR_NOT_RETURNED'}
    user = users[0]
    claims = json.loads(user.get('customAttributes', '{}'))
    permissions = claims.get('refinementPermissions', [])
    if not isinstance(permissions, list):
        permissions = []
    admin = claims.get('role') == 'admin' and user.get('disabled') is not True
    grants = {name: admin and name in permissions for name in ('read', 'edit', 'publish', 'risk')}
    return {'uidSha256': hashlib.sha256(uid.encode()).hexdigest(),
            'disabled': user.get('disabled') is True, 'liveRoleAdmin': claims.get('role') == 'admin',
            'permissions': grants, 'canView': grants['read'],
            'canEdit': grants['read'] and grants['edit'],
            'canPublish': grants['read'] and grants['publish'],
            'canPublishRisk': grants['read'] and grants['publish'] and grants['risk'],
            'allFourVerified': all(grants.values()),
            'tokenAndBrowserLoginVerified': False}

def fetch(token, url, body=None):
    lookup = 'https://identitytoolkit.googleapis.com/v1/projects/homebasedb/accounts:lookup'
    allowed_gets = {HOST + 'projects/homebasedb/sites/homebasedb',
                    HOST + 'sites/homebasedb/versions/' + VERSION,
                    HOST + 'sites/homebasedb/releases?pageSize=1'}
    if (body is None and url not in allowed_gets) or (body is not None and url != lookup):
        raise ValueError('拒絕非核准的唯讀endpoint')
    # accounts:lookup is a read operation expressed as POST; never setCustomClaims/update.
    request = urllib.request.Request(url, method='GET' if body is None else 'POST',
        data=None if body is None else json.dumps(body).encode(), headers={
            'Authorization': 'Bearer ' + token, 'X-Goog-User-Project': PROJECT,
            'Content-Type': 'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=40) as response:
            return {'http': response.status, 'data': json.load(response)}
    except urllib.error.HTTPError as error:
        return {'http': error.code}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkout', required=True)
    p.add_argument('--operator-uid')
    p.add_argument('--output', required=True)
    a = p.parse_args()
    if a.operator_uid is not None and (not a.operator_uid or len(a.operator_uid) > 128):
        raise ValueError('需指定單一有效UID，不支援帳號列舉')
    out = Path(a.output).expanduser()
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    if any(out.iterdir()):
        raise ValueError('輸出目錄必須為空')
    out.chmod(0o700)
    result = {'schema': 1, 'project': PROJECT, 'mode': 'NAMED_OPERATOR_AND_HOSTING_READ_ONLY',
              'productionWrites': False, 'deploymentExecuted': False, 'claimsChanged': False,
              'playerAssetReads': 0, 'localTarget': local_target(a.checkout), 'gaps': []}
    token = subprocess.run(['gcloud', 'auth', 'print-access-token', '--quiet'],
                           capture_output=True, text=True, check=True, timeout=40).stdout.strip()
    if not token:
        raise ValueError('沒有既有登入')
    site = fetch(token, HOST + 'projects/homebasedb/sites/homebasedb')
    result['site'] = {'http': site['http'], 'name': site.get('data', {}).get('name')}
    version = fetch(token, HOST + 'sites/homebasedb/versions/' + VERSION)
    v = version.get('data', {})
    result['rollbackVersion'] = {'http': version['http'], 'name': v.get('name'), 'status': v.get('status'), 'fileCount': v.get('fileCount')}
    releases = fetch(token, HOST + 'sites/homebasedb/releases?pageSize=1')
    rows = releases.get('data', {}).get('releases', [])
    result['liveVersion'] = rows[0].get('version', {}).get('name') if rows and rows[0].get('type') == 'DEPLOY' else None
    if not result['localTarget']['verified']:
        result['gaps'].append('HOSTING_EFFECTIVE_TARGET_NOT_VERIFIED')
    if site['http'] != 200:
        result['gaps'].append('HOSTING_SITE_IDENTITY_UNCONFIRMED')
    if version['http'] != 200 or v.get('status') != 'FINALIZED':
        result['gaps'].append('ROLLBACK_VERSION_NOT_FINALIZED')
    if result['liveVersion'] != 'sites/homebasedb/versions/' + VERSION:
        result['gaps'].append('LIVE_VERSION_CHANGED_REVIEW_NEW_ROLLBACK_TARGET')
    if a.operator_uid:
        response = fetch(token, 'https://identitytoolkit.googleapis.com/v1/projects/homebasedb/accounts:lookup', {'localId': [a.operator_uid]})
        result['operator'] = operator_summary(response['data'].get('users'), a.operator_uid) if response['http'] == 200 else {'verified': False, 'http': response['http']}
        if not result['operator'].get('allFourVerified'):
            result['gaps'].append('OPERATOR_NOT_VERIFIED_FOR_ALL_FOUR_CAPABILITIES')
    else:
        result['gaps'].append('OPERATOR_UID_NOT_PROVIDED_NO_AUTH_USER_LOOKUP')
    result['gaps'].append('ROLLBACK_HOSTING_WRITE_PERMISSION_AND_BROWSER_LOGIN_NOT_EXERCISED')
    result['rollbackCommandAfterSeparateApproval'] = ['firebase', 'hosting:clone', 'homebasedb@' + VERSION, 'homebasedb:live', '--project=homebasedb']
    result['releaseApproval'] = False
    with os.fdopen(os.open(out / 'review.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit('唯讀核對停止：' + type(error).__name__ + '；未部署／改權限')
