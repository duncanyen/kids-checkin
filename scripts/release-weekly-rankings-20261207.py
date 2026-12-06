#!/usr/bin/env python3
"""December 7 weekly reset: two field indexes, four existing source-only Functions, then two player files; no player documents or control writes."""
import urllib.error
import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,zipfile
from pathlib import Path
COMMIT='079550acb122ea7e441e06239b42637cb0268e1c';PROJECT='homebasedb'
TARGETS=[(r,n) for r in ('asia-east1','asia-southeast1') for n in ('gameOpsFarmTransaction','gameOpsAnnouncements')]
PLAYER_BASE='3fa29131fcaf05360bc5a06af4f3bb1fb606cb10'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
SPEC={'schema': 1, 'playerBase': '3fa29131fcaf05360bc5a06af4f3bb1fb606cb10', 'targetFiles': {'gameOpsFarmTransaction': ['game/ranking-core.js'], 'gameOpsAnnouncements': ['game/ranking-core.js']}, 'patches': {'game/ranking-core.js': [{'before': "export const THEFT_RANKING_START = Date.parse('2026-11-30T06:00:00+08:00');", 'after': "export const THEFT_RANKING_START = Date.parse('2026-12-07T06:00:00+08:00');"}, {'before': "export const THEFT_RANKING_END = Date.parse('2026-12-07T00:00:00+08:00');", 'after': "export const THEFT_RANKING_END = Date.parse('2026-12-14T00:00:00+08:00');"}, {'before': "export const THEFT_RANKING_FIELD = 'stolenEggs20261130';", 'after': "export const THEFT_RANKING_FIELD = 'stolenEggs20261207';"}, {'before': "export const MONSTER_RANKING_FIELD = 'monsterKills20261130';", 'after': "export const MONSTER_RANKING_FIELD = 'monsterKills20261207';"}, {'before': "const period = '記錄期間：2026/11/30 06:00:00～2026/12/07 00:00:00（台灣時間）';", 'after': "const period = '記錄期間：2026/12/07 06:00:00～2026/12/14 00:00:00（台灣時間）';"}]}, 'playerFiles': {'js/farm/ranking-core.js': '0a13449bbdcd038f87d1bc144c2ed6726d1f75b1171f943ffb3c9525a4e84bfd', 'js/farm/client-release.js': '75e7d40bcc93c4cd58d34841b3c9f1d5c128e4916aed7bdeb6d8b588435c221a'}}
PLAYER_FILES=SPEC["playerFiles"]
class Stop(ValueError):pass
def sha(x):return hashlib.sha256(x).hexdigest()
def load(out,download=False):
 p=out/'metadata-helper.py'
 if download:
  with urllib.request.urlopen('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+HELPER_COMMIT+'/scripts/release-weekly-rankings-20261130.py',timeout=45) as r:data=r.read(1024*1024)
  if sha(data)!=HELPER_SHA:raise Stop('HELPER_DOWNLOAD_HASH_MISMATCH')
  p.write_bytes(data)
 if sha(p.read_bytes())!=HELPER_SHA:raise Stop('FIXED_HELPER_CHANGED')
 spec=importlib.util.spec_from_file_location('entry_metadata_helper',p);w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w);return w

def read_spec(out,download=False):return SPEC

def target(row,region,name,w):
 env=row.get('serviceConfig',{}).get('environmentVariables',{})
 if name in ['gameOpsFarmTransaction','gameOpsAdmin'] and env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED')!='true':raise Stop('EXISTING_MASTER_GATE_NOT_TRUE_STOP_FOR_REVIEW')
 if env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','false') not in ['true','false']:raise Stop('INVALID_EXISTING_MASTER_GATE')
 test=copy.deepcopy(row);test.setdefault('serviceConfig',{}).setdefault('environmentVariables',{})['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED']='false'
 w.closed(test,name,region);return row

def patch_archive(data,replacements,w,name):
 z,rows=w.zip_entries(data);files=SPEC['targetFiles'][name]
 with z:
  if not set(files)<={r.filename for r in rows}:raise Stop('SOURCE_MODULE_MISSING:'+name)
  changed={}
  for file in files:
   text=z.read(file).decode('utf-8')
   for chunk in replacements[file]:
    if not chunk['before'] or chunk['after'] in text or text.count(chunk['before'])!=1:raise Stop('UNREVIEWED_SOURCE_CONTEXT:'+name+':'+file)
    text=text.replace(chunk['before'],chunk['after'],1)
   changed[file]=text.encode()
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as dest:
   for row in rows:dest.writestr(copy.copy(row),changed.get(row.filename,z.read(row)))
 result=buf.getvalue();before=w.archive_map(data);after=w.archive_map(result)
 if set(before)!=set(after) or {p for p in before if before[p]!=after[p]}!=set(files):raise Stop('SOURCE_CHANGE_SCOPE_NOT_EXACT')
 return result,after

def project_policy(w):
 raw=json.loads(w.run(['gcloud','projects','get-iam-policy',PROJECT,'--format=json']))
 return w.digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in raw.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':raw.get('auditConfigs',[])})

def controls(cloud,w):
 # Five fixed control documents, zero player document reads. Never write Firestore.
 docs={}
 for name in ['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards']:
  cloud.refresh()
  req=urllib.request.Request('https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,
   headers={'Authorization':'Bearer '+cloud.token,'X-Goog-User-Project':PROJECT})
  with cloud.opener.open(req,timeout=45) as r:data=r.read(2*1024*1024)
  docs[name]=json.loads(data)
 k=docs['ops_game_config/combat'].get('fields',{}).get('weapons',{}).get('mapValue',{}).get('fields',{}).get('kingbow')
 if k:
  f=k.get('mapValue',{}).get('fields',{});expected={'attack':500,'criticalRate':5,'chainCriticalRate':10}
  if set(f)!=set(expected) or any(float(f[n].get('integerValue',f[n].get('doubleValue',-1)))!=v for n,v in expected.items()):raise Stop('EXISTING_KINGBOW_OVERRIDE_DIFFERS_FROM_APPROVED_STATS')
 return {'documents':docs,'projectIamHash':project_policy(w)}

def cloud_client(w):
 class RefreshingCloud(w.Cloud):
  def refresh(self):
   if not self.token or time.time()-self.at>30:
    self.token=w.run(['gcloud','auth','print-access-token','--quiet']).decode().strip();self.at=time.time()
  def request(self,*args,**kwargs):
   self.refresh();return super().request(*args,**kwargs)
 return RefreshingCloud()

def protected(rows,w):return {k:w.digest(w.canonical(v)) for k,v in rows.items() if k not in {w.identity(*x) for x in TARGETS}}
def main_ref(w):return w.run(['git','ls-remote','https://github.com/duncanyen/kids-checkin.git','refs/heads/main']).decode().strip().split()[0]

def prepare_player(repo,out,w):
 if not repo.is_dir():raise Stop('EXISTING_KIDS_CHECKIN_REPOSITORY_REQUIRED')
 w.git(repo,'rev-parse','--git-dir');w.git(repo,'fetch','--no-tags',REMOTE,PLAYER_BASE,COMMIT)
 env=os.environ.copy();env['GIT_INDEX_FILE']=str(out/'player.index')
 for kind in ['AUTHOR','COMMITTER']:
  for field,config,fallback in [('NAME','user.name','Nexus Release'),('EMAIL','user.email','noreply@users.noreply.github.com')]:
   r=subprocess.run(['git','-C',str(repo),'config','--get',config],capture_output=True,text=True);env.setdefault('GIT_'+kind+'_'+field,r.stdout.strip() or fallback)
 w.git(repo,'read-tree',PLAYER_BASE,env=env)
 for rel,h in PLAYER_FILES.items():
  data=w.run(['git','-C',str(repo),'show',COMMIT+':'+rel])
  if sha(data)!=h:raise Stop('FIXED_PLAYER_SOURCE_MISMATCH')
  dest=out/'player-files'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
  row=w.git(repo,'ls-tree',COMMIT,'--',rel);meta,name=row.split('\t');mode,kind,blob=meta.split()
  if kind!='blob' or name!=rel:raise Stop('PLAYER_FILE_IDENTITY_MISMATCH')
  w.git(repo,'update-index','--add','--cacheinfo',mode+','+blob+','+rel,env=env)
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish December 7 weekly theft and monster contests; fresh period counters\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/weekly-20261207-'+commit,commit)
 return commit

def validate_player(out,p,w):
 repo=Path(p['repo']);commit=p['publicationCommit']
 if w.git(repo,'rev-parse',commit+'^')!=PLAYER_BASE or sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PREPARED_PLAYER_COMMIT_CHANGED')
 for rel,h in PLAYER_FILES.items():
  if sha((out/'player-files'/rel).read_bytes())!=h or sha(w.run(['git','-C',str(repo),'show',commit+':'+rel]))!=h:raise Stop('PREPARED_PLAYER_ARTIFACT_CHANGED')

def publish_player(out,p,w):
 validate_player(out,p,w)
 if main_ref(w)!=PLAYER_BASE:raise Stop('MAIN_CHANGED_NO_PLAYER_PUSH')
 w.reserve(out/'player-push-attempt.json',{'publicationCommit':p['publicationCommit'],'automaticRetry':False})
 print('本期索引與四個Functions後檢通過；單次發布本期競賽前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 index_baseline={field:read_index(cloud,field) for field in FIELDS};player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-before.zip')).write_bytes(data);(out/(prefix+'-new.zip')).write_bytes(patched);w.save(out/(prefix+'-before.private.json'),row)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'indexes':index_baseline,'protected':protected(rows,w),'hosting':hosting,'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'WEEKLY_20261207_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':4,'indexes':FIELDS,'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'onlyChangedSourceFilesByFunction':SPEC['targetFiles'],'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2))

def bindings(out):
 read_spec(out);w=load(out);p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('candidate')!=COMMIT or p.get('main')!=PLAYER_BASE or not re.fullmatch('[a-f0-9]{40}',p.get('publicationCommit','')) or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or w.digest(p)!=(out/'plan.sha256').read_text().strip() or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 replacements=SPEC['patches']
 for x in p['targets']:
  prefix=x['region']+'-'+x['function'];old=(out/(prefix+'-before.zip')).read_bytes();new=(out/(prefix+'-new.zip')).read_bytes();before=json.loads((out/(prefix+'-before.private.json')).read_text());rebuilt,manifest=patch_archive(old,replacements,w,x['function'])
  if sha(old)!=x['beforeSha256'] or sha(new)!=x['newSha256'] or sha(rebuilt)!=x['newSha256'] or manifest!=x['manifest'] or w.digest(w.canonical(before))!=x['metadataHash']:raise Stop('PRIVATE_BASELINE_CHANGED')
 validate_player(out,p,w)
 return p,w

def verify(cloud,x,out,w):
 row=target(cloud.describe(x['region'],x['function']),x['region'],x['function'],w);prefix=x['region']+'-'+x['function'];before=json.loads((out/(prefix+'-before.private.json')).read_text())
 if w.stable_config(row)!=w.stable_config(before):raise Stop('EXISTING_ENV_SECRET_OR_SERVICE_SETTINGS_CHANGED:'+prefix)
 if w.policy(row)!=x['policyHash']:raise Stop('INVOKER_IAM_CHANGED:'+prefix)
 if w.archive_map(cloud.archive(row))!=x['manifest']:raise Stop('DEPLOYED_SOURCE_NOT_VERIFIED:'+prefix)
 w.save(out/(prefix+'-after.private.json'),row)

def backend_checks(out,p,w,cloud):
 checks=[]
 for x in p['targets']:
  try:verify(cloud,x,out,w);checks.append({'region':x['region'],'function':x['function'],'verified':True})
  except Exception as e:checks.append({'region':x['region'],'function':x['function'],'verified':False,'error':str(e) if isinstance(e,(Stop,w.Stop)) else type(e).__name__})
 rows=cloud.inventory();scope=protected(rows,w)==p['protected'] and set(rows)==(set(p['protected'])|{w.identity(*x) for x in TARGETS});hosting=cloud.hosting()==p['hosting'] and controls(cloud,w)==p['controls']
 return checks,scope,hosting

def public_check(w):
 opener=urllib.request.build_opener(w.NoRedirect());rows=[]
 for rel,h in PLAYER_FILES.items():
  try:
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?weekly_20261207='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,hosting=backend_checks(out,p,w,cloud);current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and indexes_ready(cloud) and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'WEEKLY_20261207_RELEASE_VERIFIED' if passed else 'WEEKLY_20261207_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'controlsProjectIamAndHostingUnchanged':hosting,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) else None,'playerDataWrites':False,'automaticRetry':False,'automaticRollback':False,'periodTaipei':'2026/12/07 06:00:00～2026/12/14 00:00:00','indexesReady':indexes_ready(cloud),'historicalScoresPreserved':True,'output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_WEEKLY_20261207_APPROVAL')!='APPROVE_TWO_WEEKLY_INDEXES_FOUR_FUNCTIONS_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-weekly-20261207-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 ensure_indexes(out,p,w,cloud)
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH')
  w.reserve(out/(prefix+'-attempt.json'),{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True);source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(out/(prefix+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or not indexes_ready(cloud) or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
 publish_player(out,p,w)
 for attempt in range(12):
  if all(x['matches'] for x in public_check(w)):break
  print('等待Pages公開檔案更新；只做唯讀核對，不重送部署…',flush=True);time.sleep(10)
 return postcheck(out,p,w,cloud)

FIELDS=['farm.stolenEggs20261207','farm.monsterKills20261207']
def index_request(cloud,field,body=None):
 cloud.refresh();url='https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/collectionGroups/users/fields/'+field+('?updateMask=indexConfig' if body else '')
 req=urllib.request.Request(url,data=None if body is None else json.dumps(body).encode(),method='GET' if body is None else 'PATCH',headers={'Authorization':'Bearer '+cloud.token,'X-Goog-User-Project':PROJECT,'Content-Type':'application/json'})
 try:
  with cloud.opener.open(req,timeout=45) as r:data=r.read(2*1024*1024+1)
 except urllib.error.HTTPError as e:raise Stop('INDEX_API_HTTP_'+str(e.code)+'_POSTCHECK_ONLY') from None
 if len(data)>2*1024*1024:raise Stop('INDEX_RESPONSE_TOO_LARGE')
 return json.loads(data)
def read_index(cloud,field):
 row=index_request(cloud,field);normalize_indexes(row,field);return row

def normalize_indexes(row,field):
 indexes=row.get('indexConfig',{}).get('indexes');result=[]
 if not isinstance(indexes,list):raise Stop('INDEX_CONFIG_MISSING_NO_PATCH')
 for index in indexes:
  fields=index.get('fields') or [index];entry=next((x for x in fields if x.get('fieldPath')==field),None) or (index if 'fields' not in index else None)
  if not entry or any(x.get('fieldPath') not in [None,field,'__name__'] for x in fields) or index.get('queryScope') not in ['COLLECTION','COLLECTION_GROUP']:raise Stop('UNKNOWN_EXISTING_INDEX_NO_PATCH')
  if entry.get('order') in ['ASCENDING','DESCENDING'] and not entry.get('arrayConfig'):definition={'order':entry['order']}
  elif entry.get('arrayConfig')=='CONTAINS' and not entry.get('order'):definition={'arrayConfig':'CONTAINS'}
  else:raise Stop('UNKNOWN_EXISTING_INDEX_MODE_NO_PATCH')
  result.append({'queryScope':index['queryScope'],'fields':[{'fieldPath':field,**definition}],'state':index.get('state')})
 return result

def ready(row,field):
 return any(x['queryScope']=='COLLECTION_GROUP' and x['fields'][0].get('order')=='DESCENDING' and x['state']=='READY' for x in normalize_indexes(row,field))
def indexes_ready(cloud):
 try:return all(ready(read_index(cloud,f),f) for f in FIELDS)
 except Exception:return False

def index_definitions(row,field):return [{k:v for k,v in x.items() if k!='state'} for x in normalize_indexes(row,field)]
def ensure_indexes(out,p,w,cloud):
 for field in FIELDS:
  row=read_index(cloud,field)
  if index_definitions(row,field)!=index_definitions(p['indexes'][field],field):raise Stop('INDEX_CONFIG_CHANGED_NO_PATCH')
  normalized=normalize_indexes(row,field);existing=next((x for x in normalized if x['queryScope']=='COLLECTION_GROUP' and x['fields'][0].get('order')=='DESCENDING'),None)
  if existing:
   if existing['state'] not in ['CREATING','READY']:raise Stop('EXISTING_WEEKLY_INDEX_NOT_HEALTHY')
  else:
   indexes=index_definitions(row,field)+[{'queryScope':'COLLECTION_GROUP','fields':[{'fieldPath':field,'order':'DESCENDING'}]}]
   w.reserve(out/(field+'-index-attempt.json'),{'field':field,'automaticRetry':False})
   op=index_request(cloud,field,{'name':'projects/'+PROJECT+'/databases/(default)/collectionGroups/users/fields/'+field,'indexConfig':{'indexes':indexes}})
   w.save(out/(field+'-index-operation.private.json'),op)
   if op.get('error'):raise Stop('INDEX_OPERATION_FAILED_POSTCHECK_ONLY')
   print(field+' 本期索引已提交；保留其他索引',flush=True)
 for attempt in range(180):
  state={field:read_index(cloud,field) for field in FIELDS};w.save(out/'indexes-latest.private.json',state)
  for field,row in state.items():
   if any(x['queryScope']=='COLLECTION_GROUP' and x['fields'][0].get('order')=='DESCENDING' and x['state'] not in ['CREATING','READY'] for x in normalize_indexes(row,field)):raise Stop('INDEX_BUILD_FAILED_NO_FUNCTIONS_DEPLOYMENT')
  if all(ready(row,field) for field,row in state.items()):print('兩個本期索引 READY',flush=True);return
  print('等待本期索引 READY；只做唯讀檢查，不重送建立…',flush=True);time.sleep(10)
 raise Stop('INDEXES_PENDING_NO_FUNCTIONS_DEPLOYMENT_POSTCHECK_ONLY')

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);p.add_argument('--repo',type=Path,default=Path.home()/'kids-checkin');g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute-approved',action='store_true');g.add_argument('--postcheck',action='store_true');a=p.parse_args();os.umask(0o077)
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise Stop('FORMAL_FUNCTION_TOOL_REJECTS_EMULATOR_ENV')
 out=a.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if a.prepare:prepare(out,a.repo)
 else:
  if not execute(out,a.postcheck):raise SystemExit(2)
if __name__=='__main__':
 try:main()
 except Exception as e:raise SystemExit('停止；保留證據，只執行postcheck，不重送／不自動回復：'+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
