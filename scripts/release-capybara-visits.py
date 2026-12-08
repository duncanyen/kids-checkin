#!/usr/bin/env python3
"""Capybara visits: two Taiwan source-only Functions then three player files; preserve current playtime, theft chest, Admin Hosting, IAM, Rules, indexes and runtime feature gates."""
import urllib.error
import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,zipfile
from pathlib import Path
COMMIT='895ccaaa3d8d3b514350451ed00dfc7c9791c7b9'
PROJECT='homebasedb'
TARGETS=[('asia-east1', 'gameOpsFarmTransaction'), ('asia-east1', 'gameOpsAdmin')]
PLAYER_BASE='a2e425b6b7fbcf543206c02074164b0384e2612b'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
SPEC={'schema': 1, 'playerBase': 'a2e425b6b7fbcf543206c02074164b0384e2612b', 'targetFiles': {'gameOpsFarmTransaction': ['encounters.cjs', 'farm-combat.cjs', 'farm-transactions.cjs'], 'gameOpsAdmin': ['encounters.cjs']}, 'patches': {'encounters.cjs': [{'before': 'capybara:{enabled:true,home:scope(true,3,5),visit:scope(false,3,0)}', 'after': 'capybara:{enabled:true,home:scope(true,3,5),visit:scope(true,3,5)}'}, {'before': "if(kind==='capybara'&&(out.home.minLevel<3||out.visit.enabled))D.fail('invalid-argument','水豚僅能在自家三級以上雞舍出現');", 'after': "if(kind==='capybara'&&(out.home.minLevel<3||out.visit.enabled&&out.visit.minLevel<3))D.fail('invalid-argument','水豚僅能在三級以上雞舍出現；拜訪採目標雞舍等級');"}, {'before': "if(place!=='home')return null;\n const selected=['raven','capybara'].filter(id=>(id==='raven'?ravenEligible:capybaraEligible)", 'after': "if(!['home','visit'].includes(place))return null;\n const selected=['raven','capybara'].filter(id=>(id==='raven'?place==='home'&&ravenEligible:capybaraEligible)"}], 'farm-combat.cjs': [{'before': "kind==='capybara'&&session?.capybaraProtocol!==2", 'after': "kind==='capybara'&&![2,3].includes(session?.capybaraProtocol)"}, {'before': "const capybaraEligible=action==='homeEncounter'&&!requested&&!clearedHome&&place==='home'&&session?.capybaraProtocol===2&&(farm.coopLevel||1)>=3;\n  const raven=Encounters.rollHomeSpecial(settings,place,farm.coopLevel||1,random,{ravenEligible,capybaraEligible});", 'after': "const encounterLevel=place==='home'?(farm.coopLevel||1):(targetFarm?.coopLevel||1);\n  const capybaraEligible=!requested&&!clearedHome&&encounterLevel>=3&&((action==='homeEncounter'&&place==='home'&&[2,3].includes(session?.capybaraProtocol))||(action==='visitEncounter'&&place==='visit'&&session?.capybaraProtocol===3));\n  const raven=Encounters.rollHomeSpecial(settings,place,encounterLevel,random,{ravenEligible,capybaraEligible});"}], 'farm-transactions.cjs': [{'before': 'p.inputProtocol===1&&[1,2].includes(p.capybaraProtocol)', 'after': 'p.inputProtocol===1&&[1,2,3].includes(p.capybaraProtocol)'}]}, 'newFiles': {}, 'playerFiles': {'js/farm/VisitScene.js': '756dc6e52865828e8cd4e1acb2e5a509b7e7a70d30e26546e2083364b4c71f42', 'js/farm/battle-page-client.js': 'db900a57b44ab11059efa8efe307f034788d050dc77921ef8479a67d4caf4929', 'js/farm/client-release.js': 'bc06ebfff6787eb1e3b0c34967049d06108d51f06952361d012b1bab27880021'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'backendTestsPassed': 48, 'phaserVisitBrowserPassed': True, 'visitStealBlockedDuringBattle': True, 'visitSceneCleanupPassed': True, 'sameAndCrossGroupRewardsTested': True}}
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

def decode_value(v):
 if 'mapValue' in v:return {k:decode_value(x) for k,x in v['mapValue'].get('fields',{}).items()}
 if 'arrayValue' in v:return [decode_value(x) for x in v['arrayValue'].get('values',[])]
 for kind,cast in [('integerValue',int),('doubleValue',float),('booleanValue',bool),('stringValue',str)]:
  if kind in v:return cast(v[kind])
 return None

def decode_document(d):return {k:decode_value(v) for k,v in d.get('fields',{}).items()}

def validate_overrides(docs):
 chest=docs.get('ops_game_config/chests',{}).get('monsters',{}).get('capybara')
 if chest is not None and (not isinstance(chest,dict) or type(chest.get('dropRate')) not in (int,float) or not 0<=chest['dropRate']<=100):raise Stop('INVALID_EXISTING_CAPYBARA_CHEST_RATE')
 combat=docs.get('ops_game_config/combat',{}).get('monsters',{}).get('capybara')
 if combat is not None and combat!={'hp':70000}:raise Stop('EXISTING_CAPYBARA_HEALTH_OVERRIDE_REQUIRES_REVIEW')
 monsters=docs.get('ops_game_config/encounters',{}).get('monsters',{})
 capy=monsters.get('capybara')
 expected={'enabled':True,'home':{'enabled':True,'minLevel':3,'rate':5},'visit':{'enabled':False,'minLevel':3,'rate':0}}
 if capy is not None and (not isinstance(capy,dict) or not isinstance(capy.get('enabled'),bool) or any(not isinstance(capy.get(place),dict) or not isinstance(capy[place].get('enabled'),bool) or not isinstance(capy[place].get('rate'),(int,float)) or not 0<=capy[place]['rate']<=100 or not isinstance(capy[place].get('minLevel'),int) or not 1<=capy[place]['minLevel']<=5 or capy[place]['enabled'] and capy[place]['minLevel']<3 for place in ['home','visit'])):raise Stop('EXISTING_CAPYBARA_ENCOUNTER_OVERRIDE_REQUIRES_REVIEW')
 raven=monsters.get('raven',{})
 if raven.get('enabled',True) and raven.get('home',{}).get('enabled',True) and raven.get('home',{}).get('rate',5)>95:raise Stop('EXISTING_RAVEN_RATE_LEAVES_NO_CAPYBARA_WINDOW')


def configured_chest_rate(control):
 document=control.get('documents',{}).get('ops_game_config/chests')
 stored=decode_document(document or {}).get('monsters',{}).get('capybara')
 return (stored['dropRate'],'stored') if stored is not None else (5,'source-default')

def controls(cloud,w):
 docs={}
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/encounters','ops_game_config/chests']
 for i,name in enumerate(names):
  cloud.refresh();docs[name]=read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5)
 validate_overrides({k:decode_document(v or {}) for k,v in docs.items()})
 return {'documents':docs,'projectIamHash':project_policy(w),'firestoreRules':rules_evidence(cloud)}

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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish capybara boss while preserving playtime and theft chest features\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/capybara-current-'+commit,commit)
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
 print('台灣 FarmTransaction／Admin 後檢通過；單次發布拜訪水豚三檔玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);(out/(prefix+'-before.zip')).write_bytes(data);w.save(out/(prefix+'-before.private.json'),row)
  patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-new.zip')).write_bytes(patched)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'CAPYBARA_VISITS_RELEASE_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?capybara_visits='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,hosting=backend_checks(out,p,w,cloud);controls_unchanged=controls(cloud,w)==p['controls'];current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and controls_unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'CAPYBARA_VISITS_RELEASE_VERIFIED' if passed else 'CAPYBARA_VISITS_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'controlsProjectIamAndRulesUnchanged':controls_unchanged,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) else None,'playerAssetWritesByTool':False,'automaticRetry':False,'automaticRollback':False,'monster':'暴走水豚王','health':70000,'durationSeconds':40,'movementSpeedMultiplier':3,'runAnimationFps':24,'existingBattlesPreserved':True,'minimumCoopLevel':3,'homeOnly':False,'visitSupported':True,'visitUsesTargetCoopLevel':True,'visitDefaultChancePercent':5,'explicitVisitSettingsPreserved':True,'spawnChancePercent':5,'orangeQuantity':1,'orangeSellPrice':1000,'chestDropChancePercent':configured_chest_rate(p['controls'])[0],'chestDropChanceSource':configured_chest_rate(p['controls'])[1],'existingTheftAndPlaytimeSourcesPreserved':True,'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed


def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_CAPYBARA_VISITS_RELEASE_APPROVAL')!='APPROVE_CAPYBARA_VISITS_TWO_TAIWAN_FUNCTIONS_THEN_THREE_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-capybara-visits-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH')
  w.reserve(out/(prefix+'-attempt.json'),{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True);source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(out/(prefix+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
 if controls(cloud,w)!=p['controls']:raise Stop('CONTROL_CHANGED_NO_PLAYER_PUSH')
 publish_player(out,p,w)
 for attempt in range(12):
  if all(x['matches'] for x in public_check(w)):break
  print('等待Pages公開檔案更新；只做唯讀核對，不重送部署…',flush=True);time.sleep(10)
 return postcheck(out,p,w,cloud)

def read_control(cloud,url,optional=False):
 cloud.refresh();req=urllib.request.Request(url,headers={'Authorization':'Bearer '+cloud.token,'X-Goog-User-Project':PROJECT})
 try:
  with cloud.opener.open(req,timeout=45) as r:data=r.read(2*1024*1024+1)
 except urllib.error.HTTPError as e:
  if optional and e.code==404:return None
  raise Stop('READ_ONLY_CONTROL_HTTP_'+str(e.code)) from None
 if len(data)>2*1024*1024:raise Stop('CONTROL_RESPONSE_TOO_LARGE')
 return json.loads(data)

def rules_evidence(cloud):
 release=read_control(cloud,'https://firebaserules.googleapis.com/v1/projects/'+PROJECT+'/releases/cloud.firestore')
 name=release.get('rulesetName','')
 if not re.fullmatch(r'projects/(?:homebasedb|476832900272)/rulesets/[A-Za-z0-9_-]+',name):raise Stop('RULESET_IDENTITY_UNKNOWN')
 rules=read_control(cloud,'https://firebaserules.googleapis.com/v1/'+name)
 files=rules.get('source',{}).get('files',[])
 if len(files)!=1 or sha(files[0].get('content','').encode())!=SPEC['rulesSha256']:raise Stop('LIVE_FIRESTORE_RULES_REQUIRE_READ_ONLY_REVIEW_NO_DEPLOYMENT')
 return {'release':release,'ruleset':rules}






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
  if isinstance(e,NameError):
   import traceback
   frames=traceback.extract_tb(e.__traceback__);last=frames[-1] if frames else None
   print(json.dumps({'error':'NameError','missingName':getattr(e,'name',None),'function':last.name if last else None,'line':last.lineno if last else None},ensure_ascii=False),file=__import__('sys').stderr)
  message='準備未完成；未執行部署，請保留原目錄並回報錯誤：' if '--prepare' in __import__('sys').argv else '停止；保留證據，只執行postcheck，不重送／不自動回復：'
  raise SystemExit(message+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
