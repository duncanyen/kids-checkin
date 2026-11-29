#!/usr/bin/env python3
"""Privately prepare a pinned closed-feature checkout and review live metadata; never deploy."""
import argparse, datetime, errno, hashlib, json, os, platform, re, shutil, subprocess, urllib.request
from pathlib import Path
CANDIDATE='363621ced38e9ca704b16ee61ff2213866766510'
PREP_PIN='d056d1c455998b0ddb4ec22459f481faed301626'
FUNCTIONS=('gameOpsFarmTransaction','gameOpsAdmin','gameOpsDailyChallenges','gameOpsRedeem')
REGIONS=('asia-east1','asia-southeast1')
KNOWN={'NEXUS_PRIVATE_IDENTITY_ENABLED','NEXUS_FARM_BACKEND_ENABLED','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','FIREBASE_CONFIG','GCLOUD_PROJECT','GOOGLE_CLOUD_PROJECT','LOG_EXECUTION_ID','EVENTARC_CLOUD_EVENT_SOURCE','FUNCTION_TARGET','FUNCTION_SIGNATURE_TYPE'}
SELECTORS=','.join('functions:nexus-ops:'+x for x in FUNCTIONS)

def save(path,value):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=False,indent=2)

def validate_platform(raw,name,region,old):
    valid_names=['projects/'+p+'/locations/'+region+'/functions/'+name for p in ('homebasedb','476832900272')]
    if raw.get('name') not in valid_names or raw.get('state')!='ACTIVE':raise ValueError('正式函式識別／ACTIVE不符')
    sc=raw.get('serviceConfig',{});bc=raw.get('buildConfig',{});env=sc.get('environmentVariables',{});build=bc.get('environmentVariables',{})
    if not old.get('serviceRevision') or sc.get('revision')!=old['serviceRevision']:raise ValueError('正式revision已改變，先重新保存並審閱原版本')
    if env.get('FUNCTION_TARGET')!=name or bc.get('entryPoint')!=name:raise ValueError('FUNCTION_TARGET或build入口與函式名稱不符')
    if env.get('FUNCTION_SIGNATURE_TYPE','http')!='http':raise ValueError('呼叫類型不是預期HTTP')
    if build.get('GOOGLE_NODE_RUN_SCRIPTS','')!='':raise ValueError('非空自訂Node建置腳本，需私人審閱，不直接覆寫')
    if set(env)-KNOWN or set(build)-{'GOOGLE_NODE_RUN_SCRIPTS'} or sc.get('secretEnvironmentVariables') or sc.get('secretVolumes'):raise ValueError('仍有其他自訂env或secret binding，需先審閱')
    if env.get('NEXUS_PRIVATE_IDENTITY_ENABLED')!='true' or env.get('NEXUS_FARM_BACKEND_ENABLED')!='true' or env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','false')!='false':raise ValueError('既有後端或新精煉開關狀態不符')
    service=sc.get('service','')
    if service not in ['projects/'+p+'/locations/'+region+'/services/'+name.lower() for p in ('homebasedb','476832900272')]:raise ValueError('Cloud Run service名稱不符，停止IAM讀取')
    return {'function':name,'region':region,'revision':sc['revision'],'functionTarget':'MATCHES_FUNCTION','signatureType':'HTTP_OR_DEFAULT','nodeBuildScripts':'EMPTY_OR_DEFAULT','otherCustomEnvironment':False,'existingIdentityAndFarmBackend':True,'newRefinementGateClosed':True},service.rsplit('/',1)[-1]

def public_invoker(policy):return any(x.get('role')=='roles/run.invoker' and 'allUsers' in x.get('members',[]) and not x.get('condition') for x in policy.get('bindings',[]))

def execute(args,label,env=None,cwd=None):
    print(label,flush=True)
    try:r=subprocess.run(args,capture_output=True,text=True,timeout=900,env=env,cwd=cwd)
    except subprocess.TimeoutExpired:raise ValueError(label+'逾時；未執行正式deploy') from None
    if r.returncode:raise ValueError(label+'失敗；停止，未自動改IAM／API或部署')
    return r.stdout

def require_space(out,minimum):
    if shutil.disk_usage(out).free<minimum:raise ValueError('Cloud Shell可用空間不足；保留備份，只清理失敗工具安裝／npm可重建快取後重試')

def tool_search_paths(home,current):
    arch={'x86_64':'x64','aarch64':'arm64'}.get(platform.machine(),'x64')
    for root in (home/'.nexus-test-tools',home/'gugu-full-review.2FKOds/tools'):
        yield os.pathsep.join([str(root/'node_modules/node/bin'),str(root/('node_modules/node-linux-'+arch+'/bin')),str(root/'node_modules/.bin'),current])
    yield current

def pinned_tools(env):
    node=shutil.which('node',path=env['PATH']);firebase=shutil.which('firebase',path=env['PATH'])
    if not node or not firebase:return False
    try:
        n=subprocess.run([node,'-p','process.versions.node.split(".")[0]'],capture_output=True,text=True,env=env,timeout=30)
        if n.returncode or n.stdout.strip()!='22':return False
        f=subprocess.run([firebase,'--version'],capture_output=True,text=True,env=env,timeout=30)
        return f.returncode==0 and f.stdout.strip()=='14.18.0'
    except (OSError,subprocess.TimeoutExpired):return False

def tools(out):
    task_env=dict(os.environ)
    if any(task_env.get(k) for k in ('FUNCTIONS_EMULATOR','FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST','FIREBASE_DATABASE_EMULATOR_HOST','FIREBASE_STORAGE_EMULATOR_HOST')):raise ValueError('有Emulator變數，停止準備正式部署')
    found=None
    for search in tool_search_paths(Path.home(),task_env.get('PATH','')):
        probe={**task_env,'PATH':search}
        if pinned_tools(probe):found=probe;break
    if found:
        task_env=found;print('重用既有Node22／Firebase14.18工具，不重複安裝',flush=True)
    else:
        require_space(out,2*1024**3)
        npm=shutil.which('npm')
        if not npm:raise ValueError('無npm可安裝私人Node22工具，停止')
        arch={'x86_64':'x64','aarch64':'arm64'}.get(platform.machine())
        if not arch:raise ValueError('不支援處理器架構')
        folder=out/'tools';package='node-linux-'+arch
        execute([npm,'install','--prefix',str(folder),'--ignore-scripts','--no-audit','--no-fund',package+'@22.23.4','npm@10.9.2','firebase-tools@14.18.0'],'安裝私人Node22／Firebase工具（不改全域）')
        task_env['PATH']=str(folder/'node_modules'/package/'bin')+os.pathsep+str(folder/'node_modules/.bin')+os.pathsep+task_env.get('PATH','')
    if not pinned_tools(task_env):raise ValueError('工具版本不符')
    return task_env

def print_report(out,report):
    try:save(out/'summary.json',report)
    except OSError as e:
        if e.errno!=errno.ENOSPC:raise
        report['status']='INCOMPLETE';report['error']='Cloud Shell磁碟已滿，摘要未完整寫入；未部署';report['summaryFileSaved']=False
    print(json.dumps(report,ensure_ascii=False,indent=2));print('私人準備目錄：'+str(out))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--rollback-dir',required=True);parser.add_argument('--output',required=True);a=parser.parse_args()
    os.umask(0o077);out=Path(a.output).expanduser().resolve();out.mkdir(parents=True,exist_ok=True,mode=0o700)
    if any(out.iterdir()):raise ValueError('輸出需為新空目錄')
    out.chmod(0o700);rollback=Path(a.rollback_dir).expanduser().resolve();checks=[];error=None;command=None
    try:
        archived=json.loads((rollback/'summary.json').read_text())
        rows=archived.get('functions',[])
        expected={(f,r) for f in FUNCTIONS for r in REGIONS}
        if archived.get('project')!='homebasedb' or len(rows)!=8 or {(x.get('function'),x.get('region')) for x in rows}!=expected:raise ValueError('回退摘要不是預期的8個實例')
        for region in REGIONS:
            for name in FUNCTIONS:
                old=next(x for x in rows if x['function']==name and x['region']==region)
                archive=rollback/(region+'-'+name+'-source.archive')
                if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest()!=old.get('sourceArchiveSha256'):raise ValueError('本機舊來源檔hash不符')
                raw=json.loads(execute(['gcloud','functions','describe',name,'--gen2','--region='+region,'--project=homebasedb','--billing-project=homebasedb','--format=json'],'唯讀核對 '+region+'/'+name))
                checked,service=validate_platform(raw,name,region,old)
                policy=json.loads(execute(['gcloud','run','services','get-iam-policy',service,'--region='+region,'--project=homebasedb','--billing-project=homebasedb','--format=json'],'保存原Cloud Run invoker policy'))
                save(out/(region+'-'+name+'-invoker-policy.json'),policy)
                if not public_invoker(policy):raise ValueError('既有invoker不是預期public callable，需審閱，不能部署時擴權')
                checked['publicInvokerAlreadyPresent']=True;checks.append(checked)
        env=tools(out);require_space(out,512*1024**2);checkout=out/'checkout'
        execute(['git','clone','--filter=blob:none','--no-checkout','--depth=1','--single-branch','--branch','release/weapon-refinement-compat-20261128','https://github.com/duncanyen/kids-checkin.git',str(checkout)],'取得稀疏候選checkout')
        execute(['git','sparse-checkout','init','--cone'],'設定稀疏checkout',cwd=checkout)
        execute(['git','sparse-checkout','set','game-admin/functions','game-admin/site','js/farm','functions','scripts'],'只取部署／manifest需要的來源',cwd=checkout)
        execute(['git','fetch','--filter=blob:none','--depth=1','origin',CANDIDATE],'固定候選commit',cwd=checkout)
        execute(['git','checkout','--detach',CANDIDATE],'checkout固定候選',cwd=checkout)
        helper_dir=out/'review-tools';helper_dir.mkdir(mode=0o700)
        opener=urllib.request.build_opener(NoRedirect())
        for remote,filename in [('scripts/check-closed-release.py','check.py'),('docs/weapon-refinement/closed-release-manifest.json','manifest.json')]:
            with opener.open('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+PREP_PIN+'/'+remote,timeout=60) as response:data=response.read(2*1024*1024)
            if not data:raise ValueError('固定checker／manifest下載不完整')
            (helper_dir/filename).write_bytes(data);(helper_dir/filename).chmod(0o600)
        verify=['python3',str(helper_dir/'check.py'),'--checkout',str(checkout),'--manifest',str(helper_dir/'manifest.json')]
        execute(verify,'核對176個候選來源檔',env)
        require_space(out,768*1024**2)
        execute(['npm','ci','--prefix','game-admin/functions','--no-audit','--no-fund'],'安裝候選lock依賴',env,checkout)
        execute(['node','scripts/prepare-game-admin.cjs'],'封裝既有純遊戲模型',env,checkout)
        envfile=checkout/'game-admin/functions/.env.homebasedb'
        fd=os.open(envfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as f:f.write('NEXUS_PRIVATE_IDENTITY_ENABLED=true\nNEXUS_FARM_BACKEND_ENABLED=true\nNEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED=false\n')
        verified=json.loads(execute(verify+['--check-env'],'核對六個關閉開關與部署env',env))
        save(out/'candidate-verification.json',verified)
        node=shutil.which('node',path=env['PATH']);firebase=shutil.which('firebase',path=env['PATH'])
        command={'cwd':str(checkout),'nodeBinary':node,'firebaseBinary':firebase,'arguments':[firebase,'deploy','--project','homebasedb','--config','game-admin/firebase.json','--only',SELECTORS,'--non-interactive'],'pathForApprovedDeployment':env['PATH']}
        save(out/'deploy-command-after-approval.json',command)
    except Exception as e:error=str(e) if isinstance(e,ValueError) else '部署準備未完成；未輸出憑證或env值'
    report={'schema':1,'preparedAtTaipei':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),'status':'READY_FOR_CLOSED_DEPLOY_REVIEW' if command and not error else 'INCOMPLETE','project':'homebasedb','candidateCommit':CANDIDATE,'liveChecksCompleted':len(checks),'checks':checks,'error':error,'deploymentExecuted':False,'iamChanged':False,'productionPlayerDocumentReads':0,'sixNewDefaultsClosed':bool(command),'existingBackendParamsRetained':bool(command),'candidatePreparedLocally':bool(command),'deploymentAuthorized':False,'scope':{'functions':list(FUNCTIONS),'regions':list(REGIONS),'excluded':['Rules','indexes','Hosting','new observers','player frontend','migration','config document initialization','feature activation']},'limitations':['live metadata is a pre-deploy observation, not a service lock; recheck if another operator deploys','not a complete cross-service disaster recovery rehearsal','full source backups/policies remain private; share summary only']}
    print_report(out,report)
    return 0 if report['status']=='READY_FOR_CLOSED_DEPLOY_REVIEW' else 2
if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,FileNotFoundError) as e:raise SystemExit(str(e))
    except OSError as e:
        if e.errno==errno.ENOSPC:raise SystemExit('Cloud Shell磁碟已滿；未執行正式部署，請先盤點空間')
        raise SystemExit('本機檔案操作失敗；未執行正式部署')
