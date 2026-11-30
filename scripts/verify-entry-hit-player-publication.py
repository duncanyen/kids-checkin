#!/usr/bin/env python3
"""Read-only four-file monster entry-hit publication verification. No credentials, deployment or player transactions."""
import argparse,concurrent.futures,hashlib,json,sys,time,urllib.request,urllib.error
from pathlib import Path
COMMIT='3730d29cbb6581edb15841bc2cfcd408b58e3390'
HASHES={'js/farm/combat-damage.js': 'f2f6e36ab3e84708730276339c5d963f5e667983cbf30851001db1c3607c94c6', 'js/farm/verified-combat.js': 'f4ff4a816f06badb38824424e3855f9e6590071d71b5a9dec18a3eacdf329568', 'js/farm/dragon.js': '95a328209530e8c51ac869f869bc76730698f0365a6cd6c2e61359850b81514f', 'js/farm/client-release.js': '04cf958c2b8e78c61c20c866f057992d6d4b35e8ac61f1b71fc9315e10cc70be'}
BASE='https://duncanyen.github.io/kids-checkin/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def check_file(rel,expected):
 request=urllib.request.Request(BASE+rel+'?weapon_ui_check='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
 try:
  with urllib.request.build_opener(NoRedirect()).open(request,timeout=30) as r:
   data=r.read(4*1024*1024+1)
   if len(data)>4*1024*1024:return {'path':rel,'matches':False,'error':'RESPONSE_TOO_LARGE'}
   actual=hashlib.sha256(data).hexdigest()
   return {'path':rel,'matches':actual==expected,'sha256':actual,'expectedSha256':expected}
 except urllib.error.HTTPError as e:return {'path':rel,'matches':False,'http':e.code}
 except (urllib.error.URLError,TimeoutError,OSError) as e:return {'path':rel,'matches':False,'error':type(e).__name__}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args(argv)
 out=a.output.expanduser().resolve()
 if out.exists():raise ValueError('NEW_OUTPUT_DIRECTORY_REQUIRED')
 if any((x/'.git').exists() for x in [out,*out.parents]):raise ValueError('OUTPUT_OUTSIDE_GIT_REQUIRED')
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(lambda x:check_file(*x),HASHES.items()))
 passed=all(x['matches'] for x in rows)
 result={'status':'ENTRY_HIT_PLAYER_ARTIFACTS_VERIFIED' if passed else 'PUBLIC_ARTIFACTS_NOT_YET_VERIFIED','publicationCommit':COMMIT,'checkedFiles':len(rows),'matchedFiles':sum(x['matches'] for x in rows),'files':rows,'productionWrites':False,'deploymentExecuted':False,'featureActivation':False,'manualCombatAcceptance':'PENDING','limitations':['selected four publication files only; not installed PWA cache or a player transaction test'],'output':str(out)}
 out.mkdir(parents=True,mode=0o700);(out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if passed else 2
if __name__=='__main__':
 try:raise SystemExit(main())
 except ValueError as e:raise SystemExit(str(e))
