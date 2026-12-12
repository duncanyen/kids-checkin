#!/usr/bin/env python3
"""Read-only production evidence collector. GET requests only; never probes player operations or writes cloud configuration."""
import argparse,datetime,hashlib,io,json,os,re,subprocess,time,urllib.error,urllib.parse,urllib.request,zipfile
from pathlib import Path
PROJECT='homebasedb';NUMBER='476832900272'
DATABASE='homebasedb-default-rtdb.asia-southeast1.firebasedatabase.app'
FLAGS=['NEXUS_PRIVATE_IDENTITY_ENABLED','NEXUS_FARM_BACKEND_ENABLED','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','NEXUS_PLAYER_APP_CHECK_REQUIRED']
MODULES={'index.cjs','callables.cjs','service.cjs','identity-service.cjs','identity-access.cjs','identity-domain.cjs','farm-transactions.cjs','daily-challenges.cjs','growth-service.cjs','playtime.cjs','request-admission.cjs'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
class EvidenceError(Exception):pass
def sha(data):return hashlib.sha256(data).hexdigest()
def save(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
class Reader:
 def __init__(self):self.opener=urllib.request.build_opener(NoRedirect());self.token='';self.at=0
 def get(self,url,limit=4*1024*1024,binary=False):
  parsed=urllib.parse.urlparse(url)
  if parsed.scheme!='https' or parsed.hostname not in {'cloudfunctions.googleapis.com','run.googleapis.com','firebaserules.googleapis.com','firebaseappcheck.googleapis.com','firestore.googleapis.com','storage.googleapis.com',DATABASE}:raise EvidenceError('UNEXPECTED_READ_HOST')
  if time.time()-self.at>60:
   r=subprocess.run(['gcloud','auth','print-access-token','--quiet'],capture_output=True,text=True)
   if r.returncode or not r.stdout.strip():raise EvidenceError('GCLOUD_LOGIN_REQUIRED')
   self.token=r.stdout.strip();self.at=time.time()
  request=urllib.request.Request(url,method='GET',headers={'Authorization':'Bearer '+self.token,'X-Goog-User-Project':PROJECT})
  try:
   with self.opener.open(request,timeout=60) as response:data=response.read(limit+1)
  except urllib.error.HTTPError as e:raise EvidenceError('HTTP_'+str(e.code)) from None
  if len(data)>limit:raise EvidenceError('RESPONSE_TOO_LARGE')
  return data if binary else json.loads(data)
def pages(reader,url,key):
 rows=[];token=''
 for _ in range(30):
  result=reader.get(url+('&' if '?' in url else '?')+'pageToken='+urllib.parse.quote(token,safe=''));rows+=result.get(key,[]);token=result.get('nextPageToken','')
  if not token:return rows
 raise EvidenceError('PAGE_LIMIT')
def function_summary(row):
 s=row.get('serviceConfig',{});env=s.get('environmentVariables',{})
 return {'name':row.get('name'),'state':row.get('state'),'entryPoint':row.get('buildConfig',{}).get('entryPoint'),'runtime':row.get('buildConfig',{}).get('runtime'),'updateTime':row.get('updateTime'),'flags':{k:env.get(k,'UNSET') for k in FLAGS},'maxInstances':s.get('maxInstanceCount','UNSPECIFIED'),'minInstances':s.get('minInstanceCount','UNSPECIFIED'),'concurrency':s.get('maxInstanceRequestConcurrency','UNSPECIFIED'),'ingress':s.get('ingressSettings'),'service':s.get('service'),'sourceStorageConfigured':bool(row.get('buildConfig',{}).get('source',{}).get('storageSource'))}
def source_evidence(reader,row,out):
 storage=row.get('buildConfig',{}).get('source',{}).get('storageSource',{});bucket=storage.get('bucket');obj=storage.get('object');generation=storage.get('generation')
 if not bucket or not obj:raise EvidenceError('SOURCE_STORAGE_UNAVAILABLE')
 url='https://storage.googleapis.com/storage/v1/b/'+urllib.parse.quote(bucket,safe='')+'/o/'+urllib.parse.quote(obj,safe='')+'?alt=media'
 if generation:url+='&generation='+urllib.parse.quote(str(generation),safe='')
 data=reader.get(url,64*1024*1024,True);summary={'archiveSha256':sha(data),'modules':{}}
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  seen=set()
  for item in z.infolist():
   p=Path(item.filename)
   if item.is_dir() or 'node_modules' in p.parts or p.name not in MODULES:continue
   if item.file_size>4*1024*1024 or p.is_absolute() or '..' in p.parts:raise EvidenceError('UNSAFE_SOURCE_ENTRY')
   if p.name in seen:raise EvidenceError('AMBIGUOUS_SOURCE_MODULE')
   seen.add(p.name);body=z.read(item);text=body.decode('utf-8');dest=out/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(body)
   summary['modules'][p.name]={'sha256':sha(body),'lines':len(text.splitlines()),'explicitAppCheckFalseLines':[i for i,line in enumerate(text.splitlines(),1) if re.search(r'enforceAppCheck\s*:\s*false',line)],'evidenceOnly':True}
 return summary
def collect(out,include_sources=False):
 reader=Reader();report={'project':PROJECT,'checkedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cloudWrites':False,'playerDataReads':False,'attackTrafficSent':False,'sections':{},'unknowns':[]}
 def capture(name,fn):
  try:value=fn();save(out/(name+'.private.json'),value);report['sections'][name]={'status':'COLLECTED','file':name+'.private.json'};return value
  except (EvidenceError,OSError,ValueError,zipfile.BadZipFile) as e:report['sections'][name]={'status':'UNKNOWN','reason':str(e) if isinstance(e,EvidenceError) else type(e).__name__};report['unknowns'].append(name);return None
 rows=[]
 def inventory():
  rows.extend(pages(reader,'https://cloudfunctions.googleapis.com/v2/projects/'+PROJECT+'/locations/-/functions?pageSize=100','functions'))
  return [function_summary(r) for r in rows]
 facts=capture('functions',inventory)
 if facts is not None:report['functionFacts']=facts
 if rows:
  for row in rows:
   name=row.get('name','');parts=name.split('/');label=parts[-3]+'-'+parts[-1] if len(parts)>=6 else ''
   if not re.fullmatch('[A-Za-z0-9_-]+',label):continue
   service=row.get('serviceConfig',{}).get('service')
   if service and re.fullmatch(r'projects/[^/]+/locations/[^/]+/services/[^/]+',service):
    def policy(service=service):
     v=reader.get('https://run.googleapis.com/v2/'+service+':getIamPolicy');bindings=v.get('bindings',[])
     return {'allUsersInvoker':any(b.get('role')=='roles/run.invoker' and 'allUsers' in b.get('members',[]) for b in bindings),'allAuthenticatedUsersInvoker':any(b.get('role')=='roles/run.invoker' and 'allAuthenticatedUsers' in b.get('members',[]) for b in bindings),'bindingsSha256':sha(json.dumps(bindings,sort_keys=True).encode()),'note':'Public transport invocation does not imply application data access.'}
    capture('iam-'+label,policy)
   if include_sources and (parts[-1].startswith('gameOps') or parts[-1] in {'nexusIdentity','photoSession','liveSession','growthForest'}):capture('source-'+label,lambda row=row,label=label:source_evidence(reader,row,out/'sources'/label))
 releases=capture('rules-releases',lambda:pages(reader,'https://firebaserules.googleapis.com/v1/projects/'+PROJECT+'/releases?pageSize=100','releases'))
 if releases:
  for release in releases:
   name=release.get('name','');ruleset=release.get('rulesetName','')
   if not ('cloud.firestore' in name or 'firebase.storage' in name) or not re.fullmatch(r'projects/[^/]+/rulesets/[A-Za-z0-9_-]+',ruleset):continue
   label='rules-'+('firestore' if 'cloud.firestore' in name else re.sub('[^A-Za-z0-9_-]','_',name.split('/releases/')[-1]))
   evidence=capture(label,lambda ruleset=ruleset:reader.get('https://firebaserules.googleapis.com/v1/'+ruleset))
   if evidence:
    report.setdefault('rulesFacts',[]).append({'release':name,'ruleset':ruleset,'files':[{'name':f.get('name'),'sha256':sha(f.get('content','').encode()),'dateConditions':re.findall(r'timestamp[.]date\([^)]*\)',f.get('content','')),'broadRootMatchPresent':'match /{rootCollection}/{document=**}' in f.get('content',''),'signalsRequireReview':True} for f in evidence.get('source',{}).get('files',[])]})
 capture('rtdb-rules',lambda:reader.get('https://'+DATABASE+'/.settings/rules.json'))
 appcheck=capture('appcheck-services',lambda:pages(reader,'https://firebaseappcheck.googleapis.com/v1/projects/'+NUMBER+'/services?pageSize=100','services'))
 if appcheck is not None:report['appCheckServiceFacts']=[{'name':r.get('name'),'enforcementMode':r.get('enforcementMode','UNKNOWN')} for r in appcheck]
 def state():
  v=reader.get('https://firestore.googleapis.com/v1/projects/'+PROJECT+'/databases/(default)/documents/ops_identity_state/global?mask.fieldPaths=ready&mask.fieldPaths=farmReady');return {'name':v.get('name'),'fields':v.get('fields',{}),'updateTime':v.get('updateTime')}
 capture('identity-state',state)
 report['status']='READ_ONLY_EVIDENCE_COLLECTED' if not report['unknowns'] else 'READ_ONLY_EVIDENCE_PARTIAL_UNKNOWN_REMAINS';report['output']=str(out);report['sourceIncluded']=include_sources
 save(out/'summary.json',report);print(json.dumps(report,ensure_ascii=False,indent=2))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--include-sources',action='store_true');a=p.parse_args();os.umask(0o077);out=a.output.expanduser().resolve()
 if any((p/'.git').exists() for p in [out,*out.parents]):raise SystemExit('私人證據必須保存在 Git 目錄外')
 out.mkdir(parents=True,exist_ok=False,mode=0o700);collect(out,a.include_sources)
if __name__=='__main__':main()
