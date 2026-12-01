#!/usr/bin/env python3
"""Download pinned second-batch entry, prepare locally, then invoke review only."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import urllib.request

MANIFEST_SHA256 = 'b3823a459112fadee551f3202155789e29645b7b62fc2e279ab9f2e4d9ef91d7'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-prepared', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.source_commit):
        raise SystemExit('固定40字元來源commit必填')
    previous = Path(args.previous_prepared).resolve()
    spec = json.loads((previous / 'operation.private.json').read_text())
    if (spec.get('project') != 'homebasedb' or spec.get('database') != '(default)'
            or spec.get('localBinding', {}).get('batchNumber') != 2
            or spec.get('localBinding', {}).get('batchPlanHash') !=
            'b4e2b6d3ae632eedef8370ce6841790036515d2b64fe90d6109168056079b0b4'):
        raise SystemExit('原第二批私人入口識別不符')
    out = Path(args.output).resolve()
    if any((p / '.git').exists() for p in [out, *out.parents]):
        raise SystemExit('私人輸出不可在Git工作目錄內')
    if out.exists() and any(out.iterdir()):
        raise SystemExit('須使用新的空私人目錄')
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    out.chmod(0o700)
    base = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/' + args.source_commit
    def download(relative):
        with urllib.request.urlopen(base + '/' + relative, timeout=45) as response:
            data = response.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024:
            raise SystemExit('來源檔案超過大小限制')
        return data
    raw = download('scripts/second-batch-entry-downloads.json')
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise SystemExit('固定來源manifest雜湊不符')
    manifest = json.loads(raw)
    if manifest.get('mode') != 'SECOND_BATCH_WRITE_READY' or len(manifest['files']) != 16:
        raise SystemExit('來源manifest識別不符')
    root = out / 'source'
    for relative, expected in manifest['files'].items():
        parts = PurePosixPath(relative)
        if parts.is_absolute() or '..' in parts.parts or parts.parts[0] not in ('scripts', 'game-admin'):
            raise SystemExit('來源路徑不符')
        data = download(relative)
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit('來源檔案雜湊不符：' + relative)
        target = root / relative
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o600)
    inputs_file = out / 'inputs.private.json'
    inputs_file.write_text(json.dumps(spec['inputs'], indent=2) + '\n')
    inputs_file.chmod(0o600)
    original = Path(spec['inputs']['originalPrepared'])
    node = next(shlex.split(line)[1] for line in (original / 'preflight-only.sh').read_text().splitlines()
                if line.startswith('exec '))
    prepared = out / 'prepared'
    subprocess.run([node, str(root / 'scripts/prepare-second-batch-entry.cjs'),
                    '--inputs', str(inputs_file), '--output', str(prepared)], check=True)
    print('新版第二批私人入口：' + str(prepared), flush=True)
    subprocess.run([node, str(prepared / 'source/scripts/run-second-batch-entry.cjs'),
                    '--prepared-dir', str(prepared), '--operation', 'review'], check=True)

if __name__ == '__main__':
    main()
