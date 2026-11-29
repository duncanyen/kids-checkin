#!/usr/bin/env python3
"""Build two pinned local review artifacts and command plans. No network, npm or deploy."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

CANDIDATE = '7209a85730d6d42b1c067e8f6f9fd9700f9b5d38'
ROOT = Path(__file__).resolve().parents[1]
NAMES = ['gameOpsRefinement' + name for name in ('Receipt', 'DailyStone', 'GiftStone',
         'ChestStone', 'Economy', 'Battle', 'State', 'FarmSnapshot')]
PLAYER_FLAGS = ['weaponInstanceEnabled', 'weaponRefinementEnabled', 'refinementResetEnabled',
                'refinementCombatBonusEnabled', 'refinementStoneRewardEnabled', 'refinementReleaseControlEnabled']
PARAMETERS = {'NEXUS_PRIVATE_IDENTITY_ENABLED': 'true', 'NEXUS_FARM_BACKEND_ENABLED': 'true',
              'NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED': 'false',
              'NEXUS_REFINEMENT_STATISTICS_ENABLED': 'false'}
EXISTING_HOSTING = '/home/duncan_yen/nexus-admin-approved.IH6XC5/run/hosting-prep'

def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True).stdout

def source(path):
    return git('show', CANDIDATE + ':' + path)

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_bytes(data)

def save_json(path, data):
    save(path, (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())

def manifest(directory):
    return {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(directory.rglob('*')) if p.is_file()}

def build(out):
    out = Path(out).resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('需空的新目錄，不覆寫原部署或備份')
    b2, b3 = out / 'b2', out / 'b3'
    paths = git('ls-tree', '-r', '--name-only', CANDIDATE, 'game-admin/functions').decode().splitlines()
    for path in paths:
        rel = path.removeprefix('game-admin/functions/')
        if rel.endswith('.cjs') or rel in ('package.json', 'package-lock.json'):
            save(b2 / 'functions' / rel, source(path))
    script = source('scripts/prepare-game-admin.cjs').decode()
    lists = re.findall(r'for\(const file of (\[[^\]]+\])\)', script)
    if len(lists) != 2:
        raise ValueError('固定候選的packager結構不符')
    models, identity = (ast.literal_eval(value) for value in lists)
    for name in models:
        if not re.fullmatch(r'[a-z0-9-]+\.js', name):
            raise ValueError('模型檔名不符')
        save(b2 / 'functions/game' / name, source('js/farm/' + name))
    save(b2 / 'functions/game/package.json', b'{"type":"module"}')
    for name in identity:
        if name not in ('identity-domain.cjs', 'identity-access.cjs'):
            raise ValueError('identity helper範圍不符')
        save(b2 / 'functions' / name, source('functions/' + name))
    index = (b2 / 'functions/index.cjs').read_text()
    flags = (b2 / 'functions/weapon-instance-config.cjs').read_text()
    if not all(re.search(r'const\s+' + flag + r'\s*=\s*false\s*;', flags) for flag in PLAYER_FLAGS):
        raise ValueError('六個原開關未全關閉')
    if "defineBoolean('NEXUS_REFINEMENT_STATISTICS_ENABLED',{default:false})" not in index:
        raise ValueError('統計開關未預設關閉')
    if not all("['" + name + "'," in index for name in NAMES):
        raise ValueError('八個observer宣告不符')
    if json.loads((b2 / 'functions/package.json').read_text())['engines']['node'] != '22':
        raise ValueError('runtime不是Node22')
    # Ready-built game/identity helpers: no predeploy that reaches an old checkout.
    save_json(b2 / 'firebase.json', {'functions': [{'source': 'functions', 'codebase': 'nexus-ops', 'runtime': 'nodejs22'}]})
    save_json(b2 / '.firebaserc', {'projects': {'default': 'homebasedb'}})
    save(b2 / 'functions/.env.homebasedb', ''.join(k + '=' + v + '\n' for k, v in PARAMETERS.items()).encode())
    for path in git('ls-tree', '-r', '--name-only', CANDIDATE, 'game-admin/site').decode().splitlines():
        rel = path.removeprefix('game-admin/site/')
        save(b3 / 'site' / rel, source(path))
    hosting = json.loads(source('game-admin/firebase.json'))['hosting']
    save_json(b3 / 'firebase.json', {'hosting': hosting})
    save_json(b3 / '.firebaserc', {'projects': {'default': 'homebasedb'},
              'targets': {'homebasedb': {'hosting': {'nexus-game-admin': ['homebasedb']}}}})
    plans = {
        'schema': 1, 'candidate': CANDIDATE, 'project': 'homebasedb',
        'mode': 'LOCAL_REVIEW_ONLY', 'productionWrites': False, 'deploymentExecuted': False,
        'b2': {'approval': 'NOT_GRANTED', 'region': 'asia-east1', 'functions': NAMES,
               'codebase': 'nexus-ops', 'parameters': PARAMETERS, 'playerFlags': {k: False for k in PLAYER_FLAGS},
               'statisticsCollectionEnabled': False, 'maxInstancesPerObserver': 3,
               'retry': True, 'sourceFileCount': len(manifest(b2 / 'functions')),
               'commandAfterApproval': ['firebase', 'deploy', '--project=homebasedb',
                  '--config={B2_PREP_DIRECTORY}/firebase.json',
                  '--only=' + ','.join('functions:nexus-ops:' + n for n in NAMES)],
               'rollbackAutomatic': False, 'doesNotUpdateB1Callables': True},
        'b3': {'approval': 'NOT_GRANTED', 'site': 'homebasedb', 'target': 'nexus-game-admin',
               'preparedByUser': EXISTING_HOSTING, 'expectedSiteFiles': manifest(b3 / 'site'),
               'commandAfterApproval': ['firebase', 'deploy', '--project=homebasedb',
                  '--config=' + EXISTING_HOSTING + '/firebase.json', '--only=hosting:nexus-game-admin'],
               'rollbackVersion': 'sites/homebasedb/versions/a1c8db8ea7bb3871',
               'rollbackCommandAfterSeparateApproval': ['firebase', 'hosting:clone',
                  'homebasedb@a1c8db8ea7bb3871', 'homebasedb:live', '--project=homebasedb'],
               'changesHostingOnly': True},
        'excluded': ['B1 callable updates', 'other regions', 'Rules', 'player frontend',
                     'player migration', 'feature activation', 'config publication',
                     'Auth/IAM changes', 'alert policy creation', 'automatic retry or rollback']}
    save_json(out / 'b2-manifest.json', manifest(b2))
    save_json(out / 'b3-manifest.json', manifest(b3))
    save_json(out / 'review-plans.json', plans)
    return plans

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    os.umask(0o077)
    plans = build(a.output)
    print(json.dumps({'mode': plans['mode'], 'candidate': CANDIDATE,
          'b2SourceFileCount': plans['b2']['sourceFileCount'],
          'b3SiteFileCount': len(plans['b3']['expectedSiteFiles']),
          'deploymentExecuted': False, 'reviewDirectory': str(Path(a.output).resolve())}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
