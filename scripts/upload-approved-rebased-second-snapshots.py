#!/usr/bin/env python3
"""One approved archive only. Never writes Firestore, IAM, releases or migrations."""
import argparse
import datetime
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile

PLAN = '526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e'
BATCH = '9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a'
PREFLIGHT = '1460e9ffcd0d5164761ac2b616555796b9e7fd32a54e4b99b3a846edd762f74e'
SHA = '0a23f2c557eda7b1a4ddab6bcbab6b5d4298a372d9b6feceb81ff25def4e029d'
MANIFEST = '4641d0923a63267cb8b72ce11c8b7fedf3c21ff16abf9e81a7e70c631d67304c'
PROPOSAL = '7361ada93d32da2fb473eb22c654fbcc0b9208b61aae2e75b92af2b7efe3e0f6'
SIZE = 22392
BUCKET = 'homebasedb-refinement-backup-476832900272'
NAME = f'weapon-migration-snapshots/{PLAN}/{BATCH}/{PREFLIGHT}/{SHA}.tar.gz'
URI = f'gs://{BUCKET}/{NAME}'
PACKAGE = Path('/home/duncan_yen/nexus-rebased-second-snapshots.JxeBon/result/package')
ARCHIVE = PACKAGE / 'second-batch-snapshots.private.tar.gz'
NAMES = {'manifest.private.json', 'preflight-binding.private.json', 'summary.json'} | {
    f'farm-{i:03d}.full.private.json' for i in range(1, 6)}


def require(ok, code):
    if not ok:
        raise RuntimeError(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':'), allow_nan=False).encode())


def regular(file):
    require(not file.is_symlink() and file.is_file() and file.stat().st_size <= 32*1024*1024,
            'REGULAR_BOUNDED_LOCAL_FILE_REQUIRED')
    return file.read_bytes()


def verify_archive(data, *, expected_sha=SHA, expected_size=SIZE, manifest_sha=MANIFEST):
    require(len(data) == expected_size and digest(data) == expected_sha, 'ARCHIVE_SIZE_OR_SHA_MISMATCH')
    contents = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        members = archive.getmembers()
        require(len(members) <= 9, 'UNEXPECTED_ARCHIVE_MEMBER_COUNT')
        total = 0
        for member in members:
            if member.name in ('.', './') and member.isdir():
                continue
            name = member.name[2:] if member.name.startswith('./') else member.name
            p = PurePosixPath(name)
            require(member.isfile() and not p.is_absolute() and '..' not in p.parts
                    and name in NAMES and name not in contents, 'UNSAFE_OR_EXTRA_ARCHIVE_MEMBER')
            total += member.size
            require(0 <= member.size <= 8*1024*1024 and total <= 32*1024*1024, 'ARCHIVE_EXPANSION_LIMIT')
            contents[name] = archive.extractfile(member).read()
    require(set(contents) == NAMES, 'EXACT_EIGHT_FILES_REQUIRED')
    require(digest(contents['manifest.private.json']) == manifest_sha, 'MANIFEST_SHA_MISMATCH')
    manifest = json.loads(contents['manifest.private.json'])
    require(manifest.get('planHash') == PLAN and manifest.get('batchPlanHash') == BATCH
            and manifest.get('preflightHash') == PREFLIGHT, 'MANIFEST_BINDING_MISMATCH')
    entries = manifest.get('entries', [])
    require(len(entries) == 7 and len({e['path'] for e in entries}) == 7
            and {e['path'] for e in entries} == NAMES - {'manifest.private.json'}, 'MANIFEST_ENTRY_SET_MISMATCH')
    for entry in entries:
        b = contents[entry['path']]
        require(type(entry['bytes']) is int and len(b) == entry['bytes'] and digest(b) == entry['sha256'],
                'ARCHIVE_ENTRY_HASH_OR_SIZE_MISMATCH')
    return manifest


def proposal_check():
    proposal = json.loads(regular(PACKAGE / 'upload-proposal.json'))
    body = {k: v for k, v in proposal.items() if k != 'uploadProposalHash'}
    require(proposal.get('uploadProposalHash') == PROPOSAL and fingerprint(body) == PROPOSAL,
            'EXACT_APPROVED_PROPOSAL_REQUIRED')
    expected = ['gcloud', 'storage', 'cp', str(ARCHIVE), URI, '--if-generation-match=0', '--billing-project=homebasedb']
    require(proposal.get('planHash') == PLAN and proposal.get('batchPlanHash') == BATCH
            and proposal.get('preflightHash') == PREFLIGHT and proposal.get('archiveSha256') == SHA
            and proposal.get('manifestSha256') == MANIFEST and proposal.get('archiveBytes') == SIZE
            and proposal.get('fileCountIncludingManifest') == 8 and proposal.get('proposedUri') == URI
            and proposal.get('archivePath') == str(ARCHIVE) and proposal.get('uploadCommandArguments') == expected,
            'UPLOAD_SCOPE_MISMATCH')
    return proposal, expected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--execute-approved', action='store_true')
    action.add_argument('--verify-only', action='store_true')
    args = parser.parse_args(argv)
    os.umask(0o077)
    proposal, command = proposal_check()
    verify_archive(regular(ARCHIVE))
    proof = Path(tempfile.mkdtemp(prefix='nexus-rebased-second-upload-proof.', dir=str(Path.home())))
    print('本機提案、包雜湊與全部 8 檔核對通過', flush=True)
    print('作業證據目錄：'+str(proof), flush=True)
    if args.execute_approved:
        marker = PACKAGE / 'approved-upload-attempt.private.json'
        with marker.open('x') as f:
            json.dump({'proposalHash': PROPOSAL, 'archiveSha256': SHA, 'uri': URI,
                       'startedAt': datetime.datetime.now(datetime.timezone.utc).isoformat()}, f)
            f.flush()
            os.fsync(f.fileno())
        print('開始已核准的單次上傳；中斷後僅使用 --verify-only', flush=True)
        subprocess.run(command, check=True)
    obj = json.loads(subprocess.run(['gcloud', 'storage', 'objects', 'describe', URI,
                                    '--billing-project=homebasedb', '--format=json'],
                                   capture_output=True, text=True, check=True).stdout)
    generation = str(obj.get('generation', ''))
    require(generation.isdigit() and obj.get('bucket') == BUCKET and obj.get('name') == NAME
            and str(obj.get('size')) == str(SIZE), 'REMOTE_OBJECT_IDENTITY_MISMATCH')
    (proof / 'object.json').write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n')
    target = proof / 'readback.private.tar.gz'
    subprocess.run(['gcloud', 'storage', 'cp', URI+'#'+generation, str(target),
                    '--billing-project=homebasedb'], check=True)
    manifest = verify_archive(regular(target))
    expires = datetime.datetime.fromisoformat(proposal['expiresAt'].replace('Z', '+00:00'))
    require(manifest.get('expiresAt') == proposal['expiresAt'], 'ARCHIVED_EXPIRY_MISMATCH')
    result = {'status': 'SECOND_BATCH_SNAPSHOT_OFF_MACHINE_VERIFIED', 'planHash': PLAN,
              'batchPlanHash': BATCH, 'generation': generation, 'archiveSha256': SHA,
              'manifestSha256': MANIFEST, 'uploadProposalHash': PROPOSAL, 'preflightHash': PREFLIGHT,
              'verifiedFilesIncludingManifest': 8, 'expiresAt': proposal['expiresAt'],
              'preflightExpiredAtVerification': datetime.datetime.now(datetime.timezone.utc) >= expires,
              'iamChanged': False, 'playerDataWrites': False, 'migrationAuthorized': False,
              'migrationExecuted': False, 'featureActivation': False, 'proofDirectory': str(proof)}
    (proof / 'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        code = str(e) if isinstance(e, RuntimeError) else type(e).__name__
        print('上傳／核對停止；保留證據。若上傳已嘗試，不重送，改用 --verify-only。原因：'+code)
        raise SystemExit(1)
