#!/usr/bin/env python3
"""Eclipse raven repair: source-only four functions, then twelve player files. Preserve old snapshots and existing feature gates."""
import argparse,sys,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,urllib.error,zipfile
from pathlib import Path
COMMIT='2ba8c1acaae23244f57a635a7770a273937f4cb5';PROJECT='homebasedb'
PLAYER_COMMIT='615441d83b1281d5a7a759ff4f04d573c23e8110'
TARGETS=[(r,n) for r in ('asia-east1','asia-southeast1') for n in ('gameOpsFarmTransaction','gameOpsAdmin')]
PLAYER_BASE='ec19d244f0a64a0ad4d4113f16046d3497c54786'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={'assets/farm/cache-manifest.json': '00a8281a629e056eb10210a6d12befb03bfbfd2cf81068c083664abbec169392', 'assets/farm/raven/v2/raven-sheet.png': '61034ab61f5e9e4fe7413bb82121430a7cf255d6df52e2024fa88755357688e5', 'assets/farm/raven/v2/raven-sheet.json': '61e8998156dd88602f33196a3717161ae153016386375ab78241ac625da51fb3', 'js/farm/art-cache-revision.js': '9204ff68a1864164096989c35fa5f2fc88bcca5cc924a12510b4df1061f6a12c', 'js/farm/asset-manifest.js': '206093fc4657e6b8ebbc52ac75683c2c67c0aea770ea28928bba390ceae2a999', 'js/farm/battle-reward.js': '5516a96860e9b4213b0cb0ae9962f6ade91ddee5d8820eb3b93b3ca077a31acf', 'js/farm/chest-ui.js': '43e5df5b59af1a927e95a2477578c961a204faf4c7a36dd77a9d8f15661d5ddf', 'js/farm/client-release.js': '84cd2411dc9728c7b6778882f45ff319cdc6fa315fee5069c01bfc0305724e39', 'js/farm/raven-core.js': '359716c2ad1eb2e3c485e3326765ed50370f9e3706ecdb7f1d0cde9dc44e7424', 'js/farm/raven.js': 'f33411d6b6d3f5370d18f73c510727435fc13e93df33365d98c7d66acd118bcd', 'js/farm/verified-combat.js': '2f585610abebec47a6c95deb4dd15e16851d6a7b7c9663dc1cf1c5b6f87a721b', 'js/farm/verified-input-client.js': '3da9f3a41892e5819ffed28fddfd1e8b74d8b20c2f61ca9e41ab1e195ba6695b'}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
FILES={'farm-combat.cjs': ('game-admin/functions/farm-combat.cjs', '872b5aa0826aeb3f05e527cd3567273a7dab86678564af7bbdb686786d6f9e03', 'c465b7fdfb2b609e4cb79306ed8823737137f1b7eac497e6bad3b6162532a65d'), 'chests.cjs': ('game-admin/functions/chests.cjs', 'f457f9b7074fc78c6de926f720bba1ebcb78ebf3240015c9edff66c81f0db435', 'b096d72395d3b0a1e744445e102a4049d0f9741f9e0f0139ac967fed64843348'), 'encounters.cjs': ('game-admin/functions/encounters.cjs', '2084219b1550a179b832938aeef3cd7bf881600a24d849fa899e99cb06333449', '984e64812f542865665feddf16ae0702282a5e691b5338823770dd6a348dbc9f'), 'game/raven-core.js': ('js/farm/raven-core.js', '5571396001af980aaa5926479a3d3033426c995584d613922991cbda45bfafc2', '359716c2ad1eb2e3c485e3326765ed50370f9e3706ecdb7f1d0cde9dc44e7424'), 'game/verified-combat.js': ('js/farm/verified-combat.js', '391cf64136362e05a582268234573cacf6dbb142f006e27c4a8b7e36792903c5', '2f585610abebec47a6c95deb4dd15e16851d6a7b7c9663dc1cf1c5b6f87a721b')}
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

def target(row,region,name,w):
 env=row.get('serviceConfig',{}).get('environmentVariables',{})
 if env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED')!='true':raise Stop('EXISTING_MASTER_GATE_NOT_TRUE_STOP_FOR_REVIEW')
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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Farm: repair eclipse raven art, bow recovery and partial body hits\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/raven-king-'+commit,commit)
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
 print('四個Functions後檢通過；單次發布蝕月烏鴉名稱／拉弓／圖集／非核心傷害十二檔前端',flush=True)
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
 cloud=w.Cloud();rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);targets=[];settings=release_settings(w);w.save(out/'release-settings-before.private.json',settings)
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-before.zip')).write_bytes(data);(out/(prefix+'-new.zip')).write_bytes(patched);w.save(out/(prefix+'-before.private.json'),row)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'releaseSettingsHash':w.digest(settings),'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'main':main,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 bindings(out) # Recheck saved bytes and player publication before reporting readiness.
 w.save(out/'summary.json',{'status':'ECLIPSE_RAVEN_REPAIR_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':4,'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'onlyChangedSourceFiles':list(FILES),'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2))

def bindings(out):
 w=load(out);p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('candidate')!=COMMIT or p.get('main')!=PLAYER_BASE or not re.fullmatch('[a-f0-9]{40}',p.get('publicationCommit','')) or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or w.digest(p)!=(out/'plan.sha256').read_text().strip() or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 replacements={k:(out/'replacement'/k).read_bytes() for k in FILES}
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
 rows=cloud.inventory();scope=w.digest(release_settings(w))==p['releaseSettingsHash'] and protected(rows,w)==p['protected'] and set(rows)==(set(p['protected'])|{w.identity(*x) for x in TARGETS});hosting=cloud.hosting()==p['hosting']
 return checks,scope,hosting

def public_check(w):
 opener=urllib.request.build_opener(w.NoRedirect());rows=[]
 for rel,h in PLAYER_FILES.items():
  try:
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?raven_release='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,hosting=backend_checks(out,p,w,cloud);current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'ECLIPSE_RAVEN_REPAIR_RELEASE_VERIFIED' if passed else 'RAVEN_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) and scope else None,'playerDataWrites':False,'automaticRetry':False,'automaticRollback':False,'bossHealth':50000,'battleDurationSeconds':120,'coreAttackableImmediately':True,'monsterName':'蝕月烏鴉','peripheralDamage':'floor(actual arrow damage / 3), minimum 1','encounterAndRewardSettingsPreserved':scope,'output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=w.Cloud()
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_ECLIPSE_RAVEN_REPAIR_APPROVAL')!='APPROVE_ECLIPSE_RAVEN_REPAIR_FOUR_FUNCTIONS_THEN_TWELVE_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 rows=cloud.inventory()
 if w.digest(release_settings(w))!=p['releaseSettingsHash']:raise Stop('CONFIG_OR_REFINEMENT_RELEASE_CHANGED_NO_DEPLOY')
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-eclipse-raven-repair-2ba8c1a-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH')
  w.reserve(out/(prefix+'-attempt.json'),{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True);source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(out/(prefix+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
 publish_player(out,p,w)
 for attempt in range(12):
  if all(x['matches'] for x in public_check(w)):break
  print('等待Pages公開檔案更新；只做唯讀核對，不重送部署…',flush=True);time.sleep(10)
 return postcheck(out,p,w,cloud)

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
 except Exception as e:
  prefix='準備未完成；未送出部署或main推送。保留目錄，修正後使用新目錄準備：' if '--prepare' in sys.argv else '停止；保留證據，只執行postcheck，不重送／不自動回復：'
  raise SystemExit(prefix+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
