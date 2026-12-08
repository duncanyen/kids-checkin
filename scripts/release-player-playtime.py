#!/usr/bin/env python3
"""Playtime analytics: four existing source-only Functions, bounded Admin overlay, then selected player files. No economic writes, IAM, Rules, indexes or feature-gate changes."""
import urllib.error
import argparse,subprocess,copy,hashlib,importlib.util,io,json,os,re,shlex,time,urllib.request,zipfile
from pathlib import Path
COMMIT='08be327a4d4c6301775980bf12f45a50a79864a5'
PROJECT='homebasedb'
TARGETS=[('asia-east1', 'gameOpsAdmin'), ('asia-east1', 'gameOpsAnnouncements'), ('asia-southeast1', 'gameOpsAdmin'), ('asia-southeast1', 'gameOpsAnnouncements')]
PLAYER_BASE='663ed7a62569fcd611f8ab16dc9db08fd56c3bf9'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PLAYER_FILES={}
HELPER_COMMIT='f33c74d44185b8fb86ad14a86e5e81551684bc1b';HELPER_SHA='8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702'
SPEC={'schema': 1, 'playerBase': '663ed7a62569fcd611f8ab16dc9db08fd56c3bf9', 'targetFiles': {'gameOpsAdmin': ['service.cjs'], 'gameOpsAnnouncements': ['service.cjs']}, 'patches': {'service.cjs': [{'before': '    async function admin(request){', 'after': "    const playtime=require('./playtime.cjs').createPlaytime({db,now,player,identify:async request=>{const identity=await transactionSession(request);return{uid:identity.uid,groupId:request.data.groupId,accountId:request.auth.token.photoAccountId};}});\n    async function admin(request){"}, {'before': "        if(action==='farmReport')return reporting.report(payload);", 'after': "        if(action==='playtimeReport')return playtime.report(payload);\n        if(action==='playtimeSessions')return playtime.sessions(payload);\n        if(action==='farmReport')return reporting.report(payload);"}, {'before': '    async function announcements(request){', 'after': "    async function announcements(request){\n        if(request.data?.action==='playtimeHeartbeat')return playtime.handle(request);"}]}, 'newFiles': {'playtime.cjs': "/** Operational analytics only. No farm, economy, reward or ranking writes. */\nconst D=require('./domain.cjs');\nconst IDLE_MS=180000,HEARTBEAT_MS=60000,STALE_MS=150000,WINDOW_MS=90000,DAY_MS=86400000,OFFSET=8*3600000;\nconst dayKey=ms=>new Date(ms+OFFSET).toISOString().slice(0,10);\nconst total=rows=>rows.reduce((n,[a,b])=>n+b-a,0);\nfunction merge(rows){const out=[];for(const [a,b]of rows.filter(([a,b])=>b>a).sort((a,b)=>a[0]-b[0])){const last=out.at(-1);if(last&&a<=last[1])last[1]=Math.max(last[1],b);else out.push([a,b]);}return out;}\nfunction intersect(a,b){const out=[];for(const [x,y]of a)for(const [u,v]of b){const l=Math.max(x,u),r=Math.min(y,v);if(r>l)out.push([l,r]);}return merge(out);}\nfunction splitDays(rows){const out={};for(const [a,b]of rows)for(let at=a;at<b;){const end=Math.min(b,(Math.floor((at+OFFSET)/DAY_MS)+1)*DAY_MS-OFFSET),key=dayKey(at);(out[key]||=[]).push([at,end]);at=end;}return out;}\nfunction spans(value,start,end){if(!Array.isArray(value)||value.length>64)D.fail('invalid-argument','時間區間格式不符');return merge(value.map(row=>{if(!Array.isArray(row)||row.length!==2)D.fail('invalid-argument','時間區間格式不符');const a=D.integer(row[0],start,end),b=D.integer(row[1],a,end);return[a,b];}));}\nfunction status(devices,stamp,groupId){const rows=Object.values(devices||{}).filter(r=>(!groupId||r.groupId===groupId)&&stamp-r.lastSeenAt<=STALE_MS);return rows.some(r=>r.state==='active')?'active':rows.some(r=>r.state==='idle')?'idle':rows.length?'background':'offline';}\nfunction dateRange(p,stamp){\n const end=p.endDay||dayKey(stamp),start=p.startDay||dayKey(stamp-6*DAY_MS);\n for(const value of [start,end]){const ms=Date.parse(value+'T00:00:00+08:00');if(!/^\\d{4}-\\d{2}-\\d{2}$/.test(value)||!Number.isFinite(ms)||dayKey(ms)!==value)D.fail('invalid-argument','日期格式不符');}\n const a=Date.parse(start+'T00:00:00+08:00'),b=Date.parse(end+'T00:00:00+08:00');if(b<a||b-a>=31*DAY_MS)D.fail('invalid-argument','查詢區間限 1–31 天');return Array.from({length:Math.round((b-a)/DAY_MS)+1},(_,i)=>dayKey(a+i*DAY_MS));\n}\nfunction createPlaytime({db,now=Date.now,player,identify=player}){\n async function handle(request){\n  const p=request.data||{},sessionId=D.requestId(p.sessionId),seq=D.integer(p.seq,0,1000000),elapsedMs=D.integer(p.elapsedMs,0,7*DAY_MS);\n  if(!['active','idle','background'].includes(p.state))D.fail('invalid-argument','狀態不符');\n  const preliminary=await identify(request),stamp=now(),profile=D.hash(preliminary.uid),scope=D.hash(JSON.stringify([preliminary.uid,preliminary.groupId,preliminary.accountId]));\n  const ownerRef=db.doc('ops_playtime_players/'+profile),farmRef=db.doc('ops_playtime_farms/'+scope),sessionRef=farmRef.collection('sessions').doc(sessionId);\n  return db.runTransaction(async t=>{\n   const actor=await player(request,t);if(actor.uid!==preliminary.uid||actor.groupId!==preliminary.groupId||actor.accountId!==preliminary.accountId)D.fail('permission-denied','玩家身分已變更');\n   const [ownerSnap,farmSnap,sessionSnap]=await Promise.all([t.get(ownerRef),t.get(farmRef),t.get(sessionRef)]),owner=ownerSnap.data()||{},old=sessionSnap.data();\n   if(old&&seq<=old.seq)return{seq:old.seq,elapsedMs:old.elapsedMs,serverAt:stamp,replayed:true};\n   if((!old&&(seq!==0||elapsedMs!==0))||(old&&seq!==old.seq+1))D.fail('failed-precondition','遊玩時間回報順序不符');\n   const from=old?.elapsedMs||0;if(elapsedMs<from)D.fail('invalid-argument','遊玩時間不可倒退');\n   const foreground=spans(p.foreground,from,elapsedMs),active=spans(p.active,from,elapsedMs);\n   const lastInputMs=D.integer(p.lastInputMs??0,0,elapsedMs);if(active.some(([,b])=>b>lastInputMs+IDLE_MS)||p.state==='active'&&elapsedMs-lastInputMs>=IDLE_MS)D.fail('invalid-argument','閒置區間不可列為有效時間');\n   if(total(intersect(active,foreground))!==total(active))D.fail('invalid-argument','有效時間必須包含在前景區間內');\n   const startedAt=old?.startedAt??stamp;if(startedAt+elapsedMs>stamp+5000)D.fail('invalid-argument','回報時間超出伺服器範圍');\n   const clamp=rows=>merge(rows.map(([a,b])=>[Math.max(stamp-WINDOW_MS,startedAt+a,old?.lastAcceptedAt||startedAt),Math.min(stamp,startedAt+b)]));\n   const fg=clamp(foreground),act=intersect(clamp(active),fg),fDays=splitDays(fg),aDays=splitDays(act),keys=[...new Set([...Object.keys(fDays),...Object.keys(aDays)])];\n   const daily=[];for(const key of keys)for(const parent of [ownerRef,farmRef]){const ref=parent.collection('days').doc(key);daily.push({ref,key,old:(await t.get(ref)).data()||{}});}\n   const rate=owner.rate&&stamp-owner.rate.start<60000?owner.rate:{start:stamp,count:0};if(rate.count>=90)D.fail('resource-exhausted','回報過於頻繁');\n   const devices=Object.fromEntries(Object.entries(owner.devices||{}).filter(([,r])=>stamp-r.lastSeenAt<=STALE_MS));\n   if(!devices[sessionId]&&Object.keys(devices).length>=16)D.fail('resource-exhausted','同時遊玩裝置過多');\n   const lastActivityAt=Math.min(stamp,startedAt+lastInputMs);\n   devices[sessionId]={groupId:actor.groupId,state:p.state,lastSeenAt:stamp,lastActivityAt};\n   for(const row of daily){const foreground=merge([...(row.old.foreground||[]),...(fDays[row.key]||[])]),active=merge([...(row.old.active||[]),...(aDays[row.key]||[])]);if(foreground.length+active.length>8000)D.fail('resource-exhausted','單日分析區間已達上限');t.set(row.ref,{foreground,active,foregroundMs:total(foreground),activeMs:total(active),day:row.key,updatedAt:stamp});}\n   t.set(ownerRef,{profileId:actor.uid,accountId:actor.accountId,name:actor.name||actor.accountId,devices,lastSeenAt:stamp,rate:{start:rate.start,count:rate.count+1}});\n   t.set(farmRef,{profileId:actor.uid,profileKey:profile,groupId:actor.groupId,accountId:actor.accountId,name:actor.name||actor.accountId,createdAt:farmSnap.data()?.createdAt||stamp,lastStartedAt:old?farmSnap.data()?.lastStartedAt||startedAt:startedAt,lastSeenAt:stamp,lastActivityAt:lastActivityAt||farmSnap.data()?.lastActivityAt||null});\n   t.set(sessionRef,{sessionId,seq,elapsedMs,startedAt,lastSeenAt:stamp,lastAcceptedAt:Math.min(stamp,startedAt+elapsedMs),lastActivityAt,state:p.state,foregroundMs:(old?.foregroundMs||0)+total(fg),activeMs:(old?.activeMs||0)+total(act)});\n   return{seq,elapsedMs,serverAt:stamp,replayed:false};\n  });\n }\n async function report(p={}){\n  const stamp=now(),days=dateRange(p,stamp),size=p.pageSize===undefined?20:D.integer(p.pageSize,1,20);let q=db.collection('ops_playtime_farms');\n  if(p.groupId)q=q.where('groupId','==',D.id(p.groupId));if(p.accountId)q=q.where('accountId','==',D.id(p.accountId));\n  if(p.cursor){const cursor=await db.doc('ops_playtime_farms/'+D.id(p.cursor)).get();if(!cursor.exists)D.fail('invalid-argument','查詢游標失效');q=q.startAfter(cursor);}\n  const found=await q.limit(size+1).get(),rows=[],profiles=new Map();\n  for(const doc of found.docs.slice(0,size)){\n   const farm=doc.data(),ownerRef=db.doc('ops_playtime_players/'+farm.profileKey);\n   if(!profiles.has(farm.profileKey))profiles.set(farm.profileKey,Promise.all([ownerRef.get(),...days.map(day=>ownerRef.collection('days').doc(day).get())]));\n   const [owner,...globalDays]=await profiles.get(farm.profileKey),farmDays=await Promise.all(days.map(day=>doc.ref.collection('days').doc(day).get()));\n   const history=farmDays.map((r,i)=>({day:days[i],activeMs:r.data()?.activeMs||0,foregroundMs:r.data()?.foregroundMs||0})),deviceRows=Object.values(owner.data()?.devices||{}).filter(r=>r.groupId===farm.groupId);\n   rows.push({scope:doc.id,...farm,status:status(owner.data()?.devices,stamp,farm.groupId),lastSeenAt:Math.max(farm.lastSeenAt||0,...deviceRows.map(r=>r.lastSeenAt))||null,lastActivityAt:Math.max(farm.lastActivityAt||0,...deviceRows.map(r=>r.lastActivityAt||0))||null,activeMs:history.reduce((n,r)=>n+r.activeMs,0),foregroundMs:history.reduce((n,r)=>n+r.foregroundMs,0),profileActiveMs:globalDays.reduce((n,r)=>n+(r.data()?.activeMs||0),0),history});\n  }\n  return{asOf:stamp,days,rows,nextCursor:found.size>size?found.docs[size-1].id:null,definition:'foreground-visible; active-input-idle-180s; profile interval union; confirmed windows only',historicalBackfill:false};\n }\n async function sessions(p={}){const scope=D.id(p.scope),stamp=now();let q=db.collection('ops_playtime_farms/'+scope+'/sessions').orderBy('startedAt','desc');if(p.cursor){const ref=await db.doc('ops_playtime_farms/'+scope+'/sessions/'+D.requestId(p.cursor)).get();if(!ref.exists)D.fail('invalid-argument','查詢游標失效');q=q.startAfter(ref);}const found=await q.limit(21).get();return{asOf:stamp,rows:found.docs.slice(0,20).map(r=>{const d=r.data();return{...d,status:stamp-d.lastSeenAt>STALE_MS?'offline':d.state,endReason:stamp-d.lastSeenAt>STALE_MS?'heartbeat-timeout':d.state==='background'?'background':null};}),nextCursor:found.size>20?found.docs[19].id:null};}\n return{handle,report,sessions};\n}\nmodule.exports={createPlaytime,merge,intersect,total,dayKey,splitDays,status,IDLE_MS,HEARTBEAT_MS,STALE_MS,WINDOW_MS};\n"}, 'playerFiles': {'js/farm/backend-client.js': '4c6bf77ed90787f56690bb431cef99c2b2f7de12f20c8ba1089ab6d550811096', 'js/farm/client-release.js': '512754938e873fddfdc4d3f7e2a5aefb228f13f4a5870e303ff127c544dd28a5', 'js/farm/loading-ui.js': '45fceb5ba0f1b422fa9c72522a2c30d9a9be80cd71d4d0ef8796ab04e6f3b6ee', 'js/farm/main.js': '18250dafde784ad5f3ceefd90fee5d35a87cecec3c29bb13b196431e706016b4', 'js/farm/operations-client.js': 'ebc1462bd2d8a17a61772e0fc799cb02a181dd8ae4d62a5ab83d7544a60b5976', 'js/farm/playtime-client.js': '968f73632c426fdce041433046f7d755fe25318fd4636dcf8afff769358de3c4', 'js/farm/playtime-core.js': 'df314d75bb0c8542edd10d1205bc7076a2655d01b9be1322f45df1efffe18eff'}, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'verification': {'emulator': 'Firestore 1.23.0 official Cloud SDK component', 'emulatorTestsPassed': 3, 'rulesSha256': '7a11f36306c195c659426b8e01641dc984ebbcb4c6c994710f80bae9cd693a3b', 'sourceSha256': '9f080068c46252eefad956b93f64de593b2ad4f6d50c41ba3e5ba9f3cb5b0268'}}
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
  if set(added)&names:raise Stop('PLAYTIME_MODULE_ALREADY_EXISTS_REVIEW_REQUIRED')
  changed={}
  for file in files:
   text=z.read(file).decode('utf-8')
   if "require('./playtime.cjs')" in text:raise Stop('PLAYTIME_ALREADY_PRESENT_POSTCHECK_ONLY')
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
 docs={}
 names=['ops_refinement_release/current','ops_game_config/refining','ops_game_config/refinement-stones','ops_game_config/refinement-reset','ops_game_config/combat','ops_game_config/cards','ops_game_config/encounters','ops_game_config/chests']
 for i,name in enumerate(names):
  cloud.refresh();docs[name]=read_control(cloud,'https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/'+name,optional=i>=5)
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
 tree=w.git(repo,'write-tree',env=env);commit=w.git(repo,'commit-tree',tree,'-p',PLAYER_BASE,env=env,data=b'Publish active playtime analytics and Admin reporting\n')
 if sorted(w.git(repo,'diff','--name-only',PLAYER_BASE,commit).splitlines())!=sorted(PLAYER_FILES):raise Stop('PLAYER_PUBLICATION_SCOPE_MISMATCH')
 w.git(repo,'update-ref','refs/nexus-prepared/playtime-'+commit,commit)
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
 print('後端與營運中心後檢通過；單次發布遊玩時間統計玩家前端',flush=True)
 w.git(Path(p['repo']),'push',REMOTE,p['publicationCommit']+':refs/heads/main')
 if main_ref(w)!=p['publicationCommit']:raise Stop('PLAYER_PUSH_READBACK_NOT_VERIFIED_POSTCHECK_ONLY')

def prepare(out,repo):
 if any(out.iterdir()):raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 read_spec(out,True);w=load(out,True);replacements=SPEC['patches']
 cloud=cloud_client(w);rows=cloud.inventory();hosting=cloud.hosting();main=main_ref(w);control=controls(cloud,w);targets=[]
 if main!=PLAYER_BASE:raise Stop('PLAYER_MAIN_CHANGED_REVIEW_BEFORE_PREPARATION')
 admin_prepare(out,w); player=prepare_player(repo,out,w)
 for region,name in TARGETS:
  prefix=region+'-'+name;row=target(rows.get(w.identity(region,name),{}),region,name,w);print('唯讀保存來源／現行設定／權限：'+prefix,flush=True)
  data=cloud.archive(row);patched,manifest=patch_archive(data,replacements,w,name);(out/(prefix+'-before.zip')).write_bytes(data);(out/(prefix+'-new.zip')).write_bytes(patched);w.save(out/(prefix+'-before.private.json'),row)
  targets.append({'region':region,'function':name,'metadataHash':w.digest(w.canonical(row)),'beforeSha256':sha(data),'newSha256':sha(patched),'manifest':manifest,'policyHash':w.policy(row)})
 plan={'project':PROJECT,'candidate':COMMIT,'toolSha256':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':protected(rows,w),'hosting':hosting,'adminPlanSha256':sha((out/'admin/plan.private.json').read_bytes()),'main':main,'controls':control,'playerDataWrites':False,'frontendPublication':False,'repo':str(repo.resolve()),'publicationCommit':player}
 w.save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(w.digest(plan)+'\n')
 w.save(out/'summary.json',{'status':'PLAYTIME_PREPARED_NOT_EXECUTED','planHash':w.digest(plan),'functions':len(TARGETS),'publicationCommit':player,'playerFiles':list(PLAYER_FILES),'changedSourceFilesByFunction':{n:files+list(SPEC['newFiles']) for n,files in SPEC['targetFiles'].items()},'existingFeatureGatesPreserved':True,'frontendPublished':False,'output':str(out)})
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
   request=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+rel+'?playtime_release='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
   with opener.open(request,timeout=30) as r:data=r.read(4*1024*1024+1)
   rows.append({'path':rel,'matches':len(data)<=4*1024*1024 and sha(data)==h})
  except Exception:rows.append({'path':rel,'matches':False})
 return rows

def postcheck(out,p,w,cloud):
 checks,scope,_=backend_checks(out,p,w,cloud);hosting=admin_postcheck(out);controls_unchanged=controls(cloud,w)==p['controls'];current=main_ref(w);published=current==p['publicationCommit'];artifacts=public_check(w) if published else [];passed=all(x['verified'] for x in checks) and scope and hosting and controls_unchanged and published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts)
 report={'status':'PLAYTIME_RELEASE_VERIFIED' if passed else 'PLAYTIME_POSTCHECK_PENDING_NO_REDEPLOY','functionsVerified':sum(x['verified'] for x in checks),'checks':checks,'otherFunctionsUnchanged':scope,'adminHostingVerified':hosting,'mainPublished':published,'publicationCommit':p['publicationCommit'],'publicArtifactsVerified':published and len(artifacts)==len(PLAYER_FILES) and all(x['matches'] for x in artifacts),'publicArtifacts':artifacts,'refinementControlsAndProjectIamUnchanged':controls_unchanged,'existingFeatureGatesAndSettingsPreserved':True if all(x['verified'] for x in checks) else None,'playerDataWrites':False,'automaticRetry':False,'automaticRollback':False,'manualBrowserAcceptance':'PENDING','playtimeProtocol':1,'idleSeconds':180,'heartbeatSeconds':60,'backgroundPaused':True,'crossDeviceDeduplication':True,'analyticsOnly':True,'emulatorVerified':SPEC['verification'],'analyticsActivation':published,'output':str(out)};w.save(out/'postcheck-summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2));return passed

def execute(out,postcheck_only=False):
 p,w=bindings(out);cloud=cloud_client(w)
 if postcheck_only:return postcheck(out,p,w,cloud)
 if os.environ.get('NEXUS_PLAYTIME_RELEASE_APPROVAL')!='APPROVE_PLAYTIME_FOUR_EXISTING_FUNCTIONS_ADMIN_THEN_PLAYER_FILES':raise Stop('EXACT_OPERATION_APPROVAL_REQUIRED')
 if time.time()-p['createdAt']>86400:raise Stop('PLAN_EXPIRED_READ_ONLY_REVIEW_REQUIRED')
 admin_validate(out);rows=cloud.inventory()
 if protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in TARGETS}) or cloud.hosting()!=p['hosting'] or controls(cloud,w)!=p['controls'] or main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in p['targets']:
  current=rows.get(w.identity(x['region'],x['function']),{});target(current,x['region'],x['function'],w)
  if w.digest(w.canonical(current))!=x['metadataHash'] or w.policy(current)!=x['policyHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION')
 w.reserve(Path.home()/'.nexus-playtime-08be327-attempt.json',{'output':str(out),'planHash':w.digest(p),'automaticRetry':False})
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

def firestore_value(v):
 if 'mapValue' in v:return {k:firestore_value(x) for k,x in v['mapValue'].get('fields',{}).items()}
 if 'arrayValue' in v:return [firestore_value(x) for x in v['arrayValue'].get('values',[])]
 for kind in ['booleanValue','stringValue','nullValue','timestampValue']:
  if kind in v:return v[kind]
 for kind in ['integerValue','doubleValue']:
  if kind in v:return float(v[kind])
 raise Stop('UNKNOWN_CARD_CONFIG_VALUE')



HOSTING_SOURCE='#!/usr/bin/env python3\n"""Private four-file playtime Admin Hosting overlay; preserve all other live files and Hosting configuration."""\nimport argparse, datetime, gzip, hashlib, json, os, re, subprocess, time\nimport urllib.error, urllib.parse, urllib.request\nfrom pathlib import Path\nPROJECT = \'homebasedb\'\nBASE = \'https://firebasehosting.googleapis.com/v1beta1/\'\nCOMMIT=\'08be327a4d4c6301775980bf12f45a50a79864a5\'\nFILES = {}\nPLAYTIME_UI_SOURCE = "/** Read-only analytics; uses the existing verified Admin API and shared UI style. */\\nexport function createPlaytimeUI({root,api,node,button,table,formatTime,status}){\\n let version=0,active=false,busy=false,cursors=[null],page=0,query={},data;\\n const names={active:\'遊玩中\',idle:\'閒置\',background:\'背景\',offline:\'離線\'};\\n const day=ms=>new Date(ms+8*3600000).toISOString().slice(0,10);\\n const duration=ms=>{const seconds=Math.floor((ms||0)/1000);return `${Math.floor(seconds/3600)}時 ${Math.floor(seconds/60)%60}分 ${seconds%60}秒`;};\\n function field(form,label,name,type,value=\'\'){const wrap=node(\'label\',label),input=node(\'input\');input.name=name;input.type=type;input.value=value;wrap.append(input);form.append(wrap);return input;}\\n async function details(row,cursor=null,back=[]){const token=++version;busy=true;status(\'讀取遊玩明細…\');try{const result=await api(\'playtimeSessions\',{scope:row.scope,cursor});if(!active||token!==version)return;const card=node(\'section\',undefined,\'card management-card\');card.append(node(\'h2\',row.accountId+\' · 遊玩明細\'),node(\'p\',\'各次紀錄可能跨裝置重疊；統計總時間以去重後日報為準。每頁 20 次紀錄。\',\'muted\'),table([\'日期（台灣）\',\'有效遊玩\',\'前景停留\'],row.history.map(r=>[r.day,duration(r.activeMs),duration(r.foregroundMs)])),table([\'開始\',\'最後回報\',\'有效時間\',\'前景時間\',\'狀態／結束原因\'],result.rows.map(r=>[formatTime(r.startedAt),formatTime(r.lastSeenAt),duration(r.activeMs),duration(r.foregroundMs),r.endReason===\'heartbeat-timeout\'?\'回報逾時\':names[r.status]||r.status])));const pages=node(\'div\',undefined,\'pagination\'),prev=button(\'較新紀錄\',()=>details(row,back.at(-1),back.slice(0,-1))),next=button(\'較舊紀錄\',()=>details(row,result.nextCursor,[...back,cursor]));prev.disabled=!back.length;next.disabled=!result.nextCursor;pages.append(prev,next);card.append(pages);root.querySelector(\'[data-playtime-details]\')?.remove();card.dataset.playtimeDetails=\'\';root.append(card);status(\'\');}catch(e){if(active&&token===version)status(e.message||\'讀取失敗\',true);}finally{if(token===version)busy=false;}}\\n function render(){\\n  root.replaceChildren();const help=node(\'section\',undefined,\'card management-card\');help.append(node(\'h2\',\'玩家遊玩時間\'),node(\'p\',\'3 分鐘無操作即閒置；每 60 秒回報；背景暫停。台灣時間切日，只計已確認區間。資料從功能啟用後開始收集，不補算歷史。\',\'muted\'));root.append(help);\\n  const form=node(\'form\',undefined,\'filters card\');const group=field(form,\'群組 ID（選填）\',\'groupId\',\'text\',query.groupId),account=field(form,\'帳號 ID（選填）\',\'accountId\',\'text\',query.accountId),start=field(form,\'開始日期\',\'startDay\',\'date\',query.startDay),end=field(form,\'結束日期\',\'endDay\',\'date\',query.endDay);start.required=end.required=true;const submit=node(\'button\',\'查詢\',\'primary\');submit.disabled=busy;form.append(submit);form.onsubmit=e=>{e.preventDefault();query={groupId:group.value.trim(),accountId:account.value.trim(),startDay:start.value,endDay:end.value};page=0;cursors=[null];void load();};root.append(form);\\n  if(!data)return;const card=node(\'section\',undefined,\'card management-card\');card.append(node(\'p\',\'更新於 \'+formatTime(data.asOf)+\'；每頁最多 20 個農場。玩家跨群組總時數不可直接相加。\',\'muted\'));\\n  const sort=node(\'select\'),direction=node(\'select\');sort.setAttribute(\'aria-label\',\'本頁排序欄位\');direction.setAttribute(\'aria-label\',\'排序方向\');for(const [id,label]of [[\'activeMs\',\'有效遊玩\'],[\'foregroundMs\',\'前景停留\'],[\'profileActiveMs\',\'玩家跨群組去重總時間\']]){const option=node(\'option\',label);option.value=id;sort.append(option);}for(const [id,label]of [[\'desc\',\'遞減\'],[\'asc\',\'遞增\']]){const option=node(\'option\',label);option.value=id;direction.append(option);}card.append(node(\'span\',\'本頁排序：\'),sort,direction);\\n  const result=node(\'div\',undefined,\'table-wrap\'),draw=()=>{const rows=[...data.rows].sort((a,b)=>(a[sort.value]-b[sort.value])*(direction.value===\'asc\'?1:-1));result.replaceChildren(table([\'帳號\',\'群組 ID\',\'Profile ID\',\'狀態\',\'最近進場\',\'最近回報\',\'最近有效活動\',\'有效遊玩\',\'前景停留\',\'玩家跨群組去重總時間\',\'操作\'],rows.map(r=>[r.accountId,r.groupId,r.profileId,names[r.status],formatTime(r.lastStartedAt),formatTime(r.lastSeenAt),formatTime(r.lastActivityAt),duration(r.activeMs),duration(r.foregroundMs),duration(r.profileActiveMs),button(\'明細\',()=>details(r))])));};sort.onchange=direction.onchange=draw;draw();card.append(result);\\n  const controls=node(\'div\',undefined,\'pagination\'),prev=button(\'上一頁\',()=>{page--;void load();}),next=button(\'下一頁\',()=>{cursors[page+1]=data.nextCursor;page++;void load();});prev.disabled=busy||page===0;next.disabled=busy||!data.nextCursor;controls.append(prev,node(\'span\',`第 ${page+1} 頁`),next);card.append(controls);root.append(card);\\n }\\n async function load(){const token=++version;busy=true;data=null;render();status(\'讀取遊玩時間…\');try{const result=await api(\'playtimeReport\',{...query,cursor:cursors[page],pageSize:20});if(!active||token!==version)return;data=result;status(\'\');}catch(e){if(active&&token===version)status(e.message||\'查詢失敗\',true);}finally{if(active&&token===version){busy=false;render();}}}\\n return{open(){active=true;page=0;cursors=[null];query={startDay:day(Date.now()-6*86400000),endDay:day(Date.now())};data=null;render();return load();},deactivate(){active=false;version++;busy=false;},isBusy:()=>busy};\\n}\\n"\n\nclass Stop(ValueError): pass\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n def redirect_request(self, *args): return None\nOPENER = urllib.request.build_opener(NoRedirect())\ndef sha(data): return hashlib.sha256(data).hexdigest()\ndef canonical(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(\',\', \':\')).encode()\ndef save(path, value): path.write_bytes(canonical(value)+b\'\\n\')\ndef reserve(path, value):\n with path.open(\'x\') as f:\n  json.dump(value, f); f.flush(); os.fsync(f.fileno())\ndef read(url, limit=4*1024*1024):\n request=urllib.request.Request(url, headers={\'Cache-Control\':\'no-cache\',\'Accept-Encoding\':\'identity\'})\n with OPENER.open(request, timeout=45) as response: data=response.read(limit+1)\n if len(data)>limit: raise Stop(\'RESPONSE_TOO_LARGE\')\n return data\ndef api(path, body=None, method=None, raw=False):\n url=path if path.startswith(\'https://\') else BASE+path\n host=urllib.parse.urlparse(url).hostname\n if host not in [\'firebasehosting.googleapis.com\',\'upload-firebasehosting.googleapis.com\']: raise Stop(\'UNEXPECTED_API_HOST\')\n token=subprocess.run([\'gcloud\',\'auth\',\'print-access-token\',\'--quiet\'], capture_output=True, text=True, check=True).stdout.strip()\n if not token: raise Stop(\'GCLOUD_LOGIN_REQUIRED\')\n data=body if raw else None if body is None else canonical(body)\n request=urllib.request.Request(url, data=data, method=method or (\'POST\' if data is not None else \'GET\'),\n  headers={\'Authorization\':\'Bearer \'+token,\'X-Goog-User-Project\':PROJECT,\'Content-Type\':\'application/octet-stream\' if raw else \'application/json\'})\n try:\n  with OPENER.open(request, timeout=90) as response: result=response.read(8*1024*1024+1)\n except urllib.error.HTTPError as error: raise Stop(\'HOSTING_API_HTTP_\'+str(error.code)) from None\n if len(result)>8*1024*1024: raise Stop(\'API_RESPONSE_TOO_LARGE\')\n return json.loads(result) if result.strip() else {}\ndef live():\n rows=api(\'sites/\'+PROJECT+\'/releases?pageSize=1\').get(\'releases\',[])\n if len(rows)!=1 or rows[0].get(\'type\')!=\'DEPLOY\': raise Stop(\'LIVE_RELEASE_NOT_CONFIRMED\')\n return rows[0]\ndef version_name(name):\n if not isinstance(name,str) or not re.fullmatch(\'sites/homebasedb/versions/[A-Za-z0-9_-]+\',name): raise Stop(\'VERSION_IDENTITY_MISMATCH\')\n return name\ndef file_map(name):\n version_name(name); rows={}; token=\'\'\n for _ in range(30):\n  result=api(name+\'/files?pageSize=1000\'+(\'&pageToken=\'+urllib.parse.quote(token,safe=\'\') if token else \'\'))\n  for row in result.get(\'files\',[]):\n   path=row.get(\'path\'); digest=row.get(\'hash\')\n   if not isinstance(path,str) or not path.startswith(\'/\') or path in rows or not re.fullmatch(\'[a-f0-9]{64}\',digest or \'\'): raise Stop(\'INVALID_VERSION_FILE\')\n   rows[path]=digest\n  token=result.get(\'nextPageToken\')\n  if not token: return rows\n raise Stop(\'FILE_PAGE_LIMIT\')\ndef public(name): return read(\'https://homebasedb.web.app/\'+name+\'?playtime=\' +str(time.time_ns()))\n\nADDED_FILES = {\'playtime.js\': PLAYTIME_UI_SOURCE}\nPATCHED_FILES = [\'app.js\',\'index.html\',\'management.js\']\ndef once(s,before,after):\n if not before or s.count(before)!=1:raise Stop(\'ADMIN_CONTEXT_REQUIRES_REVIEW:\'+before[:60])\n return s.replace(before,after,1)\ndef patch_admin(name,data):\n if name in ADDED_FILES:\n  if data:raise Stop(\'ADMIN_PLAYTIME_MODULE_ALREADY_EXISTS\')\n  return ADDED_FILES[name].encode()\n text=data.decode(\'utf-8\')\n if \'playtime\' in text:raise Stop(\'ADMIN_PLAYTIME_ALREADY_PRESENT_REVIEW_REQUIRED\')\n if name==\'app.js\':\n  text,n=re.subn(r"(management\\.js\\?v=)[^\'\\"]+",r"\\g<1>20261208-playtime-v1",text)\n  if n!=1:raise Stop(\'ADMIN_MANAGEMENT_IMPORT_REQUIRES_REVIEW\')\n  text=once(text,\'const labels={\',"const labels={playtime:\'玩家遊玩時間\',")\n  text=once(text,"$(\'pageDescription\').textContent={", "$(\'pageDescription\').textContent={playtime:\'前景與有效遊玩時間、跨裝置去重及遊玩明細；僅供營運分析。\',")\n elif name==\'management.js\':\n  text="import {createPlaytimeUI} from \'./playtime.js?v=20261208-playtime-v1\';\\n"+text\n  text=once(text,\'const views=[\',"const views=[\'playtime\',")\n  text=once(text,\'    const report=createFarmReportUI\',"    const playtime=createPlaytimeUI({root,api,node,button,table,formatTime,status});\\n    const report=createFarmReportUI")\n  text=once(text,\'busy||report.isBusy()\', \'busy||playtime.isBusy()||report.isBusy()\')\n  text=once(text,\'open:async key=>{report.deactivate();\',\'open:async key=>{playtime.deactivate();report.deactivate();\')\n  text=once(text,\'view=key;\',"view=key;if(key===\'playtime\'){version++;return playtime.open();}")\n  text=once(text,\'deactivate:()=>{\',\'deactivate:()=>{playtime.deactivate();\')\n elif name==\'index.html\':\n  text=once(text,\'<button data-view="reports">營運報表</button>\',\'<button data-view="reports">營運報表</button><button data-view="playtime">玩家遊玩時間</button>\')\n  text,n=re.subn(r\'(src="app\\.js\\?v=)[^" ]+\',r\'\\g<1>20261208-playtime-v1\',text)\n  if n!=1:raise Stop(\'ADMIN_APP_IMPORT_REQUIRES_REVIEW\')\n else:raise Stop(\'UNEXPECTED_ADMIN_FILE\')\n return text.encode()\n\ndef validate(out):\n plan=json.loads((out/\'plan.private.json\').read_text())\n if plan.get(\'candidate\')!=COMMIT or plan.get(\'toolHash\')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/\'plan.sha256\').read_text().strip(): raise Stop(\'ADMIN_PLAN_OR_TOOL_CHANGED\')\n global FILES\n FILES=plan[\'changedFiles\']\n if set(FILES)!=(set(PATCHED_FILES)|set(ADDED_FILES)):raise Stop(\'ADMIN_SCOPE_CHANGED\')\n for name, hashes in FILES.items():\n  before=(out/\'before\'/name).read_bytes();after=(out/\'after\'/name).read_bytes()\n  if sha(before)!=hashes[\'before\'] or patch_admin(name,before)!=after or sha(after)!=hashes[\'after\']: raise Stop(\'ADMIN_ASSET_CHANGED:\'+name)\n  zipped=(out/\'gzip\'/name).read_bytes()\n  if sha(zipped)!=plan[\'files\'][\'/\'+name] or gzip.decompress(zipped)!=after: raise Stop(\'ADMIN_GZIP_BINDING_CHANGED\')\n return plan\n\ndef prepare(out):\n if any(out.iterdir()): raise Stop(\'NEW_EMPTY_ADMIN_OUTPUT_REQUIRED\')\n current=live();base=version_name(current.get(\'version\',{}).get(\'name\'));version=api(base)\n if version.get(\'status\')!=\'FINALIZED\':raise Stop(\'LIVE_NOT_FINALIZED\')\n files=file_map(base);changed={}\n for folder in [\'before\',\'after\',\'gzip\']:(out/folder).mkdir()\n for name in PATCHED_FILES+list(ADDED_FILES):\n  if name in ADDED_FILES:\n   if \'/\'+name in files:raise Stop(\'ADMIN_NEW_FILE_ALREADY_PRESENT\')\n   before=b\'\'\n  else:\n   if \'/\'+name not in files:raise Stop(\'ADMIN_FILE_MISSING:\'+name)\n   before=public(name)\n  after=patch_admin(name,before);changed[name]={\'before\':sha(before),\'after\':sha(after)}\n  (out/\'before\'/name).write_bytes(before);(out/\'after\'/name).write_bytes(after)\n  zipped=gzip.compress(after,compresslevel=9,mtime=0);(out/\'gzip\'/name).write_bytes(zipped);files[\'/\'+name]=sha(zipped)\n if live()!=current:raise Stop(\'ADMIN_CHANGED_DURING_PREPARE\')\n plan={\'candidate\':COMMIT,\'toolHash\':sha(Path(__file__).read_bytes()),\'createdAt\':time.time(),\'baselineRelease\':current,\'baselineVersion\':base,\'config\':version.get(\'config\',{}),\'files\':files,\'changedFiles\':changed}\n save(out/\'baseline-version.private.json\',version);save(out/\'plan.private.json\',plan);(out/\'plan.sha256\').write_text(sha(canonical(plan))+\'\\n\')\n validate(out)\n\ndef postcheck(out):\n plan=validate(out); attempt=json.loads((out/\'attempt.json\').read_text()); name=version_name(attempt[\'version\'])\n current=live(); version=api(name)\n checks={\'liveVersionMatches\':current.get(\'version\',{}).get(\'name\')==name,\'finalized\':version.get(\'status\')==\'FINALIZED\',\'hostingConfigPreserved\':version.get(\'config\',{})==plan[\'config\'],\'allHostedFilesMatch\':file_map(name)==plan[\'files\'],\'publicArtifactsMatch\':all(sha(public(n))==v[\'after\'] for n,v in FILES.items())}\n passed=all(checks.values())\n report={\'status\':\'PLAYTIME_ADMIN_HOSTING_RELEASE_VERIFIED\' if passed else \'PLAYTIME_ADMIN_POSTCHECK_REQUIRED_NO_RESUBMIT\',\'checks\':checks,\'changedFiles\':list(FILES),\'version\':name,\'rollbackVersion\':plan[\'baselineVersion\'],\'functionsDeploymentExecuted\':False,\'iamChangedByTool\':False,\'playerDataWrites\':False,\'featureActivation\':False,\'automaticRetry\':False,\'automaticRollback\':False,\'manualBrowserAcceptance\':\'PENDING\',\'output\':str(out)}\n save(out/\'postcheck.json\',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed\n\ndef execute(out):\n plan=validate(out)\n if time.time()-plan[\'createdAt\']>86400 or live()!=plan[\'baselineRelease\']: raise Stop(\'BASELINE_CHANGED_OR_PLAN_EXPIRED\')\n # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.\n reserve(Path.home()/\'.nexus-playtime-admin-v1-attempt.json\',{\'output\':str(out),\'candidate\':COMMIT})\n save(out/\'attempt-started.json\',{\'startedAt\':datetime.datetime.now(datetime.timezone.utc).isoformat()})\n print(\'建立單次 Hosting 版本；保留其他檔案與現行安全設定\',flush=True)\n version=api(\'sites/\'+PROJECT+\'/versions\',{\'config\':plan[\'config\']}); name=version_name(version.get(\'name\')); save(out/\'attempt.json\',{\'version\':name})\n result=api(name+\':populateFiles\',{\'files\':plan[\'files\']}); required=result.get(\'uploadRequiredHashes\',[])\n blobs={sha((out/\'gzip\'/n).read_bytes()):(out/\'gzip\'/n).read_bytes() for n in FILES}\n if not isinstance(required,list) or set(required)-set(blobs): raise Stop(\'UNEXPECTED_OLD_FILE_UPLOAD_REQUIRED_NO_RELEASE\')\n upload=result.get(\'uploadUrl\',\'\')\n for digest in required: api(upload.rstrip(\'/\')+\'/\'+digest,blobs[digest],raw=True)\n api(name+\'?updateMask=status\',{\'status\':\'FINALIZED\'},method=\'PATCH\')\n if file_map(name)!=plan[\'files\'] or api(name).get(\'config\',{})!=plan[\'config\']: raise Stop(\'FINAL_VERSION_NOT_VERIFIED_NO_RELEASE\')\n if live()!=plan[\'baselineRelease\']: raise Stop(\'LIVE_CHANGED_NO_RELEASE\')\n reserve(out/\'release-attempt.json\',{\'version\':name,\'automaticRetry\':False})\n api(\'sites/\'+PROJECT+\'/releases?versionName=\'+urllib.parse.quote(name,safe=\'\'),{\'message\':\'玩家遊玩時間查詢；保留其他營運功能\'})\n for _ in range(12):\n  if all(sha(public(n))==v[\'after\'] for n,v in FILES.items()): break\n  print(\'等待公開檔案更新；僅唯讀核對，不重送部署\',flush=True);time.sleep(5)\n return postcheck(out)\n'
def admin_helper(out):
 path=out/'playtime-hosting-helper.py';expected=HOSTING_SOURCE.encode()
 if path.exists() and path.read_bytes()!=expected:raise Stop('ADMIN_HELPER_CHANGED')
 if not path.exists():path.write_bytes(expected)
 spec=importlib.util.spec_from_file_location('playtime_hosting_helper',path);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h);return h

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
   frames=traceback.extract_tb(e.__traceback__);last=frames[-1] if frames else None
   print(json.dumps({'error':'NameError','missingName':getattr(e,'name',None),'function':last.name if last else None,'line':last.lineno if last else None},ensure_ascii=False),file=__import__('sys').stderr)
  raise SystemExit('停止；保留證據，只執行postcheck，不重送／不自動回復：'+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__))
