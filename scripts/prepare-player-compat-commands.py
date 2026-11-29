#!/usr/bin/env python3
"""Prepare local commit/bundle and separately gated publication/rollback commands. Never runs those commands."""
import argparse
import contextlib
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import uuid

BUILDER_SHA='1659bc88c743ea97c4923b2330b3b24d5e437ec0bf79ebbeae7b9cf54612bfff'
REMOTE='https://github.com/duncanyen/kids-checkin.git'
PAGES='https://duncanyen.github.io/kids-checkin/'


def load_builder():
 p=Path(__file__).with_name('build-player-compat-review.py')
 if hashlib.sha256(p.read_bytes()).hexdigest()!=BUILDER_SHA:raise ValueError('BUILDER_HASH_MISMATCH')
 spec=importlib.util.spec_from_file_location('fixed_builder',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def git(repo,*args,env=None,input=None):
 return subprocess.check_output(['git','-C',str(repo),*args],env=env,input=input).decode().strip()


def make_commits(repo,artifact,output,stamp):
 env={**os.environ,'GIT_INDEX_FILE':str(output/'private.index'),'GIT_AUTHOR_NAME':'Nexus Compatibility Release',
      'GIT_AUTHOR_EMAIL':'nexus-release@localhost','GIT_COMMITTER_NAME':'Nexus Compatibility Release',
      'GIT_COMMITTER_EMAIL':'nexus-release@localhost','GIT_AUTHOR_DATE':stamp,'GIT_COMMITTER_DATE':stamp}
 base=artifact['baseCommit'];candidate=artifact['applicationCandidate'];git(repo,'read-tree',base,env=env)
 for row in artifact['files']:
  tree=git(repo,'ls-tree',candidate,'--',row['path']).split()
  if len(tree)!=4 or tree[0]!='100644' or tree[1]!='blob':raise ValueError('UNEXPECTED_BLOB_MODE')
  git(repo,'update-index','--add','--cacheinfo','100644',tree[2],row['path'],env=env)
 tree=git(repo,'write-tree',env=env)
 publish=git(repo,'commit-tree',tree,'-p',base,env=env,input=b'Publish reviewed 38-file player compatibility update; new features remain closed\n')
 rollback=git(repo,'commit-tree',git(repo,'rev-parse',base+'^{tree}'),'-p',publish,env=env,
              input=b'Restore pre-publication player tree only after separate rollback safety review\n')
 changed=git(repo,'diff','--name-only',base,publish).splitlines()
 if changed!=sorted(r['path'] for r in artifact['files']):raise ValueError('PUBLICATION_TREE_SCOPE_MISMATCH')
 for row in artifact['files']:
  data=subprocess.check_output(['git','-C',str(repo),'show',publish+':'+row['path']])
  if hashlib.sha256(data).hexdigest()!=row['candidateSha256']:raise ValueError('PUBLICATION_BLOB_MISMATCH')
 if git(repo,'rev-parse',rollback+'^{tree}')!=git(repo,'rev-parse',base+'^{tree}'):raise ValueError('ROLLBACK_TREE_MISMATCH')
 return publish,rollback,tree


PUBLIC_CHECK=r'''import hashlib,json,sys,urllib.request,urllib.error
from pathlib import Path
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a):return None
root=Path(__file__).parent;plan=json.loads((root/'plan.json').read_text());mode=sys.argv[1]
if mode not in ('base','candidate'):raise SystemExit('unknown artifact mode')
opener=urllib.request.build_opener(NoRedirect());issues=[]
for row in plan['files']:
 expected=row['baseSha256' if mode=='base' else 'candidateSha256'];actual=None
 try:
  req=urllib.request.Request('https://duncanyen.github.io/kids-checkin/'+row['path']+'?compat='+plan['publicationCommit']+'&mode='+mode,headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
  with opener.open(req,timeout=30) as r:data=r.read(2*1024**2+1)
  actual=hashlib.sha256(data).hexdigest()
 except urllib.error.HTTPError as e:
  if e.code!=404:issues.append({'path':row['path'],'http':e.code});continue
 except Exception as e:issues.append({'path':row['path'],'error':type(e).__name__});continue
 if actual!=expected:issues.append({'path':row['path'],'expected':expected,'actual':actual})
print(json.dumps({'artifactMode':mode,'files':len(plan['files']),'issues':issues},ensure_ascii=False,indent=2))
raise SystemExit(2 if issues else 0)
'''

BACKEND_CHECK=r'''import hashlib,json,subprocess,sys,urllib.request,urllib.parse
from pathlib import Path
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a):return None
root=Path(__file__).parent;phase=sys.argv[1]
if phase not in ('before','after'):raise SystemExit('unknown phase')
a=subprocess.run(['gcloud','auth','print-access-token','--quiet'],capture_output=True,text=True)
if a.returncode or not a.stdout.strip():raise SystemExit('existing gcloud login required')
opener=urllib.request.build_opener(NoRedirect())
def get(url):
 req=urllib.request.Request(url,headers={'Authorization':'Bearer '+a.stdout.strip(),'X-Goog-User-Project':'homebasedb'},method='GET')
 try:
  with opener.open(req,timeout=60) as r:return json.load(r)
 except Exception as e:raise SystemExit('metadata read failed: '+type(e).__name__)
rows={};token=None
for _ in range(20):
 url='https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/-/functions?pageSize=100'
 if token:url+='&pageToken='+urllib.parse.quote(token,safe='')
 data=get(url)
 if data.get('unreachable'):raise SystemExit('incomplete function inventory')
 for row in data.get('functions',[]):
  name=row['name'].replace('projects/476832900272/','projects/homebasedb/',1);row['name']=name
  if not name.startswith('projects/homebasedb/locations/') or name in rows:raise SystemExit('inventory identity mismatch')
  filters=row.get('eventTrigger',{}).get('eventFilters')
  if isinstance(filters,list):row['eventTrigger']['eventFilters']=sorted(filters,key=lambda x:json.dumps(x,sort_keys=True))
  rows[name]=row
 token=data.get('nextPageToken')
 if not token:break
else:raise SystemExit('inventory pagination limit')
old=['gameOpsFarmTransaction','gameOpsAdmin','gameOpsDailyChallenges','gameOpsRedeem']
observers=['gameOpsRefinement'+s for s in ('Receipt','DailyStone','GiftStone','ChestStone','Economy','Battle','State','FarmSnapshot')]
for region,names in [('asia-east1',old+observers),('asia-southeast1',old)]:
 for name in names:
  row=rows.get('projects/homebasedb/locations/'+region+'/functions/'+name,{})
  env=row.get('serviceConfig',{}).get('environmentVariables',{})
  if row.get('state')!='ACTIVE' or env.get('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED')!='false':raise SystemExit('active/closed gate mismatch: '+name)
  if name in observers and env.get('NEXUS_REFINEMENT_STATISTICS_ENABLED')!='false':raise SystemExit('statistics not closed')
def sha(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
summary={'functions':{n:sha(v) for n,v in rows.items()},'hosting':sha(get('https://firebasehosting.googleapis.com/v1beta1/sites/homebasedb/releases?pageSize=1'))}
if phase=='before':
 path=root/'backend-before.private.json'
 if path.exists():
  if json.loads(path.read_text())!=summary:raise SystemExit('Saved preflight backend baseline drift; review without overwriting')
 else:
  with path.open('x') as f:json.dump(summary,f)
else:
 if summary!=json.loads((root/'backend-before.private.json').read_text()):raise SystemExit('Functions or B3 Hosting drift; inspect without republishing')
print('Existing Functions and Hosting verified; release-control/statistics gates remain false')
'''

MARKER=r'''import json,os,sys
from pathlib import Path
kind=sys.argv[1];root=Path(__file__).parent;p=json.loads((root/'plan.json').read_text())
if kind not in ('publication','rollback'):raise SystemExit('invalid attempt kind')
marker=Path.home()/('.nexus-player-compat-'+kind+'-attempt.json')
fd=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'w') as f:json.dump({'kind':kind,'preparedDir':str(root),'publicationCommit':p['publicationCommit'],'rollbackCandidate':p['rollbackCommit'],'automaticRetry':False},f);f.flush();os.fsync(f.fileno())
print('Reserved one attempt: '+str(marker))
'''

ROLLBACK_GUARD=r'''import datetime as dt,json,sys
from pathlib import Path
root=Path(__file__).parent;p=json.loads((root/'plan.json').read_text());a=json.loads(Path(sys.argv[1]).read_text())
required=['noV2FarmsVerified','noUnresolvedTransactionsVerified','affectedTabsSafelyStoppedAndRefreshed','separateRollbackApproved']
if a.get('publicationCommit')!=p['publicationCommit'] or any(a.get(k) is not True for k in required) or not a.get('operator') or not a.get('evidenceReferences'):raise SystemExit('Separate rollback safety evidence/approval missing; use forward repair')
t=dt.datetime.fromisoformat(a.get('verifiedAt','').replace('Z','+00:00'))
if t.tzinfo is None or not 0<=(dt.datetime.now(dt.timezone.utc)-t).total_seconds()<=900:raise SystemExit('Rollback evidence older than 15min or invalid')
print('Operator-reviewed rollback evidence accepted; these assertions are not an automated census or browser-journal proof')
'''


def render(plan,out):
 repo=shlex.quote(plan['repo']);pub=plan['publicationCommit'];back=plan['rollbackCommit'];base=plan['baseCommit']
 prefix='''#!/usr/bin/env bash
set -euo pipefail
umask 077
NEXUS_OP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
NEXUS_REPO='''+repo+'''
cd "$NEXUS_OP_DIR"
NEXUS_ORIGIN="$(git -C "$NEXUS_REPO" remote get-url origin)"
case "$NEXUS_ORIGIN" in
  https://github.com/duncanyen/kids-checkin.git|https://github.com/duncanyen/kids-checkin|git@github.com:duncanyen/kids-checkin.git) ;;
  *) echo "Origin changed; stop for review"; exit 1 ;;
esac
'''
 source='''gh api --hostname github.com --method GET repos/duncanyen/kids-checkin/pages > "$NEXUS_OP_DIR/pages.private.json"
python3 -c 'import json; p=json.load(open("pages.private.json")); assert p.get("source")=={"branch":"main","path":"/"} and p.get("build_type")=="legacy", "Pages source must be verified main/root legacy; stop for review"'
'''
 main_guard=lambda rev:'test "$(git -C "$NEXUS_REPO" ls-remote origin refs/heads/main | cut -f1)" = '+shlex.quote(rev)+' || { echo "Remote main drift; stop for review"; exit 1; }\n'
 # Only run generated scripts after separate approval; preparation never invokes them.
 preflight=prefix+source+main_guard(base)+'''python3 check-public.py base > public-before.json
python3 check-backend.py before > backend-before.log
'''+main_guard(base)+f'echo "PLAYER_COMPAT_PREFLIGHT_READY_FOR_APPROVAL; publication commit {pub}; no push executed"\n'
 publish=prefix+'''test "${NEXUS_PLAYER_APPROVAL:-}" = "APPROVE_PLAYER_COMPAT_38_CLOSED" || { echo "Publication not authorized by this preparation"; exit 1; }
test ! -e "$HOME/.nexus-player-compat-publication-attempt.json" || { echo "Previous attempt exists; postcheck only"; exit 1; }
'''+source+main_guard(base)+'''python3 check-public.py base > public-before.json
python3 check-backend.py before > backend-before.log
'''+main_guard(base)+'''python3 reserve-attempt.py publication
trap 'echo "Attempt recorded. Do not repeat push; use postcheck-publication.sh and retain this directory."' EXIT
'''+f'git -C "$NEXUS_REPO" push origin {pub}:refs/heads/main 2>&1 | tee publication-push.log\n'+'''echo "Push finished. GitHub Pages may still be building; run read-only postcheck-publication.sh."
'''
 post=prefix+main_guard(pub)+source+'''gh api --hostname github.com --method GET repos/duncanyen/kids-checkin/pages/builds/latest > latest-build.private.json
'''+f'''python3 -c 'import json; p=json.load(open("latest-build.private.json")); assert p.get("commit")=="{pub}" and p.get("status")=="built", "Pages build not yet verified; wait and rerun postcheck only"'
'''+'''python3 check-public.py candidate > public-after.json
python3 check-backend.py after > backend-after.log
echo "PLAYER_COMPAT_ARTIFACTS_VERIFIED; V1 gameplay and safe-update manual acceptance remain pending; no migration."
'''
 rollback=prefix+'''test "${NEXUS_PLAYER_ROLLBACK_APPROVAL:-}" = "APPROVE_REVIEWED_PLAYER_ROLLBACK" || { echo "Rollback requires separate approval"; exit 1; }
test ! -e "$HOME/.nexus-player-compat-rollback-attempt.json" || { echo "Previous rollback attempt exists; postcheck only"; exit 1; }
: "${NEXUS_ROLLBACK_EVIDENCE:?Provide reviewed fresh evidence, never invent true values}"
python3 rollback-evidence.py "$NEXUS_ROLLBACK_EVIDENCE"
'''+source+main_guard(pub)+'''python3 check-public.py candidate > rollback-public-before.json
python3 check-backend.py after > rollback-backend-before.log
python3 reserve-attempt.py rollback
trap 'echo "Rollback attempt recorded. Do not repeat push; inspect remote main and Pages build first."' EXIT
'''+f'git -C "$NEXUS_REPO" push origin {back}:refs/heads/main 2>&1 | tee rollback-push.log\n'
 postback=prefix+main_guard(back)+source+'''gh api --hostname github.com --method GET repos/duncanyen/kids-checkin/pages/builds/latest > rollback-build.private.json
'''+f'''python3 -c 'import json; p=json.load(open("rollback-build.private.json")); assert p.get("commit")=="{back}" and p.get("status")=="built", "Rollback build not yet verified; read-only postcheck only"'
'''+'''python3 check-public.py base > rollback-public-after.json
python3 check-backend.py after > rollback-backend-after.log
echo "ROLLBACK_ARTIFACTS_VERIFIED; manual game acceptance remains pending."
'''
 for name,text in [('preflight-only.sh',preflight),('publish-after-approval.sh',publish),('postcheck-publication.sh',post),('rollback-after-separate-approval.sh',rollback),('postcheck-rollback.sh',postback),('check-public.py',PUBLIC_CHECK),('check-backend.py',BACKEND_CHECK),('reserve-attempt.py',MARKER),('rollback-evidence.py',ROLLBACK_GUARD)]:
  (out/name).write_text(text)
  if name.endswith('.sh'):(out/name).chmod(0o700)


def prepare(repo,out):
 m=load_builder();repo=repo.resolve();out=out.resolve()
 remote=git(repo,'remote','get-url','origin')
 if remote not in (REMOTE,'https://github.com/duncanyen/kids-checkin','git@github.com:duncanyen/kids-checkin.git'):raise ValueError('EXACT_GITHUB_ORIGIN_REQUIRED')
 if out.is_relative_to(repo):raise ValueError('PREPARE_OUTSIDE_USER_WORKTREE')
 out.mkdir(parents=True,mode=0o700,exist_ok=False)
 m.ROOT=repo
 with contextlib.redirect_stdout(io.StringIO()):artifact=m.build(out/'artifact')
 for row in artifact['files']:
  if row['baseSha256'] is None:continue
  data=subprocess.check_output(['git','-C',str(repo),'show',m.BASE+':'+row['path']])
  if hashlib.sha256(data).hexdigest()!=row['baseSha256']:raise ValueError('ORIGINAL_BACKUP_HASH_MISMATCH')
  path=out/'original-files'/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
 pub,back,tree=make_commits(repo,artifact,out,dt.datetime.now(dt.timezone.utc).isoformat())
 ref='refs/nexus-player-compat/'+uuid.uuid4().hex
 git(repo,'update-ref',ref+'/publication',pub);git(repo,'update-ref',ref+'/rollback-candidate',back)
 git(repo,'bundle','create',str(out/'prepared-commits.bundle'),ref+'/publication',ref+'/rollback-candidate','^'+m.BASE)
 # Verify bundle is usable with exact base prerequisite, without fetching or changing main.
 git(repo,'bundle','verify',str(out/'prepared-commits.bundle'))
 plan={**artifact,'mode':'COMMANDS_PREPARED_NOT_EXECUTED','repo':str(repo),'publicationCommit':pub,'rollbackCommit':back,
       'publicationTree':tree,'localRefPrefix':ref,'published':False,'mainChanged':False,'rollbackSafetyVerified':False,
       'pagesSourceVerified':False,'allFeaturesMustRemainClosed':True}
 (out/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n');render(plan,out)
 (out/'rollback-evidence-template.json').write_text(json.dumps({'publicationCommit':pub,'noV2FarmsVerified':False,
  'noUnresolvedTransactionsVerified':False,'affectedTabsSafelyStoppedAndRefreshed':False,'separateRollbackApproved':False,
  'operator':'','verifiedAt':'','evidenceReferences':[]},indent=2)+'\n')
 print(json.dumps({'status':plan['mode'],'fileCount':38,'publicationCommit':pub,'rollbackCommit':back,'preparedDir':str(out),
                   'mainChanged':False,'publicationAuthorized':False,'rollbackAuthorized':False,'featuresActivated':False},ensure_ascii=False,indent=2))
 return plan


if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 a=p.parse_args()
 try:prepare(a.repo,a.output)
 except (ValueError,OSError,subprocess.SubprocessError) as e:raise SystemExit('Preparation stopped: '+(str(e) if isinstance(e,ValueError) else type(e).__name__))
