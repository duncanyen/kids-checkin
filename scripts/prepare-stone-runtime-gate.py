#!/usr/bin/env python3
"""Prepare version-bound, environment-only stone release-control change. No cloud mutations without separate explicit authorization."""
import argparse,copy,datetime,hashlib,importlib.util,json,os,re,shlex,subprocess,sys,time,urllib.request
from pathlib import Path
PROJECT='homebasedb';KEY='NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED'
VERSION='ops-28cb6746cd3db8c3a5c422d1cf07bdb3696bfe1358fda9df47f54d7b12857af3'
BUSINESS_HASH='b28be4f554ecb7feaf19b9edd8d29ad31c6917404d0fb8d43b97a7e40ba05be6'
TARGETS=[(r,n) for r in ('asia-east1','asia-southeast1') for n in ('gameOpsFarmTransaction','gameOpsDailyChallenges','gameOpsRedeem','gameOpsAdmin')]
FLAGS=['instances','refinement','combat','reset','stoneSources']
PINS={
 'review-single-farm-stones.py':('6d87598430f46ee173a53ec98c9d1cab79820f91','e85a0e4162b9730d24342e2c7f6f45f4e49948964debd0eff4e5f26e3c9cde61'),
 'lib/stone-opening-review.cjs':('6d87598430f46ee173a53ec98c9d1cab79820f91','8cd9a3f66f79fdf864c721ff2250f9f03397e63ad717bc76dd5e741aeea119ee'),
 'release-weekly-rankings-20261130.py':('f33c74d44185b8fb86ad14a86e5e81551684bc1b','8ae159aab1ef8f94c6f2420db58e43a82e800289e0a15af575cea6bfa3a33702')}
READ_PIN='ca0a903e012cb9d4c6ff7ce5c12b91e259f4fe1dc531fee5141697b50f4ec4db'
POINTERS={'refining':('ops_game_config/refining','ops_refinement_versions/'),'reset':('ops_game_config/refinement-reset','ops_refinement_reset_versions/'),'stones':('ops_game_config/refinement-stones','ops_refinement_stone_versions/')}
class Stop(ValueError):pass
def sha(x):return hashlib.sha256(x).hexdigest()
def digest(x):return sha(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())
def save(p,data):
 tmp=p.with_name(p.name+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');tmp.chmod(0o600);tmp.replace(p)
def reserve(p,data):
 with p.open('x') as f:json.dump(data,f);f.flush();os.fsync(f.fileno())
def fixed(p,h):
 if not p.is_file() or sha(p.read_bytes())!=h:raise Stop('LOCAL_PIN_MISMATCH:'+p.name)
 return p

def load(p,name):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def dependencies(out,download=False):
 root=out/'dependencies'
 if download:
  root.mkdir();opener=urllib.request.build_opener(type('NoRedirect',(urllib.request.HTTPRedirectHandler,),{'redirect_request':lambda self,*a:None})())
  for rel,(commit,h) in PINS.items():
   with opener.open('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+commit+'/scripts/'+rel,timeout=60) as r:data=r.read(2*1024*1024)
   if sha(data)!=h:raise Stop('DEPENDENCY_DOWNLOAD_HASH_MISMATCH')
   p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 for rel,(_,h) in PINS.items():fixed(root/rel,h)
 return load(root/'review-single-farm-stones.py','fixed_stone_review'),load(root/'release-weekly-rankings-20261130.py','fixed_metadata')

def check_review(report,bundle):
 if report.get('scopeHash')!='7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e' or report.get('productionWrites') is not False:raise Stop('REVIEW_SCOPE_OR_MODE_MISMATCH')
 for key in POINTERS:
  c=report.get('channels',{}).get(key,{})
  if c.get('configured') is not True or c.get('version')!=VERSION or c.get('revision')!=1 or not re.fullmatch('[a-f0-9]{64}',c.get('contentHash','')):raise Stop('EXPECTED_PUBLISHED_VERSION_NOT_VERIFIED:'+key)
 business={k:{p:v for p,v in b.items() if p not in ('version','effectiveAt')} for k,b in bundle.items()}
 if digest(business)!=BUSINESS_HASH or digest(bundle)!=report['bundleHash']:raise Stop('PUBLISHED_PARAMETERS_DIFFER_FROM_APPROVED_PREVIEW')
 release=report.get('release',{})
 if release.get('revision')!=0 or release.get('version') is not None or release.get('allowlistCount')!=0 or release.get('flags')!={k:False for k in FLAGS}:raise Stop('RELEASE_MUST_STILL_BE_UNINITIALIZED_AND_ALL_CLOSED')
 allowed={'RUNTIME_RELEASE_CONTROL_CLOSED_OR_UNKNOWN_SEPARATE_CHANGE_REQUIRED','ACTIVE_BATTLE_REVIEW_BEFORE_OPENING'}
 if set(report.get('gaps',[]))-allowed:raise Stop('UNRESOLVED_STONE_READINESS_GAP')
 if not all(r.get('matches') is True for r in report.get('publicStoneFiles',[])) or len(report.get('publicStoneFiles',[]))!=5:raise Stop('PLAYER_STONE_FILES_NOT_VERIFIED')
 return {k:report['channels'][k] for k in POINTERS}

def env_for(original,enabled):
 result=copy.deepcopy(original)
 if enabled:result[KEY]='true'
 return result

def validate_target(row,region,name,expected,w):
 test=copy.deepcopy(row);env=test.get('serviceConfig',{}).get('environmentVariables',{})
 actual=env.get(KEY,'false')
 if actual!=expected:raise Stop('RUNTIME_GATE_STATE_MISMATCH:'+region+'/'+name)
 env[KEY]='false';w.closed(test,name,region)
 return row

def expected_config(before,enabled,w):
 row=copy.deepcopy(before)
 if enabled:row['serviceConfig']['environmentVariables']=env_for(row['serviceConfig'].get('environmentVariables',{}),True)
 return w.stable_config(row)

def policy(w,row,out=None,name=None):
 service=row.get('serviceConfig',{}).get('service','');m=re.fullmatch(r'projects/(?:homebasedb|476832900272)/locations/([^/]+)/services/([^/]+)',service)
 if not m:raise Stop('RUN_RESOURCE_IDENTITY_UNKNOWN')
 raw=json.loads(w.run(['gcloud','run','services','get-iam-policy',m[2],'--region='+m[1],'--project='+PROJECT,'--billing-project='+PROJECT,'--format=json']))
 if out is not None:save(out/(name+'-invoker-policy.private.json'),raw)
 return digest({'bindings':sorted([{**b,'members':sorted(b.get('members',[]))} for b in raw.get('bindings',[])],key=lambda b:json.dumps(b,sort_keys=True)),'auditConfigs':raw.get('auditConfigs',[])})

def protected(rows,w):
 targets={w.identity(*x) for x in TARGETS}
 return {k:digest(w.canonical(v)) for k,v in rows.items() if k not in targets}

def settings_guard(plan,reader):
 # Seven exact configuration documents only; no queries, player reads or writes.
 paths=['ops_refinement_release/current']+[v[0] for v in POINTERS.values()]+[v[1]+VERSION for v in POINTERS.values()]
 reader.MASK=['schemaVersion','activeVersion','revision','version','effectiveAt','contentHash','levels','enabled','coinsRefundBp','stonesRefundBp','checkin','mission','chests','gift','extensions','flags','allowlist']
 docs,_=reader.Cloud(paths).batch(paths)
 if docs['ops_refinement_release/current'] is not None:raise Stop('RELEASE_POINTER_CREATED_SINCE_PLAN_NO_RUNTIME_WRITE')
 for key,(pointer,prefix) in POINTERS.items():
  p=docs[pointer];raw=docs[prefix+VERSION];approved=plan['bundle'][key]
  if not p or p.get('schemaVersion')!=1 or p.get('revision')!=1 or p.get('activeVersion')!=VERSION or not raw:raise Stop('SETTINGS_POINTER_CHANGED:'+key)
  selected={k:raw.get(k) for k in approved}
  if digest(selected)!=plan['channels'][key]['contentHash'] or raw.get('contentHash')!=plan['channels'][key]['contentHash']:raise Stop('SETTINGS_CONTENT_CHANGED:'+key)
 return True

def prepare(args,out):
 if any(out.iterdir()):raise Stop('PREPARE_REQUIRES_NEW_EMPTY_DIRECTORY')
 review,w=dependencies(out,True);proof=out/'read-only-review';a=type('ReviewArgs',(),{'prepared_dir':args.prepared_dir,'original_review':args.original_review,'output':proof})()
 report=review.review(a);bundle=json.loads((proof/'bundle-draft.private.json').read_text())['bundle'];channels=check_review(report,bundle)
 cloud=w.Cloud();rows=cloud.inventory();hosting=cloud.hosting();targets=[]
 for region,name in TARGETS:
  prefix=region+'-'+name;row=validate_target(rows.get(w.identity(region,name),{}),region,name,'false',w)
  print('唯讀保存設定／來源／權限：'+prefix,flush=True);save(out/(prefix+'-before.private.json'),row)
  archive=cloud.archive(row);(out/(prefix+'-source-before.zip')).write_bytes(archive);manifest=w.archive_map(archive)
  targets.append({'region':region,'function':name,'metadataHash':digest(w.canonical(row)),'sourceArchiveSha256':sha(archive),'sourceManifest':manifest,'sourceTreeHash':digest(manifest),'policyHash':policy(w,row,out,prefix)})
 plan={'project':PROJECT,'version':VERSION,'businessHash':BUSINESS_HASH,'toolSha256':sha(Path(__file__).read_bytes()),'bundle':bundle,'channels':channels,'release':report['release'],'targets':targets,'protected':protected(rows,w),'hosting':hosting,'originalReview':str(args.original_review.resolve()),'createdAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'featureActivation':False,'onlyChangedEnvironmentVariable':KEY}
 plan_hash=digest(plan);save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(plan_hash+'\n')
 python=sys.executable;tool=str(Path(__file__).resolve())
 for filename,mode,env in [('execute-after-approval.sh','--execute-approved',('NEXUS_STONE_RUNTIME_APPROVAL','APPROVE_PREPARED_STONE_RUNTIME_GATE_ONLY')),('postcheck-only.sh','--postcheck',None),('rollback-after-approval.sh','--rollback-approved',('NEXUS_STONE_RUNTIME_ROLLBACK_APPROVAL','APPROVE_CONDITIONAL_STONE_RUNTIME_ROLLBACK'))]:
  text='#!/usr/bin/env bash\nset -euo pipefail\numask 077\n'
  if env:text+='test "${'+env[0]+':-}" = '+shlex.quote(env[1])+' || { echo "Separate explicit approval required"; exit 1; }\n'
  text+='exec '+shlex.quote(python)+' '+shlex.quote(tool)+' --output '+shlex.quote(str(out))+' '+mode+'\n';p=out/filename;p.write_text(text);p.chmod(0o700)
 summary={'status':'RUNTIME_GATE_PLAN_PREPARED_NOT_EXECUTED','planHash':plan_hash,'publishedVersion':VERSION,'channels':channels,'businessParametersMatchApprovedPreview':True,'release':report['release'],'targets':[{'region':x['region'],'function':x['function'],'sourceTreeHash':x['sourceTreeHash']} for x in targets],'onlyEnvironmentChange':{KEY:'false/absent -> true'},'sourceChanges':False,'iamChanges':False,'otherEnvironmentChanges':False,'playerWrites':False,'settingsWrites':False,'whitelistWrites':False,'statisticsEnabled':False,'executionAuthorized':False,'output':str(out)}
 save(out/'summary.json',summary);print(json.dumps(summary,ensure_ascii=False,indent=2));return summary

def bindings(out):
 plan=json.loads((out/'plan.private.json').read_text())
 if digest(plan)!=(out/'plan.sha256').read_text().strip() or plan['toolSha256']!=sha(Path(__file__).read_bytes()) or plan.get('project')!=PROJECT or plan.get('version')!=VERSION or plan.get('businessHash')!=BUSINESS_HASH or [(x['region'],x['function']) for x in plan['targets']]!=TARGETS:raise Stop('PREPARED_PLAN_OR_TOOL_CHANGED')
 review,w=dependencies(out);fixed(Path(plan['originalReview']),READ_PIN);reader=load(Path(plan['originalReview']),'fixed_configuration_reader')
 for x in plan['targets']:
  prefix=x['region']+'-'+x['function'];archive=(out/(prefix+'-source-before.zip')).read_bytes();before=json.loads((out/(prefix+'-before.private.json')).read_text())
  if sha(archive)!=x['sourceArchiveSha256'] or w.archive_map(archive)!=x['sourceManifest'] or digest(w.canonical(before))!=x['metadataHash']:raise Stop('PRIVATE_BASELINE_CHANGED')
 return plan,reader,w

def verify_target(cloud,x,out,w,enabled):
 region,name=x['region'],x['function'];prefix=region+'-'+name;row=validate_target(cloud.describe(region,name),region,name,'true' if enabled else 'false',w);before=json.loads((out/(prefix+'-before.private.json')).read_text())
 if w.stable_config(row)!=expected_config(before,enabled,w):raise Stop('OTHER_RUNTIME_OR_BUILD_SETTING_CHANGED:'+prefix)
 if w.archive_map(cloud.archive(row))!=x['sourceManifest']:raise Stop('FUNCTION_SOURCE_CHANGED:'+prefix)
 if policy(w,row)!=x['policyHash']:raise Stop('INVOKER_IAM_CHANGED:'+prefix)
 save(out/(prefix+('-enabled' if enabled else '-restored')+'.private.json'),row);return row

def inspect(out,plan,reader,w,cloud):
 results=[]
 for x in plan['targets']:
  try:
   row=cloud.describe(x['region'],x['function']);v=row.get('serviceConfig',{}).get('environmentVariables',{}).get(KEY,'false')
   if v not in ('true','false'):raise Stop('UNKNOWN_GATE_VALUE')
   verify_target(cloud,x,out,w,v=='true');results.append({'region':x['region'],'function':x['function'],'verified':True,'gateEnabled':v=='true'})
  except Exception as e:results.append({'region':x['region'],'function':x['function'],'verified':False,'error':str(e) if isinstance(e,(Stop,w.Stop)) else type(e).__name__})
 settings=True
 try:settings_guard(plan,reader)
 except Exception:settings=False
 rows=cloud.inventory();scope=protected(rows,w)==plan['protected'] and set(rows)==set(plan['protected'])|{w.identity(*x) for x in TARGETS};hosting=cloud.hosting()==plan['hosting'];all_ok=len(results)==8 and all(x['verified'] for x in results);enabled=sum(x.get('gateEnabled') is True for x in results)
 status='RUNTIME_GATE_ENABLED_WHITELIST_CLOSED_VERIFIED' if all_ok and enabled==8 and settings and scope and hosting else 'RUNTIME_GATE_CLOSED_BASELINE_VERIFIED' if all_ok and enabled==0 and settings and scope and hosting else 'POSTCHECK_REQUIRED_NO_AUTOMATIC_RETRY'
 result={'status':status,'planHash':digest(plan),'publishedVersion':VERSION,'settingsAndClosedReleaseVerified':settings,'verifiedFunctions':sum(x['verified'] for x in results),'enabledGateCount':enabled,'functions':results,'sourceUnchanged':True if all_ok else None,'otherParametersAndInvokerIamUnchanged':True if all_ok else None,'protectedServicesUnchanged':scope,'adminHostingUnchanged':hosting,'playerFeatureActivation':False if settings else None,'playerWrites':False,'settingsWrites':False,'whitelistWrites':False,'automaticRollback':False,'output':str(out)}
 save(out/'postcheck-summary.json',result);print(json.dumps(result,ensure_ascii=False,indent=2));return result

def execute(args,out):
 plan,reader,w=bindings(out);cloud=w.Cloud()
 if args.postcheck:return inspect(out,plan,reader,w,cloud)
 rollback=args.rollback_approved
 env='NEXUS_STONE_RUNTIME_ROLLBACK_APPROVAL' if rollback else 'NEXUS_STONE_RUNTIME_APPROVAL';value='APPROVE_CONDITIONAL_STONE_RUNTIME_ROLLBACK' if rollback else 'APPROVE_PREPARED_STONE_RUNTIME_GATE_ONLY'
 if os.environ.get(env)!=value:raise Stop('SEPARATE_EXPLICIT_'+('ROLLBACK' if rollback else 'RUNTIME_CHANGE')+'_APPROVAL_REQUIRED')
 if not rollback and datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(plan['createdAt'])>datetime.timedelta(hours=24):raise Stop('PLAN_EXPIRED_PREPARE_FRESH_READ_ONLY_BASELINE')
 settings_guard(plan,reader);rows=cloud.inventory()
 if protected(rows,w)!=plan['protected'] or set(rows)!=set(plan['protected'])|{w.identity(*x) for x in TARGETS} or cloud.hosting()!=plan['hosting']:raise Stop('PROTECTED_BASELINE_CHANGED')
 for x in plan['targets']:
  row=rows.get(w.identity(x['region'],x['function']),{})
  if not rollback and digest(w.canonical(row))!=x['metadataHash']:raise Stop('TARGET_CHANGED_SINCE_PREPARATION:'+x['function'])
  if rollback:
   state=row.get('serviceConfig',{}).get('environmentVariables',{}).get(KEY,'false')
   if state not in ('true','false'):raise Stop('ROLLBACK_GATE_STATE_UNKNOWN')
   before=json.loads((out/(x['region']+'-'+x['function']+'-before.private.json')).read_text())
   if w.stable_config(row)!=expected_config(before,state=='true',w):raise Stop('ROLLBACK_OTHER_CONFIGURATION_CHANGED')
 marker=Path.home()/('.nexus-stone-runtime-'+('rollback' if rollback else 'enable')+'-attempt.json')
 reserve(marker,{'output':str(out),'planHash':digest(plan),'operation':'rollback' if rollback else 'enable','automaticRetry':False})
 save(out/('rollback-approval.private.json' if rollback else 'execution-approval.private.json'),{'explicitOperation':value,'planHash':digest(plan),'recordedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()})
 for x in plan['targets']:
  settings_guard(plan,reader);region,name=x['region'],x['function'];prefix=region+'-'+name;current=cloud.describe(region,name)
  if rollback:
   state=current.get('serviceConfig',{}).get('environmentVariables',{}).get(KEY,'false')
   if state=='false':verify_target(cloud,x,out,w,False);continue
   verify_target(cloud,x,out,w,True)
  else:
   if digest(w.canonical(current))!=x['metadataHash']:raise Stop('TARGET_DRIFT_BEFORE_CHANGE:'+prefix)
   verify_target(cloud,x,out,w,False)
  before=json.loads((out/(prefix+'-before.private.json')).read_text());envmap=env_for(before['serviceConfig'].get('environmentVariables',{}),not rollback)
  # Re-read immediately before the environment-map PATCH to detect concurrent updates.
  if digest(w.canonical(cloud.describe(region,name)))!=digest(w.canonical(current)):raise Stop('CONCURRENT_FUNCTION_CHANGE:'+prefix)
  attempt=prefix+('-rollback' if rollback else '-enable');reserve(out/(attempt+'-attempt.json'),{'onlyField':'serviceConfig.environmentVariables','onlyVariable':KEY,'sourceChanged':False})
  print(('回復原主開關：' if rollback else '更新單一主開關：')+prefix,flush=True)
  body={'name':w.identity(region,name),'serviceConfig':{'environmentVariables':envmap}}
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(region,name)+'?updateMask=serviceConfig.environmentVariables',body,method='PATCH');save(out/(attempt+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,attempt);verify_target(cloud,x,out,w,not rollback);settings_guard(plan,reader)
 return inspect(out,plan,reader,w,cloud)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--prepared-dir',type=Path,default=Path.home()/'nexus-single-farm-plan.pfBzTt/result');p.add_argument('--original-review',type=Path,default=Path.home()/'nexus-migration-review.jdqwRi/review.py');g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute-approved',action='store_true');g.add_argument('--postcheck',action='store_true');g.add_argument('--rollback-approved',action='store_true');a=p.parse_args()
 os.umask(0o077)
 if any(os.environ.get(k) for k in ('FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST')):raise Stop('PRODUCTION_METADATA_TOOL_REJECTS_EMULATOR_ENV')
 out=a.output.expanduser().resolve()
 if any((x/'.git').exists() for x in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_MUST_BE_OUTSIDE_GIT')
 out.mkdir(parents=True,exist_ok=True,mode=0o700);out.chmod(0o700)
 if a.prepare:prepare(a,out)
 else:execute(a,out)
if __name__=='__main__':
 try:main()
 except Exception as e:
  print('停止；保留原證據，只做postcheck、不自動重送／回復：'+(str(e) if isinstance(e,ValueError) or type(e).__name__=='Stop' else type(e).__name__),file=sys.stderr);raise SystemExit(1)
