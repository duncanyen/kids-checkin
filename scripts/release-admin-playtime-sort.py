#!/usr/bin/env python3
"""Playtime sorting: bounded four-file Admin Hosting overlay; preserve all other live files and Hosting configuration."""
import argparse, datetime, gzip, hashlib, json, os, re, subprocess, time
import urllib.error, urllib.parse, urllib.request
from pathlib import Path
PROJECT = 'homebasedb'
BASE = 'https://firebasehosting.googleapis.com/v1beta1/'
COMMIT='2311e8c3330e20523659501342000d0e07e33ca2'
FILES = {}
PATCHES={'playtime.js': [{'before': "/** Read-only analytics; uses the existing verified Admin API and shared UI style. */\nexport function createPlaytimeUI({root,api,node,button,table,formatTime,status}){\n let version=0,active=false,busy=false,cursors=[null],page=0,query={},data;\n const names={active:'遊玩中',idle:'閒置',background:'背景',offline:'離線'};\n const day=ms=>new Date(ms+8*3600000).toISOString().slice(0,10);\n", 'after': "/** Read-only analytics; uses the existing verified Admin API and shared UI style. */\nexport function createPlaytimeUI({root,api,node,button,table,formatTime,status}){\n let version=0,active=false,busy=false,cursors=[null],page=0,query={},data,sortKey='activeMs',sortDirection='desc';\n const names={active:'遊玩中',idle:'閒置',background:'背景',offline:'離線'};\n const day=ms=>new Date(ms+8*3600000).toISOString().slice(0,10);\n"}, {'before': "  const form=node('form',undefined,'filters card');const group=field(form,'群組 ID（選填）','groupId','text',query.groupId),account=field(form,'帳號 ID（選填）','accountId','text',query.accountId),start=field(form,'開始日期','startDay','date',query.startDay),end=field(form,'結束日期','endDay','date',query.endDay);start.required=end.required=true;const submit=node('button','查詢','primary');submit.disabled=busy;form.append(submit);form.onsubmit=e=>{e.preventDefault();query={groupId:group.value.trim(),accountId:account.value.trim(),startDay:start.value,endDay:end.value};page=0;cursors=[null];void load();};root.append(form);\n  if(!data)return;const card=node('section',undefined,'card management-card');card.append(node('p','更新於 '+formatTime(data.asOf)+'；每頁最多 20 個農場。玩家跨群組總時數不可直接相加。','muted'));\n  const sort=node('select'),direction=node('select');sort.setAttribute('aria-label','本頁排序欄位');direction.setAttribute('aria-label','排序方向');for(const [id,label]of [['activeMs','有效遊玩'],['foregroundMs','前景停留'],['profileActiveMs','玩家跨群組去重總時間']]){const option=node('option',label);option.value=id;sort.append(option);}for(const [id,label]of [['desc','遞減'],['asc','遞增']]){const option=node('option',label);option.value=id;direction.append(option);}card.append(node('span','本頁排序：'),sort,direction);\n  const result=node('div',undefined,'table-wrap'),draw=()=>{const rows=[...data.rows].sort((a,b)=>(a[sort.value]-b[sort.value])*(direction.value==='asc'?1:-1));result.replaceChildren(table(['帳號','群組 ID','Profile ID','狀態','最近進場','最近回報','最近有效活動','有效遊玩','前景停留','玩家跨群組去重總時間','操作'],rows.map(r=>[r.accountId,r.groupId,r.profileId,names[r.status],formatTime(r.lastStartedAt),formatTime(r.lastSeenAt),formatTime(r.lastActivityAt),duration(r.activeMs),duration(r.foregroundMs),duration(r.profileActiveMs),button('明細',()=>details(r))])));};sort.onchange=direction.onchange=draw;draw();card.append(result);\n  const controls=node('div',undefined,'pagination'),prev=button('上一頁',()=>{page--;void load();}),next=button('下一頁',()=>{cursors[page+1]=data.nextCursor;page++;void load();});prev.disabled=busy||page===0;next.disabled=busy||!data.nextCursor;controls.append(prev,node('span',`第 ${page+1} 頁`),next);card.append(controls);root.append(card);\n }\n", 'after': "  const form=node('form',undefined,'filters card');const group=field(form,'群組 ID（選填）','groupId','text',query.groupId),account=field(form,'帳號 ID（選填）','accountId','text',query.accountId),start=field(form,'開始日期','startDay','date',query.startDay),end=field(form,'結束日期','endDay','date',query.endDay);start.required=end.required=true;const submit=node('button','查詢','primary');submit.disabled=busy;form.append(submit);form.onsubmit=e=>{e.preventDefault();query={groupId:group.value.trim(),accountId:account.value.trim(),startDay:start.value,endDay:end.value};page=0;cursors=[null];void load();};root.append(form);\n  if(!data)return;const card=node('section',undefined,'card management-card');card.append(node('p','更新於 '+formatTime(data.asOf)+'；每頁最多 20 個農場。玩家跨群組總時數不可直接相加。','muted'));\n  const sortable=[['activeMs','有效遊玩',7],['foregroundMs','前景停留',8],['profileActiveMs','玩家跨群組去重總時間',9]];\n  const sort=node('select'),direction=node('select');sort.setAttribute('aria-label','本頁排序欄位');direction.setAttribute('aria-label','排序方向');for(const [id,label]of sortable){const option=node('option',label);option.value=id;sort.append(option);}for(const [id,label]of [['desc','遞減'],['asc','遞增']]){const option=node('option',label);option.value=id;direction.append(option);}sort.value=sortKey;direction.value=sortDirection;card.append(node('span','本頁排序（可點欄位標題）：'),sort,direction);\n  const result=node('div',undefined,'table-wrap'),draw=()=>{\n   const rows=data.rows.map((row,index)=>({row,index})).sort((a,b)=>{\n    const av=a.row[sortKey],bv=b.row[sortKey],aValid=Number.isFinite(av),bValid=Number.isFinite(bv);\n    if(aValid!==bValid)return aValid?-1:1;\n    return (aValid?(av-bv)*(sortDirection==='asc'?1:-1):0)||a.index-b.index;\n   }).map(entry=>entry.row);\n   const grid=table(['帳號','群組 ID','Profile ID','狀態','最近進場','最近回報','最近有效活動','有效遊玩','前景停留','玩家跨群組去重總時間','操作'],rows.map(r=>[r.accountId,r.groupId,r.profileId,names[r.status],formatTime(r.lastStartedAt),formatTime(r.lastSeenAt),formatTime(r.lastActivityAt),duration(r.activeMs),duration(r.foregroundMs),duration(r.profileActiveMs),button('明細',()=>details(r))]));\n   for(const [key,label,index]of sortable){\n    const header=grid.querySelectorAll('thead th')[index];if(!header)continue;\n    const selected=key===sortKey,indicator=selected?(sortDirection==='asc'?' ↑':' ↓'):' ↕';\n    header.setAttribute('aria-sort',selected?(sortDirection==='asc'?'ascending':'descending'):'none');\n    const toggle=button(label+indicator,()=>{sortDirection=key===sortKey&&sortDirection==='desc'?'asc':'desc';sortKey=key;sort.value=sortKey;direction.value=sortDirection;draw();});\n    toggle.setAttribute('aria-label',label+'，點擊依本頁時數'+(selected&&sortDirection==='desc'?'遞增':'遞減')+'排序');\n    toggle.style.cssText='font:inherit;font-weight:inherit;color:inherit;background:transparent;border:0;padding:0;white-space:nowrap;text-align:left';\n    header.replaceChildren(toggle);\n   }\n   result.replaceChildren(grid);\n  };\n  sort.onchange=()=>{sortKey=sort.value;draw();};direction.onchange=()=>{sortDirection=direction.value;draw();};draw();card.append(result);\n  const controls=node('div',undefined,'pagination'),prev=button('上一頁',()=>{page--;void load();}),next=button('下一頁',()=>{cursors[page+1]=data.nextCursor;page++;void load();});prev.disabled=busy||page===0;next.disabled=busy||!data.nextCursor;controls.append(prev,node('span',`第 ${page+1} 頁`),next);card.append(controls);root.append(card);\n }\n"}]}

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
def public(name): return read('https://homebasedb.web.app/'+name+'?playtime_sort=' +str(time.time_ns()))
def apply_patch(name,before):
 text=before.decode('utf-8')
 if name=='playtime.js':
  for chunk in PATCHES[name]:
   if not chunk['before'] or text.count(chunk['before'])!=1 or chunk['after'] in text:raise Stop('LIVE_PLAYTIME_CONTEXT_CHANGED')
   text=text.replace(chunk['before'],chunk['after'],1)
 elif name in ['management.js','app.js']:
  module='playtime' if name=='management.js' else 'management'
  pattern=r"from ['\"]\./"+module+r"\.js(?:\?[^'\"]*)?['\"]"
  text,count=re.subn(pattern,"from './"+module+".js?v=20261210-playtime-sort-v1'",text)
  if count!=1:raise Stop('LIVE_CACHE_IMPORT_CONTEXT_CHANGED:'+name)
 elif name=='index.html':
  text,count=re.subn(r'src="app\.js(?:\?[^\"]*)?"','src="app.js?v=20261210-playtime-sort-v1"',text)
  if count!=1:raise Stop('LIVE_APP_SCRIPT_CONTEXT_CHANGED')
 else:raise Stop('HOSTING_SCOPE_INVALID')
 return text.encode()

def validate(out):
 plan=json.loads((out/'plan.private.json').read_text())
 if plan.get('candidate')!=COMMIT or plan.get('toolHash')!=sha(Path(__file__).read_bytes()) or sha(canonical(plan))!=(out/'plan.sha256').read_text().strip(): raise Stop('ADMIN_PLAN_OR_TOOL_CHANGED')
 global FILES
 FILES=plan['changedFiles']
 if set(FILES)!={'playtime.js','management.js','app.js','index.html'}:raise Stop('ADMIN_SCOPE_CHANGED')
 for name, hashes in FILES.items():
  before=(out/'before'/name).read_bytes();after=(out/'after'/name).read_bytes()
  if sha(before)!=hashes['before'] or apply_patch(name,before)!=after or sha(after)!=hashes['after']: raise Stop('ADMIN_ASSET_CHANGED:'+name)
  zipped=(out/'gzip'/name).read_bytes()
  if sha(zipped)!=plan['files']['/'+name] or gzip.decompress(zipped)!=after: raise Stop('ADMIN_GZIP_BINDING_CHANGED')
 return plan

def prepare(out):
 if any(out.iterdir()): raise Stop('NEW_EMPTY_ADMIN_OUTPUT_REQUIRED')
 import shutil
 if shutil.disk_usage(out).free<64*1024*1024:raise Stop('LOCAL_DISK_FREE_BELOW_64MB')
 current=live();base=version_name(current.get('version',{}).get('name'));version=api(base)
 if version.get('status')!='FINALIZED':raise Stop('LIVE_NOT_FINALIZED')
 files=file_map(base);changed={}
 for folder in ['before','after','gzip']:(out/folder).mkdir()
 for name in ['playtime.js','management.js','app.js','index.html']:
  if '/'+name not in files:raise Stop('ADMIN_FILE_MISSING:'+name)
  before=public(name);after=apply_patch(name,before)
  changed[name]={'before':sha(before),'after':sha(after)}
  (out/'before'/name).write_bytes(before);(out/'after'/name).write_bytes(after)
  zipped=gzip.compress(after,compresslevel=9,mtime=0);(out/'gzip'/name).write_bytes(zipped);files['/'+name]=sha(zipped)
 if live()!=current:raise Stop('ADMIN_CHANGED_DURING_PREPARE')
 plan={'candidate':COMMIT,'toolHash':sha(Path(__file__).read_bytes()),'createdAt':time.time(),'baselineRelease':current,'baselineVersion':base,'config':version.get('config',{}),'files':files,'changedFiles':changed}
 save(out/'baseline-version.private.json',version);save(out/'plan.private.json',plan);(out/'plan.sha256').write_text(sha(canonical(plan))+'\n')
 validate(out)

def postcheck(out):
 plan=validate(out); attempt=json.loads((out/'attempt.json').read_text()); name=version_name(attempt['version'])
 current=live(); version=api(name)
 checks={'liveVersionMatches':current.get('version',{}).get('name')==name,'finalized':version.get('status')=='FINALIZED','hostingConfigPreserved':version.get('config',{})==plan['config'],'allHostedFilesMatch':file_map(name)==plan['files'],'publicArtifactsMatch':all(sha(public(n))==v['after'] for n,v in FILES.items())}
 passed=all(checks.values())
 report={'status':'ADMIN_PLAYTIME_SORT_RELEASE_VERIFIED' if passed else 'ADMIN_PLAYTIME_SORT_POSTCHECK_REQUIRED_NO_RESUBMIT','checks':checks,'changedFiles':list(FILES),'version':name,'rollbackVersion':plan['baselineVersion'],'functionsDeploymentExecuted':False,'iamChangedByTool':False,'playerDataWrites':False,'featureActivation':False,'automaticRetry':False,'automaticRollback':False,'manualBrowserAcceptance':'PENDING','output':str(out)}
 save(out/'postcheck.json',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return passed

def execute(out):
 if os.environ.get('NEXUS_ADMIN_PLAYTIME_SORT_APPROVAL')!='APPROVE_ADMIN_PLAYTIME_SORT_FOUR_HOSTING_FILES':raise Stop('EXACT_RELEASE_APPROVAL_REQUIRED')
 plan=validate(out)
 if time.time()-plan['createdAt']>86400 or live()!=plan['baselineRelease']: raise Stop('BASELINE_CHANGED_OR_PLAN_EXPIRED')
 # Reserve before any Hosting mutation. An uncertain request is never automatically sent again.
 reserve(Path.home()/'.nexus-admin-playtime-sort-v1-attempt.json',{'output':str(out),'candidate':COMMIT})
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
 api('sites/'+PROJECT+'/releases?versionName='+urllib.parse.quote(name,safe=''),{'message':'玩家遊玩時間欄位排序；保留其他營運功能'})
 for _ in range(12):
  if all(sha(public(n))==v['after'] for n,v in FILES.items()): break
  print('等待公開檔案更新；僅唯讀核對，不重送部署',flush=True);time.sleep(5)
 return postcheck(out)

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path)
 actions=parser.add_mutually_exclusive_group(required=True);actions.add_argument('--prepare',action='store_true');actions.add_argument('--execute-approved',action='store_true');actions.add_argument('--postcheck',action='store_true');args=parser.parse_args();os.umask(0o077)
 out=args.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise Stop('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
 out.mkdir(parents=True,exist_ok=True,mode=0o700)
 if args.prepare:
  if (Path.home()/'.nexus-admin-playtime-sort-v1-attempt.json').exists():raise Stop('EXISTING_ATTEMPT_POSTCHECK_ONLY')
  prepare(out);plan=validate(out)
  summary={'status':'ADMIN_PLAYTIME_SORT_PREPARED_NOT_EXECUTED','changedFiles':list(plan['changedFiles']),'planHash':sha(canonical(plan)),'functionsDeploymentExecuted':False,'playerDataWrites':False,'output':str(out)};save(out/'summary.json',summary);print(json.dumps(summary,ensure_ascii=False,indent=2))
 elif args.postcheck:
  if not postcheck(out):raise SystemExit(2)
 elif not execute(out):raise SystemExit(2)

if __name__=='__main__':
 try:main()
 except Exception as e:
  if isinstance(e,NameError):
   import traceback
   last=traceback.extract_tb(e.__traceback__)[-1];print(json.dumps({'error':'NameError','missingName':getattr(e,'name',None),'function':last.name,'line':last.lineno},ensure_ascii=False))
  import sys
  phase='準備停止；未送出部署，保留目錄：' if '--prepare' in sys.argv else '停止；保留證據，只做postcheck，不重送或自動回復：'
  raise SystemExit(phase+(str(e) if isinstance(e,Stop) else type(e).__name__))
