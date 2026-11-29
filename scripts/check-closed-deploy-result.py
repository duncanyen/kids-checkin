#!/usr/bin/env python3
"""Read-only verification of the approved B1 deployment, including actual packaged application source."""
import argparse, datetime, hashlib, json, os, re, subprocess, zipfile
from pathlib import Path
COMMIT='363621ced38e9ca704b16ee61ff2213866766510'
FUNCTIONS=('gameOpsFarmTransaction','gameOpsAdmin','gameOpsDailyChallenges','gameOpsRedeem')
REGIONS=('asia-east1','asia-southeast1')
FLAGS=('weaponInstanceEnabled','weaponRefinementEnabled','refinementResetEnabled','refinementCombatBonusEnabled','refinementStoneRewardEnabled','refinementReleaseControlEnabled')
MODELS=('verified-combat.js','archery-core.js','aerial-patrol.js','refinement-material.js','combat-damage.js','hornet-core.js','farm-scenes-core.js','poultry.js','reporting-config.js','inventory-core.js','combat-rules.js','guard-dog-core.js','poultry-housing.js','gorilla-rules.js','giant-rules.js','cobra-rules.js','mole-rules.js','combat-progress.js','garden-core.js','ranking-core.js','save-core.js')

def sha(data):return hashlib.sha256(data).hexdigest()
def read(path):return json.loads(path.read_text())
def save(path,value):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=False,indent=2)
def run(args):
    r=subprocess.run(args,capture_output=True,text=True,timeout=180)
    if r.returncode:raise ValueError('READ_ONLY_METADATA_OR_SOURCE_ACCESS_FAILED')
    return r.stdout

def policy_signature(policy):
    bindings=[{**b,'members':sorted(b.get('members',[]))} for b in policy.get('bindings',[])]
    return json.dumps({'bindings':sorted(bindings,key=lambda x:json.dumps(x,sort_keys=True)),'auditConfigs':policy.get('auditConfigs',[])},sort_keys=True)

def check_metadata(raw,baseline,started):
    name=baseline['function'];region=baseline['region'];sc=raw.get('serviceConfig',{});bc=raw.get('buildConfig',{});env=sc.get('environmentVariables',{})
    if raw.get('name') not in ['projects/'+p+'/locations/'+region+'/functions/'+name for p in ('homebasedb','476832900272')]:raise ValueError('WRONG_FUNCTION_PROJECT_OR_REGION')
    if raw.get('state')!='ACTIVE' or bc.get('runtime')!='nodejs22':raise ValueError('FUNCTION_NOT_ACTIVE_NODE22')
    revision=sc.get('revision')
    if not revision or revision==baseline.get('revision'):raise ValueError('NEW_REVISION_NOT_CONFIRMED')
    if datetime.datetime.fromisoformat(raw.get('updateTime','').replace('Z','+00:00'))<datetime.datetime.fromisoformat(started):raise ValueError('UPDATE_PRECEDES_DEPLOYMENT')
    expected={'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'false'}
    if any(env.get(k)!=v for k,v in expected.items()):raise ValueError('LIVE_PARAMETERS_NOT_TRUE_TRUE_FALSE')
    if env.get('FUNCTION_TARGET')!=name or bc.get('entryPoint')!=name or env.get('FUNCTION_SIGNATURE_TYPE','http')!='http':raise ValueError('LIVE_HTTP_ENTRYPOINT_MISMATCH')
    service=sc.get('service','')
    if service not in ['projects/'+p+'/locations/'+region+'/services/'+name.lower() for p in ('homebasedb','476832900272')]:raise ValueError('WRONG_CLOUD_RUN_SERVICE')
    source=bc.get('sourceProvenance',{}).get('resolvedStorageSource') or bc.get('source',{}).get('storageSource')
    if not isinstance(source,dict):raise ValueError('NO_VERSIONED_DEPLOYED_SOURCE')
    bucket=source.get('bucket','');obj=source.get('object','');gen=str(source.get('generation',''))
    if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{1,220}[a-z0-9]',bucket) or not obj or any(c in obj for c in ('\n','\r','#','?')) or not re.fullmatch(r'[0-9]+',gen):raise ValueError('UNVERIFIED_SOURCE_GENERATION')
    return {'function':name,'region':region,'state':'ACTIVE','runtime':'nodejs22','previousRevision':baseline['revision'],'newRevision':revision,'updateTime':raw['updateTime'],'parameters':expected},service.rsplit('/',1)[-1],'gs://'+bucket+'/'+obj+'#'+gen

def expected_sources(manifest):
    if manifest.get('project')!='homebasedb' or manifest.get('sourceCommit')!=COMMIT:raise ValueError('WRONG_SOURCE_MANIFEST')
    files=manifest['files'];prefix='game-admin/functions/'
    result={p[len(prefix):]:h for p,h in files.items() if p.startswith(prefix) and p.endswith(('.cjs','.js','.json'))}
    for file in MODELS:result['game/'+file]=files['js/farm/'+file]
    result['game/package.json']=sha(b'{"type":"module"}')
    for file in ('identity-domain.cjs','identity-access.cjs'):result[file]=files['functions/'+file]
    return result

def check_zip(path,expected):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>2000 or sum(x.file_size for x in infos)>64*1024**2:raise ValueError('SOURCE_ARCHIVE_EXCEEDS_LIMIT')
        names={}
        for info in infos:
            if info.is_dir():continue
            name=info.filename
            while name.startswith('./'):name=name[2:]
            if '..' in name.split('/') or '\\' in name or name in names:raise ValueError('AMBIGUOUS_SOURCE_ARCHIVE_PATH')
            names[name]=info
        marker='weapon-instance-config.cjs';prefixes=[n[:-len(marker)] for n in names if n==marker or n.endswith('/'+marker)]
        if len(prefixes)!=1:raise ValueError('AMBIGUOUS_APPLICATION_SOURCE_ROOT')
        prefix=prefixes[0]
        for rel,digest in expected.items():
            info=names.get(prefix+rel)
            if info is None or info.file_size>2*1024**2 or sha(z.read(info))!=digest:raise ValueError('DEPLOYED_SOURCE_MANIFEST_MISMATCH')
        flags=z.read(names[prefix+marker]).decode()
        if any(not re.search(r'const\s+'+f+r'\s*=\s*false\s*;',flags) for f in FLAGS):raise ValueError('DEPLOYED_FEATURE_DEFAULT_NOT_CLOSED')
    return {'applicationFilesMatched':len(expected),'candidateSourceMatched':True,'sixPackagedDefaultsClosed':True,'sourceArchiveSha256':sha(path.read_bytes())}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepared-dir',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    os.umask(0o077);root=Path(a.prepared_dir).expanduser().resolve();out=Path(a.output).expanduser().resolve();out.mkdir(parents=True,exist_ok=True,mode=0o700)
    if any(out.iterdir()):raise ValueError('新輸出目錄必須為空')
    out.chmod(0o700);checks=[];error=None;cache={}
    try:
        baseline=read(root/'summary.json');attempt=read(root/'deployment-attempt.json');cli=read(root/'deployment-result.json');manifest=read(root/'review-tools/manifest.json')
        if baseline.get('candidateCommit')!=COMMIT or attempt.get('candidateCommit')!=COMMIT or attempt.get('project')!='homebasedb':raise ValueError('DEPLOYMENT_EVIDENCE_IDENTITY_MISMATCH')
        if attempt.get('functions')!=list(FUNCTIONS) or set(attempt.get('regions',[]))!=set(REGIONS):raise ValueError('WRONG_DEPLOYMENT_SCOPE')
        if len(baseline.get('checks',[]))!=8 or {(x.get('function'),x.get('region')) for x in baseline['checks']}!={(f,r) for f in FUNCTIONS for r in REGIONS}:raise ValueError('INCOMPLETE_BASELINE')
        expected=expected_sources(manifest)
        for old in baseline['checks']:
            name=old['function'];region=old['region'];row={'function':name,'region':region,'verified':False}
            try:
                print('唯讀部署後核對 '+region+'/'+name,flush=True)
                raw=json.loads(run(['gcloud','functions','describe',name,'--gen2','--region='+region,'--project=homebasedb','--billing-project=homebasedb','--format=json']))
                checked,service,uri=check_metadata(raw,old,attempt['startedAtTaipei']);row.update(checked)
                policy=json.loads(run(['gcloud','run','services','get-iam-policy',service,'--region='+region,'--project=homebasedb','--billing-project=homebasedb','--format=json']))
                if policy_signature(policy)!=policy_signature(read(root/(region+'-'+name+'-invoker-policy.json'))):raise ValueError('INVOKER_POLICY_CHANGED')
                row['invokerPolicyUnchanged']=True
                if uri not in cache:
                    archive=out/(region+'-'+name+'-deployed-source.archive')
                    run(['gcloud','storage','cp',uri,str(archive),'--billing-project=homebasedb','--quiet']);archive.chmod(0o600);cache[uri]=check_zip(archive,expected)
                row.update(cache[uri]);row['verified']=True
            except Exception as e:row['error']=str(e) if isinstance(e,ValueError) and re.fullmatch('[A-Z_]+',str(e)) else 'POSTCHECK_NOT_COMPLETED'
            checks.append(row)
    except Exception as e:error=str(e) if isinstance(e,ValueError) and re.fullmatch('[A-Z_]+',str(e)) else 'LOCAL_DEPLOYMENT_EVIDENCE_UNAVAILABLE'
    passed=len(checks)==8 and all(x['verified'] for x in checks) and not error
    report={'schema':1,'checkedAtTaipei':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),'status':'B1_METADATA_AND_SOURCE_VERIFIED' if passed else 'REVIEW_REQUIRED','project':'homebasedb','candidateCommit':COMMIT,'verifiedInstances':sum(x['verified'] for x in checks),'checks':checks,'error':error,'productionPlayerDocumentReads':0,'productionWrites':False,'deploymentResubmitted':False,'iamChangedByChecker':False,'playerRefinementActivated':False,'scope':'four callables, two regions; metadata, invoker policy and packaged application source only','limitations':['not an actual authenticated gameplay transaction test','not Hosting/Rules/observer/migration/feature rollout acceptance','new source/code checks do not authorize opening player refinement']}
    save(out/'summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));print('私人部署後證據：'+str(out))
    return 0 if passed else 2
if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,FileNotFoundError) as e:raise SystemExit(str(e))
    except OSError:raise SystemExit('本機保存失敗；請保留原部署紀錄，不重送部署')
