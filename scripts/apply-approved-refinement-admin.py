#!/usr/bin/env python3
"""One approved Auth claims merge + NEW local Hosting preparation; never deploys."""
import argparse
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.error
import urllib.request

PROJECT = 'homebasedb'
AUTHORIZED_UID_SHA256 = 'aa59c361b9db39ad6a3ba5f5858eadac457d01e5fabaec5b69854e320293c062'
CANDIDATE = '7209a85730d6d42b1c067e8f6f9fd9700f9b5d38'
RIGHTS = ['read', 'edit', 'publish', 'risk']
FILES = {
 'game-admin/site/app.js': 'f5f7192d0c1fc2f73c8857f00786445de821a44d89bb0a1baa7a8e14672ed0f9',
 'game-admin/site/config.js': 'd9958d21809d9c0aedaf42944a8400abf7899bd57a6cf95b7011fe9266883367',
 'game-admin/site/index.html': '652dd72ef53d23a258feecce545b3048e946e7ed8f77a95de694a7b33ab79e8a',
 'game-admin/site/login.html': 'dd20f0a379018b0257240cf560acee6f930a6d47541b7483246141bebcc0ece9',
 'game-admin/site/login.js': '278b3a3bf50eeca292095206d9b1c0b631964094b8edf8872cde48a764d7cd8a',
 'game-admin/site/management.js': '16b17b769d00904e9d4997939338fe731891fa363636802c17e9be212260243c',
 'game-admin/site/refinement.js': '9823e9a1dc608fb2759b5b45c2268e5d28caf5c393d19c3846f405eda8243e60',
 'game-admin/site/report.js': '1b8c81c4791a350fc1812c256abfbc6303fb6519a836a086de72652f464a339a',
 'game-admin/site/runtime.js': '79952cb418a28232a8aa9649f86dddf8ece20468ca2e8220a0fb38a070108b06',
 'game-admin/site/styles.css': '3cbb118fb31304e9e95f0e8c9b731b54652b0d9c1e8d3178ecb50f78955146c3',
 'game-admin/firebase.json': 'a1be2aaa1c7fe47d9416a1f285828ab7cbff8dc2c6a98c04a7a2e14f541fbb48',
}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()

def private_write(path, value):
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.private-')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def validate_uid(uid):
    if hashlib.sha256(uid.encode()).hexdigest() != AUTHORIZED_UID_SHA256:
        raise ValueError('UID不在此次明確授權範圍')

def claims_of(user):
    if user.get('disabled') is True:
        raise ValueError('帳號已停用，停止')
    claims = json.loads(user.get('customAttributes', '{}'))
    if not isinstance(claims, dict) or claims.get('role') != 'admin':
        raise ValueError('不是現有admin，停止；本工具不授予admin角色')
    return claims

def merge_claims(before):
    after = copy.deepcopy(before)
    if 'refinementPermissions' in before and (not isinstance(before['refinementPermissions'], list)
            or not all(isinstance(p, str) for p in before['refinementPermissions'])):
        raise ValueError('既有精煉權限格式異常，停止而不覆蓋')
    legacy_before = not isinstance(before.get('refinementPermissions'), list) or before.get('opsLegacyAccess') is True
    after['refinementPermissions'] = list(before.get('refinementPermissions', []))
    after['refinementPermissions'].extend(p for p in RIGHTS if p not in after['refinementPermissions'])
    if legacy_before:
        after['opsLegacyAccess'] = True
    if len(json.dumps(after, separators=(',', ':'), ensure_ascii=False).encode()) > 1000:
        raise ValueError('合併後claims超過Firebase 1000-byte上限')
    return after

class Auth:
    def __init__(self, token):
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())
    def post(self, action, body):
        if action not in ('lookup', 'update'):
            raise ValueError('拒絕其他Auth操作')
        uid = body.get('localId')
        if action == 'lookup':
            if not isinstance(uid, list) or len(uid) != 1 or set(body) != {'localId'}:
                raise ValueError('只允許單一UID查詢')
            validate_uid(uid[0])
        else:
            validate_uid(uid)
            if set(body) != {'localId', 'customAttributes'}:
                raise ValueError('只允許修改指定帳號的customAttributes')
        request = urllib.request.Request(
            'https://identitytoolkit.googleapis.com/v1/projects/' + PROJECT + '/accounts:' + action,
            data=json.dumps(body).encode(), method='POST', headers={
                'Authorization': 'Bearer ' + self.token, 'X-Goog-User-Project': PROJECT,
                'Content-Type': 'application/json'})
        with self.opener.open(request, timeout=40) as response:
            return json.load(response)
    def lookup(self, uid):
        users = self.post('lookup', {'localId': [uid]}).get('users', [])
        if len(users) != 1 or users[0].get('localId') != uid:
            raise ValueError('沒有讀回精確指定帳號')
        return users[0]
    def update(self, uid, claims):
        return self.post('update', {'localId': uid, 'customAttributes': json.dumps(claims, separators=(',', ':'), ensure_ascii=False)})

def public_asset(path):
    url = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/' + CANDIDATE + '/' + path
    # Separate unauthenticated client: OAuth token is never sent to GitHub.
    with urllib.request.build_opener(NoRedirect()).open(url, timeout=45) as response:
        data = response.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024 or hashlib.sha256(data).hexdigest() != FILES[path]:
        raise ValueError('候選檔案大小或SHA256不符')
    return data

def prepare_hosting(out, download=public_asset):
    target = out / 'hosting-prep'
    target.mkdir(mode=0o700)
    (target / 'site').mkdir(mode=0o700)
    for path in FILES:
        data = download(path)
        if hashlib.sha256(data).hexdigest() != FILES[path]:
            raise ValueError('候選檔案SHA256不符')
        if path.endswith('/firebase.json'):
            original = json.loads(data)
            hosting = original['hosting']
            if hosting.get('target') != 'nexus-game-admin' or hosting.get('public') != 'site':
                raise ValueError('Hosting候選範圍不符')
            # New standalone config contains no Functions/Rules deployment resources.
            private_write(target / 'firebase.json', {'hosting': hosting})
        else:
            (target / 'site' / Path(path).name).write_bytes(data)
    private_write(target / '.firebaserc', {'projects': {'default': PROJECT},
        'targets': {PROJECT: {'hosting': {'nexus-game-admin': [PROJECT]}}}})
    private_write(target / 'source-manifest.json', {'candidate': CANDIDATE, 'sha256': FILES, 'deployed': False})
    return str(target)

def verify_readback(auth, uid, planned):
    try:
        return claims_of(auth.lookup(uid)) == planned
    except Exception:
        return False

def verify_hosting(path):
    path = Path(path)
    config = json.loads((path / 'firebase.json').read_text())
    rc = json.loads((path / '.firebaserc').read_text())
    if set(config) != {'hosting'} or config['hosting'].get('target') != 'nexus-game-admin' or config['hosting'].get('public') != 'site':
        raise ValueError('本機Hosting設定範圍不符')
    if rc != {'projects': {'default': PROJECT}, 'targets': {PROJECT: {'hosting': {'nexus-game-admin': [PROJECT]}}}}:
        raise ValueError('本機Hosting target綁定不符')
    for source, expected in FILES.items():
        if '/site/' in source and hashlib.sha256((path / 'site' / Path(source).name).read_bytes()).hexdigest() != expected:
            raise ValueError('本機Hosting素材已變動')

def apply_claims(auth, uid, out, apply=False):
    validate_uid(uid)
    journal_path = out / 'auth-attempt.json'
    if journal_path.exists():
        saved = json.loads(journal_path.read_text())
        planned = json.loads((out / 'claims-planned.private.json').read_text())
        # Never resend an attempted Auth write, even if the last response was lost.
        saved['readbackVerified'] = verify_readback(auth, uid, planned)
        saved['status'] = 'READBACK_VERIFIED_NO_RESEND' if saved['readbackVerified'] else 'RESULT_UNCONFIRMED_NO_RESEND'
        private_write(journal_path, saved)
        return saved
    before = claims_of(auth.lookup(uid))
    after = merge_claims(before)
    private_write(out / 'claims-before.private.json', {'uid': uid, 'claims': before})
    private_write(out / 'claims-planned.private.json', after)
    result = {'uidSha256': AUTHORIZED_UID_SHA256, 'beforeHash': digest(before), 'afterHash': digest(after),
              'requestedRights': RIGHTS, 'otherClaimsPreserved': True, 'attemptStarted': False,
              'legacyAccessPreserved': True, 'readbackVerified': False, 'status': 'DRY_RUN'}
    if not apply:
        return result
    fresh = claims_of(auth.lookup(uid))
    if fresh != before:
        raise ValueError('前置claims已改變，停止而不覆寫')
    if after == before:
        result.update(status='ALREADY_MATCHED_NO_WRITE', readbackVerified=True)
        return result
    result.update(status='ATTEMPT_STARTED_NO_AUTOMATIC_RETRY', attemptStarted=True)
    private_write(journal_path, result)  # durable BEFORE network write
    try:
        auth.update(uid, after)
    except Exception as error:
        # Timeout/HTTP error may be ambiguous: only read back, never retry update.
        result['updateErrorType'] = type(error).__name__
        if isinstance(error, urllib.error.HTTPError):
            result['updateHttpStatus'] = error.code
    result['readbackVerified'] = verify_readback(auth, uid, after)
    result['status'] = 'APPLIED_AND_READBACK_VERIFIED' if result['readbackVerified'] else 'RESULT_UNCONFIRMED_NO_RESEND'
    private_write(journal_path, result)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--operator-uid', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    validate_uid(args.operator_uid)
    os.umask(0o077)
    out = Path(args.output).expanduser().resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(out.iterdir()) and not (out / 'auth-attempt.json').exists():
        raise ValueError('需新的私人作業目錄，不修改既有準備或備份')
    out.chmod(0o700)
    with (out / '.operation.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        resumed = (out / 'auth-attempt.json').exists()
        if not resumed:
            if any(p.name != '.operation.lock' for p in out.iterdir()):
                raise ValueError('需新目錄；不得覆蓋舊備份或未完成準備')
            hosting = prepare_hosting(out)
        else:
            hosting = str(out / 'hosting-prep')
        verify_hosting(hosting)
        token = subprocess.run(['gcloud', 'auth', 'print-access-token', '--quiet'],
                               capture_output=True, text=True, check=True, timeout=40).stdout.strip()
        if not token:
            raise ValueError('沒有既有Cloud Shell登入')
        result = {'project': PROJECT, 'hostingPrep': hosting, 'localTargetBound': True,
                  'hostingDeployed': False, 'functionsDeployed': False, 'playerDataWrites': 0,
                  'featureActivation': False, 'resumedReadOnly': resumed,
                  'auth': apply_claims(Auth(token), args.operator_uid, out, args.apply),
                  'privateBackupsMustNotBeUploaded': True}
        private_write(out / 'summary.json', result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print('私人作業目錄：' + str(out))
        if args.apply and not result['auth']['readbackVerified']:
            raise SystemExit(2)

if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        detail = str(error) if type(error) is ValueError else type(error).__name__
        if isinstance(error, urllib.error.HTTPError):
            detail += ' HTTP ' + str(error.code)
        raise SystemExit('作業停止：' + detail + '；請保留目錄與日誌，不要自動重送；沒有部署')
