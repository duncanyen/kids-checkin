#!/usr/bin/env python3
"""Read four deployed callables in two regions and privately archive their original source. No deploy/IAM changes."""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
FUNCTIONS=('gameOpsFarmTransaction','gameOpsAdmin','gameOpsDailyChallenges','gameOpsRedeem')
REGIONS=('asia-east1','asia-southeast1')
PARAMS=('NEXUS_PRIVATE_IDENTITY_ENABLED','NEXUS_FARM_BACKEND_ENABLED','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED')
PLATFORM={'FIREBASE_CONFIG','GCLOUD_PROJECT','GOOGLE_CLOUD_PROJECT','LOG_EXECUTION_ID','EVENTARC_CLOUD_EVENT_SOURCE'}

def describe_args(name,region):
    if name not in FUNCTIONS or region not in REGIONS:raise ValueError('不允許的函式／區域')
    return ['gcloud','functions','describe',name,'--gen2','--region='+region,'--project=homebasedb','--billing-project=homebasedb','--format=json']

def prepare_metadata(raw,name,region):
    if raw.get('name') not in ['projects/'+project+'/locations/'+region+'/functions/'+name for project in ('homebasedb','476832900272')] or raw.get('state')!='ACTIVE':raise ValueError('函式識別或ACTIVE狀態不符')
    service=raw.get('serviceConfig',{});build=raw.get('buildConfig',{});env=service.get('environmentVariables',{})
    parameters={k:env[k] if env.get(k) in ('true','false') else 'UNSPECIFIED' if k not in env else 'UNVERIFIED_FORMAT' for k in PARAMS}
    gaps=[]
    if any(parameters[k]!='true' for k in PARAMS[:2]):gaps.append('EXISTING_BACKEND_PARAMETERS_NOT_CONFIRMED_TRUE')
    if parameters[PARAMS[2]] not in ('false','UNSPECIFIED'):gaps.append('REFINEMENT_RELEASE_GATE_NOT_CONFIRMED_CLOSED')
    unknown=sorted(set(env)-set(PARAMS)-PLATFORM)
    if unknown:gaps.append('OTHER_ENVIRONMENT_VALUES_REQUIRE_PRIVATE_REVIEW')
    if service.get('secretEnvironmentVariables'):gaps.append('EXISTING_SECRET_BINDINGS_REQUIRE_REVIEW')
    if build.get('environmentVariables'):gaps.append('BUILD_ENVIRONMENT_VALUES_REQUIRE_REVIEW')
    safe={'name':raw['name'],'state':raw['state'],'updateTime':raw.get('updateTime'),'labels':raw.get('labels',{}),'buildConfig':{k:v for k,v in build.items() if k!='environmentVariables'},'serviceConfig':{k:v for k,v in service.items() if k!='environmentVariables'},'parameters':parameters,'otherRuntimeEnvironmentVariableNames':unknown,'buildEnvironmentVariableNames':sorted(build.get('environmentVariables',{})),'gaps':gaps}
    source=build.get('sourceProvenance',{}).get('resolvedStorageSource') or build.get('source',{}).get('storageSource')
    if not isinstance(source,dict):raise ValueError('沒有可固定版本的storageSource，停止，不假造回退程式')
    bucket=source.get('bucket','');obj=source.get('object','');generation=str(source.get('generation',''))
    if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{1,220}[a-z0-9]',bucket) or not obj or any(c in obj for c in ('\n','\r','#','?')) or not re.fullmatch(r'[0-9]+',generation):raise ValueError('來源archive或generation不完整；停止，不下載未固定版本檔案')
    return safe,'gs://'+bucket+'/'+obj+'#'+generation

def save(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f,ensure_ascii=False,indent=2)

def run(args):
    try:r=subprocess.run(args,capture_output=True,text=True,timeout=180)
    except subprocess.TimeoutExpired:raise ValueError('程式回退來源讀取逾時；未修改正式服務') from None
    if r.returncode:raise ValueError('唯讀函式metadata／來源檔讀取失敗；停止，不自動新增IAM或部署')
    return r.stdout

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    os.umask(0o077);out=Path(a.output).expanduser();out.mkdir(parents=True,exist_ok=True,mode=0o700)
    if any(out.iterdir()):raise ValueError('輸出需為新空目錄，不覆寫回退證據')
    out.chmod(0o700);rows=[];error=None
    try:
        for region in REGIONS:
            for name in FUNCTIONS:
                raw=json.loads(run(describe_args(name,region)));safe,uri=prepare_metadata(raw,name,region)
                prefix=region+'-'+name;save(out/(prefix+'-metadata.json'),safe)
                path=out/(prefix+'-source.archive')
                run(['gcloud','storage','cp',uri,str(path),'--billing-project=homebasedb','--quiet'])
                path.chmod(0o600)
                if not path.is_file() or path.stat().st_size==0:raise ValueError('回退來源檔案為空，不標成功')
                digest=hashlib.sha256(path.read_bytes()).hexdigest()
                rows.append({'function':name,'region':region,'state':safe['state'],'runtime':safe['buildConfig'].get('runtime'),'serviceRevision':safe['serviceConfig'].get('revision'),'parameters':safe['parameters'],'sourceArchiveBytes':path.stat().st_size,'sourceArchiveSha256':digest,'gaps':safe['gaps']})
    except Exception as e:error=str(e) if isinstance(e,ValueError) else '回退證據未完成；未輸出憑證'
    report={'schema':1,'project':'homebasedb','mode':'READ_ONLY_DEPLOYED_SOURCE_ARCHIVE','productionServiceChanges':False,'playerDocumentReads':0,'iamChanges':False,'deploymentExecuted':False,'releaseApproval':False,'archivesCompleted':len(rows),'functions':rows,'status':'SOURCE_ARCHIVES_SAVED' if len(rows)==8 and not error else 'INCOMPLETE','error':error,'limitations':['source archives are private program artifacts, not player database backups','unknown env values are not persisted; require private review if flagged','source backups do not prove a tested rollback deployment or invoker-IAM snapshot','no emulator/full regression rerun or formal deployment performed']}
    save(out/'summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));print('私人回退檔案目錄：'+str(out))
    return 0 if report['status']=='SOURCE_ARCHIVES_SAVED' else 2
if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,FileNotFoundError) as e:raise SystemExit(str(e))
