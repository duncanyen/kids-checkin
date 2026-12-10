#!/usr/bin/env python3
"""Player card admin and card gift rewards: four existing source-only Functions, bounded Admin Hosting, two player files; no player card writes by deployment."""
import urllib.error
import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,zipfile
from pathlib import Path
COMMIT='b01bbdd5b678d623bf7f3d293463ae248d78093a'
PROJECT='homebasedb'
TARGETS=[('asia-east1', 'gameOpsAdmin'), ('asia-east1', 'gameOpsRedeem'), ('asia-southeast1', 'gameOpsAdmin'), ('asia-southeast1', 'gameOpsRedeem')]
PLAYER_BASE='64d1cab1a4b8f5a48bbd72cb5604cc5d95fddb92'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
SPEC={'schema': 1, 'playerBase': '64d1cab1a4b8f5a48bbd72cb5604cc5d95fddb92', 'targetFiles': {'gameOpsAdmin': ['domain.cjs', 'service.cjs'], 'gameOpsRedeem': ['domain.cjs', 'service.cjs']}, 'patches': {'domain.cjs': [{'before': "const kind=enumValue(r.kind,['coins','eggs','chicken','item']);", 'after': "const kind=enumValue(r.kind,['coins','eggs','chicken','item','card']);"}, {'before': "if(kind==='coins')return{kind,amount};", 'after': "if(kind==='coins')return{kind,amount};\n        if(kind==='card')return{kind,cardId:id(r.cardId),tier:integer(r.tier,0,4),amount};"}, {'before': 'const additions=rewards(value),result=structuredClone(farm);', 'after': "const additions=rewards(value),result=structuredClone(farm);\n    if(additions.some(r=>r.kind==='card'))fail('failed-precondition','圖鑑卡須由專用發放流程處理');"}], 'service.cjs': [{'before': 'const value=isGift?D.gift(payload):D.announcement(payload);', 'after': "const value=isGift?D.gift(payload):D.announcement(payload);\n        if(isGift)await require('./card-adjustments.cjs').validate(value.rewards);"}, {'before': "if(action==='cardConfig')return require('./cards.cjs').adminRead(db);", 'after': "if(action==='playerCardCollection')return require('./admin-player-cards.cjs').read({db,payload});\n        if(action==='cardConfig')return require('./cards.cjs').adminRead(db);"}, {'before': "if(action==='saveCardConfig')return await require('./cards.cjs').adminSave", 'after': "if(action==='setPlayerCardCounts')return await require('./admin-player-cards.cjs').write({db,uid,payload,requestId,stamp:now()});\n            if(action==='saveCardConfig')return await require('./cards.cjs').adminSave"}, {'before': 'return{coins:{enabled:true},eggs:', 'after': "return{...await require('./card-adjustments.cjs').rewardCatalog(),coins:{enabled:true},eggs:"}, {'before': 'limits:{coins:1000000,eggs:1000,chicken:20,item:1000}', 'after': 'limits:{coins:1000000,eggs:1000,chicken:20,item:1000,card:1000}'}, {'before': 'const awarded=await D.award(cardFarm,g.rewards,stamp,{allowRefinementStones:!!stoneReward});', 'after': "const normalRewards=g.rewards.filter(r=>r.kind!=='card');\n                let awarded=normalRewards.length?await D.award(cardFarm,normalRewards,stamp,{allowRefinementStones:!!stoneReward}):structuredClone(cardFarm);\n                const cardGrant=await require('./card-adjustments.cjs').grant({db,t,actor:current,farm:awarded,stamp,rewards:g.rewards});\n                Object.assign(awarded,Object.fromEntries(Object.entries(cardGrant.patch).map(([key,value])=>[key.slice(5),value])));"}, {'before': '                weaponWrite();\n                t.update(ownerRef,{farm:awarded});', 'after': '                cardGrant.commit();weaponWrite();\n                t.update(ownerRef,{farm:awarded});'}]}, 'newFiles': {'admin-player-cards.cjs': "/** Called only after createService.admin verifies current Auth admin claims. */\nconst D=require('./domain.cjs'),Cards=require('./cards.cjs'),Adjust=require('./card-adjustments.cjs');\nasync function scope(t,db,payload){\n const profileId=D.id(payload.uid),groupId=D.id(payload.groupId);\n const profile=await t.get(db.doc('users/'+profileId));\n if(!profile.exists)D.fail('not-found','找不到玩家');\n const accountId=D.id(profile.data().accountId),group=await t.get(db.doc('groups/'+groupId));\n if(!group.exists||!group.data().members?.includes(accountId))D.fail('failed-precondition','玩家不在指定群組');\n const farmRef=db.doc(`groups/${groupId}/users/${accountId}`),owner=await t.get(farmRef);\n if(!owner.data()?.farm)D.fail('failed-precondition','指定群組尚無農場');\n return{actor:{uid:profileId,groupId,accountId},farm:owner.data().farm,farmRef,groupName:group.data().name||groupId};\n}\nasync function read({db,payload}){\n return db.runTransaction(async t=>{\n  const s=await scope(t,db,payload),current=await Cards.state(t,db,s.actor),m=await import('./game/card-catalog.js');\n  return{...current,groupName:s.groupName,types:Object.values(m.CARD_TYPES),rarities:m.CARD_RARITIES,effects:m.cardEffects(current.cards),maxCopies:Cards.MAX_COPIES};\n });\n}\nasync function write({db,uid,payload,requestId,stamp}){\n const reason=D.text(payload.reason,500),fingerprint=D.fingerprint({action:'setPlayerCardCounts',payload});\n return db.runTransaction(async t=>{\n  const receipt=db.doc('ops_admin_requests/'+D.hash(uid+':'+requestId)),prior=await t.get(receipt);\n  if(prior.exists){if(prior.data().fingerprint!==fingerprint)D.fail('invalid-argument','請求識別碼已用於其他操作');return{...prior.data().response,replayed:true};}\n  const s=await scope(t,db,payload);\n  const prepared=await Adjust.prepare({db,t,actor:s.actor,farm:s.farm,stamp,set:{cardId:payload.cardId,counts:payload.counts,expectedRevision:payload.expectedRevision}});\n  const response={uid:s.actor.uid,accountId:s.actor.accountId,groupId:s.actor.groupId,cardId:payload.cardId,counts:prepared.result.cards[payload.cardId],revision:prepared.result.revision,effects:prepared.result.effects};\n  prepared.commit();if(Object.keys(prepared.patch).length)t.update(s.farmRef,prepared.patch);\n  t.create(db.doc('ops_audit/player-cards-'+D.hash(uid+':'+requestId)),{action:'setPlayerCardCounts',adminUid:uid,target:Cards.ownerPath(s.actor),createdAt:stamp,reason,requestId,result:'success',before:{cards:prepared.before.cards,revision:prepared.before.revision},after:response});\n  t.create(receipt,{fingerprint,response,createdAt:stamp});return response;\n });\n}\nmodule.exports={read,write};\n", 'card-adjustments.cjs': "/** Internal transactional card grants/adjustments; no callable or client write path. */\nconst D=require('./domain.cjs'),Cards=require('./cards.cjs');\nconst catalog=()=>import('./game/card-catalog.js');\nasync function validate(rewards){\n const m=await catalog();\n for(const r of rewards.filter(r=>r.kind==='card')){\n  if(!Object.hasOwn(m.CARD_TYPES,r.cardId))D.fail('invalid-argument','未知圖鑑卡');\n  D.integer(r.tier,0,m.CARD_RARITIES.length-1);D.integer(r.amount,1,1000);\n }\n}\nasync function prepare({db,t,actor,farm,stamp,rewards=[],set}){\n const m=await catalog(),current=await Cards.state(t,db,actor),next=structuredClone(current);\n if(set){\n  if(!Object.hasOwn(m.CARD_TYPES,set.cardId))D.fail('invalid-argument','未知圖鑑卡');\n  if(D.integer(set.expectedRevision,0,Number.MAX_SAFE_INTEGER-1)!==current.revision)D.fail('failed-precondition','圖鑑卡已變動，請重新讀取後再修改');\n  if(!Array.isArray(set.counts)||set.counts.length!==m.CARD_RARITIES.length)D.fail('invalid-argument','請提供各階級完整數量');\n  next.cards[set.cardId]=set.counts.map(n=>D.integer(n,0,Cards.MAX_COPIES));\n }else{\n  await validate(rewards);\n  for(const r of rewards.filter(r=>r.kind==='card'))next.cards[r.cardId][r.tier]+=r.amount;\n }\n if(Object.values(next.cards).some(counts=>counts.some(n=>!Number.isSafeInteger(n)||n>Cards.MAX_COPIES)))D.fail('resource-exhausted','圖鑑卡數量已達上限，操作未執行');\n for(const [id,counts]of Object.entries(next.cards))for(let tier=0;tier<counts.length;tier++)if(counts[tier]>0)next.unlocked[id][tier]=true;\n const beforeEffects=m.cardEffects(current.cards),afterEffects=m.cardEffects(next.cards),P=await import('./game/poultry.js');\n const changed=D.fingerprint(beforeEffects)!==D.fingerprint(afterEffects);\n const patch={...(changed?P.changeProductionSpeed({...farm,cardProductionSpeedBp:beforeEffects.productionSpeedBp,cardDirtReductionBp:beforeEffects.dirtReductionBp},afterEffects.productionSpeedBp,stamp):{}),'farm.cardProductionSpeedBp':afterEffects.productionSpeedBp,'farm.cardDirtReductionBp':afterEffects.dirtReductionBp};\n next.revision++;next.updatedAt=stamp;\n return{before:current,result:{...next,effects:afterEffects},patch,commit:()=>t.set(db.doc(Cards.ownerPath(actor)),next)};\n}\nasync function grant(options){\n const rewards=options.rewards.filter(r=>r.kind==='card');\n if(!rewards.length)return{patch:{},commit:()=>{},result:null};\n return prepare({...options,rewards});\n}\nasync function rewardCatalog(){const m=await catalog();return{cards:Object.values(m.CARD_TYPES).map(v=>({key:v.id,name:v.name,enabled:true})),cardRarities:m.CARD_RARITIES.map((v,tier)=>({tier,name:v.name}))};}\nmodule.exports={validate,prepare,grant,rewardCatalog};\n"}, 'playerFiles': {'js/farm/operations-rewards.js': '13658053677729960a0771119e85bf4edc7d3d6e6e1acd04ff8c8a6aaa46a41a', 'js/farm/client-release.js': '4a72c5803f9ea1353833a588fa07788849fc480f51b0952efce2424a02a00726'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'backendTestsPassed': 129, 'adminBrowserPassed': True, 'mobileWidthsTested': [320, 390]}}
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
 z,rows=w.zip_entries(data);files=SPEC['targetFiles'][name];added=SPEC['newFiles']
 with z:
  names={r.filename for r in rows}
  if not set(files)<=names:raise Stop('SOURCE_MODULE_MISSING:'+name)
  if set(added)&names:raise Stop('CARD_MODULE_ALREADY_EXISTS_REVIEW_REQUIRED')
  changed={}
  for required,tokens in {'cards.cjs':['MAX_COPIES','async function state('],'game/card-catalog.js':['clean_hen','dirtReductionBp']}.items():
   if required not in names or any(token not in z.read(required).decode('utf-8') for token in tokens):raise Stop('CURRENT_CARD_BACKEND_REQUIRED:'+name+':'+required)
  for file in files:
   text=z.read(file).decode('utf-8')
   for chunk in replacements[file]:
    if not chunk['before'] or text.count(chunk['before'])!=1:raise Stop('UNREVIEWED_SOURCE_CONTEXT:'+name+':'+file)
    text=text.replace(chunk['before'],chunk['after'],1)
   changed[file]=text.encode()
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as dest:
   for row in rows:dest.writestr(copy.copy(row),changed.get(row.filename,z.read(row)))
   for file,text in added.items():
    info=zipfile.ZipInfo(file,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;dest.writestr(info,text.encode())
 result=buf.getvalue();before=w.archive_map(data);after=w.archive_map(result)
 if set(after)-set(before)!=set(added) or set(before)-set(after) or {p for p in before if before[p]!=after[p]}!=set(files):raise Stop('SOURCE_CHANGE_SCOPE_NOT_EXACT')
 return result,after

def project_policy(w):
 raw=json.loads(w.run(['gcloud','projects','get-iam-policy',PROJECT,'--format=json']))
 return w.digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in raw.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':raw.get('auditConfigs',[])})

def controls(cloud,w):
 # Five fixed control documents, zero player document reads. Never write Firestore.
 docs={}
 for name in ['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat']:
  cloud.refresh()
  req=urllib.request.Request('https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,
   headers={'Authorization':'Bearer '+cloud.token,'X-Goog-User-Project':PROJECT})
  with cloud.opener.open(req,timeout=45) as r:data=r.read(2*1024*1024)
  docs[name]=json.loads(data)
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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish player card management gift reward labels\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/admin-player-cards-'+commit,commit)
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
 print('四個Functions及營運中心後檢通過；發布兩檔玩家禮包獎勵文字',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 import shutil
 if shutil.disk_usage(out).free<256*1024*1024:raise Stop('LOCAL_DISK_FREE_BELOW_256MB_CLEAN_CACHE_FIRST')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 cardsBaseline=card_status(cloud); admin_prepare(out,w); player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);(out/(prefix+'-before.zip')).write_bytes(data);w.save(out/(prefix+'-before.private.json'),row)
  patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-new.zip')).write_bytes(patched)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'adminPlanSha256':sha((out/'admin/plan.private.json').read_bytes()),'main':main,'controls':control,'cardConfigBaseline':cardsBaseline,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'ADMIN_PLAYER_CARDS_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':4,'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
 print(json.dumps(json.loads((out/'summary.json').read_text()),ensure_ascii=False,indent=2))

def bindings(out):
 read_spec(out);w=load(out);p=json.loads((out/'plan.private.json').read_text())
 if p.get('project')!=PROJECT or p.get('candidate')!=COMMIT or p.get('main')!=PLAYER_BASE or not re.fullmatch('[a-f0-9]{40}',p.get('publicationCommit','')) or p.get('toolSha256')!=sha(Path(__file__).read_bytes()) or w.digest(p)!=(out/'plan.sha256').read_text().strip() or [(x['region'],x['function']) for x in p['targets']]!=TARGETS:raise Stop('PLAN_OR_TOOL_CHANGED')
 replacements=SPEC['patches']
 for x in p['targets']:
  prefix=x['region']+'-'+x['function'];old=(out/(prefix+'-before.zip')).read_bytes();new=(out/(prefix+'-new.zip')).read_bytes();before=json.loads((out/(prefix+'-before.private.json')).read_text());rebuilt,manifest=patch_archive(old,replacements,w,x['function'])
  if sha(old)!=x['beforeSha256'] or sha(new)!=x['newSha256'] or sha(rebuilt)!=x['newSha256'] or manifest!=x['manifest'] or w.digest(w.canonical(before))!=x['metadataHash']:raise Stop('PRIVATE_BASELINE_CHANGED')
 validate_player(out,p,w)
 if sha((out/'admin/plan.private.json').read_bytes())!=p['adminPlanSha256']:raise Stop('ADMIN_PLAN_CHANGED')
 admin_validate(out)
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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?cards_release='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,_=backend_checks(out,p,w,cloud);hosting=admin_postcheck(out);cards_now=card_status(cloud);card_unchanged=cards_now==p['cardConfigBaseline'];controls_unchanged=controls(cloud,w)==p['controls'];current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and controls_unchanged and card_unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'ADMIN_PLAYER_CARDS_RELEASE_VERIFIED' if passed else 'ADMIN_PLAYER_CARDS_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingVerified':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'refinementControlsAndProjectIamUnchanged':controls_unchanged,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) else None,'playerDataWrites':False,'automaticRetry':False,'automaticRollback':False,'manualBrowserAcceptance':'PENDING','cardDropConfig':cards_now,'cardDropConfigUnchanged':card_unchanged,'featureActivation':False,'output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_ADMIN_PLAYER_CARDS_RELEASE_APPROVAL')!='APPROVE_ADMIN_PLAYER_CARDS_FOUR_FUNCTIONS_ADMIN_THEN_TWO_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')

 if card_status(cloud)!=p['cardConfigBaseline']:raise Stop('CARD_CONFIG_CHANGED_SINCE_PREPARE')
 admin_validate(out);rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-admin-player-cards-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH')
  w.reserve(out/(prefix+'-attempt.json'),{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True);source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(out/(prefix+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
 if card_status(cloud)!=p['cardConfigBaseline']:raise Stop('CARD_CONFIG_CHANGED_DURING_DEPLOYMENT')
 admin_execute(out)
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

def firestore_value(v):
 if 'mapValue' in v:return {k:firestore_value(x) for k,x in v['mapValue'].get('fields',{}).items()}
 if 'arrayValue' in v:return [firestore_value(x) for x in v['arrayValue'].get('values',[])]
 for kind in ['booleanValue','stringValue','nullValue','timestampValue']:
  if kind in v:return v[kind]
 for kind in ['integerValue','doubleValue']:
  if kind in v:return float(v[kind])
 raise Stop('UNKNOWN_CARD_CONFIG_VALUE')

def card_status(cloud,require_closed=False):
 raw=read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/ops_game_config/cards',optional=True)
 if raw is None:raise Stop('EXISTING_CARD_CONFIG_REQUIRED')
 value={k:firestore_value(v) for k,v in raw.get('fields',{}).items()}
 drops=value.get('drops');selection=value.get('selection')
 if selection is None:selection='independent'
 if type(value.get('enabled')) is not bool or not isinstance(drops,dict) or selection not in ['independent','shared']:raise Stop('INVALID_EXISTING_CARD_CONFIG')
 if set(drops)-{'harvest_hen','clean_hen'}:raise Stop('UNSUPPORTED_CARD_TYPE_REVIEW_REQUIRED')
 integer=lambda n:isinstance(n,(int,float)) and not isinstance(n,bool) and 0<=n<=10000 and n==int(n)
 total=0
 for card,row in drops.items():
  if row is None:continue
  if not isinstance(row,dict) or not integer(row.get('chanceBp')):raise Stop('INVALID_EXISTING_CARD_CHANCE:'+card)
  weights=row.get('tierWeights')
  if not isinstance(weights,list) or len(weights)!=5 or not all(integer(n) for n in weights) or sum(weights)!=10000 or weights[3] or weights[4]:raise Stop('INVALID_EXISTING_CARD_TIER_WEIGHTS:'+card)
  total+=row['chanceBp']
 if selection=='shared' and total>10000:raise Stop('INVALID_EXISTING_SHARED_CARD_TOTAL')
 if require_closed and value['enabled']:raise Stop('CARD_DROPS_NOT_CLOSED')
 approved=drops=={'harvest_hen':{'chanceBp':250,'tierWeights':[9000,900,100,0,0]},'clean_hen':{'chanceBp':250,'tierWeights':[9000,900,100,0,0]}} and selection=='shared'
 clean=drops.get('clean_hen') or {}
 return {'enabled':value['enabled'],'revision':value.get('revision'),'stored':True,'selection':selection,'drops':drops,'approvedRates':approved,'cleanCardDropEnabled':value['enabled'] and clean.get('chanceBp',0)>0,'configurationSha256':sha(json.dumps(raw,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())}

HOSTING_SOURCE='#!/usr/bin/env python3\n"""Private four-file card Admin Hosting overlay; preserve all other live files and Hosting configuration."""\nimport argparse, datetime, gzip, hashlib, json, os, re, subprocess, time\nimport urllib.error, urllib.parse, urllib.request\nfrom pathlib import Path\nPROJECT = \'homebasedb\'\nBASE = \'https://firebasehosting.googleapis.com/v1beta1/\'\nCOMMIT=\'b01bbdd5b678d623bf7f3d293463ae248d78093a\'\nFILES = {}\nSTYLE_APPEND=\'\\n.reward-row.has-card-reward{grid-template-columns:100px minmax(120px,1fr) 85px 85px auto}@media(max-width:760px){.reward-row.has-card-reward{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.reward-row.has-card-reward>button{grid-column:2}}\\n\\n.player-card-summaries{display:grid;gap:10px}.player-card-summary{padding:12px;border:1px solid var(--border);border-radius:8px}.player-card-counts{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;margin:10px 0}.player-card-counts div{min-width:0}.player-card-counts dt{font-size:12px;color:var(--muted)}.player-card-counts dd{margin:0;font-weight:650;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}\\n\'\nPATCHES={\'app.js\': [{\'before\': "function rewardRow(initial={kind:\'coins\',amount:100}){\\n    const row=node(\'div\',undefined,\'reward-row\'),kind=node(\'select\'),target=node(\'select\'),amount=node(\'input\');amount.type=\'number\';amount.min=\'1\';amount.required=true;amount.value=initial.amount;amount.setAttribute(\'aria-label\',\'獎勵數量\');kind.setAttribute(\'aria-label\',\'獎勵種類\');target.setAttribute(\'aria-label\',\'獎勵項目\');\\n    fillSelect(kind,{coins:\'金幣\',eggs:\'雞蛋\',chicken:\'母雞\',item:\'遊戲道具\'});\\n    const future=node(\'option\',\'寶石（遊戲模型未支援）\');future.disabled=true;kind.append(future);kind.value=initial.kind;\\n    function targets(){\\n        target.replaceChildren();target.hidden=kind.value===\'coins\';\\n        const values=kind.value===\'eggs\'?catalog.eggs:kind.value===\'chicken\'?catalog.chickens:catalog.items;\\n        for(const item of values||[]){const option=node(\'option\',(item.name||item.key)+(item.enabled?\'\':`（${item.reason}）`));option.value=item.key;option.disabled=!item.enabled;target.append(option);}\\n        if(initial.breed||initial.itemKey)target.value=initial.breed||initial.itemKey;\\n        amount.max=String(catalog.limits[kind.value]);\\n    }\\n    kind.onchange=()=>{initial={};targets();};targets();\\n    row.append(kind,target,amount,button(\'移除\',()=>row.remove()));row.read=()=>({kind:kind.value,amount:Number(amount.value),...(kind.value===\'eggs\'||kind.value===\'chicken\'?{breed:target.value}:kind.value===\'item\'?{itemKey:target.value}:{})});return row;\\n}\\n", \'after\': "function rewardRow(initial={kind:\'coins\',amount:100}){\\n    const row=node(\'div\',undefined,\'reward-row\'),kind=node(\'select\'),target=node(\'select\'),rarity=node(\'select\'),amount=node(\'input\');amount.type=\'number\';amount.min=\'1\';amount.required=true;amount.value=initial.amount;amount.setAttribute(\'aria-label\',\'獎勵數量\');kind.setAttribute(\'aria-label\',\'獎勵種類\');target.setAttribute(\'aria-label\',\'獎勵項目\');\\n    fillSelect(kind,{coins:\'金幣\',eggs:\'雞蛋\',chicken:\'母雞\',item:\'遊戲道具\',...(catalog.cards?{card:\'圖鑑卡\'}:{})});\\n    rarity.setAttribute(\'aria-label\',\'圖鑑卡階級\');for(const r of catalog.cardRarities||[]){const option=node(\'option\',r.name);option.value=String(r.tier);rarity.append(option);}\\n    const future=node(\'option\',\'寶石（遊戲模型未支援）\');future.disabled=true;kind.append(future);kind.value=initial.kind;\\n    function targets(){\\n        target.replaceChildren();target.hidden=kind.value===\'coins\';rarity.hidden=kind.value!==\'card\';row.classList.toggle(\'has-card-reward\',kind.value===\'card\');\\n        const values=kind.value===\'eggs\'?catalog.eggs:kind.value===\'chicken\'?catalog.chickens:kind.value===\'card\'?catalog.cards:catalog.items;\\n        for(const item of values||[]){const option=node(\'option\',(item.name||item.key)+(item.enabled?\'\':`（${item.reason}）`));option.value=item.key;option.disabled=!item.enabled;target.append(option);}\\n        if(initial.breed||initial.itemKey||initial.cardId)target.value=initial.breed||initial.itemKey||initial.cardId;rarity.value=String(initial.tier??0);\\n        amount.max=String(catalog.limits[kind.value]);\\n    }\\n    kind.onchange=()=>{initial={};targets();};targets();\\n    row.append(kind,target,rarity,amount,button(\'移除\',()=>row.remove()));row.read=()=>({kind:kind.value,amount:Number(amount.value),...(kind.value===\'eggs\'||kind.value===\'chicken\'?{breed:target.value}:kind.value===\'item\'?{itemKey:target.value}:kind.value===\'card\'?{cardId:target.value,tier:Number(rarity.value)}:{})});return row;\\n}\\n"}], \'management.js\': [{\'before\': "                farms.append(table([\'村落\',\'金幣\',\'雞隻\',\'雞舍\',\'操作\'],p.farms.map(f=>{\\n                    const adjust=button(\'調整金幣\',()=>{dialog.close();adjustCoins(p,f);});adjust.disabled=!f.hasFarm||f.coins===null;\\n                    return[f.groupName,f.hasFarm?(f.coins??\'數值需檢查\'):\'尚無農場\',f.hens??\'—\',f.coopLevel??\'—\',adjust];\\n                })));if(p.moreGroups)farms.append(node(\'p\',\'僅列出前 20 個村落，其他村落未載入。\',\'muted\'));fields.append(farms);\\n            },v=>({action:\'savePlayerControl\',value:{uid:p.uid,blocked:v.blocked===\'true\',notes:v.notes,reason:v.reason,expectedRevision:p.control.revision}}),\'確認更新這位玩家的營運功能與備註？\');\\n        }catch(error){status(error.message||\'玩家讀取失敗\',true);}\\n    }\\n    function adjustCoins(p,f){\\n", \'after\': "                farms.append(table([\'村落\',\'金幣\',\'雞隻\',\'雞舍\',\'操作\'],p.farms.map(f=>{\\n                    const adjust=button(\'調整金幣\',()=>{dialog.close();adjustCoins(p,f);});adjust.disabled=!f.hasFarm||f.coins===null;\\n                    const cards=button(\'圖鑑卡現況／修改\',()=>{dialog.close();void playerCards(p,f);});cards.disabled=!f.hasFarm;const actions=node(\'div\',undefined,\'actions\');actions.append(adjust,cards);\\n                    return[f.groupName,f.hasFarm?(f.coins??\'數值需檢查\'):\'尚無農場\',f.hens??\'—\',f.coopLevel??\'—\',actions];\\n                })));if(p.moreGroups)farms.append(node(\'p\',\'僅列出前 20 個村落，其他村落未載入。\',\'muted\'));fields.append(farms);\\n            },v=>({action:\'savePlayerControl\',value:{uid:p.uid,blocked:v.blocked===\'true\',notes:v.notes,reason:v.reason,expectedRevision:p.control.revision}}),\'確認更新這位玩家的營運功能與備註？\');\\n        }catch(error){status(error.message||\'玩家讀取失敗\',true);}\\n    }\\n    async function playerCards(p,f){\\n        status(\'正在讀取圖鑑卡…\');\\n        try{\\n            const collection=await api(\'playerCardCollection\',{uid:p.uid,groupId:f.groupId});status(\'\');\\n            edit(`圖鑑卡 · ${p.accountId} · ${collection.groupName}`,fields=>{\\n                fields.append(node(\'p\',`群組：${collection.groupId}。僅修改此農場；數量歸零保留曾解鎖紀錄，能力依現有持卡重新計算。`,\'full muted\'));\\n                const wrap=node(\'div\',undefined,\'full player-card-summaries\');\\n                for(const type of collection.types){\\n                    const counts=collection.cards[type.id],highest=counts.reduce((tier,n,i)=>n>0?i:tier,-1),summary=node(\'section\',undefined,\'player-card-summary\'),list=node(\'dl\',undefined,\'player-card-counts\');\\n                    summary.append(node(\'h3\',type.name));collection.rarities.forEach((rarity,tier)=>{const item=node(\'div\');item.append(node(\'dt\',rarity.name),node(\'dd\',String(counts[tier])));list.append(item);});\\n                    summary.append(list,node(\'p\',highest<0?\'尚未持有\':`目前能力：${type.effectLabel} ${type.effect===\'dirtReductionBp\'?\'−\':\'+\'}${type.values[highest]/100}%`,\'muted\'));wrap.append(summary);\\n                }fields.append(wrap);\\n                const select=input(fields,\'cardId\',\'調整卡片\',\'select\',collection.types[0].id,true,Object.fromEntries(collection.types.map(t=>[t.id,t.name])));\\n                const controls=collection.rarities.map((r,tier)=>{const control=input(fields,\'tier\'+tier,r.name+\'持有張數\',\'number\',collection.cards[select.value][tier]);control.min=\'0\';control.max=String(collection.maxCopies);control.step=\'1\';return control;});\\n                select.onchange=()=>controls.forEach((control,tier)=>control.value=collection.cards[select.value][tier]);\\n                input(fields,\'reason\',\'調整原因\',\'textarea\',\'\');\\n            },v=>({action:\'setPlayerCardCounts\',value:{uid:p.uid,groupId:f.groupId,cardId:v.cardId,counts:collection.rarities.map((_,i)=>Number(v[\'tier\'+i])),expectedRevision:collection.revision,reason:v.reason}}),payload=>`確認修改 ${p.accountId} 在「${collection.groupName}」的圖鑑卡數量為 ${payload.value.counts.join(\'／\')}？`);\\n        }catch(error){status(error.message||\'圖鑑卡讀取失敗\',true);}\\n    }\\n    function adjustCoins(p,f){\\n"}]}\n\nclass Stop(ValueError): pass\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n def redirect_request(self, *args): return None\nOPENER = urllib.request.build_opener(NoRedirect())\ndef sha(data): return hashlib.sha256(data).hexdigest()\ndef canonical(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(\',\', \':\')).encode()\ndef save(path, value): path.write_bytes(canonical(value)+b\'\\n\')\ndef reserve(path, value):\n with path.open(\'x\') as f:\n  json.dump(value, f); f.flush(); os.fsync(f.fileno())\ndef read(url, limit=4*1024*1024):\n request=urllib.request.Request(url, headers={\'Cache-Control\':\'no-cache\',\'Accept-Encoding\':\'identity\'})\n with OPENER.open(request, timeout=45) as response: data=response.read(limit+1)\n if len(data)>limit: raise Stop(\'RESPONSE_TOO_LARGE\')\n return data\ndef api(path, body=None, method=None, raw=False):\n url=path if path.startswith(\'https://\') else BASE+path\n host=urllib.parse.urlparse(url).hostname\n if host not in [\'firebasehosting.googleapis.com\',\'upload-firebasehosting.googleapis.com\']: raise Stop(\'UNEXPECTED_API_HOST\')\n token=subprocess.run([\'gcloud\',\'auth\',\'print-access-token\',\'--quiet\'], capture_output=True, text=True, check=True).stdout.strip()\n if not token: raise Stop(\'GCLOUD_LOGIN_REQUIRED\')\n data=body if raw else None if body is None else canonical(body)\n request=urllib.request.Request(url, data=data, method=method or (\'POST\' if data is not None else \'GET\'),\n  headers={\'Authorization\':\'Bearer \'+token,\'X-Goog-User-Project\':PROJECT,\'Content-Type\':\'application/octet-stream\' if raw else \'application/json\'})\n try:\n  with OPENER.open(request, timeout=90) as response: result=response.read(8*1024*1024+1)\n except urllib.error.HTTPError as error: raise Stop(\'HOSTING_API_HTTP_\'+str(error.code)) from None\n if len(result)>8*1024*1024: raise Stop(\'API_RESPONSE_TOO_LARGE\')\n return json.loads(result) if result.strip() else {}\ndef live():\n rows=api(\'sites/\'+PROJECT+\'/releases?pageSize=1\').get(\'releases\',[])\n if len(rows)!=1 or rows[0].get(\'type\')!=\'DEPLOY\': raise Stop(\'LIVE_RELEASE_NOT_CONFIRMED\')\n return rows[0]\ndef version_name(name):\n if not isinstance(name,str) or not re.fullmatch(\'sites/homebasedb/versions/[A-Za-z0-9_-]+\',name): raise Stop(\'VERSION_IDENTITY_MISMATCH\')\n return name\ndef file_map(name):\n version_name(name); rows={}; token=\'\'\n for _ in range(30):\n  result=api(name+\'/files?pageSize=1000\'+(\'&pageToken=\'+urllib.parse.quote(token,safe=\'\') if token else \'\'))\n  for row in result.get(\'files\',[]):\n   path=row.get(\'path\'); digest=row.get(\'hash\')\n   if not isinstance(path,str) or not path.startswith(\'/\') or path in rows or not re.fullmatch(\'[a-f0-9]{64}\',digest or \'\'): raise Stop(\'INVALID_VERSION_FILE\')\n   rows[path]=digest\n  token=result.get(\'nextPageToken\')\n  if not token: return rows\n raise Stop(\'FILE_PAGE_LIMIT\')\ndef public(name): return read(\'https://homebasedb.web.app/\'+name+\'?cards=\' +str(time.time_ns()))\ndef apply_patch(name,before):\n text=before.decode(\'utf-8\')\n for chunk in PATCHES.get(name,[]):\n  if text.count(chunk[\'before\'])!=1 or chunk[\'after\'] in text:raise Stop(\'LIVE_ADMIN_CONTEXT_CHANGED:\'+name)\n  text=text.replace(chunk[\'before\'],chunk[\'after\'],1)\n if name==\'styles.css\':\n  addition=STYLE_APPEND\n  if \'.player-card-summaries{\' in text or \'.reward-row.has-card-reward{\' in text:raise Stop(\'ADMIN_CARDS_STYLES_ALREADY_PRESENT\')\n  text+=addition\n elif name==\'app.js\':\n  text,n=re.subn(r"from [\'\\"]\\./management\\.js(?:\\?[^\'\\"]*)?[\'\\"]", "from \'./management.js?v=player-cards-v1\'",text)\n  if n!=1:raise Stop(\'ADMIN_MANAGEMENT_IMPORT_CONTEXT_CHANGED\')\n elif name==\'index.html\':\n  text,n=re.subn(r\'src="app\\.js(?:\\?[^\\"]*)?"\',\'src="app.js?v=player-cards-v1"\',text)\n  if n!=1:raise Stop(\'ADMIN_APP_SCRIPT_CONTEXT_CHANGED\')\n  text,n=re.subn(r\'href="styles\\.css(?:\\?[^\\"]*)?"\',\'href="styles.css?v=player-cards-v1"\',text)\n  if n!=1:raise Stop(\'ADMIN_STYLE_CONTEXT_CHANGED\')\n elif name!=\'management.js\':raise Stop(\'ADMIN_PATCH_SCOPE_INVALID\')\n return text.encode()\n\ndef validate(out):\n plan=json.loads((out/\'plan.private.json\').read_text())\n if plan.get(\'candidate\')!=COMMIT or plan.get(\'toolHash\')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/\'plan.sha256\').read_text().strip(): raise Stop(\'ADMIN_PLAN_OR_TOOL_CHANGED\')\n global FILES\n FILES=plan[\'changedFiles\']\n if set(FILES)!={\'management.js\',\'app.js\',\'index.html\',\'styles.css\'}:raise Stop(\'ADMIN_SCOPE_CHANGED\')\n for name, hashes in FILES.items():\n  before=(out/\'before\'/name).read_bytes();after=(out/\'after\'/name).read_bytes()\n  if sha(before)!=hashes[\'before\'] or apply_patch(name,before)!=after or sha(after)!=hashes[\'after\']: raise Stop(\'ADMIN_ASSET_CHANGED:\'+name)\n  zipped=(out/\'gzip\'/name).read_bytes()\n  if sha(zipped)!=plan[\'files\'][\'/\'+name] or gzip.decompress(zipped)!=after: raise Stop(\'ADMIN_GZIP_BINDING_CHANGED\')\n return plan\n\ndef prepare(out):\n if any(out.iterdir()): raise Stop(\'NEW_EMPTY_ADMIN_OUTPUT_REQUIRED\')\n current=live();base=version_name(current.get(\'version\',{}).get(\'name\'));version=api(base)\n if version.get(\'status\')!=\'FINALIZED\':raise Stop(\'LIVE_NOT_FINALIZED\')\n files=file_map(base);changed={}\n for folder in [\'before\',\'after\',\'gzip\']:(out/folder).mkdir()\n for name in [\'management.js\',\'app.js\',\'index.html\',\'styles.css\']:\n  if \'/\'+name not in files:raise Stop(\'ADMIN_FILE_MISSING:\'+name)\n  before=public(name);after=apply_patch(name,before)\n  changed[name]={\'before\':sha(before),\'after\':sha(after)}\n  (out/\'before\'/name).write_bytes(before);(out/\'after\'/name).write_bytes(after)\n  zipped=gzip.compress(after,compresslevel=9,mtime=0);(out/\'gzip\'/name).write_bytes(zipped);files[\'/\'+name]=sha(zipped)\n if live()!=current:raise Stop(\'ADMIN_CHANGED_DURING_PREPARE\')\n plan={\'candidate\':COMMIT,\'toolHash\':sha(Path(__file__).read_bytes()),\'createdAt\':time.time(),\'baselineRelease\':current,\'baselineVersion\':base,\'config\':version.get(\'config\',{}),\'files\':files,\'changedFiles\':changed}\n save(out/\'baseline-version.private.json\',version);save(out/\'plan.private.json\',plan);(out/\'plan.sha256\').write_text(sha(canonical(plan))+\'\\n\')\n validate(out)\n\ndef postcheck(out):\n plan=validate(out); attempt=json.loads((out/\'attempt.json\').read_text()); name=version_name(attempt[\'version\'])\n current=live(); version=api(name)\n checks={\'liveVersionMatches\':current.get(\'version\',{}).get(\'name\')==name,\'finalized\':version.get(\'status\')==\'FINALIZED\',\'hostingConfigPreserved\':version.get(\'config\',{})==plan[\'config\'],\'allHostedFilesMatch\':file_map(name)==plan[\'files\'],\'publicArtifactsMatch\':all(sha(public(n))==v[\'after\'] for n,v in FILES.items())}\n passed=all(checks.values())\n report={\'status\':\'ADMIN_PLAYER_CARDS_HOSTING_RELEASE_VERIFIED\' if passed else \'CARD_ADMIN_POSTCHECK_REQUIRED_NO_RESUBMIT\',\'checks\':checks,\'changedFiles\':list(FILES),\'version\':name,\'rollbackVersion\':plan[\'baselineVersion\'],\'functionsDeploymentExecuted\':False,\'iamChangedByTool\':False,\'playerDataWrites\':False,\'featureActivation\':False,\'automaticRetry\':False,\'automaticRollback\':False,\'manualBrowserAcceptance\':\'PENDING\',\'output\':str(out)}\n save(out/\'postcheck.json\',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed\n\ndef execute(out):\n plan=validate(out)\n if time.time()-plan[\'createdAt\']>86400 or live()!=plan[\'baselineRelease\']: raise Stop(\'BASELINE_CHANGED_OR_PLAN_EXPIRED\')\n # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.\n reserve(Path.home()/\'.nexus-admin-player-cards-hosting-v1-attempt.json\',{\'output\':str(out),\'candidate\':COMMIT})\n save(out/\'attempt-started.json\',{\'startedAt\':datetime.datetime.now(datetime.timezone.utc).isoformat()})\n print(\'建立單次 Hosting 版本；保留其他檔案與現行安全設定\',flush=True)\n version=api(\'sites/\'+PROJECT+\'/versions\',{\'config\':plan[\'config\']}); name=version_name(version.get(\'name\')); save(out/\'attempt.json\',{\'version\':name})\n result=api(name+\':populateFiles\',{\'files\':plan[\'files\']}); required=result.get(\'uploadRequiredHashes\',[])\n blobs={sha((out/\'gzip\'/n).read_bytes()):(out/\'gzip\'/n).read_bytes() for n in FILES}\n if not isinstance(required,list) or set(required)-set(blobs): raise Stop(\'UNEXPECTED_OLD_FILE_UPLOAD_REQUIRED_NO_RELEASE\')\n upload=result.get(\'uploadUrl\',\'\')\n for digest in required: api(upload.rstrip(\'/\')+\'/\'+digest,blobs[digest],raw=True)\n api(name+\'?updateMask=status\',{\'status\':\'FINALIZED\'},method=\'PATCH\')\n if file_map(name)!=plan[\'files\'] or api(name).get(\'config\',{})!=plan[\'config\']: raise Stop(\'FINAL_VERSION_NOT_VERIFIED_NO_RELEASE\')\n if live()!=plan[\'baselineRelease\']: raise Stop(\'LIVE_CHANGED_NO_RELEASE\')\n reserve(out/\'release-attempt.json\',{\'version\':name,\'automaticRetry\':False})\n api(\'sites/\'+PROJECT+\'/releases?versionName=\'+urllib.parse.quote(name,safe=\'\'),{\'message\':\'玩家圖鑑卡管理與卡片禮包；四檔前端\'})\n for _ in range(12):\n  if all(sha(public(n))==v[\'after\'] for n,v in FILES.items()): break\n  print(\'等待公開檔案更新；僅唯讀核對，不重送部署\',flush=True);time.sleep(5)\n return postcheck(out)\n'
def admin_helper(out):
 path=out/'cards-hosting-helper.py';expected=HOSTING_SOURCE.encode()
 if path.exists() and path.read_bytes()!=expected:raise Stop('ADMIN_HELPER_CHANGED')
 if not path.exists():path.write_bytes(expected)
 spec=importlib.util.spec_from_file_location('cards_hosting_helper',path);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h);return h

def admin_prepare(out,w):
 h=admin_helper(out);folder=out/'admin';folder.mkdir(mode=0o700);h.prepare(folder)
def admin_validate(out):return admin_helper(out).validate(out/'admin')
def admin_execute(out):
 if not admin_helper(out).execute(out/'admin'):raise Stop('ADMIN_NOT_VERIFIED_NO_PLAYER_PUBLICATION')
def admin_postcheck(out):
 if not (out/'admin/attempt.json').exists():return False
 return admin_helper(out).postcheck(out/'admin')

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
   last=traceback.extract_tb(e.__traceback__)[-1]
   print(json.dumps({'error':'NameError','missingName':getattr(e,'name',None),'function':last.name,'line':last.lineno},ensure_ascii=False),file=__import__('sys').stderr)
  message='準備未完成；未執行部署，保留目錄：' if '--prepare' in __import__('sys').argv else '停止；保留證據，只執行postcheck，不重送／不自動回復：'
  raise SystemExit(message+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
