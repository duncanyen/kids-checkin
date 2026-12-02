#!/usr/bin/env python3
"""Finish only never-submitted Singapore raven repair targets, then publish the original prepared player commit."""
import argparse,hashlib,importlib.util,json,os,sys,time
from pathlib import Path
ORIGINAL_SHA='f3a88a3d6ec71a5b45f55bcc28311349d6993df08b93546b73c85906b312fe37'
COMPLETED=[('asia-east1',n) for n in ('gameOpsFarmTransaction','gameOpsAdmin')]
REMAINING=[('asia-southeast1',n) for n in ('gameOpsFarmTransaction','gameOpsAdmin')]
class Stop(ValueError):pass

def load(out):
 tool=out.parent/'release.py'
 if hashlib.sha256(tool.read_bytes()).hexdigest()!=ORIGINAL_SHA:raise Stop('ORIGINAL_TOOL_CHANGED')
 spec=importlib.util.spec_from_file_location('original_eclipse_raven_repair',tool);r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
 p,w=r.bindings(out)
 if [(x['region'],x['function']) for x in p['targets']]!=COMPLETED+REMAINING:raise Stop('EXACT_ORIGINAL_FOUR_TARGETS_REQUIRED')
 return r,p,w

def prefix(x):return x['region']+'-'+x['function']
def identity(x):return x['region'],x['function']

def globals_unchanged(out,p,r,w,cloud):
 if w.digest(r.release_settings(w))!=p['releaseSettingsHash']:raise Stop('CONFIG_OR_REFINEMENT_RELEASE_CHANGED_NO_DEPLOY')
 rows=cloud.inventory()
 if r.protected(rows,w)!=p['protected'] or set(rows)!=(set(p['protected'])|{w.identity(*x) for x in COMPLETED+REMAINING}) or cloud.hosting()!=p['hosting'] or r.main_ref(w)!=p['main']:raise Stop('PROTECTED_BASELINE_CHANGED')
 return rows

def unsubmitted(out,x,r,w,cloud,row=None):
 key=prefix(x)
 if any((out/(key+'-'+suffix+'.json')).exists() for suffix in ('attempt','operation.private')):raise Stop('SINGAPORE_ALREADY_ATTEMPTED_POSTCHECK_ONLY:'+key)
 row=cloud.describe(*identity(x)) if row is None else row
 r.target(row,*identity(x),w)
 if w.digest(w.canonical(row))!=x['metadataHash'] or w.policy(row)!=x['policyHash']:raise Stop('SINGAPORE_BASELINE_CHANGED:'+key)
 old=(out/(key+'-before.zip')).read_bytes()
 if w.archive_map(cloud.archive(row))!=w.archive_map(old):raise Stop('SINGAPORE_SOURCE_NOT_ORIGINAL:'+key)
 return row

def inspect(out,p,r,w,cloud):
 if time.time()-p['createdAt']>86400:raise Stop('ORIGINAL_PLAN_EXPIRED')
 original=json.loads((Path.home()/'.nexus-eclipse-raven-repair-2ba8c1a-attempt.json').read_text())
 if original.get('output')!=str(out) or original.get('planHash')!=w.digest(p):raise Stop('ORIGINAL_ATTEMPT_NOT_BOUND_TO_THIS_PLAN')
 if (out/'raven-singapore-continuation-attempt.json').exists():raise Stop('CONTINUATION_ALREADY_ATTEMPTED_POSTCHECK_ONLY')
 if (out/'player-push-attempt.json').exists():raise Stop('PLAYER_PUBLICATION_ALREADY_ATTEMPTED_POSTCHECK_ONLY')
 rows=globals_unchanged(out,p,r,w,cloud)
 for x in p['targets']:
  if identity(x) in COMPLETED:
   if not (out/(prefix(x)+'-attempt.json')).exists():raise Stop('TAIWAN_ORIGINAL_ATTEMPT_MISSING')
   r.verify(cloud,x,out,w)
  else:unsubmitted(out,x,r,w,cloud,rows.get(w.identity(*identity(x)),{}))
 report={'status':'RAVEN_SINGAPORE_CONTINUATION_READY','originalPlanHash':w.digest(p),'verifiedCompleted':2,'neverSubmittedTargets':[w.identity(*x) for x in REMAINING],'productionWrites':False,'frontendPublished':False,'publicationCommit':p['publicationCommit'],'automaticRetry':False,'output':str(out)}
 w.save(out/'raven-singapore-continuation-review.json',report);print(json.dumps(report,ensure_ascii=False,indent=2))
 return report

def execute(out,p,r,w,cloud):
 if os.environ.get('NEXUS_RAVEN_SINGAPORE_CONTINUATION')!='CONTINUE_RAVEN_TWO_NEVER_SUBMITTED_SINGAPORE_THEN_PREPARED_PLAYER_COMMIT':raise Stop('EXACT_CONTINUATION_SCOPE_REQUIRED')
 inspect(out,p,r,w,cloud)
 w.reserve(out/'raven-singapore-continuation-attempt.json',{'planHash':w.digest(p),'targets':REMAINING,'automaticRetry':False})
 completed=[x for x in p['targets'] if identity(x) in COMPLETED]
 for x in p['targets']:
  if identity(x) not in REMAINING:continue
  globals_unchanged(out,p,r,w,cloud)
  for done in completed:r.verify(cloud,done,out,w)
  unsubmitted(out,x,r,w,cloud)
  key=prefix(x);w.reserve(out/(key+'-attempt.json'),{'name':w.identity(*identity(x)),'onlyUpdateMask':'buildConfig.source','continuation':True})
  print('僅續行尚未送出的Functions：'+key,flush=True)
  source=cloud.upload(x['region'],(out/(key+'-new.zip')).read_bytes())
  row=cloud.describe(*identity(x))
  if w.digest(w.canonical(row))!=x['metadataHash'] or w.policy(row)!=x['policyHash']:raise Stop('TARGET_CHANGED_DURING_UPLOAD_NO_PATCH_SENT')
  op=cloud.request('https://cloudfunctions.googleapis.com/v2/'+w.identity(*identity(x))+'?updateMask=buildConfig.source',{'name':w.identity(*identity(x)),'buildConfig':{'source':{'storageSource':source}}},method='PATCH')
  w.save(out/(key+'-operation.private.json'),op);w.wait_operation(cloud,op.get('name',''),out,key);r.verify(cloud,x,out,w);completed.append(x)
 checks,scope,hosting=r.backend_checks(out,p,w,cloud)
 if not all(x['verified'] for x in checks) or not scope or not hosting or r.main_ref(w)!=p['main']:raise Stop('BACKEND_NOT_VERIFIED_NO_PLAYER_PUSH')
 r.publish_player(out,p,w)
 for attempt in range(12):
  if all(x['matches'] for x in r.public_check(w)):break
  print('等待Pages更新；僅唯讀核對，不重送部署。',flush=True);time.sleep(10)
 return r.postcheck(out,p,w,cloud)

def fresh_cloud(w):
 class FreshCloud(w.Cloud):
  def request(self,*args,**kwargs):
   # Ask gcloud for a current token at each boundary; never replay a failed API call.
   self.token=None
   return super().request(*args,**kwargs)
 return FreshCloud()

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);g=parser.add_mutually_exclusive_group(required=True);g.add_argument('--review',action='store_true');g.add_argument('--execute-unsubmitted',action='store_true');args=parser.parse_args();os.umask(0o077)
 if any(os.environ.get(k) for k in ('FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST')):raise Stop('FORMAL_TOOL_REJECTS_EMULATOR_ENV')
 out=args.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 r,p,w=load(out);cloud=fresh_cloud(w)
 if args.review:inspect(out,p,r,w,cloud)
 elif not execute(out,p,r,w,cloud):raise SystemExit(2)
if __name__=='__main__':
 try:main()
 except KeyboardInterrupt:raise SystemExit('本機等待已中斷；保留同一目錄，只執行原release.py --postcheck，不重送。')
 except Exception as e:raise SystemExit('停止；保留證據，只做原工具postcheck：'+(str(e) if isinstance(e,ValueError) else type(e).__name__))
