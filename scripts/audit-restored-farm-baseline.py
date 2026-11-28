#!/usr/bin/env python3
"""Bounded read-only baseline audit of one fixed isolated restore database, never production."""
import argparse, collections, hashlib, json, math, os, subprocess, urllib.error, urllib.request
from pathlib import Path
PROJECT='gugu-rf-restore-476832900272'
RESOURCE='projects/'+PROJECT+'/databases/(default)'
BASE='https://firestore.googleapis.com/v1/'+RESOURCE
WEAPONS=('mace','battleaxe','ironhammer','katana','shortbow','huntingbow','paladinbow')
BOWS={'shortbow','huntingbow','paladinbow'}
MAX_SAFE=9007199254740991
FIELDS=['farm.coins','farm.refinementStones','farm.weaponSchemaVersion','farm.equippedWeapon','farm.equippedBow',*['farm.'+w for w in WEAPONS]]
def decode(v):
    if 'mapValue' in v:return {k:decode(x) for k,x in v['mapValue'].get('fields',{}).items()}
    if 'integerValue' in v:return int(v['integerValue'])
    for k in ('doubleValue','booleanValue','stringValue'):
        if k in v:return v[k]
    return None

def nonnegative(v):return type(v) in (int,float) and math.isfinite(v) and 0<=v<=MAX_SAFE and int(v)==v

def inspect_farm(farm):
    errors=[];gaps=[]
    if not nonnegative(farm.get('coins')):errors.append('INVALID_COINS')
    if not nonnegative(farm.get('refinementStones',0)):errors.append('INVALID_STONES')
    counts={w:0 if farm.get(w) is None else farm[w] for w in WEAPONS}
    if any(not nonnegative(v) for v in counts.values()):errors.append('INVALID_WEAPON_COUNTS')
    elif sum(counts.values())>MAX_SAFE:errors.append('UNSAFE_TOTAL_WEAPON_COUNT')
    melee=farm.get('equippedWeapon') or 'club';bow=farm.get('equippedBow') or None
    if melee!='club' and (melee not in WEAPONS or melee in BOWS or not counts.get(melee)):errors.append('INVALID_MELEE_EQUIPMENT')
    if bow and (bow not in BOWS or not counts.get(bow)):errors.append('INVALID_BOW_EQUIPMENT')
    version=farm.get('weaponSchemaVersion',1)
    if version not in (1,2) or type(version) is bool:errors.append('UNKNOWN_WEAPON_SCHEMA')
    if version==2:gaps.append('V2_INSTANCE_AUDIT_REQUIRED')
    return errors,gaps

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
class Client:
    def __init__(self):
        r=subprocess.run(['gcloud','auth','print-access-token','--quiet'],capture_output=True,text=True,timeout=45)
        self.token=r.stdout.strip();self.calls=0
        if r.returncode or not self.token:raise ValueError('無可用既有登入')
        self.opener=urllib.request.build_opener(NoRedirect())
    def request(self,method,url,body=None):
        if not ((method=='GET' and url==BASE) or (method=='POST' and url in (BASE+'/documents:runQuery',BASE+'/documents:runAggregationQuery'))):raise ValueError('拒絕非隔離核對路徑／方法')
        self.calls+=1
        if self.calls>5:raise ValueError('超出最多5次API核對請求')
        req=urllib.request.Request(url,method=method,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+self.token,'X-Goog-User-Project':'homebasedb','Content-Type':'application/json'})
        try:
            with self.opener.open(req,timeout=60) as r:
                raw=r.read(8*1024*1024+1)
                if len(raw)>8*1024*1024:raise ValueError('回應超過安全大小，停止，不截斷當通過')
                return json.loads(raw)
        except urllib.error.HTTPError as e:raise ValueError('隔離唯讀API HTTP '+str(e.code)+'；未修改權限／資料') from None

def projection_shapes(documents):
    namespaces=collections.Counter();shapes=collections.Counter();types=collections.Counter();present=collections.Counter()
    known_collections={'groups','users','members','profiles'}
    known_fields={x.split('.',1)[1] for x in FIELDS}
    for doc in documents:
        name=doc.get('name','');prefix,sep,tail=name.partition('/documents/')
        pid=prefix.split('/')[1] if prefix.startswith('projects/') else None
        namespaces['RESTORE_PROJECT_ID' if pid==PROJECT else 'RESTORE_PROJECT_NUMBER' if pid=='300594870235' else 'OTHER_OR_MALFORMED']+=1
        parts=tail.split('/') if sep else []
        shape='/'.join('*' if i%2 else part if part in known_collections else 'OTHER_COLLECTION' for i,part in enumerate(parts)) if parts else 'MALFORMED'
        shapes[shape]+=1
        farm=doc.get('fields',{}).get('farm')
        kind='absent' if farm is None else next((k for k in ('mapValue','stringValue','nullValue','arrayValue','integerValue','doubleValue','booleanValue') if k in farm),'other')
        types[kind]+=1
        if kind=='mapValue':
            for field in farm['mapValue'].get('fields',{}):
                if field in known_fields:present[field]+=1
    return {'returnedDocuments':len(documents),'queryLimitReached':len(documents)>=501,'documentNamespaceKinds':dict(namespaces),'relativePathShapes':dict(shapes),'projectedFarmRepresentation':dict(types),'knownFarmFieldPresence':dict(present)}

def diagnose_shapes(client):
    rows=client.request('POST',BASE+'/documents:runQuery',{'structuredQuery':{'from':[{'collectionId':'users','allDescendants':True}],'select':{'fields':[{'fieldPath':x} for x in FIELDS]},'limit':501}})
    if not isinstance(rows,list):raise ValueError('診斷回應不完整')
    return {'schema':1,'status':'DIAGNOSTIC_ONLY','project':PROJECT,'productionDocumentReads':0,'writes':False,'releaseApproval':False,'diagnostics':projection_shapes([x['document'] for x in rows if 'document' in x]),'note':'path shapes and selected field types/counts only; no IDs, values or names; not an asset audit pass'}

def document_parts(name):
    for prefix in (RESOURCE+'/documents/',RESOURCE.replace(PROJECT,'300594870235')+'/documents/'):
        if isinstance(name,str) and name.startswith(prefix):return name[len(prefix):].split('/')
    raise ValueError('回傳文件namespace不符隔離專案，停止，不略過後宣稱通過')

def collect(client):
    metadata=client.request('GET',BASE)
    if metadata.get('name')!='projects/'+PROJECT+'/databases/(default)' or metadata.get('locationId')!='asia-east1' or metadata.get('type')!='FIRESTORE_NATIVE':raise ValueError('隔離資料庫識別不符')
    rows=client.request('POST',BASE+'/documents:runQuery',{'structuredQuery':{'from':[{'collectionId':'users','allDescendants':True}],'select':{'fields':[{'fieldPath':x} for x in FIELDS]},'limit':501}})
    if not isinstance(rows,list):raise ValueError('查詢回應格式不完整')
    documents=[x['document'] for x in rows if 'document' in x]
    errors=[];gaps=[];farms=0;legacy=0;v2=0
    if len(documents)>500:gaps.append('USER_QUERY_CAP_REACHED')
    for doc in documents[:500]:
        name=doc.get('name','');parts=document_parts(name)
        if len(parts)!=4 or parts[0]!='groups' or parts[2]!='users':continue
        fields={k:decode(v) for k,v in doc.get('fields',{}).items()};farm=fields.get('farm')
        if not isinstance(farm,dict) or not farm:continue
        farms+=1
        if farm.get('weaponSchemaVersion',1)==2:v2+=1
        else:legacy+=1
        e,g=inspect_farm(farm);key=hashlib.sha256(name.encode()).hexdigest()
        errors.extend({'scopeHash':key,'code':c} for c in e);gaps.extend(g)
    if not farms:gaps.append('NO_FARM_OBSERVED')
    counts={}
    for collection in ('ops_weapon_owners','ops_refinement_transactions','ops_refinement_wallet'):
        result=client.request('POST',BASE+'/documents:runAggregationQuery',{'structuredAggregationQuery':{'structuredQuery':{'from':[{'collectionId':collection}]},'aggregations':[{'alias':'total','count':{}}]}})
        values=[x.get('result',{}).get('aggregateFields',{}).get('total') for x in result if x.get('result',{}).get('aggregateFields',{}).get('total') is not None]
        if len(values)!=1:raise ValueError('彙總回應不完整，不補造零')
        n=decode(values[0])
        if not nonnegative(n):raise ValueError('彙總值無效')
        counts[collection]=n
        if n:gaps.append('EXTENDED_REFINEMENT_AUDIT_REQUIRED:'+collection)
    return {'schema':1,'project':PROJECT,'mode':'ISOLATED_READ_ONLY_BASELINE','productionDocumentReads':0,'writes':False,'sourceModified':False,'userDocumentsReturned':len(documents),'projectionDiagnostics':projection_shapes(documents),'farmScopesChecked':farms,'legacyFarms':legacy,'v2Farms':v2,'refinementCollectionCounts':counts,'errorCount':len(errors),'errors':errors,'gaps':sorted(set(gaps)),'status':'BASELINE_CHECKS_PASSED' if not errors and not gaps else 'REVIEW_REQUIRED','releaseApproval':False,'limitations':['not a full database unique-document count or byte/hash equality audit','not a comparison with current production assets','no full V2/history/wallet audit when refinement records exist','bounded to 500 users documents and selected farm fields; no auth/chat/photo content','per-query reads; keep isolated database free of concurrent writes during audit']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--diagnose-shapes-only',action='store_true');a=p.parse_args()
    out=Path(a.output).expanduser();out.mkdir(parents=True,exist_ok=True,mode=0o700)
    if any(out.iterdir()):raise ValueError('輸出目錄必須為空')
    out.chmod(0o700);client=None
    try:client=Client();report=diagnose_shapes(client) if a.diagnose_shapes_only else collect(client)
    except Exception as e:report={'status':'BLOCKED','project':PROJECT,'writes':False,'releaseApproval':False,'error':str(e) if isinstance(e,ValueError) else '隔離核對未完成；未輸出憑證'}
    report['apiRequests']=0 if client is None else client.calls
    path=out/'summary.json';fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2));print('核對摘要：'+str(path))
    return 0 if report['status'] in ('BASELINE_CHECKS_PASSED','DIAGNOSTIC_ONLY') else 2
if __name__=='__main__':raise SystemExit(main())
