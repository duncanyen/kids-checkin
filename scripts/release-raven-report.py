#!/usr/bin/env python3
"""Approved three-function reporting.cjs-only release. Preserve live environment, triggers, IAM, Hosting and player files."""
import argparse, copy, hashlib, importlib.util, io, json, os, re, time, urllib.request, zipfile
from pathlib import Path
COMMIT='c421a713d99bf070713e07f05fbe7729ecf92e46'
TARGETS=[('asia-southeast1','gameOpsFarmReportCapture'),('asia-east1','gameOpsAdmin'),('asia-southeast1','gameOpsAdmin')]
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
OLD_SHA='6cb2b32824e1d675a0c98d9f5a7d58f3e7bfdf5ad701444bf3a6016c306e8aa3'
NEW_SHA='2467b62d2a628f6d1a1513e2511c92a04cd037885d2e1870fcc1436096a73df7'
class Stop(ValueError):pass
def sha(data):return hashlib.sha256(data).hexdigest()
def fetch(url,expected):
 with urllib.request.urlopen(url,timeout=45) as response:data=response.read(2*1024*1024+1)
 if len(data)>2*1024*1024 or sha(data)!=expected:raise Stop('PINNED_DOWNLOAD_HASH_MISMATCH')
 return data

def load(out,download=False):
 if download:
  (out/'metadata-helper.py').write_bytes(fetch('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+HELPER_COMMIT+'/scripts/release-weekly-rankings-20261130.py',HELPER_SHA))
  (out/'reporting.cjs').write_bytes(fetch('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+COMMIT+'/game-admin/functions/reporting.cjs',NEW_SHA))
 if sha((out/'metadata-helper.py').read_bytes())!=HELPER_SHA or sha((out/'reporting.cjs').read_bytes())!=NEW_SHA:raise Stop('LOCAL_FIXED_SOURCE_CHANGED')
 spec=importlib.util.spec_from_file_location('report_metadata',out/'metadata-helper.py');w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
 return w

def cloud_client(w):
 class Cloud(w.Cloud):
  def request(self,*args,**kwargs):
   if not self.token or time.time()-self.at>30:
    self.token=w.run(['gcloud','auth','print-access-token','--quiet']).decode().strip();self.at=time.time()
   return super().request(*args,**kwargs)
 return Cloud()

def target(row,region,name,w):
 if row.get('name') not in [f'projects/{project}/locations/{region}/functions/{name}' for project in ['homebasedb','476832900272']] or row.get('state')!='ACTIVE' or row.get('environment')!='GEN_2':raise Stop('EXISTING_ACTIVE_FUNCTION_REQUIRED')
 build=row.get('buildConfig',{});service=row.get('serviceConfig',{});env=service.get('environmentVariables',{})
 if build.get('runtime')!='nodejs22' or build.get('entryPoint')!=name or service.get('allTrafficOnLatestRevision') is False:raise Stop('RUNTIME_ENTRYPOINT_OR_TRAFFIC_MISMATCH')
 if env.get('NEXUS_REFINEMENT_STATISTICS_ENABLED','false')!='false':raise Stop('STATISTICS_STATE_REQUIRES_REVIEW')
 trigger=row.get('eventTrigger')
 if name=='gameOpsAdmin':
  if trigger or env.get('NEXUS_PRIVATE_IDENTITY_ENABLED')!='true':raise Stop('EXISTING_PRIVATE_ADMIN_REQUIRED')
 else:
  filters={f.get('attribute'):f for f in (trigger or {}).get('eventFilters',[])}
  if (trigger or {}).get('eventType')!='google.cloud.firestore.document.v1.written' or filters.get('document',{}).get('value')!='groups/{groupId}/users/{accountId}' or filters.get('document',{}).get('operator')!='match-path-pattern' or filters.get('database',{}).get('value')!='(default)':raise Stop('EXISTING_FARM_REPORT_TRIGGER_NOT_VERIFIED')
 return row

def patch_archive(data,replacement,w):
 if sha(replacement)!=NEW_SHA:raise Stop('REPLACEMENT_HASH_MISMATCH')
 archive,entries=w.zip_entries(data)
 with archive:
  if 'reporting.cjs' not in archive.namelist() or sha(archive.read('reporting.cjs'))!=OLD_SHA:raise Stop('LIVE_REPORT_MODULE_CHANGED_REVIEW_REQUIRED')
  output=io.BytesIO()
  with zipfile.ZipFile(output,'w') as dest:
   for row in entries:dest.writestr(copy.copy(row),replacement if row.filename=='reporting.cjs' else archive.read(row))
 result=output.getvalue();before=w.archive_map(data);after=w.archive_map(result)
 if set(before)!=set(after) or [name for name in before if before[name]!=after[name]]!=['reporting.cjs']:raise Stop('SOURCE_CHANGE_SCOPE_MISMATCH')
 return result,after

def stable(row,w):return {**w.stable_config(row),'eventTrigger':w.canonical(row).get('eventTrigger'),'environment':row.get('environment')}
def protected(rows,w):return {key:w.digest(w.canonical(row)) for key,row in rows.items() if key not in {w.identity(*t) for t in TARGETS}}
def project_iam(w):
 raw=json.loads(w.run(['gcloud','projects','get-iam-policy','homebasedb','--format=json']))
 return w.digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in raw.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':raw.get('auditConfigs',[])})
def main_ref(w):return w.run(['git','ls-remote','https://github.com/duncanyen/kids-checkin.git','refs/heads/main']).decode().strip().split()[0]

def prepare(out):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 w=load(out,True);cloud=cloud_client(w);rows=cloud.inventory();targets=[]
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w)
  print('唯讀保存來源／設定／觸發器／權限：'+prefix,flush=True)
  before=cloud.archive(row);after,manifest=patch_archive(before,(out/'reporting.cjs').read_bytes(),w)
  (out/(prefix+'-before.zip')).write_bytes(before);(out/(prefix+'-new.zip')).write_bytes(after);w.save(out/(prefix+'-before.private.json'),row)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'policyHash':w.policy(row),'beforeSha256':sha(before),'newSha256':sha(after),'manifest':manifest})
 plan={'candidate':COMMIT,'toolHash':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':cloud.hosting(),'projectIam':project_iam(w),'main':main_ref(w)}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 print(json.dumps({'status':'RAVEN_REPORT_PREPARED_NOT_DEPLOYED','planHash':w.digest(plan),'functions':3,'onlyChangedSourceFiles':['reporting.cjs'],'playerDataWrites':False,'hostingDeployment':False,'output':str(out)},ensure_ascii=False,indent=2))

def bindings(out):
 w=load(out);plan=json.loads((out/'plan.private.json').read_text())
 if plan.get('candidate')!=COMMIT or plan.get('toolHash')!=sha(Path(__file__).read_bytes()) or w.digest(plan)!=(out/'plan.sha256').read_text().strip() or [(t['region'],t['function']) for t in plan['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 for x in plan['targets']:
  prefix=x['region']+'-'+x['function'];before=(out/(prefix+'-before.zip')).read_bytes();after=(out/(prefix+'-new.zip')).read_bytes();rebuilt,manifest=patch_archive(before,(out/'reporting.cjs').read_bytes(),w)
  row=json.loads((out/(prefix+'-before.private.json')).read_text())
  if sha(before)!=x['beforeSha256'] or sha(after)!=x['newSha256'] or sha(rebuilt)!=x['newSha256'] or manifest!=x['manifest'] or w.digest(w.canonical(row))!=x['metadataHash']:raise Stop('PRIVATE_BASELINE_CHANGED')
 return plan,w

def verify(cloud,x,out,w):
 row=target(cloud.describe(x['region'],x['function']),x['region'],x['function'],w);prefix=x['region']+'-'+x['function'];before=json.loads((out/(prefix+'-before.private.json')).read_text())
 if stable(row,w)!=stable(before,w) or w.policy(row)!=x['policyHash']:raise Stop('EXISTING_SETTINGS_TRIGGER_OR_IAM_CHANGED:'+prefix)
 if w.archive_map(cloud.archive(row))!=x['manifest']:raise Stop('DEPLOYED_SOURCE_NOT_VERIFIED:'+prefix)
 w.save(out/(prefix+'-after.private.json'),row)

def postcheck(out,plan,w,cloud):
 checks=[]
 for x in plan['targets']:
  try:verify(cloud,x,out,w);checks.append({'region':x['region'],'function':x['function'],'verified':True})
  except Exception as error:checks.append({'region':x['region'],'function':x['function'],'verified':False,'error':str(error) if isinstance(error,(Stop,w.Stop)) else type(error).__name__})
 rows=cloud.inventory();unchanged=protected(rows,w)==plan['protected'] and set(rows)==set(plan['protected'])|{w.identity(*t) for t in TARGETS}
 other={'otherFunctionsUnchanged':unchanged,'hostingUnchanged':cloud.hosting()==plan['hosting'],'projectIamUnchanged':project_iam(w)==plan['projectIam'],'playerMainUnchanged':main_ref(w)==plan['main']}
 passed=all(c['verified'] for c in checks) and all(other.values())
 report={'status':'RAVEN_REPORT_DEPLOYMENT_VERIFIED' if passed else 'RAVEN_REPORT_POSTCHECK_REQUIRED_NO_RESUBMIT','functionsVerified':sum(c['verified'] for c in checks),'checks':checks,**other,'onlyChangedSourceFiles':['reporting.cjs'],'playerDataWrites':False,'featureActivation':False,'historicalBackfillExecuted':False,'automaticRetry':False,'automaticRollback':False,'manualReportAcceptance':'PENDING','output':str(out)}
 w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,readonly=False):
 plan,w=bindings(out);cloud=cloud_client(w)
 if readonly:return postcheck(out,plan,w,cloud)
 if time.time()-plan['createdAt']>86400:raise Stop('PLAN_EXPIRED')
 rows=cloud.inventory()
 if protected(rows,w)!=plan['protected'] or set(rows)!=set(plan['protected'])|{w.identity(*t) for t in TARGETS} or cloud.hosting()!=plan['hosting'] or project_iam(w)!=plan['projectIam'] or main_ref(w)!=plan['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in plan['targets']:
  row=target(rows.get(w.identity(x['region'],x['function']),{}),x['region'],x['function'],w)
  if w.digest(w.canonical(row))!=x['metadataHash'] or w.policy(row)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-raven-report-c421a71-attempt.json',{'output':str(out),'planHash':w.digest(plan)})
 for x in plan['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_BEFORE_UPLOAD')
  w.reserve(out/(prefix+'-attempt.json'),{'updateMask':'buildConfig.source','automaticRetry':False})
  print('單次更新既有報表 Functions 來源：'+prefix,flush=True)
  source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH')
  operation=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH')
  w.save(out/(prefix+'-operation.private.json'),operation);w.wait_operation(cloud,operation.get('name',''),out,prefix);verify(cloud,x,out,w)
 return postcheck(out,plan,w,cloud)

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);mode=parser.add_mutually_exclusive_group(required=True)
 for name in ['prepare','execute-approved','postcheck']:mode.add_argument('--'+name,action='store_true')
 args=parser.parse_args();os.umask(0o077);out=args.output.expanduser().resolve()
 if any(os.environ.get(name) for name in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise Stop('PRODUCTION_TOOL_REJECTS_EMULATOR')
 if any((path/'.git').exists() for path in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if args.prepare:prepare(out)
 elif not execute(out,args.postcheck):raise SystemExit(2)
if __name__=='__main__':
 try:main()
 except Exception as error:raise SystemExit('停止；保留證據，只執行 --postcheck，不重送或自動回復：'+(str(error) if isinstance(error,ValueError) or type(error).__name__=='Stop' else type(error).__name__))
