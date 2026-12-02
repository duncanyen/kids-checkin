#!/usr/bin/env python3
"""Approved raven release: source-only FarmTransaction/Admin in two regions, then scoped player publication. No player data writes."""
import argparse,sys,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,urllib.error,zipfile
from pathlib import Path
COMMIT='5aea2b7fd325dfab1b8b2664355bdf2ebbece512';PROJECT='homebasedb'
PLAYER_COMMIT='8c261f0400aaadb5ac55b1b25fd488b5807fd21a'
TARGETS=[(r,n) for r in ('asia-east1','asia-southeast1') for n in ('gameOpsFarmTransaction','gameOpsAdmin')]
PLAYER_BASE='c58528f4c9fee0d0ee8107cf1fea378bd179bd93'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={'assets/farm/cache-manifest.json': 'e7db95733fa346a8963e3a8fb388e06ea08418253299576a1f679360169ffba0', 'assets/farm/raven/v1/bow-button.png': '08133aa7d0df04be8178a4b7cecea869a94de4fb3e446de7ebb614caf5234471', 'assets/farm/raven/v1/melee-button.png': '0bce84ffc47770c5e114614803ffa4514aabcdc5741807a241b3bd8d26cde149', 'assets/farm/raven/v1/moonstone.png': 'fb4bdc88a604b008d5e2423c82e8e40f5566e70ad05b8ba0b2d6b66a2b946d08', 'assets/farm/raven/v1/raven-sheet.json': '2b8819ee710455b6cbdb27edf731f538f3555523600c03e03584b1409f02f5f0', 'assets/farm/raven/v1/raven-sheet.png': '7d1d438ae0289a4dc42ff4ec18ccc553d10976063c76cdce775bd3a96c7a5864', 'js/farm/MyFarmScene.js': '9ea82e6664e6b980c994fa5da0c92abecb7f5f13fe6d953081c6fd340c860253', 'js/farm/ShopScene.js': '5475195f431f5bc0aba512a314acaceb2054a6f4b408dd086a26761201c5d22e', 'js/farm/VisitScene.js': '6c6cd8934e878fc6a1f786e2fc66f4b11b9fdc858f6ae26d058d8e9f4e1580f6', 'js/farm/WarehouseScene.js': '24766204f63684b099da6cdab91d3a42a9e7e2a0ca56e13696ad24478fa9908d', 'js/farm/archery.js': 'a90b08281f923e728bdd88727929ae5b2d68122d53c55a344942c80d6b48225a', 'js/farm/art-cache-revision.js': 'fe446c9e3c1a8af59a72b2362d0ead09b98687538978c1954258c7165400dbc7', 'js/farm/asset-manifest.js': 'e3f4df78693e1bd6a5347b7a56903832065cf704368fce69b6cbb63be4ef9295', 'js/farm/assets.js': '70f9af7df67a1b6c2b03d9795281a45da48e103d73f46f88b1591088224eb62d', 'js/farm/battle-page-client.js': '81822852c65299abd3aabfcf09e80c151afa30f52c3dd6dda6e7b780fdb7cfb9', 'js/farm/battle-reward.js': '5b20b2e0cea825a052b4dbf7db7c6d2467212238d4084e25668c4c8457a815f6', 'js/farm/chest-ui.js': '3bcb0552c0b15dc2529d74b1245f60e75683ed69fa45715a7c10b355c34e4936', 'js/farm/client-release.js': '5429fd5bb99ffd8783243e14c02c5d5defd764c680a6522721b88a04bf5df703', 'js/farm/combat-rules.js': '4a92319ef46a66920365d6c6715a7cd9690e19180003d45181aa0b02c3e1ba20', 'js/farm/dragon.js': 'cfb60255bb8f18ef3ecf910d49503c07eb89ceb4d1f533ebf2790e8f6cbfc08e', 'js/farm/entry-encounter.js': '3b83b2c411315e1ffe96d6a2cda604c7edbdd4d797401d8e9bc63e44ce2ca00d', 'js/farm/hud-ui.js': 'a5ab45b33d8040e0f41576cfd27366a1f4737782e734cebba7abb4ec768201f7', 'js/farm/inventory-core.js': '01330d345be192492c88499ddbfbf34f65bcf5e2c67c4a3914163f82c33ae9cb', 'js/farm/mole.js': '4c7ef79c510403f9752a6070e7ce2f90fe4b1398565743494938b8cb02bc627d', 'js/farm/pending-battle.js': '872264ed0b4e40b7d7115b456face95f3428086f24b4e670c40fd000c8a57712', 'js/farm/predator-archery.js': '4f3ff296953f6c9abe947fed71da1ef86d67867fa82ab523af09669be84b047a', 'js/farm/ranking-core.js': '8e53357abc1fb6bc99bdeaa309fbb0981ff8136fe9f8e980c0f268f6aedc9340', 'js/farm/raven-core.js': '851fc943f8a1d8e601afe7d266e853a45b51595c8307586d6354f4e23e7d5827', 'js/farm/raven.js': '68c8f47efbb4aad5de215328a710e627ceb606dedb9c89e8c507848398ecc51f', 'js/farm/verified-combat-view.js': 'df61b8900794639b772d907ed074b1b90890114e75c7ce212e096166b130e1e7', 'js/farm/verified-combat.js': '391cf64136362e05a582268234573cacf6dbb142f006e27c4a8b7e36792903c5'}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
FILES={'chests.cjs': ('game-admin/functions/chests.cjs', '13f162399755e3377a8befb6b92da1174aa52eac1de911f0b3a82e41cff0076c', 'f457f9b7074fc78c6de926f720bba1ebcb78ebf3240015c9edff66c81f0db435'), 'domain.cjs': ('game-admin/functions/domain.cjs', '650e72f6ea0676a82107ed0ed768accb149041a03ec11652d502e1c324d5e5cc', 'dc0b86c3ee865e383449222824f9e4af7ba283cc4257801d32f3f59558c355f8'), 'encounters.cjs': ('game-admin/functions/encounters.cjs', '8f73790234004e2c8669bcac6e029dd9438fb6415c0850dce4471bfdd0144a29', '2084219b1550a179b832938aeef3cd7bf881600a24d849fa899e99cb06333449'), 'farm-combat.cjs': ('game-admin/functions/farm-combat.cjs', '83ec9fab603c67811752628200803530b06c5da97f31dd42a600217f65382cc4', '277dbae2e06a7f8ac98fe63c8e4621def7040ea97e12b470f25b03c1e1fdd230'), 'farm-transactions.cjs': ('game-admin/functions/farm-transactions.cjs', 'd80aa53a1e994baf8ca24b41155e2fac912ff9a4353ece3efa7828eac35f118f', 'c913e4a0205228c6d2e93b449bab2f9b96fb89c739fde0d020bba1248f1b9d95'), 'game/combat-rules.js': ('js/farm/combat-rules.js', '2d7e2146154477082c903619bfdea856c22a0da7d8c77f2d0f28f84984762d7a', '4a92319ef46a66920365d6c6715a7cd9690e19180003d45181aa0b02c3e1ba20'), 'game/inventory-core.js': ('js/farm/inventory-core.js', 'a22c872b60a9f56c2e228800f1d14ad5ed3cb3b0722c1aac949718ad944c29cc', '01330d345be192492c88499ddbfbf34f65bcf5e2c67c4a3914163f82c33ae9cb'), 'game/verified-combat.js': ('js/farm/verified-combat.js', 'f4ff4a816f06badb38824424e3855f9e6590071d71b5a9dec18a3eacdf329568', '391cf64136362e05a582268234573cacf6dbb142f006e27c4a8b7e36792903c5'), 'game/raven-core.js': ('js/farm/raven-core.js', None, '851fc943f8a1d8e601afe7d266e853a45b51595c8307586d6354f4e23e7d5827'), 'game/ranking-core.js': ('js/farm/ranking-core.js', 'c7032b4470fcdf8d4c60ffa86326bd7d22726883db67d7089c7081bf74b64edd', '8e53357abc1fb6bc99bdeaa309fbb0981ff8136fe9f8e980c0f268f6aedc9340')}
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

ADMIN_FILES={'chests.cjs','domain.cjs','encounters.cjs','game/combat-rules.js','game/inventory-core.js'}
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
 def decode(v):
  if 'mapValue'in v:return{k:decode(x) for k,x in v['mapValue'].get('fields',{}).items()}
  if 'arrayValue'in v:return[decode(x) for x in v['arrayValue'].get('values',[])]
  for key in ['booleanValue','stringValue','integerValue','doubleValue','nullValue']:
   if key in v:return int(v[key]) if key=='integerValue' else v[key]
  return v
 def override(name):return decode({'mapValue':{'fields':result.get(name,{}).get('fields',{})}}).get('monsters',{}).get('raven')
 encounter=override('ops_game_config/encounters');chest=override('ops_game_config/chests');combat=override('ops_game_config/combat')
 if encounter is not None and encounter!={'enabled':True,'home':{'enabled':True,'minLevel':3,'rate':5},'visit':{'enabled':False,'minLevel':3,'rate':0}}:raise Stop('EXISTING_RAVEN_ENCOUNTER_OVERRIDE_REQUIRES_REVIEW')
 if chest is not None and chest!={'dropRate':100,'coins':{'enabled':True,'min':1000,'max':3000},'items':[{'itemId':'moonstones','quantity':1}]}:raise Stop('EXISTING_RAVEN_CHEST_OVERRIDE_REQUIRES_REVIEW')
 if combat is not None and combat!={'hp':100000}:raise Stop('EXISTING_RAVEN_HP_OVERRIDE_REQUIRES_REVIEW')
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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Farm: add raven king and left/right weapon controls\n')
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
 print('四個Functions來源／參數／權限後檢通過；單次發布鴉王與左右武器玩家前端',flush=True)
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
 w.save(out/'summary.json',{'status':'RAVEN_RELEASE_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':4,'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'onlyChangedSourceFiles':list(FILES),'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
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
 report={'status':'RAVEN_RELEASE_VERIFIED' if passed else 'RAVEN_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) else None,'playerDataWrites':False,'automaticRetry':False,'automaticRollback':False,'bossHealth':100000,'ravenChancePercent':5,'moonstoneSellPrice':1000,'output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=w.Cloud()
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_RAVEN_RELEASE_APPROVAL')!='APPROVE_RAVEN_FOUR_FUNCTIONS_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 rows=cloud.inventory()
 if w.digest(release_settings(w))!=p['releaseSettingsHash']:raise Stop('CONFIG_OR_REFINEMENT_RELEASE_CHANGED_NO_DEPLOY')
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-raven-king-5aea2b7fd325-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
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
