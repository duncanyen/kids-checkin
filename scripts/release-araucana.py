#!/usr/bin/env python3
"""Araucana: eight existing source-only Functions then scoped player files; no player data or config writes."""

import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,time,urllib.request,urllib.error,zipfile,shutil
from pathlib import Path

COMMIT='31305c49b198c55b6c9ed370cd22fc74a4711d33'
PLAYER_BASE='0e2c9f1e48dd1362a6237df36db844ee0da9a1e4'
PROJECT='homebasedb'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
TARGETS=[(r,n) for r in ['asia-east1','asia-southeast1'] for n in ['gameOpsFarmTransaction','gameOpsAdmin','gameOpsRedeem','gameOpsDailyChallenges']]
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'

SPEC={'patches': {'game/poultry.js': [{'before': "    silkie: { name: '烏骨雞', texture: 'silkie', buy: 2000, sell: 1000, interval: 4 * HOUR, daily: 6, eggKey: 'silkieEggs', eggName: '烏骨雞蛋', eggIcon: 'silkie_egg', eggPrice: 30 },\n    bresse: { name: '布雷斯雞', texture: 'bresse', buy: 4000, sell: 2000, interval: 6 * HOUR, daily: 4, eggKey: 'bresseEggs', eggName: '布雷斯雞蛋', eggIcon: 'bresse_egg', eggPrice: 80 },\n    onagadori: { name: '日本長尾雞', texture: 'onagadori', buy: 6000, sell: 3000, purchasable: true, displayWidth: 104, interval: 6 * HOUR, daily: 4, eggKey: 'onagadoriEggs', eggName: '日本長尾雞蛋', eggIcon: 'egg', eggPrice: 120 }\n});\nexport const breedOf = hen => BREEDS[hen?.breed] ? hen.breed : 'hen';\n", 'after': "    silkie: { name: '烏骨雞', texture: 'silkie', buy: 2000, sell: 1000, interval: 4 * HOUR, daily: 6, eggKey: 'silkieEggs', eggName: '烏骨雞蛋', eggIcon: 'silkie_egg', eggPrice: 30 },\n    bresse: { name: '布雷斯雞', texture: 'bresse', buy: 4000, sell: 2000, interval: 6 * HOUR, daily: 4, eggKey: 'bresseEggs', eggName: '布雷斯雞蛋', eggIcon: 'bresse_egg', eggPrice: 80 },\n    onagadori: { name: '日本長尾雞', texture: 'onagadori', buy: 6000, sell: 3000, purchasable: true, displayWidth: 104, interval: 6 * HOUR, daily: 4, eggKey: 'onagadoriEggs', eggName: '日本長尾雞蛋', eggIcon: 'egg', eggPrice: 120 },\n    araucana: { name: '阿勞肯雞', texture: 'araucana', displayWidth: 74, buy: 8000, sell: 4000, purchasable: true, interval: 6 * HOUR, daily: 4, eggKey: 'araucanaEggs', eggName: '阿勞肯雞蛋', eggIcon: 'araucana_egg', eggPrice: 160 }\n});\nexport const breedOf = hen => BREEDS[hen?.breed] ? hen.breed : 'hen';\n"}], 'game/inventory-core.js': [{'before': "// Refinement materials use a separate stack; they never occupy ordinary item slots.\nexport { REFINEMENT_STONE, refinementStoneBalance } from './refinement-material.js';\nexport const INVENTORY_KEYS = ['capybaraOranges','moonstones','ancientStones', 'onagadoriEggs', 'silkieEggs', 'bresseEggs', 'inventoryEggs', 'worms', 'earthworms', 'wolfFangs', 'tigerPelts', 'dragonScales', 'gorillaFangs', 'medicines', 'mace', 'battleaxe', 'katana', 'shortbow', 'huntingbow', 'paladinbow','kingbow', 'eagleFeathers', 'honey', 'sweetPotatoes', 'ironhammer', 'cobraFangs'];\n\n// 動態計算倉庫目前使用容量\n", 'after': "// Refinement materials use a separate stack; they never occupy ordinary item slots.\nexport { REFINEMENT_STONE, refinementStoneBalance } from './refinement-material.js';\nexport const INVENTORY_KEYS = ['capybaraOranges','moonstones','ancientStones', 'araucanaEggs', 'onagadoriEggs', 'silkieEggs', 'bresseEggs', 'inventoryEggs', 'worms', 'earthworms', 'wolfFangs', 'tigerPelts', 'dragonScales', 'gorillaFangs', 'medicines', 'mace', 'battleaxe', 'katana', 'shortbow', 'huntingbow', 'paladinbow','kingbow', 'eagleFeathers', 'honey', 'sweetPotatoes', 'ironhammer', 'cobraFangs'];\n\n// 動態計算倉庫目前使用容量\n"}], 'game/save-core.js': [{'before': '// 複製可變記錄時保留 SDK Timestamp 與具 toMillis／toDate 的 RTDB 時間物件。\nexport function copyFarmSave(value) {\n', 'after': "const SAVE_BREEDS = ['hen', 'silkie', 'bresse', 'onagadori', 'araucana'];\n// 複製可變記錄時保留 SDK Timestamp 與具 toMillis／toDate 的 RTDB 時間物件。\nexport function copyFarmSave(value) {\n"}, {'before': "    if ('refinementStones' in farm && (!Number.isSafeInteger(farm.refinementStones) || farm.refinementStones < 0)) return false;\n    if (!Number.isFinite(farm.coins) || !Number.isInteger(farm.hens)) return false;\n    const counts = ['coins', 'hens', 'inventoryEggs', 'silkieEggs', 'bresseEggs', 'onagadoriEggs', 'eggsReady', 'worms', 'earthworms',\n        'ancientStones', 'giantLastMilestone', 'wolfFangs', 'tigerPelts', 'dragonScales', 'gorillaFangs', 'medicines', 'mace', 'battleaxe', 'katana', 'shortbow', 'huntingbow', 'paladinbow','kingbow', 'eagleFeathers', 'honey', 'sweetPotatoes', 'ironhammer', 'cobraFangs', 'gardenCatchCount', 'moleLastMilestone', 'cobraLastMilestone', 'warehouseLimit'];\n    if (counts.some(key => key in farm && (!Number.isFinite(farm[key]) || farm[key] < 0))) return false;\n", 'after': "    if ('refinementStones' in farm && (!Number.isSafeInteger(farm.refinementStones) || farm.refinementStones < 0)) return false;\n    if (!Number.isFinite(farm.coins) || !Number.isInteger(farm.hens)) return false;\n    const counts = ['coins', 'hens', 'inventoryEggs', 'silkieEggs', 'bresseEggs', 'onagadoriEggs', 'araucanaEggs', 'eggsReady', 'worms', 'earthworms',\n        'ancientStones', 'giantLastMilestone', 'wolfFangs', 'tigerPelts', 'dragonScales', 'gorillaFangs', 'medicines', 'mace', 'battleaxe', 'katana', 'shortbow', 'huntingbow', 'paladinbow','kingbow', 'eagleFeathers', 'honey', 'sweetPotatoes', 'ironhammer', 'cobraFangs', 'gardenCatchCount', 'moleLastMilestone', 'cobraLastMilestone', 'warehouseLimit'];\n    if (counts.some(key => key in farm && (!Number.isFinite(farm[key]) || farm[key] < 0))) return false;\n"}, {'before': "        if (!Array.isArray(farm.hensState) || farm.hensState.length !== farm.hens) return false;\n        if (!farm.readyEggs || ['hen', 'silkie', 'bresse'].some(key => !Number.isInteger(farm.readyEggs[key]) || farm.readyEggs[key] < 0)) return false;\n        if ('onagadori' in farm.readyEggs && (!Number.isInteger(farm.readyEggs.onagadori) || farm.readyEggs.onagadori < 0)) return false;\n        if (['hen', 'silkie', 'bresse', 'onagadori'].reduce((sum, key) => sum + (farm.readyEggs[key] || 0), 0) !== farm.eggsReady) return false;\n    }\n    return true;\n", 'after': "        if (!Array.isArray(farm.hensState) || farm.hensState.length !== farm.hens) return false;\n        if (!farm.readyEggs || ['hen', 'silkie', 'bresse'].some(key => !Number.isInteger(farm.readyEggs[key]) || farm.readyEggs[key] < 0)) return false;\n        if (SAVE_BREEDS.some(key => key in farm.readyEggs && (!Number.isInteger(farm.readyEggs[key]) || farm.readyEggs[key] < 0))) return false;\n        if (SAVE_BREEDS.reduce((sum, key) => sum + (farm.readyEggs[key] || 0), 0) !== farm.eggsReady) return false;\n    }\n    return true;\n"}, {'before': 'export function initialFarm(now = Date.now()) {\n    return {\n        coins: 0, inventoryEggs: 0, silkieEggs: 0, bresseEggs: 0, onagadoriEggs: 0, hens: 1, coopLevel: 1,\n        eggsReady: 0, readyEggs: { hen: 0, silkie: 0, bresse: 0, onagadori: 0 }, poultryVersion: 2,\n        lastLayTime: now, warehouseLimit: 10, worms: 0, earthworms: 0,\n        ancientStones: 0, giantLastMilestone: 0, wolfFangs: 0, tigerPelts: 0, dragonScales: 0, gorillaFangs: 0,\n', 'after': 'export function initialFarm(now = Date.now()) {\n    return {\n        coins: 0, inventoryEggs: 0, silkieEggs: 0, bresseEggs: 0, onagadoriEggs: 0, araucanaEggs: 0, hens: 1, coopLevel: 1,\n        eggsReady: 0, readyEggs: { hen: 0, silkie: 0, bresse: 0, onagadori: 0, araucana: 0 }, poultryVersion: 2,\n        lastLayTime: now, warehouseLimit: 10, worms: 0, earthworms: 0,\n        ancientStones: 0, giantLastMilestone: 0, wolfFangs: 0, tigerPelts: 0, dragonScales: 0, gorillaFangs: 0,\n'}], 'domain.cjs': [{'before': "            if(r.breed!=='hen')fail('invalid-argument','第一階段僅支援母雞獎勵，其他雞種尚未開放');return{kind,breed:'hen',amount};\n        }\n        if(kind==='eggs')return{kind,breed:enumValue(r.breed,['hen','silkie','bresse','onagadori']),amount};\n        return{kind,itemKey:enumValue(r.itemKey,ITEMS),amount};\n    });\n", 'after': "            if(r.breed!=='hen')fail('invalid-argument','第一階段僅支援母雞獎勵，其他雞種尚未開放');return{kind,breed:'hen',amount};\n        }\n        if(kind==='eggs')return{kind,breed:enumValue(r.breed,['hen','silkie','bresse','onagadori','araucana']),amount};\n        return{kind,itemKey:enumValue(r.itemKey,ITEMS),amount};\n    });\n"}]}, 'targetFiles': {'gameOpsFarmTransaction': ['game/poultry.js', 'game/inventory-core.js', 'game/save-core.js', 'domain.cjs'], 'gameOpsAdmin': ['game/poultry.js', 'game/inventory-core.js', 'game/save-core.js', 'domain.cjs'], 'gameOpsRedeem': ['game/poultry.js', 'game/inventory-core.js', 'game/save-core.js', 'domain.cjs'], 'gameOpsDailyChallenges': ['game/poultry.js', 'game/inventory-core.js', 'game/save-core.js', 'domain.cjs']}, 'playerFiles': {'assets/farm/araucana-egg.png': '9e216f199c3772ae0eaf1b9aae2d54483c89bc51556123e0c2e0b65506440b95', 'assets/farm/araucana-sheet.json': '31032d679df43f6b1473bd5b76bff1e311bf2c5f3dbcc2dccd8c33ff3a351ba9', 'assets/farm/araucana-sheet.png': '66219ace690f8d3a9fc0e43844db723d7fc409d83c2111eaf9bb88ada937f638', 'assets/farm/cache-manifest.json': 'dbf569037e7a63c3022f9294140fff83b00c890d216f91595bef361f2333cd98', 'assets/farm/catalog/v1/araucana.webp': '353cf97c99b09b57c968b3b0738311ad066e65a76c7d698eff7507ae5e71722c', 'assets/farm/catalog/v1/araucana_egg.webp': '10e32838b5bdec5189c14b7096bf59a0da9bb037aa823c70ce3c43dbc58f49fb', 'js/farm/art-cache-revision.js': 'f8ef24e13aa340a83bf9cecea1a1aa1cbbbb318ee61197d086219c274f4bb64c', 'js/farm/asset-manifest.js': '232dc06ec1f33bfed3d20f13d44deff809dc53b5614d864088fea22be4d6783c', 'js/farm/assets.js': '5835d56385f031243f90e99151b29fbe26e10835b270f4dadf0a6b0356f3c62e', 'js/farm/catalog-art.js': 'a800c33a6fab96fc9800646e5a264d7b001270022454de62caf180598a1edf20', 'js/farm/client-release.js': 'faff63b439556806b8e51060976606d808a280da1de93409577d90a0477c4b90', 'js/farm/farm-presentation.js': 'b1ca832ec682b39d4fe7019102b07cf2d9c670c7987a72aff04fc8d93c8485bb', 'js/farm/inventory-core.js': '6ac6f070d932de42c6f7ca5be3613cd65559573d7915c13fbbca7fc6a326d4c9', 'js/farm/poultry.js': 'cbac8a1e944bbc277052e4937e456fd242f94b55f430e3bf470aa0bd0d1717cc', 'js/farm/save-core.js': 'e2ef37c3cac6ed038ed0ccd6aae9c462905ae4f945df94fee09f790eec400c8c'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'frontendTestsPassed': 32, 'backendFocusedTestsPassed': 47, 'offlineOverlayTestsPassed': 2, 'phaserBrowserPassed': True, 'existingBroadSuiteFailures': 9, 'newBroadSuiteFailures': 0}}

PLAYER_FILES=SPEC['playerFiles']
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

def project_policy(w):
 raw=json.loads(w.run(['gcloud','projects','get-iam-policy',PROJECT,'--format=json']))
 return w.digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in raw.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':raw.get('auditConfigs',[])})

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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish Araucana hen shop and poultry support\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/araucana-'+commit,commit)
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
 print('八個Functions後檢通過；單次發布阿勞肯雞玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?araucana_release='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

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

def controls(cloud,w):
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/chests','ops_game_config/encounters']
 docs={name:read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5) for i,name in enumerate(names)}
 return {'documents':docs,'projectIamHash':project_policy(w),'firestoreRules':rules_evidence(cloud)}

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 if shutil.disk_usage(out).free<256*1024*1024:raise Stop('LOCAL_DISK_FREE_BELOW_256MB_CLEAN_CACHE_FIRST')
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
 w.save(out/'summary.json',{'status':'ARAUCANA_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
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

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_ARAUCANA_RELEASE_APPROVAL')!='APPROVE_ARAUCANA_EIGHT_FUNCTIONS_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')

 rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-araucana-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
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

def postcheck(out,p,w,cloud):
 checks,scope,unchanged=backend_checks(out,p,w,cloud);published=main_ref(w)==p['publicationCommit'];artifacts=public_check(w) if published else []
 passed=all(x['verified'] for x in checks) and scope and unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'ARAUCANA_RELEASE_VERIFIED' if passed else 'ARAUCANA_POSTCHECK_REQUIRED_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingAndControlsUnchanged':unchanged,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'playerDataWritesByTool':False,'automaticRetry':False,'automaticRollback':False,'monsterAndCardSettingsPreserved':unchanged,'breed':'阿勞肯雞','buyPrice':8000,'sellPrice':4000,'eggPrice':160,'layingIntervalHours':6,'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)}
 w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

if __name__=='__main__':
 try:main()
 except Exception as e:
  if isinstance(e,NameError):
   import traceback
   last=traceback.extract_tb(e.__traceback__)[-1]
   print(json.dumps({'error':'NameError','missingName':getattr(e,'name',None),'function':last.name,'line':last.lineno},ensure_ascii=False),file=__import__('sys').stderr)
  message='準備未完成；未執行部署，保留目錄：' if '--prepare' in __import__('sys').argv else '停止；保留證據，只執行postcheck，不重送／不自動回復：'
  raise SystemExit(message+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))

