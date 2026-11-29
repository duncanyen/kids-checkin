#!/usr/bin/env python3
"""Approved Nov30 ranking release: two indexes, four existing functions source-only, two-file Pages commit. No player data access."""
import argparse, copy, hashlib, io, json, os, re, shlex, subprocess, sys, time, urllib.parse, urllib.request, urllib.error, zipfile
from pathlib import Path
PROJECT='homebasedb'
BASE='34fbba302f1d2357a1840edb9e34557d4dade885'
CANDIDATE='667937576a260129f825ab25eb34f90ef6c1f576'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
OLD='c51536830ea753a6b2876cfdaa49c489e7151c26e6d53cc5f9c018a403e0c7ce'
NEW={'js/farm/ranking-core.js':'c7032b4470fcdf8d4c60ffa86326bd7d22726883db67d7089c7081bf74b64edd','js/farm/client-release.js':'c1cc66cd05d8cdec145a3aa62cb8a5c5f713d1548b4be6ab4379b78448f36eea'}
TARGETS=[(r,n) for r in ('asia-east1','asia-southeast1') for n in ('gameOpsFarmTransaction','gameOpsAnnouncements')]
FIELDS=['farm.stolenEggs20261130','farm.monsterKills20261130']
LIMIT=100*1024*1024
class Stop(ValueError):pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def sha(x):return hashlib.sha256(x).hexdigest()
def digest(x):return sha(json.dumps(x,sort_keys=True,separators=(',',':')).encode())
def save(p,value):
 data=json.dumps(value,ensure_ascii=False,indent=2)+'\n';tmp=p.with_name(p.name+'.tmp')
 with tmp.open('w') as f:f.write(data);f.flush();os.fsync(f.fileno())
 tmp.replace(p);p.chmod(0o600)
def run(args,**kw):
 p=subprocess.run(args,capture_output=True,**kw)
 if p.returncode:raise Stop('COMMAND_FAILED:'+Path(args[0]).name)
 return p.stdout

def reserve(p,value):
 with p.open('x') as f:json.dump(value,f);f.flush();os.fsync(f.fileno())

def closed(row,name,region):
 if row.get('name') not in [f'projects/{p}/locations/{region}/functions/{name}' for p in (PROJECT,'476832900272')] or row.get('state')!='ACTIVE' or row.get('environment')!='GEN_2':raise Stop('FUNCTION_IDENTITY_OR_ACTIVE_MISMATCH')
 b=row.get('buildConfig',{});e=row.get('serviceConfig',{}).get('environmentVariables',{})
 if row.get('serviceConfig',{}).get('allTrafficOnLatestRevision') is False:raise Stop('EXISTING_TRAFFIC_SPLIT_REQUIRES_REVIEW')
 if b.get('runtime')!='nodejs22' or b.get('entryPoint')!=name or row.get('eventTrigger'):raise Stop('EXISTING_HTTP_NODE22_REQUIRED')
 for key in ['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','NEXUS_REFINEMENT_STATISTICS_ENABLED']:
  if e.get(key,'false')!='false':raise Stop('NEW_FEATURE_GATE_NOT_CLOSED')
 if e.get('NEXUS_PRIVATE_IDENTITY_ENABLED')!='true' or name=='gameOpsFarmTransaction' and e.get('NEXUS_FARM_BACKEND_ENABLED')!='true':raise Stop('EXISTING_PRIVATE_BACKEND_NOT_CONFIRMED')
 return row

def stable_config(row):
 b=copy.deepcopy(row.get('buildConfig',{}));s=copy.deepcopy(row.get('serviceConfig',{}))
 for key in ['build','source','sourceProvenance']:b.pop(key,None)
 s.pop('revision',None)
 return {'buildConfig':b,'serviceConfig':s,'labels':row.get('labels',{})}

def canonical(row):
 row=copy.deepcopy(row)
 if isinstance(row.get('eventTrigger',{}).get('eventFilters'),list):row['eventTrigger']['eventFilters'].sort(key=lambda x:json.dumps(x,sort_keys=True))
 return row

def zip_entries(data):
 if len(data)>LIMIT:raise Stop('ARCHIVE_TOO_LARGE')
 z=zipfile.ZipFile(io.BytesIO(data));rows=z.infolist()
 if len(rows)>10000 or sum(x.file_size for x in rows)>LIMIT:raise Stop('EXPANDED_ARCHIVE_TOO_LARGE')
 names=set()
 for x in rows:
  if x.filename in names or x.filename.startswith('/') or '..' in x.filename.split('/') or '\\' in x.filename or (x.external_attr>>16)&0o170000==0o120000:raise Stop('UNSAFE_ARCHIVE_ENTRY')
  names.add(x.filename)
 return z,rows

def archive_map(data):
 z,rows=zip_entries(data)
 with z:return {x.filename:sha(z.read(x)) for x in rows if not x.is_dir()}

def patch_archive(data,replacement,name):
 z,rows=zip_entries(data);target=[x.filename for x in rows if x.filename=='game/ranking-core.js']
 if len(target)!=1:raise Stop('EXACT_GAME_RANKING_MODULE_NOT_FOUND')
 with z:
  if sha(z.read(target[0]))!=OLD:raise Stop('DEPLOYED_RANKING_SOURCE_NOT_REVIEWED_BASE')
  flags=[x for x in rows if x.filename=='weapon-instance-config.cjs']
  if name=='gameOpsFarmTransaction' and not flags:raise Stop('WEAPON_FEATURE_DEFAULTS_NOT_VERIFIED')
  if flags:
   source=z.read(flags[0]).decode()
   for key in ['weaponInstanceEnabled','weaponRefinementEnabled','refinementResetEnabled','refinementCombatBonusEnabled','refinementStoneRewardEnabled','refinementReleaseControlEnabled']:
    declared=re.search(r'const\s+'+key+r'\s*=',source)
    if (name=='gameOpsFarmTransaction' or declared) and not re.search(r'const\s+'+key+r'\s*=\s*false\s*;',source):raise Stop('SOURCE_FEATURE_DEFAULT_NOT_CLOSED')
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as out:
   for x in rows:out.writestr(copy.copy(x),replacement if x.filename==target[0] else z.read(x))
 result=buf.getvalue();before=archive_map(data);after=archive_map(result)
 if set(before)!=set(after) or [p for p in before if before[p]!=after[p]]!=target or after[target[0]]!=NEW['js/farm/ranking-core.js']:raise Stop('SOURCE_PATCH_SCOPE_MISMATCH')
 return result,after

class Cloud:
 def __init__(self):self.opener=urllib.request.build_opener(NoRedirect());self.token=None;self.at=0
 def request(self,url,body=None,method=None,binary=False):
  method=method or ('POST' if body is not None else 'GET')
  if urllib.parse.urlparse(url).hostname not in ['cloudfunctions.googleapis.com','storage.googleapis.com','firebasehosting.googleapis.com']:raise Stop('UNEXPECTED_API_HOST')
  if not self.token or time.time()-self.at>2700:self.token=run(['gcloud','auth','print-access-token','--quiet']).decode().strip();self.at=time.time()
  req=urllib.request.Request(url,data=None if body is None else json.dumps(body).encode(),method=method,headers={'Authorization':'Bearer '+self.token,'X-Goog-User-Project':PROJECT,'Content-Type':'application/json'})
  try:
   with self.opener.open(req,timeout=90) as r:data=r.read(LIMIT+1)
  except urllib.error.HTTPError as e:raise Stop('API_HTTP_'+str(e.code)) from None
  if len(data)>LIMIT:raise Stop('API_RESPONSE_TOO_LARGE')
  return data if binary else json.loads(data)
 def describe(self,region,name):return self.request(f'https://cloudfunctions.googleapis.com/v2/projects/{PROJECT}/locations/{region}/functions/{name}')
 def archive(self,row):
  s=row.get('buildConfig',{}).get('sourceProvenance',{}).get('resolvedStorageSource') or row.get('buildConfig',{}).get('source',{}).get('storageSource',{})
  if not s.get('bucket') or not s.get('object') or not re.fullmatch('[0-9]+',str(s.get('generation',''))):raise Stop('IMMUTABLE_SOURCE_GENERATION_REQUIRED')
  return self.request('https://storage.googleapis.com/storage/v1/b/'+urllib.parse.quote(s['bucket'],safe='')+'/o/'+urllib.parse.quote(s['object'],safe='')+'?alt=media&generation='+str(s['generation']),binary=True)
 def upload(self,region,data):
  result=self.request(f'https://cloudfunctions.googleapis.com/v2/projects/{PROJECT}/locations/{region}/functions:generateUploadUrl',{})
  url=result.get('uploadUrl','');storage=result.get('storageSource')
  if urllib.parse.urlparse(url).scheme!='https' or urllib.parse.urlparse(url).hostname!='storage.googleapis.com' or not storage:raise Stop('UPLOAD_DESTINATION_INVALID')
  req=urllib.request.Request(url,data=data,method='PUT',headers={'Content-Type':'application/zip'})
  try:
   with self.opener.open(req,timeout=120) as r:r.read(1024)
  except urllib.error.HTTPError as e:raise Stop('SOURCE_UPLOAD_HTTP_'+str(e.code)) from None
  return storage
 def inventory(self):
  rows={};token=''
  for _ in range(30):
   url=f'https://cloudfunctions.googleapis.com/v2/projects/{PROJECT}/locations/-/functions?pageSize=100'+('&pageToken='+urllib.parse.quote(token,safe='') if token else '')
   data=self.request(url)
   for row in data.get('functions',[]):
    key=row['name'].replace('projects/476832900272/','projects/homebasedb/',1)
    if key in rows:raise Stop('DUPLICATE_FUNCTION')
    rows[key]=row
   token=data.get('nextPageToken')
   if not token:return rows
  raise Stop('INVENTORY_PAGE_LIMIT')
 def hosting(self):
  rows=self.request(f'https://firebasehosting.googleapis.com/v1beta1/sites/{PROJECT}/releases?pageSize=1').get('releases',[])
  if len(rows)!=1:raise Stop('HOSTING_BASELINE_MISSING')
  return {k:rows[0].get(k) for k in ['name','version']}

def policy(row):
 service=row.get('serviceConfig',{}).get('service','');m=re.fullmatch(r'projects/(?:homebasedb|476832900272)/locations/([^/]+)/services/([^/]+)',service)
 if not m:raise Stop('RUN_SERVICE_IDENTITY_UNKNOWN')
 raw=json.loads(run(['gcloud','run','services','get-iam-policy',m[2],'--project='+PROJECT,'--billing-project='+PROJECT,'--region='+m[1],'--format=json']))
 # ETag/version aren't permissions. Retain conditions, roles and every member.
 return digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in raw.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':raw.get('auditConfigs',[])})

def node22(prepared):
 old=prepared/'preflight-only.sh'
 if not old.is_file():raise Stop('EXISTING_NODE22_PREPARATION_NOT_FOUND')
 lines=[shlex.split(l) for l in old.read_text().splitlines() if l.startswith('exec ')]
 if len(lines)!=1:raise Stop('NODE22_PATH_NOT_IDENTIFIED')
 node=lines[0][1]
 if run([node,'--version']).decode().split('.')[0]!='v22':raise Stop('NODE22_REQUIRED')
 return node

def git(repo,*args,env=None,data=None):return run(['git','-C',str(repo),*args],env=env,input=data).decode().strip()
def remote_main(repo):return git(repo,'ls-remote',REMOTE,'refs/heads/main').split()[0]
def prepare_player(repo,out):
 if remote_main(repo)!=BASE:raise Stop('MAIN_CHANGED_REVIEW_REQUIRED_NO_FORCE')
 git(repo,'fetch','--no-tags',REMOTE,BASE,CANDIDATE)
 for p,h in NEW.items():
  data=run(['git','-C',str(repo),'show',CANDIDATE+':'+p])
  if sha(data)!=h:raise Stop('CANDIDATE_FILE_HASH_MISMATCH')
  dest=out/'files'/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
 env={**os.environ,'GIT_INDEX_FILE':str(out/'player.index'),'GIT_AUTHOR_NAME':'Nexus Ranking Release','GIT_AUTHOR_EMAIL':'nexus-release@localhost','GIT_COMMITTER_NAME':'Nexus Ranking Release','GIT_COMMITTER_EMAIL':'nexus-release@localhost'}
 git(repo,'read-tree',BASE,env=env)
 for p in NEW:
  entry=git(repo,'ls-tree',CANDIDATE,'--',p).split()
  if entry[:2]!=['100644','blob']:raise Stop('CANDIDATE_FILE_MODE_INVALID')
  git(repo,'update-index','--add','--cacheinfo','100644',entry[2],p,env=env)
 tree=git(repo,'write-tree',env=env);commit=git(repo,'commit-tree',tree,'-p',BASE,env=env,data=b'Publish Nov30 theft and monster contest dates; features remain closed\n')
 if sorted(git(repo,'diff','--name-only',BASE,commit).splitlines())!=sorted(NEW):raise Stop('PLAYER_COMMIT_SCOPE_MISMATCH')
 return commit

def identity(region,name):return f'projects/{PROJECT}/locations/{region}/functions/{name}'
def protected(rows):return {k:digest(canonical(v)) for k,v in rows.items() if k not in {identity(*x) for x in TARGETS}}

def prepare(args,out):
 if any(out.iterdir()):raise Stop('PREPARE_NEEDS_EMPTY_OUTPUT')
 node=node22(args.node_prepared);cloud=Cloud();rows=cloud.inventory();hosting=cloud.hosting();prepared=[]
 for region,name in TARGETS:
  row=closed(rows.get(identity(region,name),{}),name,region);print('唯讀保存來源與權限：'+region+'/'+name,flush=True)
  data=cloud.archive(row)
  prefix=region+'-'+name;(out/(prefix+'-before.zip')).write_bytes(data);save(out/(prefix+'-before.private.json'),row)
  prepared.append({'region':region,'function':name,'beforeSha256':sha(data),'metadataHash':digest(canonical(row)),'policyHash':policy(row)})
 commit=prepare_player(args.repo,out)
 (out/'files/js/farm/package.json').write_text('{"type":"module"}\n')
 for x in prepared:
  prefix=x['region']+'-'+x['function'];data=(out/(prefix+'-before.zip')).read_bytes();patched,manifest=patch_archive(data,(out/'files/js/farm/ranking-core.js').read_bytes(),x['function']);(out/(prefix+'-new.zip')).write_bytes(patched);x.update({'patchedSha256':sha(patched),'contentManifest':manifest})
 index=run(['git','-C',str(args.repo),'show',CANDIDATE+':scripts/ensure-farm-ranking-index.cjs']);p=out/'files/scripts/ensure-farm-ranking-index.cjs';p.parent.mkdir(exist_ok=True);p.write_bytes(index)
 plan={'project':PROJECT,'base':BASE,'candidate':CANDIDATE,'publicationCommit':commit,'files':NEW,'indexToolSha256':sha(index),'targets':prepared,'protected':protected(rows),'hosting':hosting,'node':node,'repo':str(args.repo.resolve()),'fields':FIELDS,'toolSha256':sha(Path(__file__).read_bytes()),'featureActivation':False}
 save(out/'plan.private.json',plan);save(out/'summary.json',{'status':'PREPARED_NOT_DEPLOYED','publicationCommit':commit,'functions':4,'indexes':FIELDS,'playerFiles':list(NEW),'featureActivation':False,'playerDocumentReads':0,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2));return plan

def bindings(out):
 p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or p.get('candidate')!=CANDIDATE or p.get('base')!=BASE or p.get('fields')!=FIELDS or p.get('files')!=NEW or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PREPARED_PLAN_OR_TOOL_CHANGED')
 for file,h in NEW.items():
  if sha((out/'files'/file).read_bytes())!=h:raise Stop('PREPARED_PLAYER_FILE_CHANGED')
 if sha((out/'files/scripts/ensure-farm-ranking-index.cjs').read_bytes())!=p['indexToolSha256']:raise Stop('INDEX_TOOL_CHANGED')
 for x in p['targets']:
  prefix=x['region']+'-'+x['function'];original=(out/(prefix+'-before.zip')).read_bytes()
  if sha(original)!=x['beforeSha256']:raise Stop('ORIGINAL_SOURCE_BACKUP_CHANGED')
  rebuilt,manifest=patch_archive(original,(out/'files/js/farm/ranking-core.js').read_bytes(),x['function'])
  if sha(rebuilt)!=x['patchedSha256'] or manifest!=x['contentManifest'] or sha((out/(prefix+'-new.zip')).read_bytes())!=x['patchedSha256']:raise Stop('PATCHED_ARCHIVE_CHANGED')
 return p

def indexes(out,p,apply=False):
 cmd=[p['node'],str(out/'files/scripts/ensure-farm-ranking-index.cjs'),'--project',PROJECT]
 proc=subprocess.run(cmd+(['--apply'] if apply else ['--require-ready']),capture_output=True,text=True)
 with (out/'indexes.log').open('a') as f:f.write(proc.stdout+proc.stderr)
 print(proc.stdout.strip(),flush=True)
 return proc.returncode==0

def verify_function(cloud,x,out):
 region,name=x['region'],x['function'];row=closed(cloud.describe(region,name),name,region);prefix=region+'-'+name
 before=json.loads((out/(prefix+'-before.private.json')).read_text())
 if stable_config(row)!=stable_config(before):raise Stop('FUNCTION_PARAMETERS_OR_CONFIG_CHANGED:'+prefix)
 if policy(row)!=x['policyHash']:raise Stop('FUNCTION_INVOKER_IAM_CHANGED:'+prefix)
 if archive_map(cloud.archive(row))!=x['contentManifest']:raise Stop('FUNCTION_DEPLOYED_SOURCE_NOT_VERIFIED:'+prefix)
 save(out/(prefix+'-after.private.json'),row);return row

def wait_operation(cloud,name,out,prefix):
 if not re.fullmatch(r'projects/(?:homebasedb|476832900272)/locations/(?:asia-east1|asia-southeast1)/operations/[^/]+',name):raise Stop('UNEXPECTED_OPERATION_ID')
 for _ in range(120):
  result=cloud.request('https://cloudfunctions.googleapis.com/v2/'+name);save(out/(prefix+'-operation.private.json'),result)
  if result.get('done'):
   if result.get('error'):raise Stop('FUNCTION_OPERATION_FAILED:'+prefix)
   return
  time.sleep(10)
 raise Stop('FUNCTION_OPERATION_STILL_RUNNING_POSTCHECK_ONLY')

def backend_postcheck(out,p,cloud):
 for x in p['targets']:verify_function(cloud,x,out)
 rows=cloud.inventory()
 if protected(rows)!=p['protected'] or set(rows)!=(set(p['protected'])|{identity(*x) for x in TARGETS}):raise Stop('UNRELATED_FUNCTION_SCOPE_CHANGED')
 if cloud.hosting()!=p['hosting']:raise Stop('ADMIN_HOSTING_CHANGED')
 save(out/'backend-verified.json',{'verified':True,'functions':4,'newFeaturesClosed':True,'protectedServicesUnchanged':True,'toolSha256':p['toolSha256'],'publicationCommit':p['publicationCommit']})

def public_check(out,p):
 opener=urllib.request.build_opener(NoRedirect());matches=[]
 for file,h in NEW.items():
  url='https://duncanyen.github.io/kids-checkin/'+file+'?ranking_release='+p['publicationCommit']
  try:
   with opener.open(urllib.request.Request(url,headers={'Cache-Control':'no-cache'}),timeout=40) as r:data=r.read(2*1024*1024)
   matches.append(sha(data)==h)
  except (urllib.error.URLError,TimeoutError):matches.append(False)
 return all(matches)

def execute(args,out):
 p=bindings(out);cloud=Cloud()
 if args.postcheck:
  checks=[]
  for x in p['targets']:
   try:verify_function(cloud,x,out);checks.append({'region':x['region'],'function':x['function'],'verified':True})
   except (Stop,OSError,ValueError) as e:checks.append({'region':x['region'],'function':x['function'],'verified':False,'error':str(e) if isinstance(e,Stop) else type(e).__name__})
  rows=cloud.inventory();scope=protected(rows)==p['protected'] and set(rows)==(set(p['protected'])|{identity(*x) for x in TARGETS});hosting=cloud.hosting()==p['hosting']
  ready=indexes(out,p);published=remote_main(Path(p['repo']))==p['publicationCommit'];artifacts=published and public_check(out,p);count=sum(x['verified'] for x in checks)
  report={'status':'RELEASE_VERIFIED' if ready and artifacts and count==4 and scope and hosting else 'POSTCHECK_PENDING','indexesReady':ready,'functionsVerified':count,'functionChecks':checks,'protectedServicesUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicArtifactsVerified':artifacts,'newFeaturesClosed':True if count==4 else None,'featureActivation':False,'playerWrites':False,'noAutomaticRetry':True,'output':str(out)};save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return
 if time.time()>=1796572800:raise Stop('CONTEST_ALREADY_ENDED_NO_NEW_DEPLOYMENT')
 # Original authorization covers only one attempt per stage; never resubmit a timed-out update.
 lock=Path.home()/'.nexus-weekly-rankings-20261130-attempt.json'
 if lock.exists():raise Stop('RELEASE_ALREADY_ATTEMPTED_POSTCHECK_ONLY:'+str(out))
 pnow=cloud.inventory()
 if protected(pnow)!=p['protected'] or remote_main(Path(p['repo']))!=BASE or cloud.hosting()!=p['hosting']:raise Stop('PREDEPLOY_BASELINE_CHANGED')
 for x in p['targets']:
  if digest(canonical(pnow.get(identity(x['region'],x['function']),{})))!=x['metadataHash']:raise Stop('TARGET_METADATA_CHANGED_SINCE_PREPARE')
 reserve(lock,{'output':str(out),'publicationCommit':p['publicationCommit'],'candidate':CANDIDATE,'automaticRetry':False})
 print('開始已核准的兩個本期索引；保留其他索引',flush=True)
 if not indexes(out,p,True):raise Stop('INDEX_SUBMISSION_FAILED_POSTCHECK_ONLY')
 for _ in range(120):
  if indexes(out,p):break
  time.sleep(10)
 else:raise Stop('INDEXES_NOT_READY_POSTCHECK_ONLY')
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if digest(canonical(current))!=x['metadataHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH:'+prefix)
  source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes());reserve(out/(prefix+'-patch-attempt.json'),{'name':identity(region,name),'sourceOnly':True})
  print('更新既有Functions來源：'+prefix,flush=True)
  operation=cloud.request('https://cloudfunctions.googleapis.com/v2/'+identity(region,name)+'?updateMask=buildConfig.source',{'name':identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH')
  save(out/(prefix+'-operation.private.json'),operation);wait_operation(cloud,operation.get('name',''),out,prefix);verify_function(cloud,x,out)
 backend_postcheck(out,p,cloud)
 # No main push until every function source/config/IAM and both indexes have passed.
 if not indexes(out,p):raise Stop('INDEX_READY_GATE_CHANGED')
 repo=Path(p['repo']);commit=p['publicationCommit']
 if remote_main(repo)!=BASE:raise Stop('MAIN_CHANGED_BEFORE_PUBLICATION_NO_FORCE')
 if git(repo,'rev-parse',commit+'^')!=BASE or sorted(git(repo,'diff','--name-only',BASE,commit).splitlines())!=sorted(NEW):raise Stop('PLAYER_COMMIT_DIFF_CHANGED')
 for file,h in NEW.items():
  if sha(run(['git','-C',str(repo),'show',commit+':'+file]))!=h:raise Stop('PLAYER_COMMIT_CONTENT_CHANGED')
 reserve(out/'player-push-attempt.json',{'base':BASE,'commit':commit,'noForce':True})
 print('四個Functions後檢通過；推送兩檔玩家前端至main',flush=True);run(['git','-C',str(repo),'push',REMOTE,commit+':refs/heads/main'])
 save(out/'publication-sent.json',{'commit':commit,'mainPushVerified':remote_main(repo)==commit})
 for _ in range(60):
  if public_check(out,p):break
  time.sleep(10)
 else:raise Stop('PAGES_PROPAGATION_PENDING_POSTCHECK_ONLY')
 args.postcheck=True;execute(args,out)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path);p.add_argument('--node-prepared',type=Path,default=Path.home()/'nexus-single-farm-plan.pfBzTt/result');p.add_argument('--output',type=Path,required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute-approved',action='store_true');g.add_argument('--postcheck',action='store_true');a=p.parse_args()
 os.umask(0o077);out=a.output.expanduser().resolve()
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise Stop('PRODUCTION_RELEASE_REJECTS_EMULATOR_ENV')
 for parent in [out,*out.parents]:
  if (parent/'.git').exists():raise Stop('PRIVATE_EVIDENCE_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700);out.chmod(0o700)
 if a.prepare:
  if not a.repo:raise Stop('PREPARE_REQUIRES_EXISTING_REPO')
  prepare(a,out)
 else:execute(a,out)
if __name__=='__main__':
 try:main()
 except (Stop,OSError,subprocess.SubprocessError,zipfile.BadZipFile,ValueError) as e:
  print('停止；保留證據，只做postcheck，不自動重送：'+(str(e) if isinstance(e,Stop) else type(e).__name__),file=sys.stderr);raise SystemExit(1)
