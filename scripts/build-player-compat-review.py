#!/usr/bin/env python3
"""Build a local, pinned player-only patch for review. Never applies, merges, pushes or deploys."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = '0233ffd632d82ac0cede326d508718ea3cdbe734'
CANDIDATE = '19002b89d2a5bfe6874ffc8b3a95f62253a9b837'
SCOPE = ['js/farm', 'css/farm-chest.css', 'css/farm-daily.css',
         'assets/farm/cache-manifest.json', 'assets/farm/refinement/v1/refinement_stone.png']
LIVE_OLD = {'js/farm/WarehouseScene.js': '43c5339cd3e99c52da8b545a59c7fb0922e889fb97115eabdcadf122ea908a14',
            'js/farm/ShopScene.js': '06f4761c98df4fef5608501b02d4fdd9664dca2dbf64bc0ccc4e0a35a49215f9',
            'js/farm/backend-client.js': 'dde18ba67c82fdf4e7a4d7fa5c2a83c67fdf73fba01f0880d2121c5f84068922'}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def blob(rev, path):
    result = subprocess.run(['git', 'show', rev + ':' + path], cwd=ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def sha(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def build(output):
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    changes = git('diff', '--name-status', BASE, CANDIDATE, '--', *SCOPE).decode().splitlines()
    files = []
    for row in changes:
        status, name = row.split('\t')
        if status not in ('A', 'M') or not (name.startswith('js/farm/') or name in SCOPE[1:]):
            raise ValueError('UNREVIEWED_PATH_OR_DELETION')
        before, after = blob(BASE, name), blob(CANDIDATE, name)
        if after is None or (status == 'M' and before is None):
            raise ValueError('SOURCE_ARTIFACT_MISSING')
        path = output / 'candidate-files' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(after)
        files.append({'path': name, 'status': status, 'baseSha256': sha(before), 'candidateSha256': sha(after), 'bytes': len(after)})
    if len(files) != 38:
        raise ValueError('FIXED_REVIEW_EXPECTED_38_PLAYER_FILES')
    for name, expected in LIVE_OLD.items():
        if sha(blob(BASE, name)) != expected:
            raise ValueError('REPORTED_LIVE_SOURCE_BASE_MISMATCH')
    patch = git('diff', '--binary', '--full-index', BASE, CANDIDATE, '--', *SCOPE)
    (output / 'player-compat.patch').write_bytes(patch)
    report = {'mode': 'LOCAL_REVIEW_ONLY', 'baseCommit': BASE, 'applicationCandidate': CANDIDATE,
              'fileCount': len(files), 'files': files, 'patchSha256': sha(patch),
              'observedThreeOldLiveHashesMatchBase': True, 'applied': False, 'mainChanged': False,
              'deploymentExecuted': False, 'productionWrites': False, 'featureActivation': False,
              'approvalStatus': 'NOT_GRANTED_PLAYER_FRONTEND',
              'limitations': ['38-file coherent candidate delta, not proof all 38 files need semantic changes',
                              'candidate includes shared combat/input modules; no unreviewed 12-file copy',
                              'base/live must be rechecked before separately approved publication',
                              'does not update existing open tabs or installed PWA caches']}
    (output / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'files'}, ensure_ascii=False, indent=2))
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    build(args.output)
