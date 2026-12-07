#!/usr/bin/env python3
"""Read-only card flipping public Pages artifact verification. No credentials, deployment or player transactions."""
import argparse,concurrent.futures,hashlib,json,sys,time,urllib.request,urllib.error
from pathlib import Path
COMMIT='38ec0da3a83b103245370b5d55b9c655c8303d2b'
HASHES={'css/farm-cards.css': 'e8420f16085a67c82e41566244b12b6242feb9e2811135c5705b3f8b20ba8f61', 'js/farm/card-art.js': '7fd63ac7ccc84cf07394223b21188896e2aae452c93e9cae284c5b0f3e4aee61', 'js/farm/cards-ui.js': '1ca7d19d0839099b368034b80c5300b264b4f764c5c6d2fea90bb26fb091cdd2', 'js/farm/client-release.js': '9ea5b496a56900286cf57a7aa39fc29bd14d233f5f587f71bc43e432aa30c578'}
BASE='https://duncanyen.github.io/kids-checkin/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def check_file(rel,expected):
 request=urllib.request.Request(BASE+rel+'?card_flip_check='+COMMIT+'&at='+str(time.time_ns()),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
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
 result={'status':'CARD_FLIP_UI_ARTIFACTS_VERIFIED' if passed else 'PUBLIC_ARTIFACTS_NOT_YET_VERIFIED','publicationCommit':COMMIT,'checkedFiles':len(rows),'matchedFiles':sum(x['matches'] for x in rows),'files':rows,'productionWrites':False,'deploymentExecuted':False,'featureActivation':False,'manualCardFlipAcceptance':'PENDING','limitations':['selected four card-flip UI files only; not installed PWA cache or a player transaction test'],'output':str(out)}
 out.mkdir(parents=True,mode=0o700);(out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if passed else 2
if __name__=='__main__':
 try:raise SystemExit(main())
 except ValueError as e:raise SystemExit(str(e))
