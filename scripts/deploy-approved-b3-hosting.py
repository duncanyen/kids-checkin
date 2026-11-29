#!/usr/bin/env python3
"""One approved Hosting-only attempt; read-only postcheck never resubmits."""
import argparse
import datetime as dt
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.parse
import urllib.request

CORE_SHA = 'e27a350b05ffaf567b07d1e7984ad84e5ce35fa9d5b15afa42e12ed6696763a9'
CANDIDATE = '7209a85730d6d42b1c067e8f6f9fd9700f9b5d38'
OLD_VERSION = 'sites/homebasedb/versions/a1c8db8ea7bb3871'
BASE = 'https://firebasehosting.googleapis.com/v1beta1/'
FILES = {'app.js': 'f5f7192d0c1fc2f73c8857f00786445de821a44d89bb0a1baa7a8e14672ed0f9', 'config.js': 'd9958d21809d9c0aedaf42944a8400abf7899bd57a6cf95b7011fe9266883367', 'index.html': '652dd72ef53d23a258feecce545b3048e946e7ed8f77a95de694a7b33ab79e8a', 'login.html': 'dd20f0a379018b0257240cf560acee6f930a6d47541b7483246141bebcc0ece9', 'login.js': '278b3a3bf50eeca292095206d9b1c0b631964094b8edf8872cde48a764d7cd8a', 'management.js': '16b17b769d00904e9d4997939338fe731891fa363636802c17e9be212260243c', 'refinement.js': '9823e9a1dc608fb2759b5b45c2268e5d28caf5c393d19c3846f405eda8243e60', 'report.js': '1b8c81c4791a350fc1812c256abfbc6303fb6519a836a086de72652f464a339a', 'runtime.js': '79952cb418a28232a8aa9649f86dddf8ece20468ca2e8220a0fb38a070108b06', 'styles.css': '3cbb118fb31304e9e95f0e8c9b731b54652b0d9c1e8d3178ecb50f78955146c3'}
HOSTING = {'public': 'site', 'ignore': ['firebase.json', '**/.*', '**/node_modules/**', 'local-config.json'], 'headers': [{'source': '**', 'headers': [{'key': 'X-Content-Type-Options', 'value': 'nosniff'}, {'key': 'Referrer-Policy', 'value': 'no-referrer'}, {'key': 'X-Frame-Options', 'value': 'DENY'}, {'key': 'Content-Security-Policy', 'value': "default-src 'self'; script-src 'self' https://www.gstatic.com https://www.google.com https://www.recaptcha.net; style-src 'self'; connect-src 'self' https://*.googleapis.com https://*.cloudfunctions.net https://*.appcheck.debug https://www.google.com https://www.gstatic.com http://127.0.0.1:*; frame-src https://*.google.com https://*.recaptcha.net; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"}]}], 'target': 'nexus-game-admin'}
RC = {'projects': {'default': 'homebasedb'}, 'targets': {'homebasedb': {'hosting': {'nexus-game-admin': ['homebasedb']}}}}


def core():
    path = Path(__file__).with_name('b3-core.py')
    if not path.exists():
        path = Path(__file__).with_name('deploy-approved-b2-closed.py')
    if hashlib.sha256(path.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError('CORE_HASH_MISMATCH')
    spec = importlib.util.spec_from_file_location('b3_readonly_core', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate(prep):
    if prep.is_symlink() or (prep / 'site').is_symlink():
        raise ValueError('SYMLINK_SOURCE')
    for name, value in [('firebase.json', {'hosting': HOSTING}), ('.firebaserc', RC)]:
        p = prep / name
        if p.is_symlink() or json.loads(p.read_text()) != value:
            raise ValueError('CONFIG_OR_TARGET_MISMATCH:' + name)
    actual = {}
    for p in (prep / 'site').rglob('*'):
        if p.is_symlink():
            raise ValueError('SYMLINK_ASSET')
        if p.is_file():
            actual[p.relative_to(prep / 'site').as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    if actual != FILES:
        raise ValueError('FIXED_ASSET_MANIFEST_MISMATCH')


def deploy_args(node, cli, prep):
    return [node, cli, 'deploy', '--project=homebasedb', '--config=' + str(prep / 'firebase.json'),
            '--only=hosting:nexus-game-admin', '--non-interactive']


def protected(c, cloud):
    rows = cloud.functions()
    # Protect ALL functions, including the eight completed B2 observers.
    for suffix in c.DOCUMENTS:
        name = 'projects/homebasedb/locations/asia-east1/functions/' + suffix
        row = rows.get(name, {})
        if row.get('state') != 'ACTIVE':
            raise ValueError('B2_NOT_ACTIVE:' + suffix)
        env = row.get('serviceConfig', {}).get('environmentVariables', {})
        if any(env.get(k) != v for k, v in c.PARAMS.items()):
            raise ValueError('B2_CLOSED_PARAMETERS_CHANGED:' + suffix)
    result = {}
    for name, row in rows.items():
        policy = c.run_policy(row)
        result[name] = {'metadata': c.digest(c.canonical_metadata(row)),
                        'runIam': None if policy is None else c.policy_hash(policy)}
    return {'functions': result, 'projectIam': c.policy_hash(cloud.request(
        'https://cloudresourcemanager.googleapis.com/v1/projects/homebasedb:getIamPolicy', {}))}


def live(cloud):
    rows = cloud.request(BASE + 'sites/homebasedb/releases?pageSize=1').get('releases', [])
    if len(rows) != 1 or rows[0].get('type') != 'DEPLOY':
        raise ValueError('LIVE_RELEASE_UNVERIFIED')
    return rows[0]


def finalized(cloud, name):
    if not name.startswith('sites/homebasedb/versions/') or '/' in name.rsplit('/', 1)[-1]:
        raise ValueError('VERSION_IDENTITY_MISMATCH')
    row = cloud.request(BASE + name)
    if row.get('name') != name or row.get('status') != 'FINALIZED':
        raise ValueError('VERSION_NOT_FINALIZED')
    return row


def gzip_hashes(node, prep):
    # Use the exact Node/zlib gzip level used by Firebase CLI 14.18.0.
    js = "const fs=require('fs'),z=require('zlib'),c=require('crypto');let o={};for(const n of JSON.parse(process.argv[2]))o['/'+n]=c.createHash('sha256').update(z.gzipSync(fs.readFileSync(process.argv[1]+'/site/'+n),{level:9})).digest('hex');process.stdout.write(JSON.stringify(o))"
    return json.loads(subprocess.check_output([node, '-e', js, str(prep), json.dumps(list(FILES))], text=True))


def verify_version_files(cloud, name, expected):
    actual, token = {}, None
    for _ in range(20):
        url = BASE + name + '/files?pageSize=1000'
        if token:
            url += '&pageToken=' + urllib.parse.quote(token, safe='')
        data = cloud.request(url)
        for row in data.get('files', []):
            path = row.get('path')
            if path in actual:
                raise ValueError('DUPLICATE_HOSTED_PATH')
            actual[path] = row.get('hash')
        token = data.get('nextPageToken')
        if not token:
            break
    else:
        raise ValueError('HOSTING_FILE_PAGE_LIMIT')
    extras = set(actual) - set(expected)
    if extras - {'/__/firebase/init.js', '/__/firebase/init.json'}:
        raise ValueError('UNEXPECTED_HOSTED_APPLICATION_FILES')
    if any(actual.get(k) != v for k, v in expected.items()):
        raise ValueError('HOSTED_GZIP_HASH_MISMATCH')


def verify_public(c):
    opener = urllib.request.build_opener(c.NoRedirect())
    for name, expected in FILES.items():
        req = urllib.request.Request('https://homebasedb.web.app/' + name + '?b3=' + CANDIDATE,
                                     headers={'Cache-Control': 'no-cache', 'Accept-Encoding': 'identity'})
        with opener.open(req, timeout=60) as response:
            body = response.read(2 * 1024**2 + 1)
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError('PUBLIC_ASSET_HASH_MISMATCH:' + name)


def reserve(c, evidence, attempt, marker):
    # Reserve before invoking Firebase. A failed/uncertain command never permits a blind retry.
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump({'evidenceDir': str(evidence), 'candidate': CANDIDATE}, f)
        f.flush()
        os.fsync(f.fileno())
    c.save(evidence / 'attempt.json', attempt)


def postcheck(c, cloud, evidence, prep):
    attempt = json.loads((evidence / 'attempt.json').read_text())
    report = {'status': 'POSTCHECK_REQUIRED_NO_RESUBMIT', 'candidate': CANDIDATE,
              'project': 'homebasedb', 'hostingOnly': True, 'statisticsEnabled': None,
              'allFunctionsIamUnchanged': False, 'manualBrowserAcceptance': 'PENDING',
              'actualEventDeliveryTested': False, 'featureActivation': False, 'errors': [],
              'cliExitCode': (json.loads((evidence / 'cli-result.json').read_text()).get('exitCode')
                              if (evidence / 'cli-result.json').exists() else None)}
    try:
        validate(prep)
        if attempt['candidate'] != CANDIDATE or attempt['prep'] != str(prep):
            raise ValueError('ATTEMPT_SCOPE_MISMATCH')
        current = live(cloud)
        name = current.get('version', {}).get('name')
        if name == OLD_VERSION:
            raise ValueError('NEW_HOSTING_RELEASE_NOT_OBSERVED')
        if dt.datetime.fromisoformat(current.get('releaseTime', '').replace('Z', '+00:00')) < dt.datetime.fromisoformat(attempt['startedAt']):
            raise ValueError('RELEASE_PREDATES_ATTEMPT')
        version = finalized(cloud, name)
        finalized(cloud, OLD_VERSION)
        config = version.get('config', {})
        expected_headers = [{'glob': h['source'], 'headers': {x['key']: x['value'] for x in h['headers']}}
                            for h in HOSTING['headers']]
        if config.get('headers') != expected_headers or any(config.get(k) for k in ('rewrites', 'redirects', 'cleanUrls', 'trailingSlashBehavior', 'i18n')):
            raise ValueError('HOSTED_HEADERS_OR_ROUTING_MISMATCH')
        verify_version_files(cloud, name, attempt['gzipHashes'])
        verify_public(c)
        before = json.loads((evidence / 'baseline.json').read_text())
        after = protected(c, cloud)
        c.save(evidence / 'after.json', after)
        if before != after:
            raise ValueError('PROTECTED_FUNCTIONS_OR_IAM_CHANGED')
        report.update(status='B3_HOSTING_DEPLOYMENT_VERIFIED', allFunctionsIamUnchanged=True,
                      statisticsEnabled=False, release=current.get('name'), version=name,
                      rollbackVersion=OLD_VERSION, applicationFilesVerified=len(FILES))
    except Exception as error:
        report['errors'].append(str(error) if isinstance(error, (ValueError, c.Stop)) else type(error).__name__)
    c.save(evidence / 'postcheck.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report['status'] == 'B3_HOSTING_DEPLOYMENT_VERIFIED'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--hosting-prep', required=True, type=Path)
    ap.add_argument('--evidence-dir', required=True, type=Path)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--execute-approved-b3', action='store_true')
    mode.add_argument('--postcheck-only', action='store_true')
    args = ap.parse_args()
    os.umask(0o077)
    c = core()
    prep = args.hosting_prep.absolute()
    evidence = args.evidence_dir.absolute()
    evidence.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = (Path.home() / '.nexus-b3-hosting.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if args.postcheck_only:
        return 0 if postcheck(c, c.Cloud(), evidence, prep) else 1
    if any(evidence.iterdir()):
        raise ValueError('REQUIRE_NEW_EMPTY_EVIDENCE_DIRECTORY')
    validate(prep)
    node, cli, env = c.tools()
    cloud = c.Cloud()
    site = cloud.request(BASE + 'projects/homebasedb/sites/homebasedb')
    if site.get('name') != 'projects/homebasedb/sites/homebasedb':
        raise ValueError('SITE_IDENTITY_MISMATCH')
    if live(cloud).get('version', {}).get('name') != OLD_VERSION:
        raise ValueError('LIVE_VERSION_DRIFT_STOP_FOR_REVIEW')
    finalized(cloud, OLD_VERSION)
    print('核對所有Functions／IAM及B2關閉參數；不安裝依賴、不修改開關', flush=True)
    baseline = protected(c, cloud)
    c.save(evidence / 'baseline.json', baseline)
    # Recheck local assets and live release after slower inventory reads.
    validate(prep)
    if live(cloud).get('version', {}).get('name') != OLD_VERSION:
        raise ValueError('LIVE_VERSION_DRIFT_STOP_FOR_REVIEW')
    attempt = {'candidate': CANDIDATE, 'prep': str(prep),
               'startedAt': dt.datetime.now(dt.timezone.utc).isoformat(),
               'gzipHashes': gzip_hashes(node, prep), 'command': deploy_args(node, cli, prep)}
    reserve(c, evidence, attempt, Path.home() / '.nexus-b3-hosting-attempt.json')
    print('開始已核准B3單次Hosting部署；不要中斷後重送', flush=True)
    try:
        with (evidence / 'firebase.log').open('w') as log:
            proc = subprocess.Popen(attempt['command'], cwd=prep, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                log.write(line)
                log.flush()
                print(line, end='', flush=True)
            exit_code = proc.wait()
        c.save(evidence / 'cli-result.json', {'exitCode': exit_code, 'automaticRetry': False})
    finally:
        print('部署已記錄；只做唯讀後檢，不自動重送。證據：' + str(evidence), flush=True)
    return 0 if postcheck(c, cloud, evidence, prep) else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print('停止：' + (str(error) if isinstance(error, ValueError) else type(error).__name__), file=sys.stderr)
        raise SystemExit(1)
