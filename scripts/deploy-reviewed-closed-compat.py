#!/usr/bin/env python3
"""Guarded, single-attempt launcher for the explicitly approved four-function closed deployment."""
import argparse, datetime, json, os, shutil, subprocess, sys
from pathlib import Path
COMMIT='363621ced38e9ca704b16ee61ff2213866766510'
FUNCTIONS=('gameOpsFarmTransaction','gameOpsAdmin','gameOpsDailyChallenges','gameOpsRedeem')
REGIONS=('asia-east1','asia-southeast1')
SELECTORS=','.join('functions:nexus-ops:'+x for x in FUNCTIONS)
REQUIRED_APIS={'cloudfunctions.googleapis.com','cloudbuild.googleapis.com','artifactregistry.googleapis.com','run.googleapis.com','eventarc.googleapis.com','pubsub.googleapis.com','storage.googleapis.com','firebaseextensions.googleapis.com'}

def now():return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
def save_new(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f,ensure_ascii=False,indent=2)
def read(path):return json.loads(path.read_text())
def run(args,env=None,cwd=None):
    r=subprocess.run(args,capture_output=True,text=True,env=env,cwd=cwd,timeout=180)
    if r.returncode:raise ValueError('部署前唯讀／本機檢查失敗，停止；未自動改IAM、API或部署')
    return r.stdout

def policy_signature(policy):
    bindings=[]
    for b in policy.get('bindings',[]):bindings.append({**b,'members':sorted(b.get('members',[]))})
    return json.dumps({'bindings':sorted(bindings,key=lambda x:json.dumps(x,sort_keys=True)),'auditConfigs':policy.get('auditConfigs',[])},sort_keys=True)

def load_context(root):
    summary=read(root/'summary.json');cmd=read(root/'deploy-command-after-approval.json')
    if summary.get('status')!='READY_FOR_CLOSED_DEPLOY_REVIEW' or summary.get('project')!='homebasedb' or summary.get('candidateCommit')!=COMMIT or summary.get('liveChecksCompleted')!=8 or summary.get('deploymentExecuted') is not False:raise ValueError('準備摘要不符或已執行過部署，停止')
    if not all(summary.get(k) is True for k in ('sixNewDefaultsClosed','existingBackendParamsRetained','candidatePreparedLocally')):raise ValueError('候選／關閉開關準備未完成')
    scope=summary.get('scope',{})
    if scope.get('functions')!=list(FUNCTIONS) or set(scope.get('regions',[]))!=set(REGIONS):raise ValueError('授權範圍不是四函式雙區')
    checks=summary.get('checks',[])
    if len(checks)!=8 or {(x.get('function'),x.get('region')) for x in checks}!={(f,r) for f in FUNCTIONS for r in REGIONS}:raise ValueError('八個實例核對不完整')
    if Path(cmd.get('cwd','')).resolve()!=(root/'checkout').resolve():raise ValueError('checkout路徑不符')
    firebase=cmd.get('firebaseBinary');node=cmd.get('nodeBinary')
    if not firebase or not node or not Path(firebase).is_file() or not Path(node).is_file():raise ValueError('已準備Node／Firebase工具不存在；先重新準備，不換用其他版本')
    expected=[firebase,'deploy','--project','homebasedb','--config','game-admin/firebase.json','--only',SELECTORS,'--non-interactive']
    if cmd.get('arguments')!=expected:raise ValueError('部署命令被修改或超出核准範圍')
    if not isinstance(cmd.get('pathForApprovedDeployment'),str) or not cmd['pathForApprovedDeployment']:raise ValueError('缺少準備時的工具PATH')
    return summary,cmd

def check_live(raw,baseline):
    name=baseline['function'];region=baseline['region'];sc=raw.get('serviceConfig',{});bc=raw.get('buildConfig',{});env=sc.get('environmentVariables',{})
    if raw.get('name') not in ['projects/'+p+'/locations/'+region+'/functions/'+name for p in ('homebasedb','476832900272')] or raw.get('state')!='ACTIVE' or bc.get('runtime')!='nodejs22':raise ValueError('正式函式識別／狀態／runtime已變更')
    if not baseline.get('revision') or sc.get('revision')!=baseline['revision']:raise ValueError('準備後已有其他正式部署，先重審，不覆蓋新revision')
    if env.get('NEXUS_PRIVATE_IDENTITY_ENABLED')!='true' or env.get('NEXUS_FARM_BACKEND_ENABLED')!='true' or env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','false')!='false':raise ValueError('正式後端／精煉參數已變更')
    if env.get('FUNCTION_TARGET')!=name or bc.get('entryPoint')!=name or env.get('FUNCTION_SIGNATURE_TYPE','http')!='http' or bc.get('environmentVariables',{}).get('GOOGLE_NODE_RUN_SCRIPTS','')!='':raise ValueError('平台設定已變更')
    service=sc.get('service','')
    if service not in ['projects/'+p+'/locations/'+region+'/services/'+name.lower() for p in ('homebasedb','476832900272')]:raise ValueError('Cloud Run服務識別不符')
    return service.rsplit('/',1)[-1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepared-dir',required=True);p.add_argument('--apply',action='store_true');a=p.parse_args()
    os.umask(0o077);root=Path(a.prepared_dir).expanduser().resolve()
    if (root/'deployment-attempt.json').exists():raise ValueError('此工作區已開始過一次部署；先做唯讀狀態核對，不重送')
    summary,command=load_context(root)
    env={**os.environ,'PATH':command['pathForApprovedDeployment'],'npm_config_cache':str(root.parent/'npm-cache')}
    for k in ('FUNCTIONS_EMULATOR','FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST','FIREBASE_DATABASE_EMULATOR_HOST','FIREBASE_STORAGE_EMULATOR_HOST'):
        if env.get(k):raise ValueError('存在Emulator環境變數，停止')
    for k,v in {'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'false'}.items():
        if k in env and env[k]!=v:raise ValueError('shell的參數會覆蓋已審閱env，停止')
    if run([command['nodeBinary'],'-p','process.versions.node.split(".")[0]'],env).strip()!='22' or run([command['firebaseBinary'],'--version'],env).strip()!='14.18.0':raise ValueError('工具版本不符')
    verify=['python3',str(root/'review-tools/check.py'),'--checkout',str(root/'checkout'),'--manifest',str(root/'review-tools/manifest.json'),'--check-env']
    run(verify,env)
    run([command['nodeBinary'],'scripts/prepare-game-admin.cjs'],env,root/'checkout')
    run(verify,env)
    if shutil.disk_usage(root).free<128*1024**2:raise ValueError('工作區可用空間不足，停止')
    services=json.loads(run(['gcloud','services','list','--enabled','--project=homebasedb','--billing-project=homebasedb','--format=json']))
    enabled={x.get('config',{}).get('name') for x in services}
    missing=REQUIRED_APIS-enabled
    if missing:raise ValueError('必要API未確認啟用，停止，不自動啟用：'+','.join(sorted(missing)))
    for baseline in summary['checks']:
        name=baseline['function'];region=baseline['region'];print('部署前核對 '+region+'/'+name,flush=True)
        raw=json.loads(run(['gcloud','functions','describe',name,'--gen2','--region='+region,'--project=homebasedb','--billing-project=homebasedb','--format=json']))
        service=check_live(raw,baseline)
        policy=json.loads(run(['gcloud','run','services','get-iam-policy',service,'--region='+region,'--project=homebasedb','--billing-project=homebasedb','--format=json']))
        before=read(root/(region+'-'+name+'-invoker-policy.json'))
        if policy_signature(policy)!=policy_signature(before):raise ValueError('正式invoker IAM已變更；停止，不覆蓋原policy')
    if not a.apply:
        print(json.dumps({'status':'GUARDS_PASSED_NO_DEPLOY','candidateCommit':COMMIT,'functions':list(FUNCTIONS),'regions':list(REGIONS),'newFeaturesClosed':True,'deploymentExecuted':False},ensure_ascii=False,indent=2));return 0
    record={'startedAtTaipei':now(),'project':'homebasedb','candidateCommit':COMMIT,'functions':list(FUNCTIONS),'regions':list(REGIONS),'newFeaturesRequestedClosed':True,'authorization':'user explicit B1 four-callable dual-region approval in chat; no feature activation','command':command['arguments']}
    save_new(root/'deployment-attempt.json',record)
    print('開始已授權的四函式雙區部署；不重送、不加--force',flush=True)
    try:
        result=subprocess.run(command['arguments'],cwd=root/'checkout',env=env)
        report={'status':'CLI_FINISHED_POSTCHECK_REQUIRED' if result.returncode==0 else 'CLI_FAILED_OR_PARTIAL_POSTCHECK_REQUIRED','firebaseExitCode':result.returncode,'finishedAtTaipei':now(),'deploymentCommandStarted':True,'allFunctionsVerified':False,'newFeaturesRequestedClosed':True,'noAutomaticRetry':True}
    except BaseException:
        report={'status':'DEPLOYMENT_RESULT_UNKNOWN_READ_METADATA_BEFORE_RETRY','deploymentCommandStarted':True,'allFunctionsVerified':False,'noAutomaticRetry':True}
        try:save_new(root/'deployment-result.json',report)
        except OSError:pass
        print(json.dumps(report,ensure_ascii=False,indent=2));return 2
    save_new(root/'deployment-result.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));print('作業證據：'+str(root))
    return 0 if result.returncode==0 else 2
if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,FileNotFoundError) as e:raise SystemExit(str(e))
    except OSError:raise SystemExit('本機檔案操作失敗，先查deployment-attempt.json；不要重送部署')
