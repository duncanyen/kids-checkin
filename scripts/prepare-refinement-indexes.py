#!/usr/bin/env python3
"""Prepare three additive homebasedb indexes; writes require --apply and a reviewed plan."""
import argparse, datetime, hashlib, json, os, re, subprocess, time, urllib.request, urllib.error
from pathlib import Path
PROJECT='homebasedb'
BASE='https://firestore.googleapis.com/v1/projects/homebasedb/databases/(default)/collectionGroups/'
SPECS=[{'collectionGroup':'ops_refinement_records','queryScope':'COLLECTION','fields':[{'fieldPath':'filterTokens','arrayConfig':'CONTAINS'},{'fieldPath':'createdAt','order':'DESCENDING'}]}, {'collectionGroup':'ops_refinement_farm_snapshots','queryScope':'COLLECTION','fields':[{'fieldPath':'date','order':'ASCENDING'},{'fieldPath':'occurredAt','order':'ASCENDING'}]}]
FIELD='boxes/fields/openedAt'
ADDITION={'queryScope':'COLLECTION_GROUP','fields':[{'fieldPath':'openedAt','order':'ASCENDING'}]}
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def save(path,v):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(v,f,ensure_ascii=False,indent=2)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
class API:
    def __init__(self):
        p=subprocess.run(['gcloud','auth','print-access-token','--quiet'],capture_output=True,text=True,timeout=45)
        self.token=p.stdout.strip()
        if p.returncode or not self.token:raise RuntimeError('無法取得既有 gcloud 登入')
        self.opener=urllib.request.build_opener(NoRedirect())
    def request(self,method,path,data=None):
        allowed_get={FIELD,*[s['collectionGroup']+'/indexes?pageSize=0' for s in SPECS]}
        allowed_post={s['collectionGroup']+'/indexes' for s in SPECS}
        if not ((method=='GET' and path in allowed_get) or (method=='POST' and path in allowed_post) or (method=='PATCH' and path==FIELD+'?updateMask=indexConfig')):raise ValueError('不允許的 API 路徑／方法')
        req=urllib.request.Request(BASE+path,data=None if data is None else json.dumps(data).encode(),headers={'Authorization':'Bearer '+self.token,'Content-Type':'application/json'},method=method)
        try:
            with self.opener.open(req,timeout=45) as r:return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError('索引 API HTTP '+str(e.code)+'；停止。若提交結果不明，先唯讀檢查，不自動重送。') from None
        except Exception:raise RuntimeError('索引連線或回應失敗；先唯讀檢查，不自動重送寫入。') from None

def clean_index(index,field=False):
    if set(index)-{'name','state','queryScope','fields','apiScope','density'}:raise ValueError('未知既有索引選項；停止，避免遺失設定')
    if index.get('queryScope') not in ('COLLECTION','COLLECTION_GROUP'):raise ValueError('未知索引範圍')
    result={'queryScope':index['queryScope'],'fields':[]}
    if 'apiScope' in index:result['apiScope']=index['apiScope']
    if 'density' in index:
        if index['density']!='SPARSE_ALL':raise ValueError('尚未支援的索引density；停止，保留原設定')
        result['density']=index['density']
    for f in index.get('fields',[]):
        if f.get('fieldPath')=='__name__':continue
        if set(f)-{'fieldPath','order','arrayConfig'}:raise ValueError('未知欄位設定')
        if field and f.get('fieldPath')!='openedAt':raise ValueError('單欄位索引含其他欄位')
        if not ((f.get('order') in ('ASCENDING','DESCENDING') and 'arrayConfig' not in f) or (f.get('arrayConfig')=='CONTAINS' and 'order' not in f)):raise ValueError('無法辨識索引方向')
        result['fields'].append(dict(f))
    if not result['fields']:raise ValueError('缺少索引欄位')
    return result

def equal(a,b):
    a=clean_index(a);b=clean_index(b)
    # Normalize omitted defaults for comparison only; preserve explicit options in PATCH.
    a.setdefault('apiScope','ANY_API');b.setdefault('apiScope','ANY_API')
    a.setdefault('density','SPARSE_ALL');b.setdefault('density','SPARSE_ALL')
    return a==b

def inspect(api):
    composites=[]
    for spec in SPECS:
        raw=api.request('GET',spec['collectionGroup']+'/indexes?pageSize=0')
        if raw.get('nextPageToken'):raise ValueError('索引清單不完整；停止')
        rows=raw.get('indexes',[])
        target=[]
        for x in rows:
            name=x.get('name','')
            match=re.fullmatch(r'projects/(?:homebasedb|476832900272)/databases/\(default\)/collectionGroups/([^/]+)/indexes/[^/]+',name)
            if not match:raise ValueError('索引名稱缺失或專案不符；停止，避免誤判集合')
            if match.group(1)==spec['collectionGroup']:target.append(x)
        found=[x for x in target if equal(x,{k:v for k,v in spec.items() if k!='collectionGroup'})]
        composites.append({'spec':spec,'state':'READY' if any(x.get('state')=='READY' for x in found) else found[0].get('state','UNKNOWN') if found else 'MISSING'})
    raw=api.request('GET',FIELD)
    indexes=raw.get('indexConfig',{}).get('indexes')
    if not isinstance(indexes,list):raise ValueError('未取得有效既有欄位索引；停止，不清除任何設定')
    existing=[clean_index(x,True) for x in indexes]
    found=[x for x in indexes if equal(x,ADDITION)]
    field={'state':'READY' if any(x.get('state')=='READY' for x in found) else found[0].get('state','UNKNOWN') if found else 'MISSING','existing':existing,'source':raw}
    return {'composites':composites,'field':field}

def changes(snapshot):
    result=[]
    for x in snapshot['composites']:
        if x['state']=='MISSING':result.append({'method':'POST','path':x['spec']['collectionGroup']+'/indexes','body':{k:v for k,v in x['spec'].items() if k!='collectionGroup'}})
    f=snapshot['field']
    if f['state']=='MISSING':result.append({'method':'PATCH','path':FIELD+'?updateMask=indexConfig','body':{'indexConfig':{'indexes':f['existing']+[ADDITION]}}})
    return result

def build_plan(snapshot):return {'project':PROJECT,'toolSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'sourceFieldHash':digest(snapshot['field']['existing']),'changes':changes(snapshot)}
def verify_plan(plan,snapshot):
    if plan!=build_plan(snapshot):raise ValueError('正式索引或工具已變更，請重新唯讀產生並審閱計畫；未執行寫入')

def ready(snapshot):return all(x['state']=='READY' for x in snapshot['composites']) and snapshot['field']['state']=='READY'
def states(snapshot):return {**{x['spec']['collectionGroup']:x['state'] for x in snapshot['composites']},'boxes.openedAt COLLECTION_GROUP ASCENDING':snapshot['field']['state']}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--apply',action='store_true');p.add_argument('--approved-plan');p.add_argument('--wait',action='store_true');p.add_argument('--timeout',type=int,default=1200);a=p.parse_args()
    if a.apply!=bool(a.approved_plan):p.error('--apply 必須搭配 --approved-plan；沒有此旗標只讀取')
    if a.timeout<1 or a.timeout>3600:p.error('--timeout 範圍1～3600秒')
    out=Path(a.output).expanduser();out.mkdir(mode=0o700,parents=True,exist_ok=True)
    if any(out.iterdir()):raise ValueError('輸出目錄必須為空，保留歷史證據')
    out.chmod(0o700);api=API();snapshot=inspect(api);save(out/'before.json',snapshot)
    print(json.dumps(states(snapshot),ensure_ascii=False))
    if a.apply:
        plan=json.loads(Path(a.approved_plan).expanduser().read_text());verify_plan(plan,snapshot)
        # Recheck field metadata immediately before its PATCH. API provides no CAS for this configuration.
        for n,change in enumerate(plan['changes']):
            if change['method']=='PATCH':
                current=api.request('GET',FIELD)
                latest=current.get('indexConfig',{}).get('indexes')
                if not isinstance(latest,list) or digest([clean_index(x,True) for x in latest])!=plan['sourceFieldHash']:raise ValueError('既有欄位索引已改變；停止PATCH，先重做計畫')
            result=api.request(change['method'],change['path'],change['body']);save(out/('operation-'+str(n)+'.json'),result)
            if result.get('error'):raise RuntimeError('建立作業回報錯誤；停止並檢查證據')
            print('已提交：'+change['path'])
    else:
        plan=build_plan(snapshot);save(out/'plan.json',plan)
        print('唯讀計畫：'+str(out/'plan.json')+'；新增數量：'+str(len(plan['changes'])))
    if a.wait:
        end=time.monotonic()+a.timeout
        while True:
            snapshot=inspect(api);print(json.dumps(states(snapshot),ensure_ascii=False))
            if ready(snapshot):save(out/'ready.json',snapshot);print('三個索引均READY');break
            if any(s in ('NEEDS_REPAIR','ERROR','UNKNOWN') for s in states(snapshot).values()):raise RuntimeError('索引狀態異常，停止等待')
            if time.monotonic()>=end:save(out/'not-ready.json',snapshot);raise RuntimeError('等待逾時；不刪除／重建索引，稍後以唯讀--wait續查')
            time.sleep(15)
    return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except (RuntimeError,ValueError) as e:raise SystemExit(str(e))
