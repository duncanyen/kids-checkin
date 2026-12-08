#!/usr/bin/env python3
"""Capybara: eight existing source-only Functions then bounded player files; preserve current playtime, theft chest, Admin Hosting, IAM, Rules, indexes and runtime feature gates."""
import urllib.error
import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,zipfile
from pathlib import Path
COMMIT='9537046574b5f14ee66a36fa5258fbd7f8b4270d'
PROJECT='homebasedb'
TARGETS=[('asia-east1', 'gameOpsFarmTransaction'), ('asia-east1', 'gameOpsAdmin'), ('asia-east1', 'gameOpsRedeem'), ('asia-east1', 'gameOpsDailyChallenges'), ('asia-southeast1', 'gameOpsFarmTransaction'), ('asia-southeast1', 'gameOpsAdmin'), ('asia-southeast1', 'gameOpsRedeem'), ('asia-southeast1', 'gameOpsDailyChallenges')]
PLAYER_BASE='d46ff9934d619c8b602f43de22539bf4b1392487'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
SPEC={'schema': 1, 'playerBase': 'd46ff9934d619c8b602f43de22539bf4b1392487', 'targetFiles': {'gameOpsFarmTransaction': ['game/combat-rules.js', 'game/inventory-core.js', 'game/verified-combat.js', 'game/ranking-core.js', 'domain.cjs', 'chests.cjs', 'refinement-stone-rewards.cjs', 'encounters.cjs', 'farm-combat.cjs', 'farm-transactions.cjs', 'reporting.cjs'], 'gameOpsAdmin': ['game/combat-rules.js', 'game/inventory-core.js', 'game/verified-combat.js', 'game/ranking-core.js', 'domain.cjs', 'chests.cjs', 'refinement-stone-rewards.cjs', 'encounters.cjs', 'farm-combat.cjs', 'farm-transactions.cjs', 'reporting.cjs'], 'gameOpsRedeem': ['game/combat-rules.js', 'game/inventory-core.js', 'game/verified-combat.js', 'game/ranking-core.js', 'domain.cjs', 'chests.cjs', 'refinement-stone-rewards.cjs', 'encounters.cjs', 'farm-combat.cjs', 'farm-transactions.cjs', 'reporting.cjs'], 'gameOpsDailyChallenges': ['game/combat-rules.js', 'game/inventory-core.js', 'game/verified-combat.js', 'game/ranking-core.js', 'domain.cjs', 'chests.cjs', 'refinement-stone-rewards.cjs', 'encounters.cjs', 'farm-combat.cjs', 'farm-transactions.cjs', 'reporting.cjs']}, 'patches': {'game/combat-rules.js': [{'before': 'export const ENEMY_HEALTH=Object.freeze({wolf:300,tiger:400,eagle:800,dragon:1600,hornet:2400,gorilla:4000,mole:4000,cobra:6400,giant:12000,raven:50000});\n', 'after': 'export const ENEMY_HEALTH=Object.freeze({wolf:300,tiger:400,eagle:800,dragon:1600,hornet:2400,gorilla:4000,mole:4000,cobra:6400,giant:12000,raven:50000,capybara:70000});\n'}, {'before': "export const WEAPONS_CONFIG=Object.fromEntries(Object.entries(LEGACY_WEAPONS_CONFIG).map(([key,weapon])=>[key,{...weapon,damage:weapon.ranged?0:WEAPON_ATTACK[key],damageByEnemy:{...Object.fromEntries(Object.entries(weapon.damageByEnemy).map(([enemy,value])=>[enemy,value>0?WEAPON_ATTACK[key]:0])),...(weapon.ranged?Object.fromEntries(['wolf','tiger','gorilla','mole','raven'].map(enemy=>[enemy,WEAPON_ATTACK[key]])):{raven:0})}}]));\n", 'after': "export const WEAPONS_CONFIG=Object.fromEntries(Object.entries(LEGACY_WEAPONS_CONFIG).map(([key,weapon])=>[key,{...weapon,damage:weapon.ranged?0:WEAPON_ATTACK[key],damageByEnemy:{capybara:WEAPON_ATTACK[key],...Object.fromEntries(Object.entries(weapon.damageByEnemy).map(([enemy,value])=>[enemy,value>0?WEAPON_ATTACK[key]:0])),...(weapon.ranged?Object.fromEntries(['wolf','tiger','gorilla','mole','raven'].map(enemy=>[enemy,WEAPON_ATTACK[key]])):{raven:0})}}]));\n"}], 'game/inventory-core.js': [{'before': "export const INVENTORY_KEYS = ['moonstones','ancientStones', 'onagadoriEggs', 'silkieEggs', 'bresseEggs', 'inventoryEggs', 'worms', 'earthworms', 'wolfFangs', 'tigerPelts', 'dragonScales', 'gorillaFangs', 'medicines', 'mace', 'battleaxe', 'katana', 'shortbow', 'huntingbow', 'paladinbow','kingbow', 'eagleFeathers', 'honey', 'sweetPotatoes', 'ironhammer', 'cobraFangs'];\n", 'after': "export const INVENTORY_KEYS = ['capybaraOranges','moonstones','ancientStones', 'onagadoriEggs', 'silkieEggs', 'bresseEggs', 'inventoryEggs', 'worms', 'earthworms', 'wolfFangs', 'tigerPelts', 'dragonScales', 'gorillaFangs', 'medicines', 'mace', 'battleaxe', 'katana', 'shortbow', 'huntingbow', 'paladinbow','kingbow', 'eagleFeathers', 'honey', 'sweetPotatoes', 'ironhammer', 'cobraFangs'];\n"}], 'game/verified-combat.js': [{'before': 'const hitboxes={wolf:[24/256,16/256,208/256,224/256],tiger:[24/256,16/256,208/256,224/256],gorilla:[12/314,12/314,290/314,290/314],mole:[12/314,12/314,290/314,290/314],cobra:[12/256,12/256,232/256,232/256],giant:[12/224,12/224,200/224,200/224]};\nconst sizes={wolf:192,tiger:192,dragon:176,eagle:160,hornet:104,gorilla:208,cobra:160,giant:208};\n', 'after': 'const hitboxes={capybara:[.04,.04,.92,.92],wolf:[24/256,16/256,208/256,224/256],tiger:[24/256,16/256,208/256,224/256],gorilla:[12/314,12/314,290/314,290/314],mole:[12/314,12/314,290/314,290/314],cobra:[12/256,12/256,232/256,232/256],giant:[12/224,12/224,200/224,200/224]};\nconst sizes={capybara:208,wolf:192,tiger:192,dragon:176,eagle:160,hornet:104,gorilla:208,cobra:160,giant:208};\n'}, {'before': " else if(kind==='cobra'){const center=(p.left+p.right)/2;if(elapsed<arrival){x=lerp(470,center,elapsed/arrival);y=p.y;}else{x=center+Math.sin(t*1.05)*(p.right-p.left)/2;const phase=t%5;y=p.y+(phase>=4?Math.sin((phase-4)*Math.PI)*65:0);pose=phase>=4?(Math.floor(t/5)%2?'sweep':'poison'):Math.cos(t*1.05)<0?'back':'walk';}if(elapsed<arrival)pose='walk';}\n", 'after': " else if(kind==='capybara'){const center=(p.left+p.right)/2;if(elapsed<arrival){x=lerp(470,center,elapsed/arrival);y=p.y;flip=true;pose='run';}else{const phase=t%5;x=center+Math.sin(t*1.05)*(p.right-p.left)/2;y=p.y+(phase>=4?Math.sin((phase-4)*Math.PI)*65:0);flip=Math.cos(t*1.05)<0;pose=phase>=4?'attack':'run';}}\n else if(kind==='cobra'){const center=(p.left+p.right)/2;if(elapsed<arrival){x=lerp(470,center,elapsed/arrival);y=p.y;}else{x=center+Math.sin(t*1.05)*(p.right-p.left)/2;const phase=t%5;y=p.y+(phase>=4?Math.sin((phase-4)*Math.PI)*65:0);pose=phase>=4?(Math.floor(t/5)%2?'sweep':'poison'):Math.cos(t*1.05)<0?'back':'walk';}if(elapsed<arrival)pose='walk';}\n"}], 'game/ranking-core.js': [{'before': "export const RANKING_MONSTERS = Object.freeze(['wolf','tiger','mole','dragon','eagle','cobra','gorilla','giant','hornet','raven']);\n", 'after': "export const RANKING_MONSTERS = Object.freeze(['capybara','wolf','tiger','mole','dragon','eagle','cobra','gorilla','giant','hornet','raven']);\n"}], 'domain.cjs': [{'before': 'const ITEM_NAMES={', 'after': "const ITEM_NAMES={capybaraOranges:'水豚橘',"}, {'before': 'const ITEMS=Object.freeze([', 'after': "const ITEMS=Object.freeze(['capybaraOranges',"}], 'chests.cjs': [{'before': 'const MONSTERS=Object.freeze({', 'after': "const MONSTERS=Object.freeze({capybara:'暴走水豚王',"}, {'before': " if(kind==='hornet')", 'after': " if(kind==='capybara')return[kind,{dropRate:5,coins:{enabled:true,min:1,max:100},items:[]}];\n if(kind==='hornet')"}, {'before': ' const other={', 'after': " const other={capybaraOranges:['水豚橘','capybara_orange'],"}], 'refinement-stone-rewards.cjs': [{'before': "id!=='raven'&&!Object.hasOwn(raw.chests,id)", 'after': "!['raven','capybara'].includes(id)&&!Object.hasOwn(raw.chests,id)"}], 'encounters.cjs': [{'before': 'const NAMES={', 'after': "const NAMES={capybara:'暴走水豚王',"}, {'before': 'const DEFAULTS={', 'after': 'const DEFAULTS={\n capybara:{enabled:true,home:scope(true,3,5),visit:scope(false,3,0)},'}, {'before': " if(['wolf','tiger'].includes(kind)&&out.home.enabled)", 'after': " if(kind==='capybara'&&(out.home.minLevel<3||out.visit.enabled))D.fail('invalid-argument','水豚僅能在自家三級以上雞舍出現');\n if(['wolf','tiger'].includes(kind)&&out.home.enabled)"}, {'before': ' return result;\n}', 'after': " for(let level=3;level<=5;level++){const total=['raven','capybara'].reduce((n,id)=>n+(available(result[id],'home',level)?result[id].home.rate:0),0);if(total>100+1e-9)D.fail('invalid-argument','蝕月烏鴉與水豚合計機率不可超過100%');}\n return result;\n}"}, {'before': ' return{monsters,notes};', 'after': " if(!Object.hasOwn(saved,'capybara')&&[3,4,5].some(level=>['raven','capybara'].reduce((n,id)=>n+(available(monsters[id],'home',level)?monsters[id].home.rate:0),0)>100+1e-9)){monsters.capybara.home.enabled=false;notes.push('舊鴉王機率已滿，水豚暫未啟用；請先審查設定。');}\n return{monsters,notes};"}, {'before': 'module.exports={NAMES,', 'after': "function rollHomeSpecial(settings,place,level,random,{ravenEligible=false,capybaraEligible=false}={}){\n if(place!=='home')return null;\n const selected=['raven','capybara'].filter(id=>(id==='raven'?ravenEligible:capybaraEligible)&&available(settings.monsters[id]??DEFAULTS[id],place,level));\n if(!selected.length)return null;\n let roll=random()*100;\n for(const id of selected){roll-=(settings.monsters[id]??DEFAULTS[id])[place].rate;if(roll<0)return id;}\n return null;\n}\nmodule.exports={rollHomeSpecial,NAMES,"}], 'farm-combat.cjs': [{'before': 'const CONFIG={', 'after': "const CONFIG={capybara:{health:70000,durationMs:60000,flightMs:5000,item:'capybaraOranges',penalty:0},"}, {'before': '  const config=CONFIG[kind];', 'after': "  const config=CONFIG[kind];\n  if(kind==='capybara'&&session?.capybaraProtocol!==1)D.fail('failed-precondition','請更新遊戲後再挑戰水豚');"}, {'before': '  const raven=ravenEligible?Encounters.rollRaven(settings,place,farm.coopLevel||1,random):null;', 'after': "  const capybaraEligible=action==='homeEncounter'&&!requested&&!clearedHome&&place==='home'&&session?.capybaraProtocol===1&&(farm.coopLevel||1)>=3;\n  const raven=Encounters.rollHomeSpecial(settings,place,farm.coopLevel||1,random,{ravenEligible,capybaraEligible});"}, {'before': "['dragon','eagle','cobra','giant','hornet','wolf','tiger','gorilla','mole'].includes(next.kind)", 'after': "['capybara','dragon','eagle','cobra','giant','hornet','wolf','tiger','gorilla','mole'].includes(next.kind)"}], 'farm-transactions.cjs': [{'before': '    next.session.ravenProtocol=p.ravenProtocol===1&&p.inputProtocol===1?1:0;', 'after': '    next.session.ravenProtocol=p.ravenProtocol===1&&p.inputProtocol===1?1:0;\n    next.session.capybaraProtocol=p.capybaraProtocol===1&&p.inputProtocol===1?1:0;'}, {'before': 'ravenProtocol:session.ravenProtocol||0,combatProtocol:', 'after': 'ravenProtocol:session.ravenProtocol||0,capybaraProtocol:session.capybaraProtocol||0,combatProtocol:'}, {'before': '    const otherPrices={', 'after': '    const otherPrices={capybaraOranges:1000,'}], 'reporting.cjs': [{'before': 'const MONSTERS=Object.freeze({', 'after': "const MONSTERS=Object.freeze({capybara:'暴走水豚王',"}, {'before': "['eagle','dragon','gorilla','cobra','mole','giant','hornet','raven']", 'after': "['capybara','eagle','dragon','gorilla','cobra','mole','giant','hornet','raven']"}]}, 'newFiles': {}, 'playerFiles': {'assets/farm/cache-manifest.json': '4af4f7a4ec2c9f60ea9149b12173fdc576e1e72bd181549196d6fc549c40e761', 'assets/farm/capybara/v1/orange.webp': '6843ce90feb709329f676b7e2affd1172bc6b296f95fee6df880d15ccb0e6c16', 'assets/farm/capybara/v1/sheet.json': '221d2ac5bd49307ab6e4085d2d4f8ad50254cf0002d35128da57740b1d81652f', 'assets/farm/capybara/v1/sheet.webp': '5c81188d4cc9df58b0d24093c743ef6a813f62ec8aa9061362258d9886fa6eaf', 'assets/farm/catalog/v1/capybara_orange.webp': '054c92713c9ce82daf68bd65ca13a3c9cf5ba0feb9ce6902d914a39de8214407', 'js/farm/MyFarmScene.js': 'c271c4ffa9355416be81d93dacbc1a096809ad41f008ebcfbc0ba9464a889ccc', 'js/farm/ShopScene.js': 'f72ee19c4dfbe3dad1b523a3c462d876932583b27c79f42b2834b519c75bfb28', 'js/farm/WarehouseScene.js': '4be37d3a13fad0b2a67a617d9b4a235f7bc3e2f146ac2cf8b899a612e83f2604', 'js/farm/art-cache-revision.js': '826a8779e388172e2fb7bcc13b25fdcbf52521990505455427ab4084cb0ded51', 'js/farm/asset-manifest.js': 'bd1c7fb9ea556a6e4ffce4781f9c5d0ac1e9c259ca7f27d7233062b298e01cd2', 'js/farm/assets.js': '63a66c83c75d604d1c766527ff025cb0a78f9e461c6b031bd73563dd0f3808fd', 'js/farm/battle-page-client.js': '8a4e2f1e507490db129938ea06e3a7b604fe2e35db610732a7278eed8c5bc53e', 'js/farm/battle-reward.js': '3827a30c864bad68528545f634892ffa94f8ed63ed8161213642b874c2dcb0b8', 'js/farm/capybara.js': '3b9d8396cf55ea5a9e3bc5756a5f05d5d1581b0faf1b0a7859ef4dce8a5ade4d', 'js/farm/catalog-art.js': '4c4c72d63c1c6628c8a7da3ba2f83846282e254ee8aa0dc44bb50988b078e65b', 'js/farm/chest-ui.js': '0b6f78fa4134276c1e25a62204294bac673ff8d7e327753d951cf5a31796a7f3', 'js/farm/client-release.js': '545cf7363e830186fb1d8ae4458f227b2ef7cfeb46cc3fd2c609d837fd592219', 'js/farm/combat-rules.js': '139e69571a0ed30fc699880f472613ea517d387865a7fbc8b13709579f9284ec', 'js/farm/entry-encounter.js': '8f2cbcb76b8eaea606aa19612983da958c751e525ed4639bc641b49e470cc839', 'js/farm/hen-navigation.js': '67d3c7764c872b8eebc954f34df97a68ded9aeed857e3d8e0ded25b79b67f798', 'js/farm/hud-ui.js': '8675758dc0cc5d86903a514a14ff58bd6090a0233064ec5ac72dda6f72e16027', 'js/farm/inventory-core.js': '99769884db3f29f19fcb598e02d7ccca72149795f5b0ebbbb2f36fe945d5c8b4', 'js/farm/pending-battle.js': 'b579b212646f67c9f7e704f4790b9d2d98bd1bd5b862bcf23e98a4a5ce3a08e5', 'js/farm/ranking-core.js': '7e13f5696b1b4561ea3f6f6b8340adb5343a6360c6509230fc6cfcda0cb2b561', 'js/farm/scenery.js': 'e8dee1de9c1453d6e9eb74c392b21a19678b4b00ede9baa325222974405a8b09', 'js/farm/verified-combat.js': '2f63af6ec0b542c52608b249f68c8e0cca013021ff70db8b03e79a37072533cf'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'backendTestsPassed': 34, 'frontendTestsPassed': 6, 'phaserBrowserPassed': True, 'existingTheftChestPreserved': True, 'existingPlaytimePreserved': True}}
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
 if chest is not None and chest.get('dropRate')!=5:raise Stop('EXISTING_CAPYBARA_CHEST_OVERRIDE_REQUIRES_REVIEW')
 combat=docs.get('ops_game_config/combat',{}).get('monsters',{}).get('capybara')
 if combat is not None and combat!={'hp':70000}:raise Stop('EXISTING_CAPYBARA_HEALTH_OVERRIDE_REQUIRES_REVIEW')
 monsters=docs.get('ops_game_config/encounters',{}).get('monsters',{})
 capy=monsters.get('capybara')
 expected={'enabled':True,'home':{'enabled':True,'minLevel':3,'rate':5},'visit':{'enabled':False,'minLevel':3,'rate':0}}
 if capy is not None and capy!=expected:raise Stop('EXISTING_CAPYBARA_ENCOUNTER_OVERRIDE_REQUIRES_REVIEW')
 raven=monsters.get('raven',{})
 if raven.get('enabled',True) and raven.get('home',{}).get('enabled',True) and raven.get('home',{}).get('rate',5)>95:raise Stop('EXISTING_RAVEN_RATE_LEAVES_NO_CAPYBARA_WINDOW')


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
 print('八個 Functions 後檢通過；單次發布暴走水豚王玩家前端',flush=True)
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
  data=cloud.archive(row);patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-before.zip')).write_bytes(data);(out/(prefix+'-new.zip')).write_bytes(patched);w.save(out/(prefix+'-before.private.json'),row)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'CAPYBARA_RELEASE_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?capybara_release='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,hosting=backend_checks(out,p,w,cloud);controls_unchanged=controls(cloud,w)==p['controls'];current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and controls_unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'CAPYBARA_RELEASE_VERIFIED' if passed else 'CAPYBARA_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'controlsProjectIamAndRulesUnchanged':controls_unchanged,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) else None,'playerAssetWritesByTool':False,'automaticRetry':False,'automaticRollback':False,'monster':'暴走水豚王','health':70000,'durationSeconds':60,'minimumCoopLevel':3,'homeOnly':True,'spawnChancePercent':5,'orangeQuantity':1,'orangeSellPrice':1000,'chestDropChancePercent':5,'existingTheftAndPlaytimeSourcesPreserved':True,'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed


def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_CAPYBARA_RELEASE_APPROVAL')!='APPROVE_CAPYBARA_EIGHT_FUNCTIONS_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-capybara-1b3f4aa-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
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
