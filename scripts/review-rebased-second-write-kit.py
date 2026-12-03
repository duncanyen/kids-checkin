#!/usr/bin/env python3
"""Prepare fixed write-kit sources and run READ-ONLY review. No snapshot/upload/migration action."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import urllib.request

MANIFEST_SHA = '0a20c46d9fe428e2c962116df25d14c93133c348e43c64d11807bf08ef28a107'
PLAN = '526fba2ca38bb06b2dfdfa4d351d7f0eca7c9474982de8e971e2bf06f9fb7c6e'
BATCH = '9b4ed78b81980f1a61fda20aa45e6efb45eaee0f5a3a2bc93798d3ad370f4d6a'


def fetch(url, limit):
    with urllib.request.urlopen(url, timeout=45) as response:
        body = response.read(limit+1)
    if len(body) > limit:
        raise RuntimeError('PUBLIC_SOURCE_TOO_LARGE')
    return body


def validate_manifest(data):
    if hashlib.sha256(data).hexdigest() != MANIFEST_SHA:
        raise RuntimeError('FIXED_SOURCE_MANIFEST_CHANGED')
    manifest = json.loads(data)
    if manifest.get('schema') != 1 or manifest.get('planHash') != PLAN or manifest.get('batchPlanHash') != BATCH or len(manifest.get('files', {})) != 18:
        raise RuntimeError('EXACT_18_SOURCE_FILES_REQUIRED')
    for name, digest in manifest['files'].items():
        p = PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or p.parts[0] not in ('scripts', 'game-admin') or str(p) != name or not re.fullmatch('[0-9a-f]{64}', digest):
            raise RuntimeError('UNSAFE_PUBLIC_SOURCE_MANIFEST')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.source_commit):
        raise RuntimeError('EXACT_SOURCE_COMMIT_REQUIRED')
    os.umask(0o077)
    out = Path(args.output).resolve()
    if out.exists() or any((p/'.git').exists() for p in (out, *out.parents)):
        raise RuntimeError('NEW_PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    base = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/'+args.source_commit
    data = fetch(base+'/scripts/rebased-second-write-sources.json', 65536)
    manifest = validate_manifest(data)
    out.mkdir(parents=True, mode=0o700)
    kit = out/'source-kit'
    kit.mkdir(mode=0o700)
    for name, expected in manifest['files'].items():
        body = fetch(base+'/'+name, 4*1024*1024)
        if hashlib.sha256(body).hexdigest() != expected:
            raise RuntimeError('PUBLISHED_SOURCE_SHA_MISMATCH')
        target = kit/name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open('xb') as f:
            f.write(body)
    (kit/'scripts/rebased-second-write-sources.json').write_bytes(data)
    home = Path.home()
    inputs = {'rebasePrepared': str(home/'nexus-second-rebaseline.iqZUKC/prepared'),
              'historicalSnapshotDir': str(home/'nexus-rebased-second-snapshots.JxeBon/result'),
              'historicalProofDir': str(home/'nexus-rebased-second-upload-proof.kzn_2qkz')}
    inputs_file = out/'inputs.private.json'
    inputs_file.write_text(json.dumps(inputs, ensure_ascii=False, indent=2)+'\n')
    node = home/'.nexus-test-tools/node_modules/node/bin/node'
    prepared = out/'prepared'
    print('固定 18 檔來源核對通過；離線準備正式入口，不取得新快照', flush=True)
    subprocess.run([str(node), str(kit/'scripts/prepare-rebased-second-batch-write-kit.cjs'),
                    '--inputs', str(inputs_file), '--output', str(prepared)], check=True)
    print('私人正式入口：'+str(prepared), flush=True)
    print('開始唯讀入口審查；尚未授權移轉', flush=True)
    subprocess.run([str(node), str(prepared/'source/scripts/run-rebased-second-batch-entry.cjs'),
                    '--prepared-dir', str(prepared), '--operation', 'review'], check=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('正式入口準備／唯讀審查停止：'+type(e).__name__+'；未執行移轉或取得新快照。')
        raise SystemExit(1)
