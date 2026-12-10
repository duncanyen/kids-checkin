#!/usr/bin/env python3
"""Offline overlay for an extracted, verified live Functions source directory.

Does not call Firebase/gcloud, deploy, change IAM, or access player data.
The Git backend tree predates several source-only releases; do not deploy it
wholesale. Apply these exact reviewed changes to each function's saved source.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
NEW_FILES = []


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(source, output):
    source, output = source.resolve(), output.resolve()
    if not source.is_dir() or output.exists() or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError('INDEPENDENT_NEW_OUTPUT_REQUIRED')
    patches = json.loads((ROOT / 'scripts/araucana-source-patches.json').read_text())
    changed = {}
    for name, chunks in patches.items():
        path = source / name
        if not path.is_file() or path.is_symlink():
            raise ValueError('MISSING_SOURCE:' + name)
        text = path.read_text()
        if name in ['game/inventory-core.js', 'game/save-core.js'] and 'araucanaEggs' in text:
            raise ValueError('ARAUCANA_ALREADY_PRESENT_REVIEW_REQUIRED:' + name)
        for chunk in chunks:
            if not chunk['before'] or text.count(chunk['before']) != 1 or chunk['after'] in text:
                raise ValueError('UNREVIEWED_SOURCE_CONTEXT:' + name)
            text = text.replace(chunk['before'], chunk['after'], 1)
        changed[name] = text.encode()
    for name in NEW_FILES:
        if (source / name).exists() or (source / name).is_symlink():
            raise ValueError('NEW_MODULE_ALREADY_EXISTS:' + name)
        changed[name] = (ROOT / 'game-admin/functions' / name).read_bytes()
    shutil.copytree(source, output, symlinks=True,
                    ignore=shutil.ignore_patterns('node_modules', '.git', '__pycache__'))
    report = {'mode': 'OFFLINE_SOURCE_OVERLAY_ONLY', 'changedFiles': {},
              'deploymentExecuted': False, 'productionWrites': False}
    for name, data in changed.items():
        (output / name).write_bytes(data)
        before = source / name
        report['changedFiles'][name] = {'beforeSha256': digest(before.read_bytes()) if before.exists() else None,
                                      'afterSha256': digest(data)}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(prepare(args.source_dir, args.output_dir), ensure_ascii=False, indent=2))
