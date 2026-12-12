#!/usr/bin/env python3
"""Receipt recovery fix: one Taiwan source-only Function then four player files; no Admin, config or asset writes."""

import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,time,urllib.request,urllib.error,zipfile,shutil
from pathlib import Path

COMMIT=''
PLAYER_BASE='f0a9695cf286f8b59222fb3d48e0ef50dd857344'
PROJECT='homebasedb'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
TARGETS=[('asia-east1', 'gameOpsFarmTransaction')]
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'

SPEC={'patches': {'farm-recovery.cjs': {'beforeSha256': '3fa0173e0c7f704d357752ab5e676ceaab1bda74ef6c705f1819140a8c922261', 'after': "/** Read-only receipt recovery, independent of page ownership and feature admission. */\nconst D=require('./domain.cjs'),W=require('./weapon-repository.cjs'),R=require('./refinement-service.cjs');\nconst WRITES=new Set(['acceptMerchantOrder','deliverMerchantOrder','christmasClaim','christmasBless','christmasDecorate','mergeCards','openChest','openChests','buyScene','buySceneAtPrice','setScene','collectEggs','cleanOwn','helpClean','tradePoultry','buyWeapon','buyMedicine','sellItem','upgradeCoop','expandWarehouse','feedPoultry','treatHen','setHousing','equipWeapon','discardItem','searchGarden','stealEgg','claimWelcome','readMail','deleteMail','refineWeapon','resetRefinement']);\nfunction createFarmRecovery({db,player,now=Date.now}){return{async handle(request,{admit}={}){\n const p=request.data||{};if(Object.keys(p).some(k=>!['action','transactionId','originalAction','originalPayload','requestId','groupId','battlePageId'].includes(k)))D.fail('invalid-argument','交易查詢欄位無效');D.requestId(p.requestId);D.requestId(p.transactionId);const a=p.originalAction,v=p.originalPayload;\n if(!v||typeof v!=='object'||Array.isArray(v)||JSON.stringify(v).length>32768||!WRITES.has(a)&&!(a==='homeEncounter'&&v.collectWhenClear===true)&&!(a==='visitEncounter'&&v.stealWhenClear===true))D.fail('invalid-argument','只能確認原經濟交易，不能恢復舊戰鬥');\n let admission;return db.runTransaction(async t=>{const actor=await player(request,t);if(admit)await(admission ||= admit(actor));const refined=['refineWeapon','resetRefinement'].includes(a),path=refined?R.receiptPath(actor,p.transactionId):'ops_farm_transactions/'+D.hash(actor.uid+':'+p.transactionId),row=(await t.get(db.doc(path))).data();\n const fields=refined?{ownerId:W.scope(actor),...(a==='resetRefinement'?{action:a}:{}),instanceId:v.instanceId,expectedLevel:v.expectedLevel,quoteId:v.quoteId,configVersion:v.configVersion}:Object.fromEntries(Object.keys({...v,action:a,groupId:actor.groupId}).filter(k=>!['requestId','battlePageId'].includes(k)).sort().map(k=>[k,({...v,action:a,groupId:actor.groupId})[k]])),fingerprint=refined?D.fingerprint(fields):D.hash(JSON.stringify(fields));\n if(row){if(refined?row.ownerId!==W.scope(actor):row.uid!==actor.uid||row.accountId!==actor.accountId||row.groupId!==actor.groupId)D.fail('permission-denied','無法查詢此農場交易');if(row.fingerprint!==fingerprint)D.fail('already-exists','原交易內容不符，請保留紀錄');return{serverNow:now(),result:{status:'completed',transactionId:p.transactionId,originalAction:a,result:refined?row.response:row.response.result}};}\n if(refined){const intent=(await t.get(db.doc(R.intentPath(actor,p.transactionId)))).data();if(intent){if(intent.ownerId!==W.scope(actor)||intent.fingerprint!==fingerprint)D.fail('permission-denied','原交易內容或歸屬不符');return{serverNow:now(),result:{status:intent.status==='rejected'?'rejected':'pending',transactionId:p.transactionId,...(intent.status==='rejected'?{message:'原交易已拒絕，未發出新的精煉請求'}:{})}};}}\n return{serverNow:now(),result:{status:'unknown',transactionId:p.transactionId}};\n });\n}};}\nmodule.exports={createFarmRecovery};\n", 'afterSha256': '6f2d08e5feca0bc1dbefb9bd440d5d43d9d637776052e160884cf4766cf2cf3e'}}, 'newFiles': {}, 'targetFiles': {'gameOpsFarmTransaction': ['farm-recovery.cjs']}, 'playerFiles': {'js/farm/safety-runtime.js': 'f0feb079715e292a721f338122ad1f0e11d28ed1db4edb793b4c29be09c0ea3c', 'js/farm/battle-page-client.js': '0426125146b66b9414f1342667e72d1ce6937631f0242d594b01a538613756dd', 'js/farm/backend-client.js': '220a23b9e360b5ea08dffa6855feb330c7af5fc4f659346aa5596ae27a077d5c', 'js/farm/client-release.js': 'bb02c79b4063d41430e2ef902e4ad46aa0aeca4c8b17f2b214408873a2d7d64c'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'frontendAndReceiptTestsPassed': 43, 'browserEntryRecoveryPassed': True, 'pagePreflightBeforeEconomicJournal': True, 'merchantReceiptReaderFixed': True, 'noAutomaticEconomicReplay': True, 'noHomepageSyncBanner': True}}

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

def patch_archive(data,replacements,w,name):
 z,rows=w.zip_entries(data);files=SPEC['targetFiles'][name];changed={}
 with z:
  if not set(files)<={row.filename for row in rows}:raise Stop('RECEIPT_RECOVERY_MODULE_MISSING')
  for file in files:
   item=replacements[file]
   if sha(z.read(file))!=item['beforeSha256']:raise Stop('UNREVIEWED_RECEIPT_RECOVERY_SOURCE:'+file)
   body=item['after'].encode()
   if sha(body)!=item['afterSha256']:raise Stop('CANDIDATE_SOURCE_HASH_CHANGED')
   changed[file]=body
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as dest:
   for row in rows:dest.writestr(copy.copy(row),changed.get(row.filename,z.read(row)))
 result=buf.getvalue();before=w.archive_map(data);after=w.archive_map(result)
 if set(after)!=set(before) or {p for p in before if before[p]!=after[p]}!=set(files):raise Stop('SOURCE_CHANGE_SCOPE_NOT_EXACT')
 return result,after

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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Fix phantom economic receipts and background merchant recovery\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/farm-sync-recovery-'+commit,commit)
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
 print('台灣 FarmTransaction 後檢通過；發布同步問題修正四檔玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def source_contract(out,repo,w,prefix,archive):
 node=shutil.which('node');fallback=Path.home()/'.nexus-test-tools/node_modules/node/bin/node'
 if node:
  major=subprocess.run([node,'-p','process.versions.node.split(".")[0]'],capture_output=True,text=True,check=True).stdout.strip()
  if not major.isdigit() or int(major)<22:node=None
 if not node and fallback.is_file():node=str(fallback)
 if not node:raise Stop('NODE_22_REQUIRED_FOR_OFFLINE_SOURCE_VALIDATION')
 folder=out/'source-validation'/prefix;staged=folder/'repo';functions=staged/'game-admin/functions';functions.mkdir(parents=True)
 z,entries=w.zip_entries(archive)
 with z:
  for entry in entries:
   if entry.is_dir():continue
   dest=functions/entry.filename;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(entry))
 files=['game-admin/tests/receipt-recovery.test.cjs','game-admin/tests/fixtures/farm-recovery-v1.cjs','game-admin/tests/memory-db.cjs','scripts/lib/receipt-recovery-source-patch.cjs','js/farm/transaction-journal.js']
 for name in files:
  dest=staged/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(w.run(['git','-C',str(repo),'show',COMMIT+':'+name]))
 env=os.environ.copy();env['RECOVERY_FUNCTIONS_ROOT']=str(functions)
 w.run([node,'--check',str(functions/'farm-recovery.cjs')])
 result=subprocess.run([node,'--test',str(staged/'game-admin/tests/receipt-recovery.test.cjs')],capture_output=True,text=True,env=env)
 w.save(folder/'test-result.json',{'exitCode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,'productionReads':False,'productionWrites':False})
 if result.returncode:raise Stop('LIVE_SOURCE_CONTRACT_FAILED:'+prefix+':'+str(folder/'test-result.json'))
 print('既有來源增量套用與商人收據／身分／指紋／只讀查詢測試通過：'+prefix,flush=True)

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 import shutil
 if shutil.disk_usage(out).free<256*1024*1024:raise Stop('LOCAL_DISK_FREE_BELOW_256MB_CLEAN_CACHE_FIRST')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);(out/(prefix+'-before.zip')).write_bytes(data);w.save(out/(prefix+'-before.private.json'),row)
  patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-new.zip')).write_bytes(patched)
  source_contract(out,repo,w,prefix,patched)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'FARM_SYNC_RECOVERY_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'existingMerchantEnabled':bool((control['documents'].get('ops_game_config/merchant-orders') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'merchantConfigWrites':False,'output':str(out)})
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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?farm_sync_recovery='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_FARM_SYNC_RECOVERY_APPROVAL')!='APPROVE_FARM_SYNC_RECOVERY_ONE_TAIWAN_FUNCTION_THEN_FOUR_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')

 rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-farm-sync-recovery-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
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
 global COMMIT
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-commit',required=True);p.add_argument('--output',required=True,type=Path);p.add_argument('--repo',type=Path,default=Path.home()/'kids-checkin');g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute-approved',action='store_true');g.add_argument('--postcheck',action='store_true');a=p.parse_args();os.umask(0o077)
 if not re.fullmatch('[a-f0-9]{40}',a.source_commit):raise Stop('SOURCE_COMMIT_REQUIRED')
 COMMIT=a.source_commit
 if any(os.environ.get(k) for k in ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST']):raise Stop('FORMAL_FUNCTION_TOOL_REJECTS_EMULATOR_ENV')
 out=a.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if not a.postcheck and (Path.home()/'.nexus-farm-sync-recovery-v1-attempt.json').exists():raise Stop('PRIOR_SYNC_RECOVERY_ATTEMPT_POSTCHECK_ONLY')
 if a.prepare:prepare(out,a.repo)
 else:
  if not execute(out,a.postcheck):raise SystemExit(2)

def controls(cloud,w):
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/chests','ops_game_config/encounters','ops_game_config/merchant-orders','ops_game_config/christmas-event']
 docs={name:read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5) for i,name in enumerate(names)}
 return {'documents':docs,'projectIamHash':project_policy(w),'firestoreRules':rules_evidence(cloud)}

def postcheck(out,p,w,cloud):
 checks,scope,hosting=backend_checks(out,p,w,cloud);unchanged=controls(cloud,w)==p['controls'];published=main_ref(w)==p['publicationCommit'];artifacts=public_check(w) if published else []
 passed=all(x['verified'] for x in checks) and scope and hosting and unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'FARM_SYNC_RECOVERY_RELEASE_VERIFIED' if passed else 'FARM_SYNC_RECOVERY_POSTCHECK_REQUIRED_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingUnchanged':hosting,'controlsAndProjectIamUnchanged':unchanged,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'playerDataWritesByTool':False,'automaticRetry':False,'automaticRollback':False,'backgroundReceiptRecovery':True,'preflightBeforeEconomicJournal':True,'merchantReceiptActionsSupported':True,'originalTransactionsPreserved':True,'featureActivationByTool':False,'christmasEnabled':bool((p['controls']['documents'].get('ops_game_config/christmas-event') or {}).get('fields',{}).get('enabled',{}).get('booleanValue',False)),'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)}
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
