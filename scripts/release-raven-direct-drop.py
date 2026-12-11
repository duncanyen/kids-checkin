#!/usr/bin/env python3
"""Raven direct moonstone: four source-only Functions, bounded Admin Hosting, two player files; no player data/config writes."""

import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,time,urllib.request,urllib.error,zipfile,shutil
from pathlib import Path

COMMIT='cf576d475764aeafe7ac01b3279fde63d0bc7749'
PLAYER_BASE='cdc059d7b6b07ac792bcc4ec83f9791773e0ec13'
PROJECT='homebasedb'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
TARGETS=[(r,n) for r in ['asia-east1','asia-southeast1'] for n in ['gameOpsFarmTransaction','gameOpsAdmin']]
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b'
HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'

SPEC={'patches': {'farm-combat.cjs': [{'before': 'raven:{health:50000,durationMs:120000,flightMs:0,item:null,penalty:0}', 'after': "raven:{health:50000,durationMs:120000,flightMs:0,item:'moonstones',penalty:0}"}], 'chests.cjs': [{'before': "const Cards=require('./cards.cjs');", 'after': "const Cards=require('./cards.cjs');\nconst RavenLoot=require('./raven-loot-policy.cjs');"}, {'before': "if(kind==='raven')return[kind,{dropRate:100,coins:{enabled:true,min:1000,max:3000},items:[{itemId:'moonstones',quantity:1}]}];", 'after': "if(kind==='raven')return[kind,{dropRate:100,coins:{enabled:true,min:1000,max:3000},items:[]}];"}, {'before': 'async function validate(value){', 'after': 'async function validate(value,{monster=null}={}){'}, {'before': ' const products=await catalog(),seen=new Set();', 'after': ' RavenLoot.assertNewChestItems(monster,value.items);\n const products=await catalog(),seen=new Set();'}, {'before': 'const monsters={};for(const kind of Object.keys(MONSTERS))monsters[kind]=await validate(raw.monsters?.[kind]??DEFAULTS[kind]);', 'after': 'const monsters={};for(const kind of Object.keys(MONSTERS))monsters[kind]=RavenLoot.newChestConfig(kind,await validate(raw.monsters?.[kind]??DEFAULTS[kind]));'}], 'management.cjs': [{'before': 'const value=await Chests.validate(payload.config);', 'after': 'const value=await Chests.validate(payload.config,{monster:kind});'}]}, 'targetFiles': {'gameOpsFarmTransaction': ['farm-combat.cjs', 'chests.cjs', 'management.cjs'], 'gameOpsAdmin': ['farm-combat.cjs', 'chests.cjs', 'management.cjs']}, 'newFiles': {'raven-loot-policy.cjs': "/** Raven moonstones are fixed victory loot; existing chest snapshots stay immutable. */\nconst D=require('./domain.cjs');\nfunction assertNewChestItems(monster,items){\n if(monster==='raven'&&items.some(row=>row?.itemId==='moonstones'))D.fail('invalid-argument','月光石已改為擊敗蝕月烏鴉直接取得 1 顆，不可再加入其寶箱獎勵');\n}\n/** Input must first pass the ordinary chest validator. Never writes stored config. */\nfunction newChestConfig(monster,value){\n if(monster!=='raven'||!value.items.some(row=>row.itemId==='moonstones'))return value;\n const items=value.items.filter(row=>row.itemId!=='moonstones');\n // A legacy moonstone-only chest becomes unnecessary; do not create empty boxes.\n const hasReward=items.length>0||(value.coins.enabled&&value.coins.max>0);\n return{...value,items,dropRate:hasReward?value.dropRate:0};\n}\nmodule.exports={assertNewChestItems,newChestConfig};\n"}, 'playerFiles': {'js/farm/raven.js': 'a064535cac0a2e9d72ec9abd628698d292378b4af159259806a8ec6c463301e5', 'js/farm/client-release.js': '675d15a371f28387e9b8eaac5cfc9f114a82d51d06c7467c24749db3821727ac'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'backendTestsPassed': 40, 'frontendRewardTestsPassed': 3, 'adminBrowserPassed': True}}

PLAYER_FILES=SPEC['playerFiles']
class Stop(ValueError):pass

HOSTING_SOURCE='#!/usr/bin/env python3\n"""Raven direct-drop policy: bounded three-file Admin Hosting overlay; preserve all other live files and Hosting configuration."""\nimport argparse, datetime, gzip, hashlib, json, os, re, subprocess, time\nimport urllib.error, urllib.parse, urllib.request\nfrom pathlib import Path\nPROJECT = \'homebasedb\'\nBASE = \'https://firebasehosting.googleapis.com/v1beta1/\'\nCOMMIT=\'cf576d475764aeafe7ac01b3279fde63d0bc7749\'\nFILES = {}\nPATCHES={\'management.js\': [{\'before\': "        edit(`寶箱設定 · ${chests.names[kind]}`,fields=>{\\n            fields.append(node(\'p\',\'新設定只套用到儲存後掉落的寶箱。金幣等機率抽整數；物品清單為每次開箱全部發放，沒有額外抽選。\',\'full muted\'));\\n            const rate=input(fields,\'dropRate\',\'寶箱掉落機率（%）\',\'number\',value.dropRate);rate.min=\'0\';rate.max=\'100\';rate.step=\'0.01\';\\n            const enabled=input(fields,\'coinsEnabled\',\'金幣獎勵\',\'select\',String(value.coins.enabled),true,{true:\'啟用\',false:\'停用\'});\\n", \'after\': "        edit(`寶箱設定 · ${chests.names[kind]}`,fields=>{\\n            fields.append(node(\'p\',\'新設定只套用到儲存後掉落的寶箱。金幣等機率抽整數；物品清單為每次開箱全部發放，沒有額外抽選。\',\'full muted\'));\\n            if(kind===\'raven\')fields.append(node(\'p\',\'勝利直接取得月光石 1 顆，不再放入新寶箱；舊寶箱依原內容發放。舊設定若只有月光石且未啟用金幣，新寶箱掉落率會視為 0%，請設定其他獎勵後再開放。\',\'full muted\'));\\n            const rate=input(fields,\'dropRate\',\'寶箱掉落機率（%）\',\'number\',value.dropRate);rate.min=\'0\';rate.max=\'100\';rate.step=\'0.01\';\\n            const enabled=input(fields,\'coinsEnabled\',\'金幣獎勵\',\'select\',String(value.coins.enabled),true,{true:\'啟用\',false:\'停用\'});\\n"}, {\'before\': "                const label=node(\'label\',`商品 ${index}`),select=node(\'select\');select.required=true;select.setAttribute(\'aria-label\',`寶箱商品 ${index}`);select.dataset.chestItem=\'\';\\n                const placeholder=node(\'option\',\'請選擇商品\');placeholder.value=\'\';select.append(placeholder);\\n                for(const item of chests.catalog){const option=node(\'option\',item.name+(item.enabled?\'\':`（不可交付：${item.reason}）`));option.value=item.id;option.disabled=!item.enabled;option.title=item.reason;select.append(option);}\\n                select.value=row?.itemId||\'\';label.append(select);\\n                const quantityLabel=node(\'label\',`數量 ${index}`),quantity=node(\'input\');quantity.type=\'number\';quantity.required=true;quantity.min=\'1\';quantity.step=\'1\';quantity.value=String(row?.quantity||1);quantity.setAttribute(\'aria-label\',`寶箱數量 ${index}`);quantity.dataset.chestQuantity=\'\';quantityLabel.append(quantity);\\n", \'after\': "                const label=node(\'label\',`商品 ${index}`),select=node(\'select\');select.required=true;select.setAttribute(\'aria-label\',`寶箱商品 ${index}`);select.dataset.chestItem=\'\';\\n                const placeholder=node(\'option\',\'請選擇商品\');placeholder.value=\'\';select.append(placeholder);\\n                for(const item of chests.catalog){const directOnly=kind===\'raven\'&&item.id===\'moonstones\',reason=directOnly?\'擊敗蝕月烏鴉直接取得，不放入其寶箱\':item.reason;const option=node(\'option\',item.name+(directOnly?\'（勝利直接取得）\':item.enabled?\'\':`（不可交付：${item.reason}）`));option.value=item.id;option.disabled=directOnly||!item.enabled;option.title=reason;select.append(option);}\\n                select.value=row?.itemId||\'\';label.append(select);\\n                const quantityLabel=node(\'label\',`數量 ${index}`),quantity=node(\'input\');quantity.type=\'number\';quantity.required=true;quantity.min=\'1\';quantity.step=\'1\';quantity.value=String(row?.quantity||1);quantity.setAttribute(\'aria-label\',`寶箱數量 ${index}`);quantity.dataset.chestQuantity=\'\';quantityLabel.append(quantity);\\n"}]}\n\nclass Stop(ValueError): pass\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n def redirect_request(self, *args): return None\nOPENER = urllib.request.build_opener(NoRedirect())\ndef sha(data): return hashlib.sha256(data).hexdigest()\ndef canonical(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(\',\', \':\')).encode()\ndef save(path, value): path.write_bytes(canonical(value)+b\'\\n\')\ndef reserve(path, value):\n with path.open(\'x\') as f:\n  json.dump(value, f); f.flush(); os.fsync(f.fileno())\ndef read(url, limit=4*1024*1024):\n request=urllib.request.Request(url, headers={\'Cache-Control\':\'no-cache\',\'Accept-Encoding\':\'identity\'})\n with OPENER.open(request, timeout=45) as response: data=response.read(limit+1)\n if len(data)>limit: raise Stop(\'RESPONSE_TOO_LARGE\')\n return data\ndef api(path, body=None, method=None, raw=False):\n url=path if path.startswith(\'https://\') else BASE+path\n host=urllib.parse.urlparse(url).hostname\n if host not in [\'firebasehosting.googleapis.com\',\'upload-firebasehosting.googleapis.com\']: raise Stop(\'UNEXPECTED_API_HOST\')\n token=subprocess.run([\'gcloud\',\'auth\',\'print-access-token\',\'--quiet\'], capture_output=True, text=True, check=True).stdout.strip()\n if not token: raise Stop(\'GCLOUD_LOGIN_REQUIRED\')\n data=body if raw else None if body is None else canonical(body)\n request=urllib.request.Request(url, data=data, method=method or (\'POST\' if data is not None else \'GET\'),\n  headers={\'Authorization\':\'Bearer \'+token,\'X-Goog-User-Project\':PROJECT,\'Content-Type\':\'application/octet-stream\' if raw else \'application/json\'})\n try:\n  with OPENER.open(request, timeout=90) as response: result=response.read(8*1024*1024+1)\n except urllib.error.HTTPError as error: raise Stop(\'HOSTING_API_HTTP_\'+str(error.code)) from None\n if len(result)>8*1024*1024: raise Stop(\'API_RESPONSE_TOO_LARGE\')\n return json.loads(result) if result.strip() else {}\ndef live():\n rows=api(\'sites/\'+PROJECT+\'/releases?pageSize=1\').get(\'releases\',[])\n if len(rows)!=1 or rows[0].get(\'type\')!=\'DEPLOY\': raise Stop(\'LIVE_RELEASE_NOT_CONFIRMED\')\n return rows[0]\ndef version_name(name):\n if not isinstance(name,str) or not re.fullmatch(\'sites/homebasedb/versions/[A-Za-z0-9_-]+\',name): raise Stop(\'VERSION_IDENTITY_MISMATCH\')\n return name\ndef file_map(name):\n version_name(name); rows={}; token=\'\'\n for _ in range(30):\n  result=api(name+\'/files?pageSize=1000\'+(\'&pageToken=\'+urllib.parse.quote(token,safe=\'\') if token else \'\'))\n  for row in result.get(\'files\',[]):\n   path=row.get(\'path\'); digest=row.get(\'hash\')\n   if not isinstance(path,str) or not path.startswith(\'/\') or path in rows or not re.fullmatch(\'[a-f0-9]{64}\',digest or \'\'): raise Stop(\'INVALID_VERSION_FILE\')\n   rows[path]=digest\n  token=result.get(\'nextPageToken\')\n  if not token: return rows\n raise Stop(\'FILE_PAGE_LIMIT\')\ndef public(name): return read(\'https://homebasedb.web.app/\'+name+\'?raven_direct_drop=\' +str(time.time_ns()))\ndef apply_patch(name,before):\n text=before.decode(\'utf-8\')\n for chunk in PATCHES.get(name,[]):\n  if not chunk[\'before\'] or text.count(chunk[\'before\'])!=1 or chunk[\'after\'] in text:raise Stop(\'LIVE_RAVEN_ADMIN_CONTEXT_CHANGED:\'+name)\n  text=text.replace(chunk[\'before\'],chunk[\'after\'],1)\n if name==\'app.js\':\n  text,count=re.subn(r"from [\'\\"]\\./management\\.js(?:\\?[^\'\\"]*)?[\'\\"]", "from \'./management.js?v=20261211-raven-direct-moonstone-v1\'",text)\n  if count!=1:raise Stop(\'LIVE_MANAGEMENT_IMPORT_CONTEXT_CHANGED\')\n elif name==\'index.html\':\n  text,count=re.subn(r\'src="app\\.js(?:\\?[^\\"]*)?"\',\'src="app.js?v=20261211-raven-direct-moonstone-v1"\',text)\n  if count!=1:raise Stop(\'LIVE_APP_SCRIPT_CONTEXT_CHANGED\')\n elif name!=\'management.js\':raise Stop(\'HOSTING_SCOPE_INVALID\')\n return text.encode()\n\ndef validate(out):\n plan=json.loads((out/\'plan.private.json\').read_text())\n if plan.get(\'candidate\')!=COMMIT or plan.get(\'toolHash\')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/\'plan.sha256\').read_text().strip(): raise Stop(\'ADMIN_PLAN_OR_TOOL_CHANGED\')\n global FILES\n FILES=plan[\'changedFiles\']\n if set(FILES)!={\'management.js\',\'app.js\',\'index.html\'}:raise Stop(\'ADMIN_SCOPE_CHANGED\')\n for name, hashes in FILES.items():\n  before=(out/\'before\'/name).read_bytes();after=(out/\'after\'/name).read_bytes()\n  if sha(before)!=hashes[\'before\'] or apply_patch(name,before)!=after or sha(after)!=hashes[\'after\']: raise Stop(\'ADMIN_ASSET_CHANGED:\'+name)\n  zipped=(out/\'gzip\'/name).read_bytes()\n  if sha(zipped)!=plan[\'files\'][\'/\'+name] or gzip.decompress(zipped)!=after: raise Stop(\'ADMIN_GZIP_BINDING_CHANGED\')\n return plan\n\ndef prepare(out):\n if any(out.iterdir()): raise Stop(\'NEW_EMPTY_ADMIN_OUTPUT_REQUIRED\')\n import shutil\n if shutil.disk_usage(out).free<64*1024*1024:raise Stop(\'LOCAL_DISK_FREE_BELOW_64MB\')\n current=live();base=version_name(current.get(\'version\',{}).get(\'name\'));version=api(base)\n if version.get(\'status\')!=\'FINALIZED\':raise Stop(\'LIVE_NOT_FINALIZED\')\n files=file_map(base);changed={}\n for folder in [\'before\',\'after\',\'gzip\']:(out/folder).mkdir()\n for name in [\'management.js\',\'app.js\',\'index.html\']:\n  if \'/\'+name not in files:raise Stop(\'ADMIN_FILE_MISSING:\'+name)\n  before=public(name);after=apply_patch(name,before)\n  changed[name]={\'before\':sha(before),\'after\':sha(after)}\n  (out/\'before\'/name).write_bytes(before);(out/\'after\'/name).write_bytes(after)\n  zipped=gzip.compress(after,compresslevel=9,mtime=0);(out/\'gzip\'/name).write_bytes(zipped);files[\'/\'+name]=sha(zipped)\n if live()!=current:raise Stop(\'ADMIN_CHANGED_DURING_PREPARE\')\n plan={\'candidate\':COMMIT,\'toolHash\':sha(Path(__file__).read_bytes()),\'createdAt\':time.time(),\'baselineRelease\':current,\'baselineVersion\':base,\'config\':version.get(\'config\',{}),\'files\':files,\'changedFiles\':changed}\n save(out/\'baseline-version.private.json\',version);save(out/\'plan.private.json\',plan);(out/\'plan.sha256\').write_text(sha(canonical(plan))+\'\\n\')\n validate(out)\n\ndef postcheck(out):\n plan=validate(out); attempt=json.loads((out/\'attempt.json\').read_text()); name=version_name(attempt[\'version\'])\n current=live(); version=api(name)\n checks={\'liveVersionMatches\':current.get(\'version\',{}).get(\'name\')==name,\'finalized\':version.get(\'status\')==\'FINALIZED\',\'hostingConfigPreserved\':version.get(\'config\',{})==plan[\'config\'],\'allHostedFilesMatch\':file_map(name)==plan[\'files\'],\'publicArtifactsMatch\':all(sha(public(n))==v[\'after\'] for n,v in FILES.items())}\n passed=all(checks.values())\n report={\'status\':\'RAVEN_DIRECT_DROP_ADMIN_HOSTING_VERIFIED\' if passed else \'RAVEN_DIRECT_DROP_ADMIN_POSTCHECK_REQUIRED_NO_RESUBMIT\',\'checks\':checks,\'changedFiles\':list(FILES),\'version\':name,\'rollbackVersion\':plan[\'baselineVersion\'],\'functionsDeploymentExecuted\':False,\'iamChangedByTool\':False,\'playerDataWrites\':False,\'featureActivation\':False,\'automaticRetry\':False,\'automaticRollback\':False,\'manualBrowserAcceptance\':\'PENDING\',\'output\':str(out)}\n save(out/\'postcheck.json\',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed\n\ndef execute(out):\n plan=validate(out)\n if time.time()-plan[\'createdAt\']>86400 or live()!=plan[\'baselineRelease\']: raise Stop(\'BASELINE_CHANGED_OR_PLAN_EXPIRED\')\n # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.\n reserve(Path.home()/\'.nexus-raven-direct-drop-hosting-v1-attempt.json\',{\'output\':str(out),\'candidate\':COMMIT})\n save(out/\'attempt-started.json\',{\'startedAt\':datetime.datetime.now(datetime.timezone.utc).isoformat()})\n print(\'建立單次 Hosting 版本；保留其他檔案與現行安全設定\',flush=True)\n version=api(\'sites/\'+PROJECT+\'/versions\',{\'config\':plan[\'config\']}); name=version_name(version.get(\'name\')); save(out/\'attempt.json\',{\'version\':name})\n result=api(name+\':populateFiles\',{\'files\':plan[\'files\']}); required=result.get(\'uploadRequiredHashes\',[])\n blobs={sha((out/\'gzip\'/n).read_bytes()):(out/\'gzip\'/n).read_bytes() for n in FILES}\n if not isinstance(required,list) or set(required)-set(blobs): raise Stop(\'UNEXPECTED_OLD_FILE_UPLOAD_REQUIRED_NO_RELEASE\')\n upload=result.get(\'uploadUrl\',\'\')\n for digest in required: api(upload.rstrip(\'/\')+\'/\'+digest,blobs[digest],raw=True)\n api(name+\'?updateMask=status\',{\'status\':\'FINALIZED\'},method=\'PATCH\')\n if file_map(name)!=plan[\'files\'] or api(name).get(\'config\',{})!=plan[\'config\']: raise Stop(\'FINAL_VERSION_NOT_VERIFIED_NO_RELEASE\')\n if live()!=plan[\'baselineRelease\']: raise Stop(\'LIVE_CHANGED_NO_RELEASE\')\n reserve(out/\'release-attempt.json\',{\'version\':name,\'automaticRetry\':False})\n api(\'sites/\'+PROJECT+\'/releases?versionName=\'+urllib.parse.quote(name,safe=\'\'),{\'message\':\'蝕月烏鴉直接掉落月光石；保留其他營運功能\'})\n for _ in range(12):\n  if all(sha(public(n))==v[\'after\'] for n,v in FILES.items()): break\n  print(\'等待公開檔案更新；僅唯讀核對，不重送部署\',flush=True);time.sleep(5)\n return postcheck(out)\n'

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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish raven direct moonstone reward label\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/raven-direct-drop-'+commit,commit)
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
 print('四個Functions及營運中心後檢通過；發布蝕月烏鴉直接掉落月光石玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 import shutil
 if shutil.disk_usage(out).free<256*1024*1024:raise Stop('LOCAL_DISK_FREE_BELOW_256MB_CLEAN_CACHE_FIRST')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 admin_prepare(out,w); player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);(out/(prefix+'-before.zip')).write_bytes(data);w.save(out/(prefix+'-before.private.json'),row)
  patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-new.zip')).write_bytes(patched)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'adminPlanSha256':sha((out/'admin/plan.private.json').read_bytes()),'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'RAVEN_DIRECT_DROP_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':4,'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?raven_direct_drop='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_RAVEN_DIRECT_DROP_APPROVAL')!='APPROVE_RAVEN_DIRECT_DROP_FOUR_FUNCTIONS_ADMIN_THEN_TWO_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')

 admin_validate(out);rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-raven-direct-drop-v1-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
 for x in p['targets']:
  region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_BEFORE_PATCH')
  w.reserve(out/(prefix+'-attempt.json'),{'name':w.identity(region,name),'onlyUpdateMask':'buildConfig.source'})
  print('單次更新既有Functions來源：'+prefix,flush=True);source=cloud.upload(region,(out/(prefix+'-new.zip')).read_bytes())
  if w.digest(w.canonical(cloud.describe(region,name)))!=x['metadataHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=buildConfig.source',{'name':w.identity(region,name),'buildConfig':{'source':{'storageSource':source}}},method='PATCH');w.save(out/(prefix+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,prefix);verify(cloud,x,out,w)
 checks,scope,hosting=backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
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

def controls(cloud,w):
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/chests','ops_game_config/encounters']
 docs={name:read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5) for i,name in enumerate(names)}
 return {'documents':docs,'projectIamHash':project_policy(w),'firestoreRules':rules_evidence(cloud)}

def postcheck(out,p,w,cloud):
 checks,scope,_=backend_checks(out,p,w,cloud);hosting=admin_postcheck(out);unchanged=controls(cloud,w)==p['controls'];published=main_ref(w)==p['publicationCommit'];artifacts=public_check(w) if published else []
 passed=all(x['verified'] for x in checks) and scope and hosting and unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'RAVEN_DIRECT_MOONSTONE_RELEASE_VERIFIED' if passed else 'RAVEN_DIRECT_DROP_POSTCHECK_REQUIRED_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingVerified':hosting,'controlsAndProjectIamUnchanged':unchanged,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'playerDataWritesByTool':False,'automaticRetry':False,'automaticRollback':False,'directVictoryMoonstones':1,'newRavenChestMoonstones':False,'existingChestSnapshotsPreserved':True,'verification':SPEC['verification'],'manualBrowserAcceptance':'PENDING','output':str(out)}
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
