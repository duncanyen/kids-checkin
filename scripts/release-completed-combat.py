#!/usr/bin/env python3
"""Approved local combat completion: two existing Functions, then five player files. No data migration or feature admission changes."""
import argparse,sys,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,urllib.error,zipfile
from pathlib import Path
COMMIT='c29637920c477101c5e4b143505e4608c6780b00';PROJECT='homebasedb'
PLAYER_COMMIT='c29637920c477101c5e4b143505e4608c6780b00'
TARGETS=[(r,'gameOpsFarmTransaction') for r in ('asia-east1','asia-southeast1')]
PLAYER_BASE='f83e97168151b6d567ce06528569bbb4f613f6c5'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={'js/farm/backend-client.js': 'b7382e0f8d5e9a65a9613cd069c2d417f2b0dc2f8fd1db9b0ff770de89e3fb63', 'js/farm/battle-page-client.js': '067f69ef7ba6a9c479e075a86181c5dcdce890985e51a25169063631e7789f8e', 'js/farm/completed-combat-client.js': 'b69426fba0d67ad3fd46b63fe081dfb50095738fb71660446a345d685f5ad283', 'js/farm/verified-combat.js': 'c7b5c2e908d84a34800ede4766616f748058917cdeac9b038feaf37439c309d8', 'js/farm/client-release.js': '509536a6cafade006d8b6a1e109784fabec9bcfc2c77d39b08d0c86fff1fdd62'}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
FILES={'farm-combat.cjs': ('game-admin/functions/farm-combat.cjs', 'c465b7fdfb2b609e4cb79306ed8823737137f1b7eac497e6bad3b6162532a65d', '5743a8f7880eecedeadca64aab18bacf5d56f6b1bbd14990d59decfea0f4cb55'), 'farm-transactions.cjs': ('game-admin/functions/farm-transactions.cjs', 'c913e4a0205228c6d2e93b449bab2f9b96fb89c739fde0d020bba1248f1b9d95', '5502e79c305b99c377bfb46b0936cd614eb64f79f4b26bf70d68822dbca9e904'), 'game/verified-combat.js': ('js/farm/verified-combat.js', '2f585610abebec47a6c95deb4dd15e16851d6a7b7c9663dc1cf1c5b6f87a721b', 'c7b5c2e908d84a34800ede4766616f748058917cdeac9b038feaf37439c309d8')}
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

def fresh_cloud(w):
 class FreshCloud(w.Cloud):
  def request(self,*args,**kwargs):
   # Refresh before each RPC. On 401/unknown PATCH result we still stop, never replay.
   self.token=None
   return super().request(*args,**kwargs)
 return FreshCloud()

def prepare_rollback(out,p,w):
 repo=Path(p['repo']);env={**os.environ,'GIT_INDEX_FILE':str(out/'rollback.index'),'GIT_AUTHOR_NAME':'Nexus Combat Release','GIT_AUTHOR_EMAIL':'nexus-release@localhost','GIT_COMMITTER_NAME':'Nexus Combat Release','GIT_COMMITTER_EMAIL':'nexus-release@localhost'}
 w.git(repo,'read-tree',p['publicationCommit'],env=env);hashes={}
 for rel in ['js/farm/battle-page-client.js','js/farm/client-release.js']:
  data=(out/'player-files'/rel).read_text()
  if rel.endswith('battle-page-client.js'):
   old='battlePageId: id,completionProtocol:1,'
   if data.count(old)!=1:raise Stop('ROLLBACK_NEGOTIATION_POINT_NOT_EXACT')
   data=data.replace(old,'battlePageId: id,completionProtocol:0,')
  else:data=data.replace('20261204-combat-completion-v1','20261204-combat-completion-paused-v1')
  encoded=data.encode();hashes[rel]=sha(encoded);blob=w.git(repo,'hash-object','-w','--stdin',data=encoded);w.git(repo,'update-index','--add','--cacheinfo','100644,'+blob+','+rel,env=env)
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',p['publicationCommit'],env=env,data=b'Farm: pause new completion sessions while preserving existing settlement recovery\n')
 p['rollbackCommit']=commit;p['rollbackFileHashes']=hashes
 w.git(repo,'update-ref','refs/nexus-prepared/combat-completion-rollback-'+commit,commit)
 w.save(out/'rollback-proposal.json',{'commit':commit,'parent':p['publicationCommit'],'files':hashes,'commandAfterSeparateDecision':['git','-C',str(repo),'push',REMOTE,commit+':refs/heads/main'],'automaticRollback':False,'backendMustRemainCompatible':True})

def validate_rollback(out,p,w):
 repo=Path(p['repo']);commit=p.get('rollbackCommit','')
 if not re.fullmatch('[a-f0-9]{40}',commit) or w.git(repo,'rev-parse',commit+'^')!=p['publicationCommit'] or sorted(w.git(repo,'diff','--name-only',p['publicationCommit'],commit).splitlines())!=sorted(p['rollbackFileHashes']):raise Stop('ROLLBACK_COMMIT_CHANGED')
 for rel,h in p['rollbackFileHashes'].items():
  if sha(w.run(['git','-C',str(repo),'show',commit+':'+rel]))!=h:raise Stop('ROLLBACK_SOURCE_CHANGED')

def target(row,region,name,w):
 env=row.get('serviceConfig',{}).get('environmentVariables',{})
 if env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','false') not in ['true','false']:raise Stop('EXISTING_MASTER_GATE_NOT_RECOGNIZED')
 test=copy.deepcopy(row);test['serviceConfig']['environmentVariables']['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED']='false';w.closed(test,name,region);return row

ADMIN_FILES={'chests.cjs','encounters.cjs'}
def patch_archive(data,replacements,w,function):
 allowed=set(FILES) if function=='gameOpsFarmTransaction' else ADMIN_FILES
 z,rows=w.zip_entries(data)
 with z:
  names={r.filename for r in rows}
  for name in allowed:
   _,old,new=FILES[name]
   if old is None:
    if name in names:raise Stop('NEW_MODULE_ALREADY_EXISTS:'+name)
   elif name not in names or sha(z.read(name))!=old:raise Stop('CURRENT_SOURCE_BASE_NOT_REVIEWED:'+function+':'+name)
   if sha(replacements[name])!=new:raise Stop('REPLACEMENT_SOURCE_HASH_MISMATCH:'+name)
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as dest:
   for row in rows:dest.writestr(copy.copy(row),replacements[row.filename] if row.filename in allowed else z.read(row))
   for name in sorted(allowed-names):
    # ZipFile.writestr(str, ...) embeds wall-clock time. Rebuilds must be byte-identical.
    info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16;info.compress_type=zipfile.ZIP_STORED
    dest.writestr(info,replacements[name])
 result=buf.getvalue();before=w.archive_map(data);after=w.archive_map(result)
 if set(before)-set(after) or set(after)-set(before)!={name for name in allowed if FILES[name][1] is None} or {name for name in before if before[name]!=after[name]}!={name for name in allowed if FILES[name][1] is not None}:raise Stop('SOURCE_CHANGE_SCOPE_NOT_EXACT')
 return result,after

# Metadata/config only: no player asset reads and no configuration writes.
def release_settings(w):
 token=w.run(['gcloud','auth','print-access-token','--quiet']).decode().strip()
 if not token:raise Stop('EXISTING_LOGIN_REQUIRED')
 opener=urllib.request.build_opener(w.NoRedirect());result={}
 for name in ['ops_game_config/encounters','ops_game_config/chests','ops_game_config/combat','ops_refinement_release/current']:
  req=urllib.request.Request('https://firestore.googleapis.com/v1/projects/homebasedb/databases/(default)/documents/'+name,headers={'Authorization':'Bearer '+token,'X-Goog-User-Project':PROJECT},method='GET')
  try:
   with opener.open(req,timeout=45) as r:data=json.load(r)
  except urllib.error.HTTPError as error:
   if error.code==404:result[name]={'exists':False};continue
   raise Stop('CONFIG_READ_HTTP_'+str(error.code)) from None
  result[name]={'fields':data.get('fields',{}),'updateTime':data.get('updateTime')}
 # This update never changes encounter/chest documents. Bind their exact current
 # fields and updateTime rather than requiring first-launch defaults.
 return result

def protected(rows,w):return {k:w.digest(w.canonical(v)) for k,v in rows.items() if k not in {w.identity(*x) for x in TARGETS}}
def main_ref(w):return w.run(['git','ls-remote','https://github.com/duncanyen/kids-checkin.git','refs/heads/main']).decode().strip().split()[0]

def prepare_player(repo,out,w):
 if not repo.is_dir():raise Stop('EXISTING_KIDS_CHECKIN_REPOSITORY_REQUIRED')
 w.git(repo,'rev-parse','--git-dir');w.git(repo,'fetch','--no-tags',REMOTE,PLAYER_BASE,COMMIT,PLAYER_COMMIT)
 env=os.environ.copy();env['GIT_INDEX_FILE']=str(out/'player.index')
 for kind in ['AUTHOR','COMMITTER']:
  for field,config,fallback in [('NAME','user.name','Nexus Release'),('EMAIL','user.email','noreply@users.noreply.github.com')]:
   r=subprocess.run(['git','-C',str(repo),'config','--get',config],capture_output=True,text=True);env.setdefault('GIT_'+kind+'_'+field,r.stdout.strip() or fallback)
 w.git(repo,'read-tree',PLAYER_BASE,env=env)
 for rel,h in PLAYER_FILES.items():
  data=w.run(['git','-C',str(repo),'show',PLAYER_COMMIT+':'+rel])
  if sha(data)!=h:raise Stop('FIXED_PLAYER_SOURCE_MISMATCH')
  dest=out/'player-files'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
  row=w.git(repo,'ls-tree',PLAYER_COMMIT,'--',rel);meta,name=row.split('\t');mode,kind,blob=meta.split()
  if kind!='blob' or name!=rel:raise Stop('PLAYER_FILE_IDENTITY_MISMATCH')
  w.git(repo,'update-index','--add','--cacheinfo',mode+','+blob+','+rel,env=env)
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Farm: simulate combat locally and validate once at settlement\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/combat-completion-'+commit,commit)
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
 print('兩區FarmTransaction後檢通過；單次發布本機戰鬥／結束驗算五檔玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 w=load(out,True)
 if main_ref(w)!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 replacements={}
 opener=urllib.request.build_opener(w.NoRedirect())
 for name,(source,_,h) in FILES.items():
  with opener.open('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+COMMIT+'/'+source,timeout=45) as r:data=r.read(2*1024*1024)
  if sha(data)!=h:raise Stop('FIXED_REPLACEMENT_DOWNLOAD_MISMATCH')
  p=out/'replacement'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);replacements[name]=data
 cloud=fresh_cloud(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);targets=[];settings=release_settings(w);w.save(out/'release-settings-before.private.json',settings)
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-before.zip')).write_bytes(data);(out/(prefix+'-new.zip')).write_bytes(patched);w.save(out/(prefix+'-before.private.json'),row)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'releaseSettingsHash':w.digest(settings),'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'main':main,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 prepare_rollback(out,plan,w);w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 bindings(out) # Recheck saved bytes and player publication before reporting readiness.
 w.save(out/'summary.json',{'status':'COMBAT_COMPLETION_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':2,'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'onlyChangedSourceFiles':list(FILES),'rollbackCommit':plan['rollbackCommit'],'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2))

def bindings(out):
 w=load(out);p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('candidate')!=COMMIT or p.get('main')!=PLAYER_BASE or not re.fullmatch('[a-f0-9]{40}',p.get('publicationCommit','')) or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or w.digest(p)!=(out/'plan.sha256').read_text().strip() or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 replacements={k:(out/'replacement'/k).read_bytes() for k in FILES}
 for x in p['targets']:
  prefix=x['region']+'-'+x['function'];old=(out/(prefix+'-before.zip')).read_bytes();new=(out/(prefix+'-new.zip')).read_bytes();before=json.loads((out/(prefix+'-before.private.json')).read_text());rebuilt,manifest=patch_archive(old,replacements,w,x['function'])
  if sha(old)!=x['beforeSha256'] or sha(new)!=x['newSha256'] or sha(rebuilt)!=x['newSha256'] or manifest!=x['manifest'] or w.digest(w.canonical(before))!=x['metadataHash']:raise Stop('PRIVATE_BASELINE_CHANGED')
 validate_player(out,p,w);validate_rollback(out,p,w)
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
 rows=cloud.inventory();scope=w.digest(release_settings(w))==p['releaseSettingsHash'] and protected(rows,w)==p['protected'] and set(rows)==(set(p['protected'])|{w.identity(*x) for x in TARGETS});hosting=cloud.hosting()==p['hosting']
 return checks,scope,hosting

def public_check(w):
 opener=urllib.request.build_opener(w.NoRedirect());rows=[]
 for rel,h in PLAYER_FILES.items():
  try:
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?combat_completion_release='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,hosting=backend_checks(out,p,w,cloud);current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'COMBAT_COMPLETION_RELEASE_VERIFIED' if passed else 'COMPLETION_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) and scope else None,'playerDataWrites':False,'automaticRetry':False,'automaticRollback':False,'completionProtocol':1,'rollbackCommit':p.get('rollbackCommit'),'clientDesignNoLiveAttackUpload':True,'manualBrowserAcceptance':'PENDING','encounterAndRewardSettingsPreserved':scope,'output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,postcheck_only=False,continue_unsubmitted=False):
 p,w=bindings(out);cloud=fresh_cloud(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_COMBAT_COMPLETION_APPROVAL')!='APPROVE_TWO_FARM_FUNCTIONS_THEN_PLAYER_COMPLETION':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 rows=cloud.inventory()
 if w.digest(release_settings(w))!=p['releaseSettingsHash']:raise Stop('CONFIG_OR_REFINEMENT_RELEASE_CHANGED_NO_DEPLOY')
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting']:raise Stop('PROTECTED_BASELINE_CHANGED')
 current_main=main_ref(w)
 if current_main==p['publicationCommit']:return postcheck(out,p,w,cloud)
 if current_main!=p['main']:raise Stop('MAIN_CHANGED_NO_PUSH')
 marker=Path.home()/'.nexus-combat-completion-v1-attempt.json'
 if marker.exists():
  original=json.loads(marker.read_text())
  if original.get('output')!=str(out) or original.get('planHash')!=w.digest(p):raise Stop('ANOTHER_PLAN_ALREADY_ATTEMPTED_POSTCHECK_REQUIRED')
  if not continue_unsubmitted:raise Stop('ATTEMPT_EXISTS_USE_POSTCHECK_OR_CONTINUE_UNSUBMITTED')
 else:
  if continue_unsubmitted:raise Stop('NO_ORIGINAL_ATTEMPT_TO_CONTINUE')
  # Validate BOTH targets before reserving/submitting any mutation.
  for x in p['targets']:
   row=rows.get(w.identity(x['region'],x['function']),{});target(row,x['region'],x['function'],w)
   if w.digest(w.canonical(row))!=x['metadataHash'] or w.policy(row)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
  w.reserve(marker,{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;attempt=out/(prefix+'-attempt.json');operation=out/(prefix+'-operation.private.json')
  if attempt.exists():
   if operation.exists():
    op=json.loads(operation.read_text());w.wait_operation(cloud,op.get('name',''),out,prefix)
   # No operation response can mean a lost accepted PATCH. Verify only; NEVER resend it.
   verify(cloud,x,out,w);continue
  row=cloud.describe(region,name);target(row,region,name,w)
  if w.digest(w.canonical(row))!=x['metadataHash'] or w.policy(row)!=x['policyHash']:raise Stop('UNSUBMITTED_TARGET_BASELINE_CHANGED')
  source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  w.reserve(attempt,{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True)
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(operation,op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
 if (out/'player-push-attempt.json').exists():raise Stop('PLAYER_PUSH_ALREADY_ATTEMPTED_POSTCHECK_ONLY')
 publish_player(out,p,w)
 for attempt in range(12):
  if all(x['matches'] for x in public_check(w)):break
  print('等待Pages公開檔案更新；只做唯讀核對，不重送部署…',flush=True);time.sleep(10)
 return postcheck(out,p,w,cloud)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);p.add_argument('--repo',type=Path,default=Path.home()/'kids-checkin');g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute-approved',action='store_true');g.add_argument('--postcheck',action='store_true');g.add_argument('--continue-unsubmitted',action='store_true');a=p.parse_args();os.umask(0o077)
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise Stop('FORMAL_FUNCTION_TOOL_REJECTS_EMULATOR_ENV')
 out=a.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if a.prepare:prepare(out,a.repo)
 else:
  if not execute(out,a.postcheck,a.continue_unsubmitted):raise SystemExit(2)
if __name__=='__main__':
 try:main()
 except Exception as e:
  prefix='準備未完成；未送出部署或main推送。保留目錄，修正後使用新目錄準備：' if '--prepare' in sys.argv else '停止；保留證據。未知結果先postcheck；不重送已嘗試目標、不自動回復：'
  raise SystemExit(prefix+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
