#!/usr/bin/env python3
"""Prepare the selected third cohort and back up its snapshots in one bounded workflow.

The only cloud write is one generation-zero upload to the private proposal path.
No migration, resume, rollback, deployment, IAM or admission action is supported.
After an interrupted upload, --verify-only performs cloud reads only.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import uuid
import urllib.request
from zoneinfo import ZoneInfo

SOURCE_HASH = 'd90cd156f94bc29ab294b136c68815a0170e6944af13ddc107c83bac0777df35'
PREFIX = 'gs://homebasedb-refinement-backup-476832900272/weapon-migration-snapshots/'
READ_MODES = {'prepare', 'capture', 'verify-upload', 'bind', 'review'}
MIN_SECONDS = 180


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def read_json(file):
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 4 * 1024 * 1024:
        raise ValueError('BOUNDED_REGULAR_JSON_REQUIRED')
    return json.loads(file.read_text())


def save(root, name, data):
    with (root / name).open('x') as out:
        json.dump(data, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write('\n')


def seconds_left(expires_at, now=None):
    stamp = datetime.datetime.fromisoformat(expires_at.replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('TIMEZONE_REQUIRED')
    return (stamp - (now or datetime.datetime.now(datetime.timezone.utc))).total_seconds()


def fresh(expires_at):
    if seconds_left(expires_at) < MIN_SECONDS:
        raise ValueError('SNAPSHOT_EXPIRED_OR_LESS_THAN_THREE_MINUTES_REMAINING')


def taipei(expires_at):
    return datetime.datetime.fromisoformat(expires_at.replace('Z', '+00:00')).astimezone(ZoneInfo('Asia/Taipei')).isoformat()


def verify_source(prepared):
    spec = read_json(prepared / 'operation.private.json')
    if (spec.get('mode') != 'SELECTED_THIRD_WRITE_KIT' or spec.get('project') != 'homebasedb' or
            spec.get('database') != '(default)' or
            len(spec.get('sourceSha256', {})) != 12 or fingerprint(spec['sourceSha256']) != SOURCE_HASH):
        raise ValueError('EXACT_SELECTED_THIRD_SOURCE_REQUIRED')
    for name, expected in spec['sourceSha256'].items():
        if (str(PurePosixPath(name)) != name or not name.startswith(('scripts/', 'game-admin/')) or
                any(part in ('', '.', '..') for part in name.split('/'))):
            raise ValueError('SAFE_SOURCE_PATH_REQUIRED')
        file = prepared / 'source' / name
        if file.is_symlink() or not file.is_file() or file.stat().st_size > 4 * 1024 * 1024 or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError('PINNED_ENTRY_SOURCE_CHANGED')
    return spec


class Runner:
    def __init__(self, work, node=None):
        self.work = work
        self.node = node or Path.home() / '.nexus-test-tools/node_modules/node/bin/node'

    def node_operation(self, prepared, operation, *args):
        if operation not in READ_MODES:
            raise ValueError('MIGRATION_AND_OTHER_WRITE_ENTRY_OPERATIONS_FORBIDDEN')
        verify_source(prepared)
        entry = prepared / 'source/scripts/run-selected-third-entry.cjs'
        self._invoke(entry, operation, *args)

    def prepare_toolkit(self, toolkit, review_dir, completed_second_dir, prepared):
        entry = toolkit / 'scripts/run-selected-third-entry.cjs'
        self._invoke(entry, 'prepare', '--review-dir', review_dir, '--completed-second-dir', completed_second_dir, '--output', prepared)

    def _invoke(self, entry, operation, *args):
        if operation not in READ_MODES:
            raise ValueError('MIGRATION_AND_OTHER_WRITE_ENTRY_OPERATIONS_FORBIDDEN')
        result = subprocess.run([str(self.node), str(entry), operation, *map(str, args)],
                                capture_output=True, text=True)
        tag = operation + '-' + uuid.uuid4().hex
        save(self.work, tag + '.private.json', {'exitCode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr})
        if result.returncode:
            raise ValueError('READ_ONLY_ENTRY_' + operation.upper().replace('-', '_') + '_FAILED_SEE_PRIVATE_LOG')

    def validate_package(self, prepared, package):
        verify_source(prepared)
        code = """const path=require('node:path');
const [prepared,pack]=process.argv.slice(1),E=require(path.join(prepared,'source/scripts/run-selected-third-entry.cjs'));
const loaded=E.load(prepared),P=require(path.join(prepared,'source/scripts/selected-third-packets.cjs'));
P.validatePackage(loaded,pack,path.join(pack,'third-batch-final-snapshots.private.tar.gz'));
"""
        # The pinned entry's validator checks all eleven files and the full evidence bindings.
        subprocess.run([str(self.node), '-e', code, str(prepared), str(package)],
                       capture_output=True, text=True, check=True)
        return validate_proposal(prepared, package)

    def upload_once(self, prepared, package):
        proposal = self.validate_package(prepared, package)
        fresh(proposal['expiresAt'])
        marker = self.work / 'upload-attempt.private.json'
        save(self.work, marker.name, {'proposalHash': proposal['uploadProposalHash'],
                                     'archiveSha256': proposal['archiveSha256'], 'uri': proposal['proposedUri']})
        print('新包及全部 11 檔核對通過；單次上傳，既有物件不覆寫', flush=True)
        # Construct arguments here; never execute a command supplied by a proposal.
        result = subprocess.run(['gcloud', 'storage', 'cp',
                                 str(package / 'third-batch-final-snapshots.private.tar.gz'), proposal['proposedUri'],
                                 '--if-generation-match=0', '--billing-project=homebasedb'])
        if result.returncode:
            raise ValueError('UPLOAD_UNCERTAIN_USE_VERIFY_ONLY_NO_RESUBMIT')


def validate_proposal(prepared, package):
    p = read_json(package / 'upload-proposal.json')
    spec = read_json(prepared / 'operation.private.json')
    body = {k: v for k, v in p.items() if k != 'uploadProposalHash'}
    if (fingerprint(body) != p.get('uploadProposalHash') or
            p.get('status') != 'SELECTED_THIRD_SNAPSHOT_UPLOAD_PROPOSAL_ONLY' or
            p.get('planHash') != spec['planHash'] or p.get('batchPlanHash') != spec['batchPlanHash'] or
            p.get('fileCountIncludingManifest') != 11 or
            any(not re.fullmatch('[a-f0-9]{64}', str(p.get(k, ''))) for k in
                ['planHash', 'batchPlanHash', 'preflightHash', 'archiveSha256', 'manifestSha256'])):
        raise ValueError('SNAPSHOT_PROPOSAL_BINDING_MISMATCH')
    uri = PREFIX + '/'.join([p['planHash'], p['batchPlanHash'], p['preflightHash'], p['archiveSha256'] + '.tar.gz'])
    archive = package / 'third-batch-final-snapshots.private.tar.gz'
    if (p.get('proposedUri') != uri or p.get('cloudWrites') is not False or p.get('migrationAuthorized') is not False or
            p.get('migrationExecuted') is not False or p.get('featureActivation') is not False or
            type(p.get('archiveBytes')) is not int or not 0 < p['archiveBytes'] <= 32 * 1024 * 1024 or
            archive.is_symlink() or not archive.is_file() or archive.stat().st_size != p['archiveBytes'] or
            hashlib.sha256(archive.read_bytes()).hexdigest() != p['archiveSha256']):
        raise ValueError('PRIVATE_ARCHIVE_OR_DESTINATION_MISMATCH')
    return p


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download_toolkit(work, commit):
    if not re.fullmatch('[a-f0-9]{40}', commit or ''):
        raise ValueError('EXACT_FIXED_SOURCE_COMMIT_REQUIRED')
    base = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/' + commit
    opener = urllib.request.build_opener(NoRedirect())

    def fetch(name, limit):
        with opener.open(base + '/' + name, timeout=45) as response:
            data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError('PUBLISHED_SOURCE_TOO_LARGE')
        return data

    raw = fetch('scripts/selected-third-sources.json', 65536)
    manifest = json.loads(raw)
    files = manifest.get('files', {})
    if manifest.get('schema') != 1 or len(files) != 12 or fingerprint(files) != SOURCE_HASH:
        raise ValueError('EXACT_FIXED_SOURCE_MANIFEST_REQUIRED')
    toolkit = work / 'fixed-toolkit'
    for name, expected in files.items():
        if (str(PurePosixPath(name)) != name or not name.startswith(('scripts/', 'game-admin/')) or
                any(part in ('', '.', '..') for part in name.split('/'))):
            raise ValueError('SAFE_PUBLISHED_SOURCE_PATH_REQUIRED')
        data = fetch(name, 4 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('FIXED_SOURCE_HASH_MISMATCH')
        target = toolkit / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open('xb') as out:
            out.write(data)
    (toolkit / 'scripts/selected-third-sources.json').write_bytes(raw)
    return toolkit


def finish(runner, work, prepared, package, allow_historical=False):
    proposal = runner.validate_package(prepared, package)
    if not allow_historical:
        fresh(proposal['expiresAt'])
    proof = work / ('proof-' + uuid.uuid4().hex)
    print('下載同一物件版本並核對全部 11 檔；不再上傳', flush=True)
    runner.node_operation(prepared, 'verify-upload', '--prepared-dir', prepared,
                          '--package-dir', package, '--output', proof)
    verification = read_json(proof / 'verification.json')
    if (verification.get('status') != 'SELECTED_THIRD_SNAPSHOT_OFF_MACHINE_VERIFIED' or
            verification.get('archiveSha256') != proposal['archiveSha256'] or
            verification.get('preflightHash') != proposal['preflightHash'] or
            verification.get('uploadProposalHash') != proposal['uploadProposalHash'] or
            verification.get('verifiedFilesIncludingManifest') != 11):
        raise ValueError('OFF_MACHINE_VERIFICATION_REQUIRED')
    if allow_historical and seconds_left(proposal['expiresAt']) < MIN_SECONDS:
        report = {'status': 'SNAPSHOT_OFF_MACHINE_VERIFIED_HISTORICAL_ONLY',
                  'archiveSha256': proposal['archiveSha256'], 'generation': str(verification['generation']),
                  'verifiedFilesIncludingManifest': 11, 'proofDirectory': str(proof),
                  'snapshotExpiresAtTaipei': taipei(proposal['expiresAt']),
                  'cloudWrites': False, 'migrationAuthorized': False, 'migrationExecuted': False,
                  'featureActivation': False, 'finalApprovalEntryCreated': False}
        save(work, 'historical-verification-' + uuid.uuid4().hex + '.json', report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return report
    fresh(proposal['expiresAt'])
    final = work / ('final-prepared-' + uuid.uuid4().hex)
    runner.node_operation(prepared, 'bind', '--prepared-dir', prepared, '--package-dir', package,
                          '--proof-dir', proof, '--output', final)
    print('建立最終綁定並完成唯讀入口審查；不執行移轉', flush=True)
    runner.node_operation(final, 'review', '--prepared-dir', final)
    reviewed = read_json(final / 'entry-review.private.json')
    binding = reviewed['binding']
    if (reviewed.get('blockers') != [] or fingerprint(binding) != reviewed.get('entryBindingHash') or
            binding.get('offMachineVerified') is not True or
            str(binding.get('snapshotGeneration')) != str(verification.get('generation'))):
        raise ValueError('FINAL_REVIEW_NOT_READY')
    fresh(proposal['expiresAt'])
    final_plan = read_json(prepared / 'design.private.json')['plan']
    planned = final_plan['farms']
    report = {'status': 'SELECTED_THIRD_FINAL_READY_FOR_SEPARATE_APPROVAL',
              'planHash': proposal['planHash'], 'batchPlanHash': proposal['batchPlanHash'],
              'entryBindingHash': reviewed['entryBindingHash'], 'preflightHash': proposal['preflightHash'],
              'candidatePlanHash': final_plan.get('candidateHash'), 'requestedSelectionHash': final_plan.get('requestedSelectionHash'),
              'sourceManifestHash': SOURCE_HASH, 'farmCount': 5, 'requestedOpeningFarmCount': 7, 'alreadyMigratedSkippedCount': 2,
              'expectedPaidWeapons': sum(r['expectedPaidWeapons'] for r in planned),
              'expectedAllocationDocuments': sum(r['expectedAllocationCount'] for r in planned),
              'archiveSha256': proposal['archiveSha256'],
              'generation': str(verification['generation']), 'verifiedFilesIncludingManifest': 11,
              'snapshotExpiresAt': proposal['expiresAt'], 'snapshotExpiresAtTaipei': taipei(proposal['expiresAt']),
              'snapshotSecondsRemaining': int(seconds_left(proposal['expiresAt'])),
              'finalPreparedDirectory': str(final), 'proofDirectory': str(proof),
              'cloudSnapshotUploaded': True, 'productionPlayerWrites': False, 'migrationAuthorized': False,
              'migrationExecuted': False, 'featureActivation': False, 'iamChanged': False,
              'writeExecutorPrepared': True, 'newlyAllowlisted': 0, 'priorBatchCurrentAssetsVerified': True,
              'latestSnapshotIndependentlyRestored': False,
              'automaticRetry': False, 'automaticRollback': False}
    save(work, 'ready-' + uuid.uuid4().hex + '.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def workflow(args):
    if args.verify_only:
        work = args.output.resolve()
        state = read_json(work / 'flow.private.json')
        prepared, package = Path(state['preparedDirectory']), Path(state['packageDirectory'])
        proposal = Runner(work).validate_package(prepared, package)
        if proposal['uploadProposalHash'] != state.get('proposalHash') or state.get('migrationAuthorized') is not False:
            raise ValueError('ORIGINAL_FLOW_PROPOSAL_CHANGED')
        print('僅續做異機下載及唯讀審查；不重新上傳、不移轉', flush=True)
        return finish(Runner(work), work, prepared, package, allow_historical=True)
    work = args.output.resolve()
    if work.exists() or any((p / '.git').exists() for p in [work, *work.parents]):
        raise ValueError('NEW_PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    work.mkdir(parents=True, mode=0o700)
    print('私人作業目錄：' + str(work), flush=True)
    runner = Runner(work)
    prepared, package = work / 'base-prepared', work / 'package'
    toolkit = download_toolkit(work, args.source_commit)
    print('重新核對現況並建立新計畫；過期舊包保留，不延長其日期', flush=True)
    runner.prepare_toolkit(toolkit, args.review_dir.resolve(), args.completed_second_dir.resolve(), prepared)
    runner.node_operation(prepared, 'capture', '--prepared-dir', prepared, '--output', package)
    p = runner.validate_package(prepared, package)
    save(work, 'flow.private.json', {'preparedDirectory': str(prepared), 'packageDirectory': str(package),
                                   'proposalHash': p['uploadProposalHash'], 'migrationAuthorized': False})
    runner.upload_once(prepared, package)
    return finish(runner, work, prepared, package)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--refresh-and-backup', action='store_true')
    mode.add_argument('--verify-only', action='store_true')
    parser.add_argument('--review-dir', type=Path)
    parser.add_argument('--completed-second-dir', type=Path)
    parser.add_argument('--source-commit')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.refresh_and_backup and (args.review_dir is None or args.completed_second_dir is None or args.source_commit is None):
        parser.error('--review-dir, --completed-second-dir and --source-commit are required for --refresh-and-backup')
    os.umask(0o077)
    workflow(args)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('流程停止；不自動重送、不移轉：' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
        print('若曾送出上傳，只以同一 --output 搭配 --verify-only 續查；不要重跑上傳。')
        raise SystemExit(2)
