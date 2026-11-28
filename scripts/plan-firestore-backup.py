#!/usr/bin/env python3
"""Read source database metadata and print a PITR export plan. Never execute export/import."""
import argparse, datetime as D, json, os, shlex, subprocess, uuid
from pathlib import Path
SOURCE='homebasedb'
BUCKET='gs://homebasedb-refinement-backup-476832900272'
UTC=D.timezone.utc

def timestamp(value):
    if not isinstance(value,str):raise ValueError('缺少有效的PITR時間欄位')
    value=D.datetime.fromisoformat(value.replace('Z','+00:00'))
    if value.tzinfo is None:raise ValueError('時間必須包含timezone')
    return value.astimezone(UTC)

def make_plan(database,now):
    if database.get('name')!='projects/homebasedb/databases/(default)' or database.get('locationId')!='asia-east1' or database.get('type')!='FIRESTORE_NATIVE':raise ValueError('來源資料庫識別／位置／類型不符，停止')
    if database.get('pointInTimeRecoveryEnablement')!='POINT_IN_TIME_RECOVERY_ENABLED':raise ValueError('PITR未確認啟用，不退回一般export')
    snapshot=(now.astimezone(UTC)-D.timedelta(minutes=5)).replace(second=0,microsecond=0)
    if database.get('latestRecoveryTime'):snapshot=min(snapshot,timestamp(database['latestRecoveryTime']).replace(second=0,microsecond=0))
    if snapshot<timestamp(database.get('earliestVersionTime')):raise ValueError('五分鐘前完整分鐘不在PITR可用範圍，停止')
    stamp=snapshot.isoformat().replace('+00:00','Z')
    uri=BUCKET+'/refinement-release-'+now.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]+'/firestore'
    command=['gcloud','firestore','export',uri,'--project=homebasedb','--billing-project=homebasedb','--database=(default)','--snapshot-time='+stamp,'--async','--format=json']
    return {'schema':1,'mode':'READ_ONLY_PLAN','productionWrites':False,'playerDocumentReads':0,'exportExecuted':False,'importExecuted':False,'deploymentExecuted':False,'sourceDatabase':database['name'],'sourceLocation':'asia-east1','sourcePitrEnabled':True,'earliestVersionTime':database['earliestVersionTime'],'snapshotTimeUtc':stamp,'snapshotTimeTaipei':snapshot.astimezone(D.timezone(D.timedelta(hours=8))).isoformat(),'backupUri':uri,'coverage':'full database at snapshot time; subsequent gameplay is not included','cost':'export document reads and private GCS storage; count/bytes/cost not measured','approvalRequiredFor':'this single production export only; no import, IAM, migration, deployment or feature activation','exportCommandArguments':command,'exportCommandAfterApproval':shlex.join(command)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    out=Path(a.output).expanduser();out.mkdir(parents=True,exist_ok=True,mode=0o700)
    if any(out.iterdir()):raise ValueError('輸出目錄需為空，保留舊計畫')
    out.chmod(0o700)
    env={**os.environ,'CLOUDSDK_PAGER':'cat','PAGER':'cat'}
    help_result=subprocess.run(['gcloud','firestore','export','--help'],capture_output=True,text=True,env=env,timeout=60)
    if help_result.returncode or '--snapshot-time' not in help_result.stdout:raise ValueError('目前CLI未確認支援snapshot-time；停止，不執行一般export')
    args=['gcloud','firestore','databases','describe','--project=homebasedb','--billing-project=homebasedb','--database=(default)','--format=json']
    r=subprocess.run(args,capture_output=True,text=True,timeout=60)
    if r.returncode:raise ValueError('無法讀取來源database metadata；未執行匯出或資料讀取')
    plan=make_plan(json.loads(r.stdout),D.datetime.now(UTC))
    path=out/'plan.json'
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(plan,f,ensure_ascii=False,indent=2)
    print(json.dumps(plan,ensure_ascii=False,indent=2));print('唯讀計畫：'+str(path))
if __name__=='__main__':
    try:main()
    except (ValueError,FileNotFoundError,subprocess.TimeoutExpired) as e:raise SystemExit(str(e))
