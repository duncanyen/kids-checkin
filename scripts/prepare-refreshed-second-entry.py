#!/usr/bin/env python3
"""Download a pinned source graph, prepare the second-batch entry and review it read-only.

Does not capture fresh full snapshots, upload evidence, authorize or execute migration.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, limit):
    with urllib.request.build_opener(NoRedirect()).open(url, timeout=45) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('PUBLISHED_SOURCE_TOO_LARGE')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--parent-prepared', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if not re.fullmatch('[a-f0-9]{40}', args.source_commit):
        raise ValueError('EXACT_SOURCE_COMMIT_REQUIRED')
    dest = args.output.resolve()
    if dest.exists() or any((p / '.git').exists() for p in [dest, *dest.parents]):
        raise ValueError('NEW_PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    base = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/' + args.source_commit
    manifest_bytes = fetch(base + '/scripts/refreshed-second-sources.json', 65536)
    manifest = json.loads(manifest_bytes)
    files = manifest['files']
    if manifest.get('schema') != 1 or len(files) != 14 or 'scripts/refresh-second-batch-entry.cjs' not in files:
        raise ValueError('COMPLETE_PINNED_SOURCE_GRAPH_REQUIRED')
    for name, sha in files.items():
        p = PurePosixPath(name)
        if (not name.startswith(('scripts/', 'game-admin/')) or str(p) != name or
                any(part in ('', '.', '..') for part in name.split('/')) or
                not re.fullmatch('[a-f0-9]{64}', sha)):
            raise ValueError('SAFE_PINNED_SOURCE_PATH_REQUIRED')
    dest.mkdir(parents=True, mode=0o700)
    source = dest / 'toolkit'
    for name, sha in files.items():
        data = fetch(base + '/' + name, 4 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError('PINNED_SOURCE_HASH_MISMATCH')
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open('xb') as out:
            out.write(data)
    (source / 'scripts/refreshed-second-sources.json').write_bytes(manifest_bytes)
    node = Path.home() / '.nexus-test-tools/node_modules/node/bin/node'
    if not node.is_file():
        raise ValueError('EXISTING_PRIVATE_NODE_REQUIRED')
    prepared = dest / 'prepared'
    print('固定 14 檔來源核對通過；開始新計畫與唯讀入口審查，不取得新快照、不移轉', flush=True)
    subprocess.run([str(node), str(source / 'scripts/refresh-second-batch-entry.cjs'), 'prepare',
                    '--parent-prepared', str(args.parent_prepared.resolve()), '--output', str(prepared)], check=True)
    print('新版私人入口：' + str(prepared), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('第二批入口準備停止；未移轉或部署：' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
        raise SystemExit(2)
