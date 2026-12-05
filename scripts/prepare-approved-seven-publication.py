#!/usr/bin/env python3
"""Pinned form/packet preparation and read-only postcheck; publication uses the official admin site."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import urllib.request


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation', choices=['prepare', 'postcheck', 'form', 'form-postcheck', 'history-postcheck'])
    p.add_argument('--source-commit', required=True)
    p.add_argument('--review-dir', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', a.source_commit):
        raise ValueError('FULL_COMMIT_REQUIRED')
    root = Path(a.output).expanduser().absolute()
    if root.exists() or any((d / '.git').exists() for d in [root, *root.parents]):
        raise ValueError('NEW_PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    os.umask(0o077)
    root.mkdir(parents=True, mode=0o700)
    base = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/' + a.source_commit + '/'
    with urllib.request.urlopen(base + 'scripts/approved-seven-publication-sources.json', timeout=40) as response:
        manifest = json.load(response)
    files = manifest.get('files', {})
    if manifest.get('schema') != 1 or len(files) != 16:
        raise ValueError('EXACT_PUBLICATION_KIT_REQUIRED')
    for name, expected in files.items():
        if (str(PurePosixPath(name)) != name or not name.startswith(('scripts/', 'game-admin/')) or
                any(x in ('', '.', '..') for x in name.split('/')) or not re.fullmatch('[a-f0-9]{64}', expected)):
            raise ValueError('INVALID_SOURCE_PIN')
        with urllib.request.urlopen(base + name, timeout=40) as response:
            data = response.read(4194305)
        if len(data) > 4194304 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('SOURCE_CHANGED')
        dest = root / 'source' / name
        dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        dest.write_bytes(data)
    (root / 'source-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('固定 16 檔核對通過；Cloud Shell 僅唯讀重檢／對帳', flush=True)
    result = subprocess.run([
        str(Path.home() / '.nexus-test-tools/node_modules/node/bin/node'),
        str(root / 'source/scripts/prepare-approved-seven-publication.cjs'), a.operation,
        '--review-dir', str(Path(a.review_dir).expanduser().resolve()), '--output', str(root / 'result')],
        capture_output=True, text=True)
    (root / 'execution.private.json').write_text(json.dumps({
        'exitCode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr,
        'sourceCommit': a.source_commit}, ensure_ascii=False, indent=2) + '\n')
    print(result.stdout, end='')
    if result.returncode:
        for line in result.stderr.splitlines():
            if line.startswith('READ_ONLY_DIAGNOSTIC_JSON:'):
                print(json.dumps(json.loads(line.partition(':')[2]), ensure_ascii=False, indent=2))
        print('入口停止；診斷：' + str(root / 'execution.private.json'))
        raise SystemExit(result.returncode)
    if a.operation == 'prepare':
        print('開啟已登入的 https://homebasedb.web.app；在瀏覽器主控台貼上以下內容（不是 Cloud Shell）：')
        print((root / 'result/publish.browser.js').read_text())
    elif a.operation == 'form':
        for filename, operation in [('recheck-only.sh', 'form'), ('postcheck-only.sh', 'form-postcheck')]:
            command = shlex.join(['python3', str(Path(__file__).resolve()), operation,
                                  '--source-commit', a.source_commit, '--review-dir', str(Path(a.review_dir).expanduser().resolve())])
            script = ('#!/usr/bin/env bash\nset -euo pipefail\numask 077\n'
                      'NEXUS_CHECK_DIR="$(mktemp -d "$HOME/nexus-seven-form-check.XXXXXX")"\n'
                      'exec ' + command + ' --output "$NEXUS_CHECK_DIR/run"\n')
            (root / filename).write_text(script)
        print('填妥表單後、按預覽前，唯讀複核：bash ' + shlex.quote(str(root / 'recheck-only.sh')))
        print('按鈕發布後，唯讀後檢：bash ' + shlex.quote(str(root / 'postcheck-only.sh')))


if __name__ == '__main__':
    main()
