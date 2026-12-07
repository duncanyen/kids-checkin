#!/usr/bin/env python3
"""Tokyo Tower scene: four source-only FarmTransaction/Admin functions, then verified player files. No player data writes or gate changes."""
import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,zipfile
from pathlib import Path
COMMIT='cca17877f09dfcbbd0407950b0ddedca9786cd42';PROJECT='homebasedb'
TARGETS=[(r,n) for r in ('asia-east1','asia-southeast1') for n in ('gameOpsFarmTransaction','gameOpsAdmin')]
PLAYER_BASE='b56622548a3c9f77ba11bdcd9a6f04a3620b4577'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={'assets/farm/cache-manifest.json': '8f25b447e76f58cea7d47933512287fa95830f162b22a3f94482a4570c06e8dc', 'assets/farm/scenes/tokyo-day-v1-landscape.webp': '38f7e5f79f46c57876d317143338e49d262cb9be7bd2d6bbbbba08e425396b02', 'assets/farm/scenes/tokyo-day-v1-portrait.webp': '477af5864f314309b647d99072c2a71b38a45701439320f09d1113a03f4f99e4', 'assets/farm/scenes/tokyo-night-v1-landscape.webp': '8e56477ca42a9dd3d22bd484d5831338b098643b6afbd88d69cddf48204d0c18', 'assets/farm/scenes/tokyo-night-v1-portrait.webp': 'd1bc45a59f54f6f16a1c41a159ca5ad159243271f62f5a225fdd051452245187', 'assets/farm/scenes/tokyo-v1-thumb.webp': '4c9d0abbf8c158c254934d1040b6dcbf7219a3a76c7d434fcc6b33f1195e25c9', 'js/farm/art-cache-revision.js': '8f6369a31b22c9b23545a5b864aaa618e5ce0af11b6b4f9aaa290c6055ef7cf9', 'js/farm/asset-manifest.js': 'a6b90802ad2a91ae54766ca755b45a54f06e9f281dbb6a2cc416fcd379e0940a', 'js/farm/client-release.js': '06388164541d97182fbf8f9b60bd4da8dbaf38cc66a2339e6096d89b62333032', 'js/farm/farm-presentation.js': '85d9cd027f462624288eeae29ebb88812fcd0a60ac1ea1044f658d4d03fdac08', 'js/farm/farm-scene-ui.js': '65aeec0cae5f061b1963d3b17062f26f117e58efadccf4a3da61ea5834fc6c2a', 'js/farm/farm-scenes-core.js': '57a4f60fa87fe40a4a464ecab5ceda581f4b07416b10c02a8eb33d1f44ad7ac4', 'js/farm/scenery.js': '81549c594edb4dac2e6028aedfc546acf8766ddfbd73575204fe370a53999e6f'}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
FILES={'game/farm-scenes-core.js': ('js/farm/farm-scenes-core.js', '19e7b9133ba4a5935bb4a59b79dcaecc0dc5f5edc85b9663c06204fa330f79c9', '57a4f60fa87fe40a4a464ecab5ceda581f4b07416b10c02a8eb33d1f44ad7ac4')}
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

def patch_archive(data,replacements,w):
 z,rows=w.zip_entries(data)
 with z:
  names={r.filename for r in rows}
  if not set(FILES)<=names:raise Stop('EXACT_CATALOG_SOURCE_PATH_REQUIRED')
  for name,(_,old,new) in FILES.items():
   if sha(z.read(name))!=old:raise Stop('CURRENT_SOURCE_BASE_NOT_REVIEWED:'+name)
   if sha(replacements[name])!=new:raise Stop('REPLACEMENT_SOURCE_HASH_MISMATCH:'+name)
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as dest:
   for row in rows:dest.writestr(copy.copy(row),replacements.get(row.filename,z.read(row)))
 result=buf.getvalue();before=w.archive_map(data);after=w.archive_map(result)
 if set(before)!=set(after) or {p for p in before if before[p]!=after[p]}!=set(FILES):raise Stop('SOURCE_CHANGE_SCOPE_NOT_EXACT')
 return result,after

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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Shop: Tokyo Tower scene at 500000 coins, Taipei 06:00 day / 18:00 night\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/tokyo-scene-'+commit,commit)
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
 print('四個Functions來源／參數／權限後檢通過；單次發布東京鐵塔日夜場景玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 w=load(out,True);replacements={}
 opener=urllib.request.build_opener(w.NoRedirect())
 for name,(source,_,h) in FILES.items():
  with opener.open('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+COMMIT+'/'+source,timeout=45) as r:data=r.read(2*1024*1024)
  if sha(data)!=h:raise Stop('FIXED_REPLACEMENT_DOWNLOAD_MISMATCH')
  p=out/'replacement'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);replacements[name]=data
 cloud=w.Cloud();rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);patched,manifest=patch_archive(data,replacements,w);(out/(prefix+'-before.zip')).write_bytes(data);(out/(prefix+'-new.zip')).write_bytes(patched);w.save(out/(prefix+'-before.private.json'),row)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'main':main,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'TOKYO_RELEASE_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':4,'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'onlyChangedSourceFiles':list(FILES),'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2))

def bindings(out):
 w=load(out);p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('candidate')!=COMMIT or p.get('main')!=PLAYER_BASE or not re.fullmatch('[a-f0-9]{40}',p.get('publicationCommit','')) or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or w.digest(p)!=(out/'plan.sha256').read_text().strip() or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 replacements={k:(out/'replacement'/k).read_bytes() for k in FILES}
 for x in p['targets']:
  prefix=x['region']+'-'+x['function'];old=(out/(prefix+'-before.zip')).read_bytes();new=(out/(prefix+'-new.zip')).read_bytes();before=json.loads((out/(prefix+'-before.private.json')).read_text());rebuilt,manifest=patch_archive(old,replacements,w)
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
 rows=cloud.inventory();scope=protected(rows,w)==p['protected'] and set(rows)==(set(p['protected'])|{w.identity(*x) for x in TARGETS});hosting=cloud.hosting()==p['hosting']
 return checks,scope,hosting

def public_check(w):
 opener=urllib.request.build_opener(w.NoRedirect());rows=[]
 for rel,h in PLAYER_FILES.items():
  try:
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?tokyo_release='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,hosting=backend_checks(out,p,w,cloud);current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'TOKYO_RELEASE_VERIFIED' if passed else 'TOKYO_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) else None,'playerDataWrites':False,'automaticRetry':False,'automaticRollback':False,'buyPrice':500000,'timeZone':'Asia/Taipei','dayStartsAt':'06:00','nightStartsAt':'18:00','output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=w.Cloud()
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_TOKYO_RELEASE_APPROVAL')!='APPROVE_TOKYO_FOUR_FUNCTIONS_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-tokyo-scene-cca17877f09d-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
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
 except Exception as e:raise SystemExit('停止；保留證據，只執行postcheck，不重送／不自動回復：'+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
