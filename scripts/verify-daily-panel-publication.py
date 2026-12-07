#!/usr/bin/env python3
"""Read-only daily mission UI public Pages artifact verification. No credentials, deployment or player transactions."""
import argparse,concurrent.futures,hashlib,json,sys,time,urllib.request,urllib.error
from pathlib import Path
COMMIT='63a0f047ce1927406a8e4b4ead2714d97be6d1ca'
HASHES={'css/farm-daily.css': '3278c02785f124bfc5b248f8e49d29829a9944999ebd96b9e5a0141771fb4e79', 'js/farm/daily-ui.js': 'e0156f350cb89b919b9749b8a8914be1566f5bc18429ae860641973c3e7febac', 'js/farm/client-release.js': 'a88f5621eb55c009d86cec70d3db1aba456c88d5bb821d1df8fe20179de9179b', 'assets/farm/refinement/v1/refinement_stone.png': 'bccfe01d1cf19507fb398d2f44b3f24b3b27bb2ff51b39f42fc52ab4bad7a44c'}
BASE='https://duncanyen.github.io/kids-checkin/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def check_file(rel,expected):
 request=urllib.request.Request(BASE+rel+'?daily_ui_check='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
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
 result={'status':'DAILY_PANEL_UI_ARTIFACTS_VERIFIED' if passed else 'PUBLIC_ARTIFACTS_NOT_YET_VERIFIED','publicationCommit':COMMIT,'checkedFiles':len(rows),'matchedFiles':sum(x['matches'] for x in rows),'files':rows,'productionWrites':False,'deploymentExecuted':False,'featureActivation':False,'manualDailyPanelAcceptance':'PENDING','limitations':['three changed daily UI files and the existing stone icon; not installed PWA cache or a player reward test'],'output':str(out)}
 out.mkdir(parents=True,mode=0o700);(out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if passed else 2
if __name__=='__main__':
 try:raise SystemExit(main())
 except ValueError as e:raise SystemExit(str(e))
