#!/usr/bin/env python3
"""Read-only diagnosis/postcheck of B2. The legacy noninteractive deploy path is disabled."""
import argparse
import datetime as dt
import fcntl
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

PROJECT='homebasedb'
CANDIDATE='7209a85730d6d42b1c067e8f6f9fd9700f9b5d38'
REVIEW='26b20f732c13f6a7791ed3783d741e93e4144868'
MANIFEST_SHA='789dc375c9cf7ecb98784759abab32ef4e10af3fa754ca5b8d9440b913ad4aee'
DOCUMENTS=dict(zip(['gameOpsRefinement'+s for s in ('Receipt','DailyStone','GiftStone','ChestStone','Economy','Battle','State','FarmSnapshot')],
 ['ops_refinement_transactions/{id}','ops_daily_grants/{id}','ops_redemptions/{id}','ops_farm_chests/{owner}/boxes/{id}','ops_farm_report_events/{id}','ops_verified_farm_events/{id}','ops_weapon_owners/{owner}/states/{id}','groups/{groupId}/users/{accountId}']))
PARAMS={'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'false','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false'}
FLAGS=('weaponInstanceEnabled','weaponRefinementEnabled','refinementResetEnabled','refinementCombatBonusEnabled','refinementStoneRewardEnabled','refinementReleaseControlEnabled')
APIS=('cloudfunctions.googleapis.com','cloudbuild.googleapis.com','artifactregistry.googleapis.com','run.googleapis.com','eventarc.googleapis.com','pubsub.googleapis.com','storage.googleapis.com','firebaseextensions.googleapis.com')
class Stop(ValueError):pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
def sha(data):return hashlib.sha256(data).hexdigest()
def digest(value):return sha(json.dumps(value,sort_keys=True,separators=(',',':')).encode())
def canonical_metadata(row):
 # Only this API filter array is an unordered conjunction; retain every value,
 # duplicate, secret binding, revision and all other array ordering unchanged.
 result=json.loads(json.dumps(row))
 filters=result.get('eventTrigger',{}).get('eventFilters')
 if isinstance(filters,list):result['eventTrigger']['eventFilters']=sorted(filters,key=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')))
 return result
def prove_legacy_filter_order(row,old_hash):
 if digest(row)==old_hash:return 'EXACT_RAW_MATCH'
 filters=row.get('eventTrigger',{}).get('eventFilters')
 if not isinstance(filters,list) or len(filters)>6:return None
 for permutation in itertools.permutations(filters):
  candidate={**row,'eventTrigger':{**row['eventTrigger'],'eventFilters':list(permutation)}}
  if digest(candidate)==old_hash:return 'EXACT_RAW_HASH_RECOVERED_BY_FILTER_PERMUTATION'
 return None
def save(path,value):
 fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.journal-')
 try:
  with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
  os.replace(tmp,path)
  d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(d)
  finally:os.close(d)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
def command(args,env=None,cwd=None,log_path=None):
 r=subprocess.run(args,capture_output=True,text=True,env=env,cwd=cwd,timeout=600)
 if log_path:log_path.write_text(r.stdout+'\n'+r.stderr)
 if r.returncode:raise Stop('LOCAL_COMMAND_FAILED:'+Path(args[0]).name)
 return r.stdout.strip()
def fetch_public(url):
 if not url.startswith('https://raw.githubusercontent.com/duncanyen/kids-checkin/'):raise Stop('UNAPPROVED_PUBLIC_HOST')
 with urllib.request.build_opener(NoRedirect()).open(url,timeout=60) as r:data=r.read(2*1024**2+1)
 if len(data)>2*1024**2:raise Stop('PUBLIC_FILE_TOO_LARGE')
 return data
class Cloud:
 def __init__(self):self.token=command(['gcloud','auth','print-access-token','--quiet']);self.opener=urllib.request.build_opener(NoRedirect())
 def request(self,url,body=None,binary=False):
  if urllib.parse.urlsplit(url).hostname not in {'cloudfunctions.googleapis.com','serviceusage.googleapis.com','cloudresourcemanager.googleapis.com','firebasehosting.googleapis.com','eventarc.googleapis.com','storage.googleapis.com'}:raise Stop('UNAPPROVED_CLOUD_HOST')
  if body is not None and url!='https://cloudresourcemanager.googleapis.com/v1/projects/homebasedb:getIamPolicy':raise Stop('UNAPPROVED_POST')
  req=urllib.request.Request(url,data=None if body is None else json.dumps(body).encode(),method='GET' if body is None else 'POST',headers={'Authorization':'Bearer '+self.token,'X-Goog-User-Project':PROJECT,'Content-Type':'application/json'})
  try:
   with self.opener.open(req,timeout=90) as r:
    data=r.read(32*1024**2+1)
    if len(data)>32*1024**2:raise Stop('METADATA_OR_ARCHIVE_TOO_LARGE')
    return data if binary else json.loads(data)
  except urllib.error.HTTPError as e:raise Stop('CLOUD_HTTP_'+str(e.code)+':'+urllib.parse.urlsplit(url).hostname) from None
 def functions(self):
  result={};cursor=None
  for _ in range(20):
   url='https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/-/functions?pageSize=100'
   if cursor:url+='&pageToken='+urllib.parse.quote(cursor,safe='')
   data=self.request(url)
   if data.get('unreachable'):raise Stop('FUNCTION_INVENTORY_UNREACHABLE')
   for row in data.get('functions',[]):
    if not re.fullmatch(r'projects/(?:homebasedb|476832900272)/locations/[a-z0-9-]+/functions/[A-Za-z0-9_-]+',row.get('name','')):raise Stop('FUNCTION_INVENTORY_PROJECT_MISMATCH')
    row={**row,'name':row['name'].replace('projects/476832900272/','projects/homebasedb/',1)}
    if row['name'] in result:raise Stop('DUPLICATE_FUNCTION_RESOURCE')
    result[row['name']]=row
   cursor=data.get('nextPageToken')
   if not cursor:return result
  raise Stop('FUNCTION_INVENTORY_LIMIT')
def policy_hash(policy):
 return digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in policy.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':policy.get('auditConfigs',[])})
def run_policy(row):
 service=row.get('serviceConfig',{}).get('service')
 if not service:return None
 m=re.fullmatch(r'projects/(?:homebasedb|476832900272)/locations/([a-z0-9-]+)/services/([a-z0-9-]+)',service)
 if not m:raise Stop('UNEXPECTED_RUN_SERVICE')
 policy=json.loads(command(['gcloud','run','services','get-iam-policy',m[2],'--region='+m[1],'--project=homebasedb','--billing-project=homebasedb','--format=json']))
 return policy
def snapshot(cloud,rows,semantic=False):
 protected={}
 for name,row in rows.items():
  if name.rsplit('/',1)[-1] in DOCUMENTS:continue
  policy=run_policy(row)
  protected[name]={'metadataHash':digest(canonical_metadata(row) if semantic else row),'runPolicyHash':policy_hash(policy) if policy is not None else None}
 project_policy=cloud.request('https://cloudresourcemanager.googleapis.com/v1/projects/homebasedb:getIamPolicy',{})
 if any(b.get('role')=='roles/run.invoker' and any(m in ('allUsers','allAuthenticatedUsers') for m in b.get('members',[])) for b in project_policy.get('bindings',[])):raise Stop('PROJECT_WIDE_PUBLIC_RUN_INVOKER_REQUIRES_REVIEW')
 result={'protected':protected,'projectIamHash':policy_hash(project_policy),
         'hostingLive':cloud.request('https://firebasehosting.googleapis.com/v1beta1/sites/homebasedb/releases?pageSize=1')}
 if semantic:result['metadataHashMode']='CANONICAL_EVENT_FILTERS_V1'
 return result
def snapshot_diff(before,after):
 old,new=before.get('protected',{}),after.get('protected',{})
 return {'protectedFunctionsAdded':sorted(set(new)-set(old)),
         'protectedFunctionsRemoved':sorted(set(old)-set(new)),
         'protectedFunctionMetadataChanged':[n for n in sorted(set(old)&set(new)) if old[n].get('metadataHash')!=new[n].get('metadataHash')],
         'protectedRunIamChanged':[n for n in sorted(set(old)&set(new)) if old[n].get('runPolicyHash')!=new[n].get('runPolicyHash')],
         'projectIamChanged':before.get('projectIamHash')!=after.get('projectIamHash'),
         'hostingReleaseChanged':before.get('hostingLive')!=after.get('hostingLive')}
def cli_failure_notes(evidence):
 log=(evidence/'firebase.log').read_text(errors='replace') if (evidence/'firebase.log').exists() else ''
 return {'retryPolicyConfirmationRequired':'Pass the --force option to deploy functions with a failure policy' in log,
         'functionCreateOrUpdateLogged':bool(re.search(r'functions: (?:creating|updating) ',log)),
         'sourceUploadSuccessLogged':'functions source uploaded successfully' in log}
def iam_audit_notes(started):
 try:
  start=dt.datetime.fromisoformat(started);end=min(dt.datetime.now(dt.timezone.utc),start+dt.timedelta(minutes=15))
  if start.tzinfo is None:raise Stop('ATTEMPT_TIMEZONE_MISSING')
  query='protoPayload.serviceName="cloudresourcemanager.googleapis.com" AND protoPayload.methodName:"SetIamPolicy" AND timestamp>="'+start.isoformat()+'" AND timestamp<="'+end.isoformat()+'"'
  rows=json.loads(command(['gcloud','logging','read',query,'--project=homebasedb','--billing-project=homebasedb','--limit=20','--format=json']))
  result=[]
  for row in rows:
   payload=row.get('protoPayload',{});delta=payload.get('serviceData',{}).get('policyDelta',{}) or payload.get('metadata',{}).get('policyDelta',{})
   items=[]
   for change in delta.get('bindingDeltas',[]):
    member=change.get('member','');items.append({'action':change.get('action'),'role':change.get('role'),'memberSha256':sha(member.encode()),'memberKind':'PUBLIC' if member in ('allUsers','allAuthenticatedUsers') else 'SERVICE_ACCOUNT' if member.startswith('serviceAccount:') else 'OTHER'})
   actor=payload.get('authenticationInfo',{}).get('principalEmail','')
   result.append({'timestamp':row.get('timestamp'),'method':payload.get('methodName'),'resource':payload.get('resourceName'),'principalSha256':sha(actor.encode()),'deltas':items})
  return {'status':'BOUNDED_AUDIT_READ','entries':result,'emptyDoesNotProveNoChange':True}
 except Exception:return {'status':'AUDIT_READ_UNAVAILABLE_NO_IAM_CHANGE_ATTEMPTED'}
def preflight(cloud):
 rows=cloud.functions()
 if any(name.rsplit('/',1)[-1] in DOCUMENTS for name in rows):raise Stop('TARGET_ALREADY_EXISTS_DO_NOT_OVERWRITE_OR_RETRY')
 for region in ('asia-east1','asia-southeast1'):
  for name in ('gameOpsFarmTransaction','gameOpsAdmin','gameOpsDailyChallenges','gameOpsRedeem'):
   row=rows.get('projects/homebasedb/locations/'+region+'/functions/'+name)
   if not row or row.get('state')!='ACTIVE':raise Stop('B1_BASELINE_NOT_ACTIVE')
 if not any(r.get('eventTrigger',{}).get('eventType')=='google.cloud.firestore.document.v1.written' for r in rows.values()):raise Stop('EXISTING_FIRESTORE_EVENT_SERVICE_NOT_CONFIRMED')
 for service in APIS:
  info=cloud.request('https://serviceusage.googleapis.com/v1/projects/476832900272/services/'+service)
  if info.get('state')!='ENABLED':raise Stop('API_NOT_ENABLED:'+service)
 return snapshot(cloud,rows)
def artifact_bytes(rel):
 if rel=='.firebaserc':return (json.dumps({'projects':{'default':PROJECT}},ensure_ascii=False,indent=2)+'\n').encode()
 if rel=='firebase.json':return (json.dumps({'functions':[{'source':'functions','codebase':'nexus-ops','runtime':'nodejs22'}]},ensure_ascii=False,indent=2)+'\n').encode()
 if rel=='functions/.env.homebasedb':return ''.join(k+'='+v+'\n' for k,v in PARAMS.items()).encode()
 if rel=='functions/game/package.json':return b'{"type":"module"}'
 if rel.startswith('functions/game/'):source='js/farm/'+rel.split('/')[-1]
 elif rel in ('functions/identity-domain.cjs','functions/identity-access.cjs'):source=rel
 elif rel.startswith('functions/'):source='game-admin/'+rel
 else:raise Stop('UNEXPECTED_ARTIFACT_PATH')
 return fetch_public('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+CANDIDATE+'/'+source)
def prepare(work,manifest):
 work.mkdir(mode=0o700,parents=True,exist_ok=True)
 if any(work.iterdir()):raise Stop('WORK_DIRECTORY_NOT_EMPTY')
 if shutil.disk_usage(work).free<1024**3:raise Stop('TMP_SPACE_LESS_THAN_1GB_KEEP_BACKUPS')
 for rel,expected in manifest.items():
  if rel.startswith('/') or '..' in rel.split('/') or '\\' in rel:raise Stop('UNSAFE_MANIFEST_PATH')
  data=artifact_bytes(rel)
  if sha(data)!=expected:raise Stop('CANDIDATE_FILE_HASH_MISMATCH:'+rel)
  p=work/rel;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True);p.write_bytes(data)
def tools():
 homes=[Path.home()/'.nexus-test-tools/node_modules',Path.home()/'gugu-full-review.2FKOds/tools/node_modules']
 nodes=[p for root in homes for p in (root/'node/bin/node',root/'node-linux-x64/bin/node',root/'node-linux-arm64/bin/node')]
 if shutil.which('node'):nodes.append(Path(shutil.which('node')).resolve())
 clis=[root/'firebase-tools/lib/bin/firebase.js' for root in homes]
 if shutil.which('firebase'):clis.append(Path(shutil.which('firebase')).resolve())
 for node in nodes:
  if not node.is_file():continue
  try:
   if command([str(node),'-p','process.versions.node.split(".")[0]'])!='22':continue
   env={**os.environ,'PATH':str(node.parent)+os.pathsep+os.environ.get('PATH','')}
   for cli in clis:
    if cli.is_file() and command([str(node),str(cli),'--version'],env=env)=='14.18.0':return str(node),str(cli),env
  except (Stop,OSError,subprocess.SubprocessError):continue
 raise Stop('REUSE_NODE22_AND_FIREBASE_14_18_REQUIRED_NO_GLOBAL_INSTALL')
def deployment_command(node,cli,work):
 return [node,cli,'deploy','--project=homebasedb','--config='+str(work/'firebase.json'),'--only='+','.join('functions:nexus-ops:'+n for n in DOCUMENTS),'--non-interactive']
def record_attempt(evidence,attempt,global_path=None):
 global_path=global_path or Path.home()/'.nexus-b2-closed-attempt.json'
 try:fd=os.open(global_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 except FileExistsError:raise Stop('B2_ATTEMPT_ALREADY_RESERVED_USE_ORIGINAL_EVIDENCE_POSTCHECK_ONLY') from None
 with os.fdopen(fd,'w') as f:
  json.dump({'candidate':CANDIDATE,'evidenceDir':str(evidence),'startedAt':attempt['startedAt'],'automaticRetry':False},f);f.flush();os.fsync(f.fileno())
 directory=os.open(global_path.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(directory)
 finally:os.close(directory)
 save(evidence/'attempt.json',attempt)
def validate_target(row,name,started):
 if row.get('name')!='projects/homebasedb/locations/asia-east1/functions/'+name or row.get('state')!='ACTIVE' or row.get('buildConfig',{}).get('runtime')!='nodejs22':raise Stop('TARGET_IDENTITY_STATE_RUNTIME_MISMATCH')
 sc=row.get('serviceConfig',{});trigger=row.get('eventTrigger',{});env=sc.get('environmentVariables',{})
 if sc.get('maxInstanceCount')!=3 or any(env.get(k)!=v for k,v in PARAMS.items()) or env.get('FUNCTION_TARGET')!=name or row['buildConfig'].get('entryPoint')!=name:raise Stop('TARGET_PARAMETERS_OR_ENTRYPOINT_MISMATCH')
 if sc.get('serviceAccountEmail')!='476832900272-compute@developer.gserviceaccount.com' or sc.get('secretEnvironmentVariables') or sc.get('secretVolumes') or env.get('FUNCTION_SIGNATURE_TYPE','cloudevent')!='cloudevent':raise Stop('UNEXPECTED_RUNTIME_IDENTITY_SECRET_OR_SIGNATURE')
 if dt.datetime.fromisoformat(row['updateTime'].replace('Z','+00:00'))<dt.datetime.fromisoformat(started):raise Stop('TARGET_UPDATE_PRECEDES_ATTEMPT')
 filters={f.get('attribute'):f for f in trigger.get('eventFilters',[])}
 if trigger.get('eventType')!='google.cloud.firestore.document.v1.written' or trigger.get('triggerRegion')!='asia-east1' or trigger.get('retryPolicy')!='RETRY_POLICY_RETRY' or filters.get('document',{}).get('value')!=DOCUMENTS[name] or filters.get('document',{}).get('operator')!='match-path-pattern' or filters.get('database',{}).get('value')!='(default)':raise Stop('EVENT_TRIGGER_MISMATCH')
 source=row['buildConfig'].get('sourceProvenance',{}).get('resolvedStorageSource') or row['buildConfig'].get('source',{}).get('storageSource',{})
 if not re.fullmatch(r'[a-z0-9._-]+',source.get('bucket','')) or not source.get('object') or not re.fullmatch(r'\d+',str(source.get('generation',''))):raise Stop('SOURCE_GENERATION_NOT_CONFIRMED')
 return source
def check_zip(data,manifest):
 with zipfile.ZipFile(io.BytesIO(data)) as archive:
  entries=archive.infolist()
  if len(entries)>2000 or sum(i.file_size for i in entries)>64*1024**2:raise Stop('SOURCE_ARCHIVE_TOO_LARGE')
  files={}
  for i in entries:
   if i.is_dir():continue
   n=i.filename.removeprefix('./')
   if n in files or '..' in n.split('/') or '\\' in n:raise Stop('UNSAFE_ARCHIVE_PATH')
   files[n]=i
  marker='weapon-instance-config.cjs';prefixes=[n[:-len(marker)] for n in files if n==marker or n.endswith('/'+marker)]
  if len(prefixes)!=1:raise Stop('AMBIGUOUS_ARCHIVE_ROOT')
  prefix=prefixes[0];count=0
  for rel,h in manifest.items():
   if not rel.startswith('functions/') or not rel.endswith(('.cjs','.js','.json')):continue
   p=prefix+rel.removeprefix('functions/')
   if p not in files or files[p].file_size>2*1024**2 or sha(archive.read(files[p]))!=h:raise Stop('DEPLOYED_SOURCE_HASH_MISMATCH')
   count+=1
  flags=archive.read(files[prefix+marker]).decode()
  if any(not re.search(r'const\s+'+f+r'\s*=\s*false\s*;',flags) for f in FLAGS):raise Stop('PACKAGED_PLAYER_FLAG_NOT_FALSE')
 return count
def postcheck(cloud,evidence):
 baseline=json.loads((evidence/'baseline.json').read_text());attempt=json.loads((evidence/'attempt.json').read_text());manifest=json.loads((evidence/'manifest.json').read_text())
 if attempt.get('candidate')!=CANDIDATE or attempt.get('functions')!=list(DOCUMENTS) or attempt.get('project')!=PROJECT:raise Stop('ATTEMPT_SCOPE_MISMATCH')
 if sha((evidence/'manifest.json').read_bytes())!=MANIFEST_SHA:raise Stop('MANIFEST_CHANGED')
 rows=cloud.functions();checks=[];cache={}
 for name in DOCUMENTS:
  item={'function':name,'verified':False}
  try:
   row=rows.get('projects/homebasedb/locations/asia-east1/functions/'+name,{})
   if not row:raise Stop('TARGET_NOT_IN_COMPLETE_INVENTORY')
   src=validate_target(row,name,attempt['startedAt']);key=digest(src)
   if key not in cache:
    data=cloud.request('https://storage.googleapis.com/storage/v1/b/'+src['bucket']+'/o/'+urllib.parse.quote(src['object'],safe='')+'?alt=media&generation='+str(src['generation']),binary=True)
    cache[key]={'sourceFilesMatched':check_zip(data,manifest),'sourceArchiveSha256':sha(data),'sourceGeneration':str(src['generation'])}
   trigger=row['eventTrigger'].get('trigger','')
   if not re.fullmatch(r'projects/(?:homebasedb|476832900272)/locations/asia-east1/triggers/[a-z0-9-]+',trigger):raise Stop('EVENTARC_TRIGGER_RESOURCE_MISMATCH')
   eventarc=cloud.request('https://eventarc.googleapis.com/v1/'+trigger)
   if any(c.get('code',0)!=0 for c in eventarc.get('conditions',{}).values()):raise Stop('EVENTARC_CONDITION_NOT_READY')
   policy=run_policy(row)
   if policy is None or any('allUsers' in b.get('members',[]) or 'allAuthenticatedUsers' in b.get('members',[]) for b in policy.get('bindings',[]) if b.get('role')=='roles/run.invoker'):raise Stop('EVENT_SERVICE_PUBLIC_OR_POLICY_UNVERIFIED')
   item.update(verified=True,state='ACTIVE',region='asia-east1',revision=row['serviceConfig'].get('revision'),parameters=PARAMS,eventarcReady=True,**cache[key])
  except Exception as e:item['error']=str(e) if isinstance(e,Stop) else 'POSTCHECK_READ_UNAVAILABLE'
  checks.append(item)
 save(evidence/'target-checks.json',{'checks':checks,'checkedAt':dt.datetime.now(dt.timezone.utc).isoformat()})
 global_error=None;differences=None;diagnostics={}
 try:
  after=snapshot(cloud,rows,semantic=baseline.get('metadataHashMode')=='CANONICAL_EVENT_FILTERS_V1');unchanged=after==baseline;differences=snapshot_diff(baseline,after)
  save(evidence/'snapshot-after.json',after)
  if differences['projectIamChanged']:diagnostics['projectIamAudit']=iam_audit_notes(attempt['startedAt'])
  changed=differences['protectedFunctionMetadataChanged']
  if changed:
   diagnostics['currentChangedFunctionSummaries']=[{'function':n,'revision':rows[n].get('serviceConfig',{}).get('revision'),'updateTime':rows[n].get('updateTime'),'state':rows[n].get('state')} for n in changed]
   try:
    again=cloud.functions()
    diagnostics['metadataChangesOnImmediateRepeat']=[n for n in changed if n in again and digest(rows[n])!=digest(again[n])]
   except Exception:diagnostics['metadataRepeatReadUnavailable']=True
 except Exception as error:unchanged=False;global_error=str(error) if isinstance(error,Stop) else 'PROTECTED_BASELINE_READ_UNAVAILABLE'
 expected={ 'projects/homebasedb/locations/asia-east1/functions/'+n for n in DOCUMENTS}
 added=set(rows)-set(baseline['protected'])
 scope_ok=added==expected
 passed=all(c['verified'] for c in checks) and unchanged and scope_ok
 cli=json.loads((evidence/'cli-result.json').read_text()) if (evidence/'cli-result.json').exists() else {}
 status='B2_CLOSED_DEPLOYMENT_VERIFIED' if passed and cli.get('exitCode')==0 else 'B2_FUNCTIONS_VERIFIED_CLI_REVIEW_REQUIRED' if passed else 'POSTCHECK_REQUIRED_NO_RESUBMIT'
 report={'status':status,'checkedAt':dt.datetime.now(dt.timezone.utc).isoformat(),'project':PROJECT,'candidate':CANDIDATE,'allFunctionsVerified':passed,'verifiedFunctions':sum(c['verified'] for c in checks),'checks':checks,'protectedServicesProjectIamHostingUnchanged':unchanged,'globalPostcheckError':global_error,'exactNewResourceScope':scope_ok,'statisticsEnabled':False if passed else None,'playerFeaturesActivated':False,'hostingDeployed':False,'deploymentResubmitted':False,'cliExitCode':cli.get('exitCode'),'actualEventDeliveryTested':False,'notificationDeliveryTested':False}
 report.update(protectedDiff=differences,diagnostics=diagnostics,cliFailure=cli_failure_notes(evidence),expectedTargetsPresent=sum('projects/homebasedb/locations/asia-east1/functions/'+n in rows for n in DOCUMENTS),unexpectedNewFunctions=sorted(added-expected))
 previous=evidence/'postcheck.json'
 if previous.exists():
  data=previous.read_bytes();history=evidence/'postcheck-history';history.mkdir(mode=0o700,exist_ok=True)
  save(history/(sha(data)+'.json'),json.loads(data))
 save(previous,report)
 brief={k:report[k] for k in ('status','project','candidate','allFunctionsVerified','verifiedFunctions','protectedServicesProjectIamHostingUnchanged','exactNewResourceScope','statisticsEnabled','playerFeaturesActivated','hostingDeployed','cliExitCode','actualEventDeliveryTested','notificationDeliveryTested')}
 brief['errors']=[{'function':c['function'],'error':c['error']} for c in checks if not c['verified']]
 brief['globalPostcheckError']=global_error
 for k in ('expectedTargetsPresent','unexpectedNewFunctions','protectedDiff','diagnostics','cliFailure'):brief[k]=report[k]
 brief['fullReport']=str(evidence/'postcheck.json')
 print(json.dumps(brief,ensure_ascii=False,indent=2));return passed
def execute(a,evidence):
 if a.postcheck_only:return 0 if postcheck(Cloud(),evidence) else 2
 raise Stop('NONINTERACTIVE_RETRY_POLICY_DEPLOY_PATH_DISABLED_USE_POSTCHECK_ONLY')

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',required=True);p.add_argument('--work-dir');mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--execute-approved-b2',action='store_true');mode.add_argument('--postcheck-only',action='store_true');a=p.parse_args();os.umask(0o077)
 evidence=Path(a.evidence_dir).expanduser().resolve();evidence.mkdir(mode=0o700,parents=True,exist_ok=True)
 if not a.postcheck_only and any(p.name!='.operation.lock' for p in evidence.iterdir()):raise Stop('NEW_EVIDENCE_DIRECTORY_REQUIRED_USE_POSTCHECK_ONLY_IF_ATTEMPTED')
 with (evidence/'.operation.lock').open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise Stop('OPERATION_IN_PROGRESS_DO_NOT_START_ANOTHER') from None
  return execute(a,evidence)
if __name__=='__main__':
 try:raise SystemExit(main())
 except (Stop,OSError,subprocess.SubprocessError,ValueError) as e:
  detail=str(e) if isinstance(e,Stop) else type(e).__name__
  raise SystemExit('B2停止：'+detail+'；請保留證據，勿重送部署。B3未執行。')
