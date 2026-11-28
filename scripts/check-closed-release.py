#!/usr/bin/env python3
"""Offline source/flag check only. No credentials, Firebase calls, deployments or file changes."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
FLAGS=('weaponInstanceEnabled','weaponRefinementEnabled','refinementResetEnabled','refinementCombatBonusEnabled','refinementStoneRewardEnabled','refinementReleaseControlEnabled')
def verify(root,manifest,environment=False):
    head=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    if head!=manifest['sourceCommit']:raise ValueError('不是固定候選commit；停止')
    for name,digest in manifest['files'].items():
        path=root/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('候選檔案不符：'+name)
    flags=(root/'game-admin/functions/weapon-instance-config.cjs').read_text()
    if any(not re.search(r'const\s+'+f+r'\s*=\s*false\s*;',flags) for f in FLAGS):raise ValueError('六個預設開關必須全部false')
    if environment:
        folder=root/'game-admin/functions';p=folder/'.env.homebasedb'
        if any(x.exists() for x in [folder/'.env',folder/'.env.local']):raise ValueError('發現額外env檔，先審閱，不自動覆寫')
        if not p.is_file():raise ValueError('尚未建立已審閱的.env.homebasedb')
        values={}
        for line in p.read_text().splitlines():
            if not line.strip() or line.lstrip().startswith('#'):continue
            k,v=line.split('=',1)
            if k in values:raise ValueError('env參數重複')
            values[k]=v
        if values!=manifest['requiredDeploymentParameters']:raise ValueError('部署env不符：既有兩項true，精煉主開關false')
    return {'sourceCommit':head,'checkedFiles':len(manifest['files']),'sixDefaultsClosed':True,'deploymentEnvChecked':environment,'deploymentAuthorized':False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--checkout',required=True);p.add_argument('--manifest',required=True);p.add_argument('--check-env',action='store_true');a=p.parse_args()
    print(json.dumps(verify(Path(a.checkout).resolve(),json.loads(Path(a.manifest).read_text()),a.check_env),ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except (ValueError,subprocess.CalledProcessError) as e:raise SystemExit(str(e))
