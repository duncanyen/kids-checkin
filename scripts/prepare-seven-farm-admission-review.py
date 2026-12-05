#!/usr/bin/env python3
"""Download a pinned read-only review kit; never publish, upload or migrate."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import urllib.request


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-commit', required=True)
    p.add_argument('--completed-third-dir', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', a.source_commit):
        raise ValueError('FULL_COMMIT_REQUIRED')
    root = Path(a.output).expanduser().absolute()
    if root.exists() or any((parent / '.git').exists() for parent in [root, *root.parents]):
        raise ValueError('NEW_PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    os.umask(0o077)
    root.mkdir(parents=True, mode=0o700)
    base = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/' + a.source_commit + '/'
    with urllib.request.urlopen(base + 'scripts/seven-farm-admission-sources.json', timeout=40) as response:
        manifest = json.load(response)
    if manifest.get('schema') != 1 or len(manifest.get('files', {})) != 12:
        raise ValueError('EXACT_READ_ONLY_KIT_REQUIRED')
    for name, expected in manifest['files'].items():
        parts = PurePosixPath(name)
        if (str(parts) != name or not name.startswith(('scripts/', 'game-admin/')) or
                any(part in ('', '.', '..') for part in name.split('/')) or
                not re.fullmatch('[0-9a-f]{64}', expected)):
            raise ValueError('INVALID_SOURCE_PIN')
        with urllib.request.urlopen(base + name, timeout=40) as response:
            data = response.read(4 * 1024 * 1024 + 1)
        if len(data) > 4 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('PINNED_SOURCE_CHANGED')
        dest = root / 'source' / name
        dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        dest.write_bytes(data)
    (root / 'source-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (root / 'source/scripts/seven-farm-admission-sources.json').write_text(json.dumps(manifest, indent=2) + '\n')
    node = Path.home() / '.nexus-test-tools/node_modules/node/bin/node'
    print('固定 12 檔核對通過；唯讀審查七農場、參數與權限，不發布、不移轉', flush=True)
    command = [str(node), str(root / 'source/scripts/review-seven-farm-admission.cjs'),
               '--completed-third-dir', str(Path(a.completed_third_dir).expanduser().resolve()),
               '--output', str(root / 'review')]
    result = subprocess.run(command, capture_output=True, text=True)
    (root / 'execution.private.json').write_text(json.dumps({
        'exitCode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr,
        'sourceCommit': a.source_commit}, ensure_ascii=False, indent=2) + '\n')
    print(result.stdout, end='')
    if result.returncode:
        print('唯讀審查停止；私人診斷：' + str(root / 'execution.private.json'))
        raise SystemExit(result.returncode)
    print('審查目錄：' + str(root / 'review'))


if __name__ == '__main__':
    main()
