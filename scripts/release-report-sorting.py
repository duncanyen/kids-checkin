#!/usr/bin/env python3
"""Approved five-file Hosting-only report sorting release. No CLI deployment, Functions, IAM or player writes."""
import argparse, datetime, gzip, hashlib, json, os, re, subprocess, time
import urllib.error, urllib.parse, urllib.request
from pathlib import Path
PROJECT = 'homebasedb'
BASE = 'https://firebasehosting.googleapis.com/v1beta1/'
COMMIT = 'ceba7e5aa197fa5b79050548084f6e65f5b68206'
FILES = {'app.js': {'before': 'f5f7192d0c1fc2f73c8857f00786445de821a44d89bb0a1baa7a8e14672ed0f9', 'after': 'c3929f9e903df3613ec05727053bff79c2703b5eeab41840401b91a62d3b9b8f'}, 'index.html': {'before': '652dd72ef53d23a258feecce545b3048e946e7ed8f77a95de694a7b33ab79e8a', 'after': 'acb0d0a33b66a6c43b316d5cb6f5f8f8665136ca682d92fb96c3cded90cb7154'}, 'management.js': {'before': '16b17b769d00904e9d4997939338fe731891fa363636802c17e9be212260243c', 'after': '8858560471b2d281dab771306295580ff3a3c7b47fd2e233659a703c9638c4d7'}, 'report.js': {'before': '1b8c81c4791a350fc1812c256abfbc6303fb6519a836a086de72652f464a339a', 'after': '13cf8d17fcc0ac8ddfafd074afc4da6a1b33c072385f4946ea937271aaef7588'}, 'styles.css': {'before': '3cbb118fb31304e9e95f0e8c9b731b54652b0d9c1e8d3178ecb50f78955146c3', 'after': 'd3a3a51dde97019cd54021588f7cabf7853c9cf16822ad16a5387252b0270e75'}}

class Stop(ValueError): pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self, *args): return None
OPENER = urllib.request.build_opener(NoRedirect())
def sha(data): return hashlib.sha256(data).hexdigest()
def canonical(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
def save(path, value): path.write_bytes(canonical(value)+b'\n')
def reserve(path, value):
 with path.open('x') as f:
  json.dump(value, f); f.flush(); os.fsync(f.fileno())
def read(url, limit=4*1024*1024):
 request=urllib.request.Request(url, headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
 with OPENER.open(request, timeout=45) as response: data=response.read(limit+1)
 if len(data)>limit: raise Stop('RESPONSE_TOO_LARGE')
 return data
def api(path, body=None, method=None, raw=False):
 url=path if path.startswith('https://') else BASE+path
 host=urllib.parse.urlparse(url).hostname
 if host not in ['firebasehosting.googleapis.com','upload-firebasehosting.googleapis.com']: raise Stop('UNEXPECTED_API_HOST')
 token=subprocess.run(['gcloud','auth','print-access-token','--quiet'], capture_output=True, text=True, check=True).stdout.strip()
 if not token: raise Stop('GCLOUD_LOGIN_REQUIRED')
 data=body if raw else None if body is None else canonical(body)
 request=urllib.request.Request(url, data=data, method=method or ('POST' if data is not None else 'GET'),
  headers={'Authorization':'Bearer '+token,'X-Goog-User-Project':PROJECT,'Content-Type':'application/octet-stream' if raw else 'application/json'})
 try:
  with OPENER.open(request, timeout=90) as response: result=response.read(8*1024*1024+1)
 except urllib.error.HTTPError as error: raise Stop('HOSTING_API_HTTP_'+str(error.code)) from None
 if len(result)>8*1024*1024: raise Stop('API_RESPONSE_TOO_LARGE')
 return json.loads(result) if result.strip() else {}
def live():
 rows=api('sites/'+PROJECT+'/releases?pageSize=1').get('releases',[])
 if len(rows)!=1 or rows[0].get('type')!='DEPLOY': raise Stop('LIVE_RELEASE_NOT_CONFIRMED')
 return rows[0]
def version_name(name):
 if not isinstance(name,str) or not re.fullmatch('sites/homebasedb/versions/[A-Za-z0-9_-]+',name): raise Stop('VERSION_IDENTITY_MISMATCH')
 return name
def file_map(name):
 version_name(name); rows={}; token=''
 for _ in range(30):
  result=api(name+'/files?pageSize=1000'+('&pageToken='+urllib.parse.quote(token,safe='') if token else ''))
  for row in result.get('files',[]):
   path=row.get('path'); digest=row.get('hash')
   if not isinstance(path,str) or not path.startswith('/') or path in rows or not re.fullmatch('[a-f0-9]{64}',digest or ''): raise Stop('INVALID_VERSION_FILE')
   rows[path]=digest
  token=result.get('nextPageToken')
  if not token: return rows
 raise Stop('FILE_PAGE_LIMIT')
def public(name): return read('https://homebasedb.web.app/'+name+'?report_sort='+str(time.time_ns()))
def validate(out):
 plan=json.loads((out/'plan.private.json').read_text())
 if plan.get('candidate')!=COMMIT or plan.get('toolHash')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/'plan.sha256').read_text().strip(): raise Stop('PLAN_OR_TOOL_CHANGED')
 for name, hashes in FILES.items():
  if sha((out/'after'/name).read_bytes())!=hashes['after'] or sha((out/'before'/name).read_bytes())!=hashes['before']: raise Stop('ASSET_CHANGED:'+name)
  zipped=(out/'gzip'/name).read_bytes()
  if sha(zipped)!=plan['files']['/'+name] or gzip.decompress(zipped)!=(out/'after'/name).read_bytes(): raise Stop('GZIP_BINDING_CHANGED')
 return plan

def prepare(out):
 if any(out.iterdir()): raise Stop('NEW_EMPTY_OUTPUT_REQUIRED')
 site=api('projects/'+PROJECT+'/sites/'+PROJECT)
 if site.get('name')!='projects/homebasedb/sites/homebasedb': raise Stop('SITE_MISMATCH')
 current=live(); base=version_name(current.get('version',{}).get('name')); version=api(base)
 if version.get('status')!='FINALIZED': raise Stop('LIVE_VERSION_NOT_FINALIZED')
 files=file_map(base)
 for folder in ['before','after','gzip']: (out/folder).mkdir()
 for name, hashes in FILES.items():
  if '/'+name not in files: raise Stop('EXISTING_FILE_MISSING:'+name)
  before=public(name)
  if sha(before)!=hashes['before']: raise Stop('LIVE_ASSET_CHANGED_REVIEW_REQUIRED:'+name)
  after=read('https://raw.githubusercontent.com/duncanyen/kids-checkin/'+COMMIT+'/game-admin/site/'+name)
  if sha(after)!=hashes['after']: raise Stop('FIXED_SOURCE_HASH_MISMATCH:'+name)
  (out/'before'/name).write_bytes(before); (out/'after'/name).write_bytes(after)
  zipped=gzip.compress(after, compresslevel=9, mtime=0); (out/'gzip'/name).write_bytes(zipped); files['/'+name]=sha(zipped)
 if live()!=current: raise Stop('LIVE_CHANGED_DURING_PREPARATION')
 plan={'candidate':COMMIT,'toolHash':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'baselineRelease':current,'baselineVersion':base,'config':version.get('config',{}),'files':files}
 save(out/'baseline-version.private.json',version); save(out/'plan.private.json',plan); (out/'plan.sha256').write_text(sha(canonical(plan))+'\n')
 print(json.dumps({'status':'REPORT_SORT_HOSTING_PREPARED','planHash':sha(canonical(plan)),'changedFiles':list(FILES),'rollbackVersion':base,'deploymentExecuted':False,'output':str(out)},ensure_ascii=False,indent=2))

def postcheck(out):
 plan=validate(out); attempt=json.loads((out/'attempt.json').read_text()); name=version_name(attempt['version'])
 current=live(); version=api(name)
 checks={'liveVersionMatches':current.get('version',{}).get('name')==name,'finalized':version.get('status')=='FINALIZED','hostingConfigPreserved':version.get('config',{})==plan['config'],'allHostedFilesMatch':file_map(name)==plan['files'],'publicArtifactsMatch':all(sha(public(n))==v['after'] for n,v in FILES.items())}
 passed=all(checks.values())
 report={'status':'REPORT_SORT_HOSTING_RELEASE_VERIFIED' if passed else 'REPORT_SORT_POSTCHECK_REQUIRED_NO_RESUBMIT','checks':checks,'changedFiles':list(FILES),'version':name,'rollbackVersion':plan['baselineVersion'],'functionsDeploymentExecuted':False,'iamChangedByTool':False,'playerDataWrites':False,'featureActivation':False,'automaticRetry':False,'automaticRollback':False,'manualBrowserAcceptance':'PENDING','output':str(out)}
 save(out/'postcheck.json',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed

def execute(out):
 plan=validate(out)
 if time.time()-plan['createdAt']>86400 or live()!=plan['baselineRelease']: raise Stop('BASELINE_CHANGED_OR_PLAN_EXPIRED')
 # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.
 reserve(Path.home()/'.nexus-report-sort-20261205-attempt.json',{'output':str(out),'candidate':COMMIT})
 save(out/'attempt-started.json',{'startedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()})
 print('建立單次 Hosting 版本；保留其他檔案與現行安全設定',flush=True)
 version=api('sites/'+PROJECT+'/versions',{'config':plan['config']}); name=version_name(version.get('name')); save(out/'attempt.json',{'version':name})
 result=api(name+':populateFiles',{'files':plan['files']}); required=result.get('uploadRequiredHashes',[])
 blobs={sha((out/'gzip'/n).read_bytes()):(out/'gzip'/n).read_bytes() for n in FILES}
 if not isinstance(required,list) or set(required)-set(blobs): raise Stop('UNEXPECTED_OLD_FILE_UPLOAD_REQUIRED_NO_RELEASE')
 upload=result.get('uploadUrl','')
 for digest in required: api(upload.rstrip('/')+'/'+digest,blobs[digest],raw=True)
 api(name+'?updateMask=status',{'status':'FINALIZED'},method='PATCH')
 if file_map(name)!=plan['files'] or api(name).get('config',{})!=plan['config']: raise Stop('FINAL_VERSION_NOT_VERIFIED_NO_RELEASE')
 if live()!=plan['baselineRelease']: raise Stop('LIVE_CHANGED_NO_RELEASE')
 reserve(out/'release-attempt.json',{'version':name,'automaticRetry':False})
 api('sites/'+PROJECT+'/releases?versionName='+urllib.parse.quote(name,safe=''),{'message':'營運報表欄位遞增／遞減排序；僅五檔前端'})
 for _ in range(12):
  if all(sha(public(n))==v['after'] for n,v in FILES.items()): break
  print('等待公開檔案更新；僅唯讀核對，不重送部署',flush=True);time.sleep(5)
 return postcheck(out)

def main():
 parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--output',type=Path,required=True); modes=parser.add_mutually_exclusive_group(required=True)
 for mode in ['prepare','execute-approved','postcheck']: modes.add_argument('--'+mode,action='store_true')
 args=parser.parse_args(); os.umask(0o077); out=args.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]): raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if args.prepare: prepare(out)
 elif not (postcheck(out) if args.postcheck else execute(out)): raise SystemExit(2)
if __name__=='__main__':
 try: main()
 except Exception as error: raise SystemExit('停止；保留證據，不重送或自動回復：'+(str(error) if isinstance(error,Stop) else type(error).__name__))
